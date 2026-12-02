import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { coast, gradeSites, heightAt, makeTerrain, noise, seedRandom, surfaceHeight } from './terrain.js'
import { addGulls } from './gulls.js'
import { addGardenSwing, swingSite } from './garden-swing.js'
import { addMeadow } from './meadow.js'
import { addCoastalTrees } from './coastal-trees.js'
import { addIslandPool, nearPool, poolWalkingSurface } from './island-pool.js'
import { loadSurfaces, setSurface, setTidalRock, setTreeFoliage } from './surfaces.js'

import { dock, glasshouse, houses, landscapePaths, lookout, obstacles, padSites, route, terrace } from './island-layout.js'

export { route }

const models = ['garden-swing', 'tidal-pool', 'shore-rocks', 'cottage-tall', 'cottage-low', 'conservatory', 'pavilion', 'dock',
  'rowboat', 'olive', 'cypress', 'lantern', 'wildflowers', 'bougainvillea', 'harbor-terrace', 'seagull', 'meadow', 'coastal-trees']
export const walkSpeed = 1.035
export const stops = [
  { title: '木码头', caption: '湾里的小船随浪轻晃', look: new THREE.Vector3(-50, .99, 66.3) },
  { title: '玻璃花房', caption: '石径尽头的玫瑰花房', look: new THREE.Vector3(5, 16.7, -15.5) },
  { title: '观海亭', caption: '从铜顶亭回望海湾', look: new THREE.Vector3(71, 15.5, 27) },
]

const routeSamples = route.getSpacedPoints(370)
const [, coastal, garden, pavilion, terraceWalk] = landscapePaths
const loopSamples = coastal.curve.getSpacedPoints(275)
const landSamples = routeSamples.concat(loopSamples, garden.curve.getSpacedPoints(20),
  pavilion.curve.getSpacedPoints(14), terraceWalk.curve.getSpacedPoints(24))
  .filter(point => coast(point.x, point.z) > 2.4)

export function nearestRoutePoint(x, z) {
  let index = 0
  let distance = Infinity
  for (let i = 0; i < routeSamples.length; i++) {
    const point = routeSamples[i]
    const candidate = (point.x - x) ** 2 + (point.z - z) ** 2
    if (candidate < distance) {
      index = i
      distance = candidate
    }
  }
  return index / (routeSamples.length - 1)
}

stops[0].progress = 0.006
stops[1].progress = nearestRoutePoint(5, -2.3)
stops[2].progress = 1

function localXZ(x, z, site) {
  const dx = x - site.x
  const dz = z - site.z
  const cos = Math.cos(site.heading)
  const sin = Math.sin(site.heading)
  return [cos * dx - sin * dz, sin * dx + cos * dz]
}

export function walkingSurface(x, z) {
  const poolGround = poolWalkingSurface(x,z)
  if (poolGround !== undefined) return poolGround
  const [dockX, dockZ] = localXZ(x, z, dock)
  if (Math.abs(dockX) <= dock.width * 0.47 && dockZ <= 0.35 && dockZ >= -dock.length + 0.1) {
    return dock.y + 0.10
  }
  if (coast(x, z) < 1.8) return null
  const hillY = surfaceHeight(x, z)
  if (Math.hypot(x - lookout.x, z - lookout.z) < 3.72) return hillY + 0.71
  const [terraceX, terraceZ] = localXZ(x, z, terrace)
  if (Math.abs(terraceX) < 3.92 && Math.abs(terraceZ) < 2.41) return terrace.elevation + 0.24
  return hillY + 0.085
}

const trees = []
const boulders = []
const columns = Array.from({ length: 6 }, (_, i) => {
  const angle = (i + 0.5) * Math.PI / 3
  return { x: lookout.x + 3.16 * Math.cos(angle), z: lookout.z - 3.16 * Math.sin(angle) }
})

