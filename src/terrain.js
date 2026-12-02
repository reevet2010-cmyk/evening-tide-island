import * as THREE from 'three'
import { shoreMotion } from './ocean-spectrum.js'
import { excavatePool } from './island-pool.js'

const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x))
const smooth = (lo, hi, value) => {
  const t = clamp((value - lo) / (hi - lo))
  return t * t * (3 - 2 * t)
}
const mix = (a, b, t) => a + (b - a) * t

export function seedRandom(seed) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
}

function hash(x, z) {
  let n = Math.imul(x, 1836311903) ^ Math.imul(z, 2971215073)
  n = Math.imul(n ^ (n >>> 16), 0x45d9f3b)
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296
}

export function noise(x, z) {
  const ix = Math.floor(x)
  const iz = Math.floor(z)
  const sx = smooth(0, 1, x - ix)
  const sz = smooth(0, 1, z - iz)
  return mix(mix(hash(ix, iz), hash(ix + 1, iz), sx), mix(hash(ix, iz + 1), hash(ix + 1, iz + 1), sx), sz)
}

function roundMax(a, b, width) {
  const blend = Math.max(width - Math.abs(a - b), 0) / width
  return Math.max(a, b) + blend * blend * width * 0.25
}

function oval(x, z, cx, cz, rx, rz) {
  return (1 - Math.hypot((x - cx) / rx, (z - cz) / rz)) * Math.min(rx, rz)
}

export function coast(x, z) {
  const main = oval(x, z, -10, -13, 106, 69)
  const harbor = oval(x, z, -70, 26, 45, 44)
  const cape = oval(x, z, 76, 22, 37, 31)
  const land = roundMax(roundMax(main, harbor, 16), cape, 19)
  const bay = oval(x, z, -13, 66, 44, 42)
  const edge = -roundMax(-land, bay, 8)
  return edge + 4.4 * (noise(x * 0.082 + 12, z * 0.082) - 0.5) +
    1.12 * (noise(x * 0.23, z * 0.23 + 8) - 0.5)
}

const platforms = []
export function gradeSites(sites) {
  platforms.length = 0
  for (const { x, z, radius, elevation, gradingRadius = radius, levelRadius = radius*.72 } of sites) {
    platforms.push({ x, z, gradingRadius, levelRadius, y: elevation ?? naturalHeight(x, z) })
  }
}

function hill(x, z, cx, cz, ux, uz, height) {
  return height * Math.exp(-(((x - cx) / ux) ** 2 + ((z - cz) / uz) ** 2))
}

function naturalHeight(x, z) {
  const edge = coast(x, z)
  const undulation = noise(x * 0.051, z * 0.051) * 2.2 + noise(x * 0.125 + 4, z * 0.125) * 0.86
  const hills = hill(x, z, -18, -42, 53, 28, 24) + hill(x, z, 36, -18, 39, 33, 10.4) +
    hill(x, z, 88, 22, 25, 21, 8.7) + hill(x, z, -86, -9, 30, 31, 8.3)
  const ledge = 2.02 * smooth(-1, 7, edge) + 1.45 * smooth(5, 14, edge)
  return Math.max(-9.2, edge * 0.25 - 0.15) * (1 - smooth(-0.6, 5.8, edge)) +
    ledge + (undulation + hills) * smooth(0, 15, edge)
}

export function heightAt(x, z) {
  let y = naturalHeight(x, z)
  for (const site of platforms) {
    const distance = Math.hypot(site.x - x, site.z - z)
    y = mix(y, site.y, 1 - smooth(site.levelRadius, site.gradingRadius, distance))
  }
  return excavatePool(x, z, y)
}

export function surfaceHeight(x, z) {
  const west = Math.floor(x)
  const north = Math.floor(z)
  const u = x - west
  const v = z - north
  const eastHeight = heightAt(west + 1, north)
  const southHeight = heightAt(west, north + 1)
  if (u + v <= 1) return heightAt(west, north) * (1 - u - v) + eastHeight * u + southHeight * v
  return heightAt(west + 1, north + 1) * (u + v - 1) + eastHeight * (1 - v) + southHeight * (1 - u)
}

