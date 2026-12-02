import * as THREE from 'three'
import { seedRandom } from './terrain.js'
import { meadowCoverage } from './meadow-field.js'

const smooth = THREE.MathUtils.smoothstep
const tau = Math.PI * 2

function meadowMaterial(time, eye, range) {
  const material = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide })
  material.onBeforeCompile = shader => {
    shader.uniforms.meadowTime = time
    shader.uniforms.meadowEye = { value: eye }
    shader.uniforms.meadowRange = { value: range }
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>
      uniform float meadowTime, meadowRange;
      uniform vec3 meadowEye;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vec3 root = instanceMatrix[3].xyz;
        float phase = dot(root.xz,vec2(.32,.15)) - meadowTime*1.75;
        float gust = .50 + .37*sin(phase) + .24*sin(phase*.57-root.z*.18);
        float seed = fract(sin(dot(root.xz,vec2(.73,2.61)))*1541.);
        float reach = meadowRange*(.58+.42*seed);
        float visibility = 1.-smoothstep(reach*.71,reach,distance(root,meadowEye));
        float wave = (.46+gust+.13*sin(phase*2.1 + seed*6.28))*position.y*position.y*.53;
        vec3 wind = vec3(.87,-.09,.50);
        // Bring the common wind direction back into each randomly oriented tuft.
        vec3 localWind = vec3(dot(normalize(instanceMatrix[0].xyz),wind),
          dot(normalize(instanceMatrix[1].xyz),wind),dot(normalize(instanceMatrix[2].xyz),wind));
        transformed=(transformed+localWind*wave)*visibility;`)
    // Broad sky-facing normals approximate light diffusing through thin grass.
    // Both faces share that response, including when the sun is behind a blade.
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>',
      '#include <normal_fragment_begin>\nnormal *= faceDirection;')
  }
  return material
}

export function addMeadow(scene, terrain, time, compact, clearOfProps, specimens) {
  const random = seedRandom(17041)
  const eye = new THREE.Vector3()
  const range = compact ? 30 : 43
  const material = meadowMaterial(time, eye, range)
  const detail = compact ? "touch" : "near"
  const shapes = Array.from({ length: 6 }, (_, i) => specimens.getObjectByName(`Tuft_${i}_${detail}`).geometry)
  const leanShapes = Array.from({ length: 6 }, (_, i) => specimens.getObjectByName(`Tuft_${i}_distant`).geometry)
  const turfIndex = shapes.length
  shapes.push(specimens.getObjectByName(`Turf_${detail}`).geometry)
  leanShapes.push(shapes[turfIndex])
  const turfRange = compact ? 8 : 12
  const turfMaterial = meadowMaterial(time, eye, turfRange)
  const { position, waterEdge } = terrain.geometry.attributes
  const index = terrain.geometry.index
  const tiles = new Map()
  const tileSize = 10
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3()
  const normal = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0)
  const root = new THREE.Vector3(), scale = new THREE.Vector3(), orientation = new THREE.Quaternion()
  const yaw = new THREE.Quaternion(), world = new THREE.Matrix4(), tone = new THREE.Color()
  for (let i = 0; i < index.count; i += 3) {
    const ia = index.getX(i), ib = index.getX(i+1), ic = index.getX(i+2)
    const shore = (waterEdge.getX(ia)+waterEdge.getX(ib)+waterEdge.getX(ic))/3
    if (shore < 4.3) continue
    a.fromBufferAttribute(position, ia)
    b.fromBufferAttribute(position, ib).sub(a)
    c.fromBufferAttribute(position, ic).sub(a)
    normal.crossVectors(b,c).normalize()
    const slope = smooth(normal.y, .67, .91)
    if (slope === 0) continue
    const cover = meadowCoverage(a.x + (b.x+c.x)/3, a.z + (b.z+c.z)/3)
    const fertility = smooth(shore,4.3,9.8)*slope
    const count = Math.floor((.38 + 2.95*cover)*fertility*(compact ? .57 : 1) + random())
    for (let n = 0; n < count; n++) {
      let u = random(), v = random()
      if (u+v > 1) { u = 1-u; v = 1-v }
      root.copy(a).addScaledVector(b,u).addScaledVector(c,v)
      if (!clearOfProps(root.x,root.z)) continue
      const tx = Math.floor(root.x/tileSize), tz = Math.floor(root.z/tileSize)
      const key = tx + 100*tz
      let tile = tiles.get(key)
      if (!tile) {
        tile = { groups: [[],[],[]], variants: [Math.floor(random()*4), 4+Math.floor(random()*2), turfIndex] }
        tiles.set(key, tile)
      }
      const oats = random() < .035 + (1-cover)*.074
      const leafLength = (.60 + random()*.77)*(.70 + .43*cover)
      const spread = .81 + random()*.37
      scale.set(spread,leafLength,spread)
      orientation.setFromUnitVectors(up,normal)
      yaw.setFromAxisAngle(up,random()*tau)
      root.y -= .012
      world.compose(root,orientation.multiply(yaw),scale)
      const light = .80 + random()*.30
      tone.setRGB(light*(1.05-cover*.10),light*(.91+cover*.12),light*(.77+cover*.19))
      tile.groups[oats ? 1 : 0].push({ matrix: world.clone(), color: tone.clone() })
      if (random() < .42 + cover*.18 && clearOfProps(root.x+.62,root.z) &&
        clearOfProps(root.x-.62,root.z) && clearOfProps(root.x,root.z+.62) && clearOfProps(root.x,root.z-.62)) {
        tile.groups[2].push({ matrix: world.clone(), color: tone.clone() })
      }
    }
  }
  const meshes = []
  for (const tile of tiles.values()) {
    tile.groups.forEach((instances,i) => {
      if (!instances.length) return
      const turf = i === 2
      const mesh = new THREE.InstancedMesh(shapes[tile.variants[i]],turf ? turfMaterial : material,instances.length)
      mesh.name = ['Coastal fescue','Meadow seedheads','Short turf'][i]
      mesh.userData.range = turf ? turfRange : range
      mesh.userData.tuft = tile.variants[i]
      instances.forEach(({matrix,color},slot) => {
        mesh.setMatrixAt(slot,matrix)
        mesh.setColorAt(slot,color)
      })
      mesh.receiveShadow = true
      mesh.computeBoundingSphere()
      mesh.boundingSphere.radius += .3
      scene.add(mesh)
      meshes.push(mesh)
    })
  }
  return camera => {
    if (!camera) return
    eye.copy(camera.position)
    for (const mesh of meshes) {
      const distance = eye.distanceToSquared(mesh.boundingSphere.center)
      mesh.visible = distance < (mesh.userData.range + mesh.boundingSphere.radius)**2
      if (!mesh.visible) continue
      const detailed = distance < (mesh.boundingSphere.radius+(compact ? 5 : 7))**2
      mesh.geometry = (detailed ? shapes : leanShapes)[mesh.userData.tuft]
    }
  }
}