export function canWalk(x, z) {
  if (walkingSurface(x, z) === null) return false
  const [swingX, swingZ] = localXZ(x,z,swingSite)
  if (Math.hypot(Math.abs(swingX)-1.29,swingZ)<.30) return false
  if (obstacles.some((site) => {
    const [xx, zz] = localXZ(x, z, site)
    return Math.abs(xx) < site.width / 2 + 0.23 && Math.abs(zz) < site.depth / 2 + 0.23
  })) return false
  if (trees.some(site => (site.x - x) ** 2 + (site.z - z) ** 2 < 0.53)) return false
  if (columns.some(site => (site.x - x) ** 2 + (site.z - z) ** 2 < 0.34)) return false
  if (boulders.some(site => Math.abs(site.x - x) < site.radius &&
    (site.x - x) ** 2 + (site.z - z) ** 2 < site.radius ** 2)) return false
  return true
}

function makeProp(template, x, z, heading = 0, scale = 1, y = heightAt(x, z)) {
  const prop = template.clone()
  prop.position.set(x, y, z)
  prop.rotation.y = heading
  prop.scale.setScalar(scale)
  return prop
}

const stamp = new THREE.Object3D()
const tint = new THREE.Color()

function scatterMesh(geo, material, poses, color, shadow = false) {
  const mesh = new THREE.InstancedMesh(geo, material, poses.length)
  poses.forEach((pose, i) => {
    stamp.position.set(pose.x, pose.y, pose.z)
    stamp.rotation.set(pose.rx || 0, pose.heading || 0, pose.rz || 0)
    const s = pose.scale
    if (Array.isArray(s)) stamp.scale.set(...s)
    else stamp.scale.setScalar(s)
    stamp.updateMatrix()
    mesh.setMatrixAt(i, stamp.matrix)
    if (color) mesh.setColorAt(i, tint.set(color).multiplyScalar(pose.tint ?? 1))
  })
  mesh.castShadow = shadow
  mesh.receiveShadow = true
  mesh.computeBoundingSphere()
  return mesh
}

function instanceAsset(scene, template, poses, shadow = false) {
  template.updateMatrixWorld(true)
  template.traverse((part) => {
    if (!part.isMesh) return
    const geo = part.geometry.clone().applyMatrix4(part.matrixWorld)
    scene.add(scatterMesh(geo, part.material, poses, '#ffffff', shadow))
  })
}

function pathDistance(x, z, max) {
  const limit = max * max
  let nearest = limit
  for (const p of landSamples) {
    const dx = p.x - x
    if (Math.abs(dx) < max) nearest = Math.min(nearest, dx * dx + (p.z - z) ** 2)
  }
  return Math.sqrt(nearest)
}

function fromBuilding(x, z, extra) {
  return !nearPool(x,z,Math.max(.6,extra)) && padSites.every(p => Math.hypot(x - p.x, z - p.z) > p.radius + extra)
}

function addShoreRocks(scene, surfaces, template, elapsed) {
  const rng = seedRandom(439)
  const poses = Array.from({ length: 6 }, () => [])
  boulders.length = 0
  for (let i = 0; i < 8500; i++) {
    const x = rng() * 248 - 124
    const z = rng() * 159 - 83
    const edge = coast(x, z)
    const detail = noise(x * 0.041 + 84, z * 0.041 - 41)
    const outcrop = noise(x*.083 + z*.042, z*.15-x*.041)
    const inside = edge > -4.4 && edge < 6.2 && rng() < .07 + outcrop*outcrop*1.65
    const shelf = edge >= 6.2 && noise(x * 0.124, z * 0.124) > 0.73 && rng() > 0.81
    if (!inside && !shelf) continue
    const size = inside ? (0.31 + rng() ** 2.4 * 2.5) * (0.53 + detail * 0.85) : 0.23 + rng() ** 2.4 * 1.35
    const scale = [size * (1.10 + rng() * .57), size * (.58 + detail * .78), size * (.59 + rng() * .52)]
    const spread = Math.max(scale[0], scale[2])
    const shoreNearDock = x > -70 && x < -49 && z > 54
    const beach = x > -70 && x < 46 && z > 16 && edge < 1.1
    if (shoreNearDock || (beach && rng() < 0.58) ||
      pathDistance(x, z, 7.0) < 1.88 + spread || !fromBuilding(x, z, spread * 0.65)) continue
    const y = surfaceHeight(x, z) - size * (.015+rng()*.08)
    poses[i % poses.length].push({ x, z, y, heading: detail*1.35 + (rng()-.5)*(size < .7 ? 4.8 : .63),
      scale, tint: 0.81 + rng() * 0.31, rz: (rng() - 0.5) * 0.15 })
    if (edge > 1.8 && size > 0.88) boulders.push({ x, z, radius: spread * 0.78 })
  }
  const material = template.getObjectByName('ShoreRock01').material
  setTidalRock(material, surfaces.coastalRock, elapsed)
  template.updateMatrixWorld(true)
  const waterRocks = poses.map((set, index) => {
    const form = template.getObjectByName(`ShoreRock0${index + 1}`)
    const geometry = form.geometry.clone().applyMatrix4(form.matrixWorld)
    return scatterMesh(geometry, material, set, '#ffffff', true)
  })
  scene.add(...waterRocks)
  return waterRocks
}