function stampRockWaterlines(data, width, height, groups) {
  const matrix = new THREE.Matrix4()
  const extent = new THREE.Box3()
  for (const group of groups) {
    const geometry = group.geometry
    geometry.computeBoundingBox()
    const position = geometry.attributes.position
    const indices = geometry.index.array
    const vertices = Array.from({ length: position.count }, () => new THREE.Vector3())
    for (let instance = 0; instance < group.count; instance++) {
      group.getMatrixAt(instance, matrix)
      extent.copy(geometry.boundingBox).applyMatrix4(matrix)
      if (extent.min.y >= 0 || extent.max.y <= 0) continue
      vertices.forEach((point,i) => point.fromBufferAttribute(position,i).applyMatrix4(matrix))
      const lines = []
      for (let i = 0; i < indices.length; i += 3) {
        const points = []
        for (let k = 0; k < 3; k++) {
          const a = vertices[indices[i + k]]
          const b = vertices[indices[i + (k + 1) % 3]]
          if ((a.y < 0) === (b.y < 0)) continue
          const t = a.y / (a.y - b.y)
          points.push({ x: mix(a.x,b.x,t), z: mix(a.z,b.z,t) })
        }
        if (points.length !== 2) continue
        const [a,b] = points
        const dx = b.x-a.x, dz = b.z-a.z
        const length2 = dx*dx + dz*dz
        if (length2 > 1e-12) lines.push({ a, b, dx, dz, length2 })
      }
      if (!lines.length) continue
      const firstX = clamp(Math.floor((extent.min.x - 3 + 150) * width / 300), 0, width - 1)
      const lastX = clamp(Math.ceil((extent.max.x + 3 + 150) * width / 300), 0, width - 1)
      const firstZ = clamp(Math.floor((extent.min.z - 3 + 110) * height / 220), 0, height - 1)
      const lastZ = clamp(Math.ceil((extent.max.z + 3 + 110) * height / 220), 0, height - 1)
      for (let j = firstZ; j <= lastZ; j++) {
        const z = (j + .5) * 220 / height - 110
        for (let i = firstX; i <= lastX; i++) {
          const x = (i + .5) * 300 / width - 150
          let nearest2 = 9
          let inside = false
          for (const { a, b, dx, dz, length2 } of lines) {
            if ((a.z > z) !== (b.z > z) && x < a.x + (z-a.z)*dx/dz) inside = !inside
            const t = clamp(((x-a.x)*dx + (z-a.z)*dz)/length2)
            const ux = x - a.x - t * dx, uz = z - a.z - t * dz
            nearest2 = Math.min(nearest2, ux*ux + uz*uz)
          }
          const signedDistance = Math.sqrt(nearest2) * (inside ? 1 : -1)
          const pixel = (j*width+i)*4+2
          data[pixel] = Math.max(data[pixel], Math.round(clamp((signedDistance+3)/4)*255))
        }
      }
    }
  }
}

export function makeShoreTexture(shoreRocks) {
  const width = 600
  const height = 440
  const data = new Uint8Array(width * height * 4)
  for (let j = 0; j < height; j++) {
    for (let i = 0; i < width; i++) {
      const x = (i + 0.5) * 300 / width - 150
      const z = (j + 0.5) * 220 / height - 110
      const index = (j * width + i) * 4
      const edge = coast(x, z)
      const sandbanks = noise(x * 0.071 - 418, z * 0.071) + noise(x * 0.18, z * 0.18 + 18) * 0.35
      const bed = edge < -8 ? -2.55 : edge > 8 ? 2.55 : surfaceHeight(x, z)
      const outerDepth = Math.pow(Math.max(-edge, 0), 0.96) * (0.29 + sandbanks * 0.31)
      const depth = mix(Math.max(0, -bed), outerDepth, smooth(2, 8, -edge))
      data[index] = Math.round(clamp((edge + 24) / 48) * 255)
      data[index + 1] = Math.round(clamp(depth / 14) * 255)
      data[index + 3] = Math.round(clamp(bed / 5.10 + .5) * 255)
    }
  }
  stampRockWaterlines(data, width, height, shoreRocks)
  const texture = new THREE.DataTexture(data, width, height, THREE.RGBAFormat)
  texture.magFilter = THREE.LinearFilter
  texture.minFilter = THREE.LinearFilter
  texture.needsUpdate = true
  return texture
}

