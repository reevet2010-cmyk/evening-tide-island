export const swingSite = { x: .30, z: -8.80, heading: .32 }
export const swingVisit = { x: 3.55, z: -4.85, lookX: swingSite.x, lookZ: swingSite.z }

// The two suspension pins are on the same local X axis in the Blender asset.
export function addGardenSwing(scene, template, elevation) {
  const frame = template.clone()
  frame.position.set(swingSite.x, elevation, swingSite.z)
  frame.rotation.y = swingSite.heading
  scene.add(frame)
  const hinge = frame.getObjectByName('SwingHinge')
  let angle = 0
  let speed = 0
  let lastPushFrame
  return {
    near(x, z) {
      return Math.hypot(x-swingSite.x, z-swingSite.z) <= 5.3
    },
    push() {
      if (lastPushFrame === undefined) lastPushFrame = performance.now()
      speed = Math.max(-.84, Math.min(.84, speed + (speed < -.12 ? -.48 : .48)))
    },
    update(time) {
      if (lastPushFrame !== undefined) {
        // Manual motion follows wall time even when reduced motion freezes the breeze.
        const now = performance.now()
        const dt = Math.max(0, (now-lastPushFrame)*.001)
        lastPushFrame = now
        const damping = .22, frequency = 2.21
        const cosine = Math.cos(frequency*dt), sine = Math.sin(frequency*dt)
        const initial = angle
        const drive = (speed+damping*initial)/frequency
        const fade = Math.exp(-damping*dt)
        angle = fade*(initial*cosine + drive*sine)
        speed = fade*frequency*(drive*cosine-initial*sine)-damping*angle
        if (Math.abs(angle)+Math.abs(speed)<.001) {
          angle = speed = 0
          lastPushFrame = undefined
        }
      }
      hinge.rotation.x = angle+.010*Math.sin(time*1.56)
    },
  }
}
