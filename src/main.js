import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { addAtmosphere } from './atmosphere.js'
import { createDaylight, initialPeriod, timeLabels } from './time-of-day.js'
import { createCoastalAudio } from './coastal-audio.js'
import { createAmbientOcclusion } from './ambient-occlusion.js'
import { buildIsland, canWalk, nearestRoutePoint, route, stops, walkingSurface, walkSpeed } from './island.js'
import { swingVisit } from './garden-swing.js'
import { poolVisit } from './island-pool.js'
import './style.css'

const viewport = document.querySelector('#viewport')
const loading = document.querySelector('#loading')
const orbitButton = document.querySelector('#orbit')
const angleMenu = document.querySelector('#camera-angle')
const walkButton = document.querySelector('#walk')
const followButton = document.querySelector('#follow')
const stopButtons = [...document.querySelectorAll('[data-stop]')]
const placeButtons = [...document.querySelectorAll('[data-place]')]
const swingPush = document.querySelector('#swing-push')
const places = {
  swing: { visit: swingVisit, caption: '樱花树下的绳索秋千', aimHeight: 2.0 },
  pool: { visit: poolVisit, caption: '从池畔望向海湾', aimHeight: .27 },
  palms: { visit: { x:-56.7, z:65.8, lookX:-60.0, lookZ:47.0 }, caption:'从栈桥看椰林沙湾', aimHeight:4.75 },
}
const hint = document.querySelector('#hint')
const viewLabel = document.querySelector('#view-label')
const movement = document.querySelector('#movement')
const experience = document.querySelector('#experience')
const timeButtons = [...document.querySelectorAll('[data-period]')]
const sceneTime = document.querySelector('#scene-time')
const walkHint = 'WASD 移动 · 左键环顾 · 按住右键拖移 · 滚轮缩放'
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
const isTouch = window.matchMedia('(pointer: coarse)')
const routeLength = route.getLength()
const routeTime = Math.round(routeLength / walkSpeed / 60)
document.querySelector('#route-duration').textContent = `约 ${routeTime} 分钟`