export function makeTerrain(mesh, textures, time) {
  // glTF custom attributes are lowercased by GLTFLoader. The exported field
  // measures signed horizontal distance to the shore, in metres.
  mesh.geometry.setAttribute('waterEdge', mesh.geometry.getAttribute('_shore_edge'))
  mesh.geometry.setAttribute('sandCover', mesh.geometry.getAttribute('_sand_cover'))
  const material = new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: 0.98, normalMap: textures.meadow.normal,
    normalScale: new THREE.Vector2(0.39, 0.39),
  })
  material.onBeforeCompile = (shader) => {
    shader.uniforms.time = time
    shader.uniforms.sward = { value: textures.meadow.diffuse }
    shader.uniforms.rubble = { value: textures.limestone.diffuse }
    shader.uniforms.rockNormal = { value: textures.limestone.normal }
    shader.uniforms.sandScan = { value: textures.sand.diffuse }
    shader.uniforms.sandNormal = { value: textures.sand.normal }
    shader.vertexShader = shader.vertexShader.replace('#include <common>',
      '#include <common>\nattribute float waterEdge, sandCover;\nvarying vec3 vTerrain;\nvarying float vWaterEdge, vSand;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvTerrain = position;\nvWaterEdge = waterEdge; vSand = sandCover;')
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>',
      `#include <common>
      varying vec3 vTerrain;
      varying float vWaterEdge;
      varying float vSand;
      uniform sampler2D sward, rubble, rockNormal, sandScan, sandNormal;
      ${shoreMotion}
      float wetSand() {
        if (vWaterEdge>2.2 || vTerrain.y>1.22) return 0.;
        float phase=swashClock(vTerrain.xz);
        float shoreEdge=vWaterEdge-.09*sin(vTerrain.x*.8+vTerrain.z*.51);
        float fresh=smoothstep(shoreEdge-.21,shoreEdge+.06,swashReach(phase));
        // Last falling crossing at this location. Damp grains lose their gloss gradually.
        float reach=clamp((shoreEdge+1.30)/2.95,.0001,.9999);
        float falling=3.141592654-asin(2.*pow(reach,1./1.7)-1.);
        float secondsSince=mod(phase-falling,6.283185307)/1.256637061;
        float drying=exp(-secondsSince/2.35)*(1.-smoothstep(1.50,1.90,shoreEdge));
        return max(fresh,drying)*(1.-smoothstep(.87,1.22,vTerrain.y));
      }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec2 turf = vTerrain.xz / 2.3;
        mat2 turn = mat2(.8,.6,-.6,.8);
        vec2 second = turn*turf*.77 + vec2(.34,.67);
        float patches = .50 + .27*sin(turf.x*.54+sin(turf.y*.41)) + .19*cos(turf.y*.75-turf.x*.24);
        vec3 scan = mix(texture2D(sward,turf).rgb,texture2D(sward,second).rgb,patches);
        float grassTone = clamp(pow(max(.012,dot(scan,vec3(.23,.67,.10)))/.073,.52),.61,1.47);
        vec3 shore = texture2D(rubble,turf*.74).rgb;
        vec3 landNormal = normalize(cross(dFdx(vTerrain),dFdy(vTerrain)));
        float slope = length(landNormal.xz)/max(.01,abs(landNormal.y));
        float bedrock = max(1.-smoothstep(1.0,3.1,vTerrain.y),smoothstep(.41,.85,slope)*.56);
        vec3 detail = mix(vec3(grassTone),clamp(shore*1.9+.38,.68,1.4),bedrock);
        float wetness = wetSand();
        vec2 sandUV = vTerrain.xz*.25;
        float sandGrain = dot(texture2D(sandScan,sandUV).rgb,vec3(.25,.60,.15));
        float sandTone = clamp(pow(max(.005,sandGrain)/.24,.56),.42,1.48);
        diffuseColor.rgb *= mix(detail,vec3(sandTone),vSand)*mix(vec3(1.),vec3(.48,.51,.54),wetness);`)
      .replace('#include <roughnessmap_fragment>',
        '#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.24,wetness);')
      .replace('#include <normal_fragment_maps>', `
        vec2 grainA = texture2D(normalMap,turf).xy * 2. - 1.;
        vec2 grainB = (texture2D(normalMap,second).xy * 2. - 1.) * turn;
        vec2 grain = mix(grainA,grainB,patches);
        vec2 mineral = texture2D(rockNormal,turf*.74).xy * 2. - 1.;
        float pixelWidth = max(length(dFdx(vTerrain.xz)),length(dFdy(vTerrain.xz)));
        float nearDetail = 1.-smoothstep(.10,.68,pixelWidth);
        vec2 relief = mix(grain*.53,mineral*.28,bedrock) * nearDetail * (1.-wetness*.82);
        vec2 sandSlope = texture2D(sandNormal,sandUV).xy*2.-1.;
        relief = mix(relief,sandSlope*(.54-.32*wetness)*nearDetail,vSand);
        normal = normalize(tbn * vec3(relief,1.));`)
  }
  mesh.material = material
  mesh.receiveShadow = true
  mesh.castShadow = true
  return mesh
}
