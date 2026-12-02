// Supply the same elevations and path alignments used for walking to Blender.
import { coast, gradeSites, heightAt, noise, surfaceHeight } from '../src/terrain.js'
import { landscapePaths, padSites } from '../src/island-layout.js'
import { meadowCoverage } from '../src/meadow-field.js'

gradeSites(padSites)
const width = 268, depth = 178
const field = []
for (let z = -depth / 2; z <= depth / 2; z++) {
  for (let x = -width / 2; x <= width / 2; x++) {
    const h = heightAt(x, z)
    const slope = Math.hypot(heightAt(x + .6, z) - h, heightAt(x, z + .6) - h) / .6
    field.push([h, coast(x, z), meadowCoverage(x, z), noise(x * .15 + 17, z * .15), slope])
  }
}
const paths = landscapePaths.map(({ name, curve, width, primary = false }) => {
  const rows = []
  const steps = Math.ceil(curve.getLength() / .41)
  for (let i = 0; i <= steps; i++) {
    const t = i / steps
    const { x, z } = curve.getPointAt(t)
    const tangent = curve.getTangentAt(t)
    if (primary && coast(x, z) < 3.8) continue
    const apron = primary ? 1 + 1.55 * Math.exp(-(((t - .074) / .043) ** 2)) : 1
    const localWidth = width * apron * (.88 + .22 * noise(x * .26, z * .26))
    const row = []
    for (let j = 0; j < 5; j++) {
      const shift = (j / 4 - .5) * localWidth
      const px = x - tangent.z * shift, pz = z + tangent.x * shift
      row.push([px, -pz, surfaceHeight(px, pz) + .115])
    }
    rows.push(row)
  }
  return { name, primary, rows }
})
process.stdout.write(JSON.stringify({ width, depth, field, paths }))
