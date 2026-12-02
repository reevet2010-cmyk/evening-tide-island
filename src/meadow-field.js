// Broad, continuous patches describe the same growing conditions for ground and blades.
export function meadowCoverage(x, z) {
  const alongSlope = x * .094 + z * .062 + 1.55 * Math.sin(z * .047 - x * .023)
  const acrossSlope = z * .173 - x * .091 + 1.10 * Math.sin(x * .051 + z * .061)
  return .50 + .26 * Math.sin(alongSlope) + .16 * Math.cos(acrossSlope) +
    .08 * Math.sin(alongSlope * 1.81 - acrossSlope * .73)
}
