import * as THREE from 'three'

const flightPaths = [
  [-21, 49, 45, 22, 13, 0.151, 1.57, 0.91],
  [-24, 53, 57, 27, 17, 0.128, 1.09, 0.84],
  [3, 55, 80, 24, 15, 0.101, 2.02, 0.89],
  [-5, 13, 72, 45, 29, 0.103, 2.50, 0.81],
  [43, 24, 74, 49, 26, 0.113, 5.21, 0.99],
  [14, -25, 84, 39, 35, 0.091, 4.23, 0.85],
]

function positionAt(path, time, destination) {
  const [x, z, rx, rz, altitude, speed, phase] = path
  const a = phase + time * speed
  return destination.set(
    x + Math.cos(a) * rx + Math.sin(a * 2 + phase) * 7.0,
    altitude + Math.sin(a * 2.2 + phase) * 2.45 + Math.cos(a * 3.4) * 0.68,
    z + Math.sin(a) * rz + Math.cos(a * 2 - phase) * 3.9,
  )
}

export function addGulls(scene, template) {
  const parts = []
  template.traverse(part => { if (part.isMesh) parts.push(part) })
  const birds = flightPaths.map((path) => {
    const body = new THREE.Group()
    const left = new THREE.Group()
    const right = new THREE.Group()
    body.add(left, right)
    left.position.x = -0.12
    right.position.x = 0.12
    for (const part of parts) {
      const copy = part.clone()
      copy.castShadow = copy.receiveShadow = false
      if (part.name.includes('seagull-left')) {
        copy.position.x -= left.position.x
        left.add(copy)
      } else if (part.name.includes('seagull-right')) {
        copy.position.x -= right.position.x
        right.add(copy)
      } else {
        body.add(copy)
      }
    }
    body.scale.setScalar(path[7])
    scene.add(body)
    return { body, left, right, path }
  })
  const positions = birds.map(({ body }) => body.position)
  const ahead = new THREE.Vector3()
  const delta = new THREE.Vector3()
  const behind = new THREE.Vector3()
  const bank = new THREE.Vector3()

  function update(time) {
    for (const { body, left, right, path } of birds) {
      positionAt(path, time, body.position)
      positionAt(path, time + 0.29, ahead)
      positionAt(path, time - 0.29, behind)
      delta.subVectors(ahead, body.position)
      bank.subVectors(behind, body.position).cross(delta)
      const pitch = Math.atan2(delta.y, Math.hypot(delta.x, delta.z))
      const yaw = Math.atan2(-delta.x, -delta.z)
      const roll = THREE.MathUtils.clamp(bank.y * 0.88, -0.36, 0.36)
      body.rotation.set(pitch, yaw, roll, 'YXZ')
      const activity = Math.max(0, Math.sin(time * 0.62 + path[6]))
      const stroke = Math.sin(time * 15.0 + path[6] * 6.5) * activity ** 1.3
      left.rotation.z = -0.06 - stroke * 0.58
      right.rotation.z = 0.06 + stroke * 0.58
    }
  }

  return { positions, update }
}