function meadowClearance(scene) {
  // Stamp the actual path cross-sections, including the wider dock landing.
  // The spatial index keeps placement inexpensive even along a winding trail.
  const cells = new Map()
  const cellSize = 8
  function mask(x,z,radius) {
    for (let cz = Math.floor((z-radius)/cellSize); cz <= Math.floor((z+radius)/cellSize); cz++) {
      for (let cx = Math.floor((x-radius)/cellSize); cx <= Math.floor((x+radius)/cellSize); cx++) {
        const key = cx + cz*100
        if (!cells.has(key)) cells.set(key,[])
        cells.get(key).push({x,z,r2:radius*radius})
      }
    }
  }
  for (const road of scene.children.filter(mesh => mesh.userData.isIslandPath)) {
    const { position } = road.geometry.attributes
    const index = road.geometry.index
    for (let i = 0; i < index.count; i += 3) {
      const a = index.getX(i), b = index.getX(i + 1), c = index.getX(i + 2)
      const x = (position.getX(a) + position.getX(b) + position.getX(c)) / 3
      const z = (position.getZ(a) + position.getZ(b) + position.getZ(c)) / 3
      const radius = Math.max(...[a, b, c].map(j => Math.hypot(position.getX(j)-x, position.getZ(j)-z)))
      mask(x, z, radius + .16)
    }
  }
  for (const rock of boulders) mask(rock.x,rock.z,rock.radius)
  mask(swingSite.x,swingSite.z,1.23)
  mask(lookout.x,lookout.z,4.70)
  const buildings = [...obstacles, {...terrace,width:7.8,depth:4.85}]
  return (x,z) => {
    if (nearPool(x,z,.56)) return false
    const nearby = cells.get(Math.floor(x/cellSize)+100*Math.floor(z/cellSize))
    if (nearby?.some(p => (x-p.x)**2+(z-p.z)**2 < p.r2)) return false
    return buildings.every(site => {
      if (Math.abs(x-site.x) > site.width+1 || Math.abs(z-site.z) > site.width+1) return true
      const [localX,localZ] = localXZ(x,z,site)
      return Math.abs(localX) > site.width/2+.42 || Math.abs(localZ) > site.depth/2+.42
    })
  }
}

