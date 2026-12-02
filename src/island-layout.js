import * as THREE from 'three'

const home = [
  ['cottage-tall', -84, 49, -0.38], ['cottage-low', -77, 54, 0.34],
  ['cottage-low', -91, 40, 0.31], ['cottage-tall', -80, 34, -0.17],
  ['cottage-low', -62, 37, -0.30], ['cottage-tall', -66, 22, 0.34],
]
const glasshouse = { x: 5, z: -15.5, heading: -0.17 }
const lookout = { x: 94, z: 22 }
const dock = { x: -61, z: 60, y: 1.87, heading: Math.PI + 0.65, width: 2.86, length: 9.0 }
const terrace = { x: -77.2, z: 58.4, heading: -0.13, radius: 6.02, elevation: 4.28 }
const mainPoints = [[-56,66.7],[-60.4,60.7],[-66,54],[-72,49],[-74,42],[-70,34],
  [-62,28],[-55,17],[-47,4],[-33,2],[-18,-4],[-9,-5],[5,-2.3],
  [20,-6],[33,6],[47,10],[56,3],[64,-5],[75,0],[83,10],[92,15.5],[101.3,19]]
const returnPoints = [[101.3,19],[99,26],[94,28],[84,35],[72,38],[61,31],[48,23],[34,23],[17,16],
  [6,12],[-5,10],[-19,11],[-33,14],[-46,21],[-55,28],[-62,28]]

function roadCurve(points) {
  const curve = new THREE.CatmullRomCurve3(points.map(([x, z]) => new THREE.Vector3(x, 0, z)), false, 'centripetal')
  curve.arcLengthDivisions = 750
  return curve
}

export const route = roadCurve(mainPoints)
const coastalPath = roadCurve(returnPoints)
const gardenEntrance = roadCurve([[5,-2.3],[4.91,-7.41],[4.33,-11.0]])
const pavilionEntrance = roadCurve([[94,28.5],[94,26.2],[94,24.7]])
const terracePath = roadCurve([[-65.4,54.8],[-70.2,56.3],[-75.2,58.25]])
const houses = home.map(([asset, x, z, heading]) => ({
  asset, x, z, heading, width: asset.endsWith('tall') ? 8.2 : 6.6, depth: asset.endsWith('tall') ? 6.3 : 5.3,
}))
const obstacles = [...houses, { ...glasshouse, width: 11.2, depth: 8.8 }]
const padSites = [...houses.map(({ x, z }) => ({ x, z, radius: 7.1 })), terrace,
  { x: glasshouse.x, z: glasshouse.z, radius: 7.6, gradingRadius: 27, levelRadius: 8.1, elevation: 14.1 },
  { x: lookout.x, z: lookout.z, radius: 13.25, elevation: 13.05 },
  { x: -60.8, z: 59.8, radius: 3.35, elevation: 1.91 }]

export const landscapePaths = [
  { name: 'HarborPromenade', curve: route, width: 2.75, primary: true },
  { name: 'CoastalReturn', curve: coastalPath, width: 1.61 },
  { name: 'RoseGardenWalk', curve: gardenEntrance, width: 2.06 },
  { name: 'PavilionStepsWalk', curve: pavilionEntrance, width: 1.65 },
  { name: 'TerraceWalk', curve: terracePath, width: 1.65 },
]

export { dock, glasshouse, houses, lookout, obstacles, padSites, terrace }