async function start() {
  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
  })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, isTouch.matches ? 1.25 : 1.65))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.15
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  renderer.shadowMap.autoUpdate = false
  renderer.shadowMap.needsUpdate = true
  renderer.domElement.setAttribute('aria-label', '三维海岛')
  viewport.append(renderer.domElement)

  const scene = new THREE.Scene()
  scene.fog = new THREE.FogExp2('#96c9e4', 0.00085)
  const camera = new THREE.PerspectiveCamera(46, 1, 0.27, 4300)
  const orbit = new OrbitControls(camera, renderer.domElement)
  const orbitTarget = new THREE.Vector3(-5, 10, -3)
  const overview = viewport.clientWidth / viewport.clientHeight < 0.78
    ? new THREE.Vector3(70, 104, 196)
    : new THREE.Vector3(5, 73, 216)
  orbit.target.copy(orbitTarget)
  camera.position.copy(overview)
  orbit.enableDamping = !reducedMotion
  orbit.dampingFactor = 0.075
  orbit.screenSpacePanning = false
  orbit.cursor.copy(orbitTarget)
  orbit.maxTargetRadius = 105
  orbit.minDistance = 74
  orbit.maxDistance = 460
  orbit.minPolarAngle = 0.001
  orbit.maxPolarAngle = Math.PI * 0.483
  orbit.rotateSpeed = 0.69

  const daylight = createDaylight()
  const sun = new THREE.DirectionalLight()
  sun.castShadow = true
  sun.shadow.mapSize.setScalar(isTouch.matches ? 1024 : 2048)
  Object.assign(sun.shadow.camera, { near: 10, far: 410, left: -118, right: 118, top: 100, bottom: -105 })
  sun.shadow.normalBias = 0.15
  sun.shadow.bias = -0.00029
  sun.shadow.radius = 4.3
  const skylight = new THREE.HemisphereLight()
  scene.add(sun, sun.target, skylight)
  const elapsed = { value: 0 }
  const island = await buildIsland(scene, elapsed)
  const atmosphere = addAtmosphere(scene, daylight.state, island.shoreRocks, island.boat, isTouch.matches,
    () => { experience.dataset.ocean = 'spectral' })
  const updateAudio = createCoastalAudio(document.querySelector('#sound'), island.birdPositions)
  const ambientOcclusion = createAmbientOcclusion(renderer, isTouch.matches)

  let shadowPending = true
  let shadowAge = 0
  function updateLight() {
    const state = daylight.state
    sun.position.copy(state.sun).multiplyScalar(246)
    sun.position.y = Math.max(66, sun.position.y)
    sun.color.copy(state.sunColor)
    sun.intensity = state.sunlight
    skylight.color.copy(state.skyLight)
    skylight.groundColor.copy(state.groundLight)
    skylight.intensity = state.ambient
    scene.fog.color.copy(state.fog)
    renderer.toneMappingExposure = state.exposure
    shadowPending = true
  }

  updateLight()
  function selectPeriod(period) {
    if (!daylight.select(period, reducedMotion)) return
    experience.dataset.time = period
    sceneTime.value = timeLabels[period]
    for (const button of timeButtons) button.setAttribute('aria-pressed', String(button.dataset.period === period))
    if (reducedMotion) updateLight()
  }

  experience.dataset.time = initialPeriod
  sceneTime.value = timeLabels[initialPeriod]
  timeButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.period === initialPeriod)))
  timeButtons.forEach((button) => button.addEventListener('click', () => selectPeriod(button.dataset.period)))

  let mode = 'orbit'
  let following = false
  let progress = stops[0].progress
  let selected = 0
  let activePlace = null
  let walkZoom = 1
  let yaw = 0
  let pitch = 0
  const eyes = 1.66
  const position = new THREE.Vector2()
  const lookAt = new THREE.Vector3()
  const keys = new Set()
  const keyCodes = new Set(['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'KeyW', 'KeyA', 'KeyS', 'KeyD'])
  const moveButtons = [...movement.querySelectorAll('button')]
  const canvas = renderer.domElement
  const pointers = new Map()
  const ray = new THREE.Raycaster()
  const screenPoint = new THREE.Vector2()
  const pickTargets = scene.children.filter(object => object === island.terrain ||
    object.userData.isIslandPath || object.userData.destination || object.userData.blocksLanding)

  function refreshUI() {
    experience.dataset.mode = mode
    orbitButton.setAttribute('aria-pressed', String(mode === 'orbit'))
    walkButton.setAttribute('aria-pressed', String(mode === 'walk'))
    movement.hidden = mode !== 'walk' || !isTouch.matches
    angleMenu.hidden = mode !== 'orbit'
    followButton.innerHTML = following
      ? '暂停散步 <span aria-hidden="true">Ⅱ</span>'
      : '沿步道散步 <span aria-hidden="true">↗</span>'
    hint.textContent = mode === 'orbit'
      ? isTouch.matches ? '拖动旋转 · 双指缩放' : '左键旋转 · 按住右键拖移 · 滚轮缩放'
      : isTouch.matches ? '拖动环顾 · 双指缩放' : walkHint
    viewLabel.textContent = mode === 'orbit' ? '俯瞰小岛' : (places[activePlace]?.caption ?? stops[selected].caption)
    stopButtons.forEach((button, i) => {
      if (!activePlace && i === selected) button.setAttribute('aria-current', 'location')
      else button.removeAttribute('aria-current')
    })
    for (const button of placeButtons) {
      if (button.dataset.place === activePlace) button.setAttribute('aria-current','location')
      else button.removeAttribute('aria-current')
    }
  }

  function updateSelectedStop() {
    let best = 0
    stops.forEach((stop, i) => {
      if (Math.abs(stop.progress - progress) < Math.abs(stops[best].progress - progress)) best = i
    })
    if (best !== selected) {
      selected = best
      refreshUI()
    }
  }

  const orbitPosition = overview.clone()
  let compactScale = 1
  function applyWalkZoom() {
    camera.zoom = mode === 'walk' ? walkZoom : 1
    camera.updateProjectionMatrix()
  }
  function zoomWalk(factor) {
    walkZoom = THREE.MathUtils.clamp(walkZoom * factor, .75, 3)
    applyWalkZoom()
  }
  function resize() {
    const width = viewport.clientWidth
    const height = viewport.clientHeight
    camera.aspect = width / height
    const compact = camera.aspect < 1.43 && mode === 'orbit'
    camera.fov = compact ? Math.min(81, 46 * 1.43 / camera.aspect)
      : (mode === 'walk' && camera.aspect < 1 ? 64 : 46)
    if (mode === 'orbit') {
      const targetScale = THREE.MathUtils.clamp(0.75 / camera.aspect, 1, 2.0)
      camera.position.sub(orbit.target).multiplyScalar(targetScale / compactScale).add(orbit.target)
      compactScale = targetScale
    }
    applyWalkZoom()
    renderer.setSize(width, height, false)
    ambientOcclusion.resize()
  }
  window.addEventListener('resize', resize)

  function anglesFor(target, smoothing = 1) {
    const dx = target.x - camera.position.x
    const dz = target.z - camera.position.z
    const desiredYaw = Math.atan2(-dx, -dz)
    const turn = Math.atan2(Math.sin(desiredYaw - yaw), Math.cos(desiredYaw - yaw))
    yaw += turn * smoothing
    const desiredPitch = Math.atan2(target.y - camera.position.y, Math.hypot(dx, dz))
    pitch += (desiredPitch - pitch) * smoothing
  }

  function placeCamera(dt) {
    const surface = walkingSurface(position.x, position.y)
    if (surface === null) return
    const height = dt && !reducedMotion
      ? THREE.MathUtils.lerp(camera.position.y, surface + eyes, 1 - Math.exp(-dt * 12))
      : surface + eyes
    camera.position.set(position.x, height, position.y)
    camera.rotation.set(pitch, yaw, 0, 'YXZ')
  }

  function switchToOrbit() {
    if (mode === 'orbit') return
    mode = 'orbit'
    activePlace = null
    following = false
    keys.clear()
    orbit.enabled = true
    camera.position.copy(orbitPosition)
    orbit.update()
    resize()
    refreshUI()
  }

  function enterWalk() {
    if (mode === 'walk') return
    orbitPosition.copy(camera.position)
    orbit.enabled = false
    mode = 'walk'
    const point = route.getPointAt(progress)
    position.set(point.x, point.z)
    placeCamera()
    anglesFor(stops[selected].look)
    placeCamera()
    resize()
    refreshUI()
  }

  function jumpTo(i) {
    keys.clear()
    activePlace = null
    progress = stops[i].progress
    selected = i
    enterWalk()
    following = false
    const point = route.getPointAt(progress)
    position.set(point.x, point.z)
    placeCamera()
    anglesFor(stops[i].look)
    placeCamera()
    refreshUI()
  }

  function visitPlace(id) {
    const { visit, aimHeight } = places[id]
    enterWalk()
    following = false
    keys.clear()
    activePlace = id
    position.set(visit.x,visit.z)
    progress = nearestRoutePoint(visit.x,visit.z)
    updateSelectedStop()
    placeCamera()
    lookAt.set(visit.lookX, (walkingSurface(visit.x,visit.z) ?? 0)+aimHeight, visit.lookZ)
    anglesFor(lookAt)
    placeCamera()
    refreshUI()
  }

  function aimAlongPath(dt) {
    const ahead = route.getPointAt(Math.min(progress + 0.027, 1))
    lookAt.set(ahead.x, (walkingSurface(ahead.x, ahead.z) ?? camera.position.y - eyes) + eyes * 0.82, ahead.z)
    const target = progress > 0.98 ? stops[2].look : lookAt
    anglesFor(target, reducedMotion ? 1 : Math.min(1, dt * 2.1))
  }

  function toggleFollow() {
    if (following) {
      following = false
      refreshUI()
      return
    }
    if (activePlace) {
      const nearest = route.getPointAt(progress)
      position.set(nearest.x,nearest.z)
      activePlace = null
      placeCamera()
    }
    if (progress > 0.99) jumpTo(0)
    enterWalk()
    following = true
    keys.clear()
    refreshUI()
  }

  function handleKey(event, down) {
    if (mode !== 'walk' || !keyCodes.has(event.code)) return
    if (event.altKey || event.metaKey || event.ctrlKey) return
    event.preventDefault()
    if (down) {
      keys.add(event.code)
      if (following) {
        following = false
        refreshUI()
      }
    } else {
      keys.delete(event.code)
    }
  }

  function visitLandmarkAt(x, y) {
    const bounds = canvas.getBoundingClientRect()
    screenPoint.set((x - bounds.left) / bounds.width * 2 - 1, 1 - (y - bounds.top) / bounds.height * 2)
    camera.updateMatrixWorld()
    ray.setFromCamera(screenPoint, camera)
    const hit = ray.intersectObjects(pickTargets, true)[0]
    if (!hit) return
    let root = hit.object
    while (root.parent && root.parent !== scene) root = root.parent
    const destination = root.userData.destination
    if (destination in places) return visitPlace(destination)
    if (destination) return jumpTo(Number(destination))
  }
  canvas.addEventListener('pointerdown', event => {
    const rightDrag = event.pointerType === 'mouse' && event.button === 2
    if (event.button !== 0 && !rightDrag) return
    const point = { x:event.clientX, y:event.clientY, startX:event.clientX, startY:event.clientY, rightDrag, tap:!rightDrag }
    pointers.set(event.pointerId, point)
    if (pointers.size > 1) for (const p of pointers.values()) p.tap = false
    if (mode === 'walk') canvas.setPointerCapture(event.pointerId)
  })
  canvas.addEventListener('pointermove', event => {
    const p = pointers.get(event.pointerId)
    if (!p) return
    const x = event.clientX, y = event.clientY
    if (Math.hypot(x-p.startX, y-p.startY) > 6) p.tap = false
    if (mode === 'walk' && p.rightDrag) {
      if (!(event.buttons & 2)) return
      const dx = x-p.x, dy = y-p.y
      if (dx || dy) {
        if (following) {
          following = false
          refreshUI()
        }
        const metresPerPixel = .018 / walkZoom
        moveOnGround(-dx*metresPerPixel, dy*metresPerPixel)
        placeCamera()
      }
    } else if (mode === 'walk' && pointers.size === 2) {
      const other = [...pointers.values()].find(point => point !== p)
      const last = Math.hypot(p.x-other.x,p.y-other.y)
      const next = Math.hypot(x-other.x,y-other.y)
      if (last > 2 && next > 2) zoomWalk(next/last)
    } else if (mode === 'walk' && !p.tap && pointers.size === 1) {
      yaw -= (x-p.x)*.0044
      pitch = THREE.MathUtils.clamp(pitch-(y-p.y)*.0044,-1.12,1.16)
    } else if (mode === 'orbit' && !p.tap) angleMenu.value = 'free'
    p.x = x
    p.y = y
  })
  canvas.addEventListener('pointerup', event => {
    const p = pointers.get(event.pointerId)
    pointers.delete(event.pointerId)
    if (p?.tap && Math.hypot(event.clientX-p.startX,event.clientY-p.startY) <= 6)
      visitLandmarkAt(event.clientX,event.clientY)
  })
  for (const name of ['lostpointercapture','pointercancel'])
    canvas.addEventListener(name, event => pointers.delete(event.pointerId))
  canvas.addEventListener('contextmenu', event => event.preventDefault())
  canvas.addEventListener('wheel', event => {
    if (mode !== 'walk') return
    event.preventDefault()
    const pixels = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? canvas.clientHeight : 1)
    zoomWalk(Math.exp(-THREE.MathUtils.clamp(pixels,-500,500)*.0018))
  }, { passive:false })
  angleMenu.addEventListener('change', () => {
    const preset = angleMenu.value
    const damping = orbit.enableDamping
    orbit.enableDamping = false
    orbit.update()
    orbit.enableDamping = damping
    const direction = preset === 'top' ? new THREE.Vector3(0,230,1)
      : preset === 'cape' ? new THREE.Vector3(175,94,115) : overview.clone().sub(orbitTarget)
    orbit.target.copy(orbitTarget)
    camera.position.copy(orbitTarget).addScaledVector(direction, compactScale)
    orbit.update()
  })
  window.addEventListener('keydown', event => handleKey(event, true))
  window.addEventListener('keyup', event => handleKey(event, false))
  window.addEventListener('blur', () => { keys.clear(); pointers.clear() })
  isTouch.addEventListener('change', refreshUI)
  moveButtons.forEach((button) => {
    const code = button.dataset.key
    button.addEventListener('pointerdown', (event) => {
      event.preventDefault()
      button.setPointerCapture(event.pointerId)
      keys.add(code)
      if (following) {
        following = false
        refreshUI()
      }
    })
    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) {
      button.addEventListener(name, () => keys.delete(code))
    }
  })
  orbitButton.addEventListener('click', switchToOrbit)
  walkButton.addEventListener('click', enterWalk)
  followButton.addEventListener('click', toggleFollow)
  stopButtons.forEach((button, i) => button.addEventListener('click', () => jumpTo(i)))
  placeButtons.forEach(button => button.addEventListener('click', () => visitPlace(button.dataset.place)))
  swingPush.addEventListener('click', () => island.swing.push())

  function moveFreely(dt) {
    const forward = Number(keys.has('KeyW') || keys.has('ArrowUp')) - Number(keys.has('KeyS') || keys.has('ArrowDown'))
    const sideways = Number(keys.has('KeyD') || keys.has('ArrowRight')) - Number(keys.has('KeyA') || keys.has('ArrowLeft'))
    if (!(forward || sideways)) return
    const speed = dt * walkSpeed / Math.hypot(forward, sideways)
    moveOnGround(sideways*speed,forward*speed)
  }

  function moveOnGround(sideways, forward) {
    // Sample long drags along their path so a single mouse event cannot skip a barrier.
    const steps = Math.max(1,Math.ceil(Math.hypot(sideways, forward)/.18))
    const x = (sideways * Math.cos(yaw) - forward * Math.sin(yaw)) / steps
    const z = (-sideways * Math.sin(yaw) - forward * Math.cos(yaw)) / steps
    for (let i=0; i<steps; i++) {
      if (canWalk(position.x + x, position.y)) position.x += x
      if (canWalk(position.x, position.y + z)) position.y += z
    }
    const place = places[activePlace]?.visit
    if (place && Math.hypot(position.x-place.x,position.y-place.z)>7) {
      activePlace = null
      refreshUI()
    }
    progress = nearestRoutePoint(position.x, position.y)
    updateSelectedStop()
  }

  function followRoad(dt) {
    progress = Math.min(1, progress + (dt * walkSpeed) / routeLength)
    const point = route.getPointAt(progress)
    const dx = point.x - position.x
    const dz = point.z - position.y
    const distance = Math.hypot(dx, dz)
    const join = Math.min(1, dt * 4.5 / Math.max(distance, 0.00001))
    const x = THREE.MathUtils.lerp(position.x, point.x, join)
    const z = THREE.MathUtils.lerp(position.y, point.z, join)
    if (canWalk(x, z)) position.set(x, z)
    else position.set(point.x, point.z)
    if (!pointers.size) aimAlongPath(dt)
    updateSelectedStop()
    if (progress === 1) {
      following = false
      anglesFor(stops[2].look)
      refreshUI()
    }
  }

  resize()
  refreshUI()
  const startTime = performance.now()
  let lastTime = startTime
  let loaded = false
  renderer.setAnimationLoop((now) => {
    const seconds = Math.max(0, now - lastTime) / 1000
    const dt = Math.min(0.1, seconds)
    lastTime = now
    if (daylight.update(seconds)) updateLight()
    shadowAge += seconds
    if (shadowPending && shadowAge >= 0.10) {
      renderer.shadowMap.needsUpdate = true
      shadowPending = false
      shadowAge = 0
    }
    if (mode === 'orbit') orbit.update()
    else {
      if (following) followRoad(dt)
      else moveFreely(dt)
      placeCamera(dt)
    }
    const animationTime = reducedMotion ? 0 : Math.max(0,(now - startTime) / 1000)
    elapsed.value = animationTime
    atmosphere.update(animationTime, camera)
    island.update(animationTime, daylight.state.lamps, atmosphere.heightAt, camera)
    const canPush = mode === 'walk' && !following && island.swing.near(position.x,position.y)
    if (swingPush.hidden === canPush) swingPush.hidden = !canPush
    updateAudio(camera)
    atmosphere.reflection(renderer, camera)
    ambientOcclusion.draw(scene, camera)
    if (!loaded) {
      loaded = true
      loading.hidden = true
    }
  })
}

start().catch((error) => {
  console.error(error)
  loading.querySelector('span').textContent = '小岛载入失败，请确认浏览器支持 WebGL 2 后刷新。'
})