function addGarden(scene, templates, elapsed, terrain) {
  const rng = seedRandom(8317)
  trees.length = 0
  const grove = [[-90,-9],[-91,2],[-84,12],[-78,4],[-74,-15],[-55,-19],[-46,-13],[-35,-20],[-30,-18],
    [-15,-24],[-10,-33],[1,-29],[14,-22],[21,-16],[26,-21],[34,-23],[34,-10],[30,18],[47,-17],
    [57,-14],[52,35],[75,24],[81,-2],[95,35],[-92,23],[-89,33],[-60,11],[-51,-32],[-29,-46],
    [-13,-51],[6,-52],[17,-46],[35,-42],[49,-34],[62,-25],[-69,-40],[-90,-24]]
  const cypressSites = [[-90,29],[-80,24],[-53,-4],[-56,0],[-12,-42],[-8,-47],[-3,-44],[22,-36],[60,25],[63,27],[86,34],[78,-5]]
  const treePoses = (sites, min, max) => sites.map(([x, z]) => ({
    x, z, y: heightAt(x, z) - 0.12, heading: rng() * 6.28, scale: min + rng() * (max - min),
  })).filter(({ x, z }) => fromBuilding(x, z, -2.2) && pathDistance(x, z, 4.8) > 3.5)
  const olives = treePoses(grove, 0.84, 1.8)
  const cypresses = treePoses(cypressSites, 0.79, 1.52)
  // Back-slope gaps, well behind the bay viewpoints and away from paths.
  const backSlope = [[-78,-32,1.20,.76],[-28,-58,1.34,2.55],[26,-55,1.16,4.2],[60,-40,1.29,1.6]]
  for (const [x,z,scale,heading] of backSlope) {
    if (coast(x,z)>10 && fromBuilding(x,z,3) && pathDistance(x,z,6)>5)
      olives.push({x,z,y:heightAt(x,z)-.12,scale,heading})
  }
  trees.push(...olives, ...cypresses)
  instanceAsset(scene, templates.olive, olives, true)
  instanceAsset(scene, templates.cypress, cypresses, true)

  const flowerPoses = []
  const patches = [[-77,46],[-84,52],[-66,49],[-81,29],[-60,24],[-43,14],[-30,6],[-19,-9],
    [-9,-13],[-1,-8],[11,-9],[14,-15],[8,-22],[24,4],[36,18],[45,6],[61,6],[72,30],[87,28],
    [88,17],[97,26],[34,25],[56,24],[-50,-3],[-35,-25],[-16,7],[6,18],[20,15],[-91,36],
    [1.9,-8.4],[8.2,-7.4],[10.8,-9.3],[-2.8,-9.5],[-.9,-5.6]]
  for (const [cx, cz] of patches) {
    for (let i = 0; i < 7; i++) {
      const x = cx + (rng() - 0.5) * 5.6
      const z = cz + (rng() - 0.5) * 4.7
      const y = heightAt(x, z)
      if (!nearPool(x,z,.55) && coast(x, z) > 3.1 && pathDistance(x, z, 2.1) > 1.69 && Math.hypot(x-terrace.x,z-terrace.z) > 3.65 &&
        Math.hypot(x-swingSite.x,z-swingSite.z)>1.52 &&
        obstacles.every(site => {
        const [localX, localZ] = localXZ(x, z, site)
        return Math.abs(localX) > site.width / 2 + 0.2 || Math.abs(localZ) > site.depth / 2 + 0.2
      })) {
        flowerPoses.push({ x, y: y - 0.045, z, scale: 0.54 + rng() * 0.9, heading: rng() * 6.28 })
      }
    }
  }
  instanceAsset(scene, templates.wildflowers, flowerPoses)

  return addMeadow(scene, terrain, elapsed, window.matchMedia('(pointer: coarse)').matches, meadowClearance(scene), templates.meadow)
}

function makeGlowTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 64
  const ctx = canvas.getContext('2d')
  const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32)
  gradient.addColorStop(0, 'rgba(255,255,255,.96)')
  gradient.addColorStop(0.19, 'rgba(255,255,255,.70)')
  gradient.addColorStop(0.46, 'rgba(255,255,255,.28)')
  gradient.addColorStop(1, 'rgba(255,255,255,0)')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, 64, 64)
  return new THREE.CanvasTexture(canvas)
}

