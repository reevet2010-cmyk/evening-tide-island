import * as THREE from 'three'

// The oblique projection follows Eric Lengyel's reflection-plane construction.
export function createSeaReflections(compact) {
  const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: compact ? 0 : 2 })
  const transform = new THREE.Matrix4()
  const mirror = new THREE.PerspectiveCamera()
  const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0.015)
  const viewPlane = new THREE.Plane()
  const clip = new THREE.Vector4()
  const edge = new THREE.Vector4()
  const look = new THREE.Vector3()
  const up = new THREE.Vector3()
  const lastCamera = new THREE.Vector3(Infinity, Infinity, Infinity)
  const lastLook = new THREE.Quaternion()
  const savedClearColor = new THREE.Color()
  const ready = { value: 0 }
  const framePixel = { value: new THREE.Vector2(1, 1) }
  let lastRender = -Infinity
  let sky

  function draw(renderer, scene, camera, sea) {
    const now = performance.now()
    const displacement = lastCamera.distanceToSquared(camera.position)
    const turn = lastLook.angleTo(camera.quaternion)
    const stable = displacement < 0.15 && turn < 0.013
    const cameraCut = displacement > 16 || turn > 0.16
    if (!cameraCut && now - lastRender < (stable ? 222 : 130)) return
    lastCamera.copy(camera.position)
    lastLook.copy(camera.quaternion)
    lastRender = now
    const width = Math.max(1, Math.round(Math.min(compact ? 292 : 520, camera.aspect * (compact ? 520 : 640))))
    const height = Math.max(1, Math.round(width / camera.aspect))
    if (target.width !== width || target.height !== height) {
      target.setSize(width, height)
      framePixel.value.set(1 / width, 1 / height)
    }

    mirror.position.copy(camera.position)
    mirror.position.y *= -1
    camera.getWorldDirection(look)
    look.y *= -1
    look.add(mirror.position)
    up.set(0, 1, 0).applyQuaternion(camera.quaternion)
    up.y *= -1
    mirror.up.copy(up)
    mirror.lookAt(look)
    mirror.far = camera.far
    mirror.updateMatrixWorld()
    mirror.projectionMatrix.copy(camera.projectionMatrix)
    transform.multiplyMatrices(mirror.projectionMatrix, mirror.matrixWorldInverse)
    viewPlane.copy(plane).applyMatrix4(mirror.matrixWorldInverse)
    clip.set(viewPlane.normal.x, viewPlane.normal.y, viewPlane.normal.z, viewPlane.constant)
    const values = mirror.projectionMatrix.elements
    edge.set((Math.sign(clip.x) + values[8]) / values[0],
      (Math.sign(clip.y) + values[9]) / values[5], -1, (1 + values[10]) / values[14])
    clip.multiplyScalar(2 / clip.dot(edge))
    values[2] = clip.x
    values[6] = clip.y
    values[10] = clip.z + 0.999
    values[14] = clip.w
    mirror.projectionMatrixInverse.copy(mirror.projectionMatrix).invert()

    // The water shader integrates the sky and sun itself. Transparent pixels
    // leave that radiance intact, even inside the projected reflection frame.
    sky ??= scene.children.find(child => child.userData.isAtmosphereSky)
    const previous = renderer.getRenderTarget()
    const background = scene.background
    const clearAlpha = renderer.getClearAlpha()
    const autoClear = renderer.autoClear
    const showSea = sea.visible
    const showSky = sky?.visible
    renderer.getClearColor(savedClearColor)
    try {
      sea.visible = false
      if (sky) sky.visible = false
      scene.background = null
      renderer.autoClear = true
      renderer.setClearColor(0x000000, 0)
      renderer.setRenderTarget(target)
      renderer.render(scene, mirror)
    } finally {
      renderer.setRenderTarget(previous)
      renderer.setClearColor(savedClearColor, clearAlpha)
      renderer.autoClear = autoClear
      scene.background = background
      if (sky) sky.visible = showSky
      sea.visible = showSea
    }
    ready.value = 1
  }

  return {
    uniforms: {
      reflectedScene: { value: target.texture }, reflectedTransform: { value: transform },
      reflectionReady: ready, reflectionPixel: framePixel,
    },
    draw,
  }
}