function addLightsAndProps(scene, templates) {
  const glow = makeGlowTexture()
  const pools = new THREE.PlaneGeometry(1.0, 1.0)
  pools.rotateX(-Math.PI / 2)
  const poolMaterial = new THREE.MeshBasicMaterial({ color: '#ffad58', map: glow, transparent: true,
    opacity: 0.27, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -2 })
  const spriteMaterial = new THREE.SpriteMaterial({ color: '#ffc777', map: glow, transparent: true, opacity: 0.30,
    depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false })
  const localLights = []
  function glowAt(x, z, y, size) {
    const sprite = new THREE.Sprite(spriteMaterial)
    sprite.position.set(x, y, z)
    sprite.scale.setScalar(size)
    scene.add(sprite)
  }
  function lightAt(x, z, y, intensity, distance) {
    const light = new THREE.PointLight('#ffc589', intensity, distance, 2)
    light.position.set(x, y, z)
    scene.add(light)
    localLights.push({ light, intensity })
  }
  const lanterns = [[-59.8,58.6],[-68.2,55.8],[-72.7,47.1],[-68.7,33.5],[-57.4,19.1],[-44.3,5.9],
    [-13.8,-3.8],[-3.7,-8.5],[15.6,-5.4],[38.4,9.6],[65.8,-2.1],[86.1,11.6],[91.5,24.8],[73.1,36.7],[42,24.7],[0.8,11.2]];
  for (const [x, z] of lanterns) {
    if (coast(x, z) < 3.0) continue
    const y = heightAt(x, z)
    scene.add(makeProp(templates.lantern, x, z, 0.18, 0.86, y))
    glowAt(x, z, y + 1.84, 2.45)
    const pool = new THREE.Mesh(pools, poolMaterial)
    pool.position.set(x, y + 0.19, z)
    pool.scale.setScalar(3.4)
    scene.add(pool)
  }
  lightAt(-72, 49, heightAt(-72, 49) + 2.0, 30, 12)
  lightAt(terrace.x, terrace.z, terrace.elevation + 2.1, 26, 8)
  lightAt(glasshouse.x,glasshouse.z,heightAt(glasshouse.x,glasshouse.z)+2.55, 76, 15)
  lightAt(94,22,heightAt(94,22)+2.32, 32, 10)
  glowAt(glasshouse.x,glasshouse.z,heightAt(glasshouse.x,glasshouse.z)+2.64,4.7)
  glowAt(94,22,heightAt(94,22)+2.89,3.5)

  for (const [x, z, height, direction, scale] of [
    [-84.0, 51.5, 1.13, -0.37, 1.32], [-83.7, 51.8, 3.72, -0.37, 1.24],
    [-81.9, 51.8, 2.9, -0.37, 0.85], [-78.7, 37.1, 3.4, -0.17, 0.91],
    [92.35, 24.55, 0.75, 1.0, 0.64], [92.43, 24.65, 2.02, 1.0, 0.62],
  ]) scene.add(makeProp(templates.bougainvillea, x, z, direction, scale, heightAt(x, z) + height))
  return (lamps) => {
    poolMaterial.opacity = 0.27 * lamps
    spriteMaterial.opacity = 0.30 * lamps
    for (const { light, intensity } of localLights) light.intensity = intensity * lamps
  }
}

export async function buildIsland(scene, elapsed) {
  gradeSites(padSites)
  const loader = new GLTFLoader()
  const glowingMaterials = new Map()
  const idleGlass = new THREE.Color('#766253')
  const [surfaces, landscape] = await Promise.all([
    loadSurfaces(), loader.loadAsync(`${import.meta.env.BASE_URL}models/island-landscape.glb`),
  ])
  const configuredMaterials = new Set()
  const entries = await Promise.all(models.map(async (name) => {
    const { scene: template } = await loader.loadAsync(`${import.meta.env.BASE_URL}models/${name}.glb`)
    template.traverse((part) => {
      if (!part.isMesh) return
      const mat = part.material
      const glass = mat.name.endsWith('glass')
      part.castShadow = !glass
      part.receiveShadow = !glass
      if (configuredMaterials.has(mat)) return
      configuredMaterials.add(mat)
      if (glass) {
        mat.side = THREE.DoubleSide
        mat.transparent = true
        mat.opacity = 0.28
        mat.depthWrite = false
      } else if (/warm(?:_dim)?$/.test(mat.name)) {
        glowingMaterials.set(mat, { color: mat.color.clone(), emissiveIntensity: mat.emissiveIntensity })
      } else if (/(olive|cypress)\d+$/.test(mat.name)) {
        setTreeFoliage(mat, elapsed, name === 'cypress')
      } else if (/(ivory|blush)$/.test(mat.name)) {
        setSurface(mat, surfaces.modelPlaster, { relief: 0.56, colorWeight: 0.58, colorGain: 2.48, patina: 0.20 })
      } else if (/(stone|bark)$/.test(mat.name)) {
        setSurface(mat, surfaces.modelStone, { relief: 0.64, colorWeight: 0.58, colorGain: 2.35 })
      } else if (/paving$/.test(mat.name)) {
        setSurface(mat, surfaces.modelPavers, { relief: 0.52, colorWeight: 0.64, colorGain: 2.26 })
      } else if (/(roof[0-2]|clay|copper)$/.test(mat.name)) {
        setSurface(mat, surfaces.modelPlaster, { relief: 0.41, colorWeight: 0.29, colorGain: 2.45 })
      }
    })
    return [name, template]
  }))
  const templates = Object.fromEntries(entries)
  for (const [asset, target] of Object.entries({dock:'0', conservatory:'1', pavilion:'2','tidal-pool':'pool','garden-swing':'swing'}))
    templates[asset].userData.destination = target
  for (const asset of ['cottage-low','cottage-tall','rowboat']) templates[asset].userData.blocksLanding = true
  const terrain = makeTerrain(landscape.scene.getObjectByName('IslandTerrain'), surfaces, elapsed)
  scene.add(terrain)
  const primaryRoad = new THREE.MeshStandardMaterial({ roughness: 0.94, side: THREE.DoubleSide })
  const secondaryRoad = new THREE.MeshStandardMaterial({ color: '#ded3bf', roughness: 0.96, side: THREE.DoubleSide })
  for (const road of [primaryRoad, secondaryRoad]) {
    setSurface(road, surfaces.gardenPaving, { relief: 0.87, colorWeight: 0.91, colorGain: 1.08 })
  }
  for (const path of landscapePaths) {
    const mesh = landscape.scene.getObjectByName(path.name)
    mesh.material = path.primary ? primaryRoad : secondaryRoad
    mesh.receiveShadow = true
    mesh.userData.isIslandPath = true
    scene.add(mesh)
  }
  const shoreRocks = addShoreRocks(scene, surfaces, templates['shore-rocks'], elapsed)
  const updatePool = addIslandPool(scene, templates['tidal-pool'], elapsed)
  for (const house of houses) scene.add(makeProp(templates[house.asset], house.x, house.z, house.heading))
  scene.add(makeProp(templates.conservatory, glasshouse.x, glasshouse.z, glasshouse.heading))
  const swing = addGardenSwing(scene, templates['garden-swing'], surfaceHeight(swingSite.x, swingSite.z))
  scene.add(makeProp(templates.pavilion, lookout.x, lookout.z))
  scene.add(makeProp(templates['harbor-terrace'], terrace.x, terrace.z, terrace.heading, 1, terrace.elevation))
  scene.add(makeProp(templates.dock, dock.x, dock.z, dock.heading, 1, dock.y))
  const boat = makeProp(templates.rowboat, -49.0, 66.35, -0.93, 0.95, 0.12)
  boat.rotation.order = 'YXZ'
  const hullSin = Math.sin(boat.rotation.y), hullCos = Math.cos(boat.rotation.y)
  boat.traverse(part => { part.castShadow = false })
  scene.add(boat)
  const updateMeadow = addGarden(scene, templates, elapsed, terrain)
  trees.push(...addCoastalTrees(scene, templates['coastal-trees'], elapsed))
  const applyLights = addLightsAndProps(scene, templates)
  const gulls = addGulls(scene, templates.seagull)
  let previousLamps = -1

  function update(time, lamps, waveHeight, camera) {
    swing.update(time)
    updatePool()
    updateMeadow(camera)
    const { x,z } = boat.position
    const fore = waveHeight(x+1.92*hullSin,z+1.92*hullCos)
    const aft = waveHeight(x-1.92*hullSin,z-1.92*hullCos)
    const right = waveHeight(x+.73*hullCos,z-.73*hullSin)
    const left = waveHeight(x-.73*hullCos,z+.73*hullSin)
    boat.position.y = .11+(fore+aft+left+right)*.25
    boat.rotation.x = Math.atan2(aft-fore,3.84)
    boat.rotation.z = Math.atan2(right-left,1.46)
    gulls.update(time)
    if (Math.abs(lamps - previousLamps) < 0.0001) return
    previousLamps = lamps
    for (const [mat, baseline] of glowingMaterials) {
      mat.color.copy(idleGlass).lerp(baseline.color, lamps)
      mat.emissiveIntensity = baseline.emissiveIntensity * lamps
    }
    applyLights(lamps)
  }
  return { update, terrain, shoreRocks, boat, swing, birdPositions: gulls.positions }
}
