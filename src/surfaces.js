import * as THREE from 'three'
import { shoreMotion } from './ocean-spectrum.js'

export async function loadSurfaces() {
  const loader = new THREE.TextureLoader()
  async function load(name, color = false) {
    const texture = await loader.loadAsync(`${import.meta.env.BASE_URL}textures/${name}`)
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping
    texture.anisotropy = 8
    if (color) texture.colorSpace = THREE.SRGBColorSpace
    return texture
  }
  async function scanned(name, hasRoughness = true) {
    const [diffuse, normal, roughness] = await Promise.all([
      load(`${name}-diff.jpg`, true),
      load(`${name}-nor_gl.jpg`),
      hasRoughness ? load(`${name}-rough.jpg`) : null,
    ])
    return { diffuse, normal, roughness }
  }
  const [plaster, limestone, meadow, sand, coastalRock, [diffuse, normal, ambientOcclusion]] = await Promise.all([
    scanned('plaster'), scanned('limestone'), scanned('meadow', false), scanned('sand', false), scanned('coastal-rock'),
    Promise.all([load('pavers-diffuse.png', true), load('pavers-normal.png'), load('pavers-ao.png')]),
  ])
  const modelTexture = (texture) => {
    if (!texture) return null
    const model = texture.clone()
    model.flipY = false
    model.needsUpdate = true
    return model
  }
  const forModels = (textureSet) => Object.fromEntries(
    Object.entries(textureSet).map(([name, tex]) => [name, modelTexture(tex)]),
  )
  return {
    plaster, limestone, meadow, sand, coastalRock,
    gardenPaving: { diffuse, normal, ambientOcclusion },
    modelPlaster: forModels(plaster),
    modelStone: forModels(limestone),
    modelPavers: forModels({ diffuse, normal, ambientOcclusion }),
  }
}

export function setSurface(material, surface, { relief, colorWeight, colorGain, patina = 0 } = {}) {
  material.map = surface.diffuse
  material.normalMap = surface.normal
  material.normalScale.setScalar(relief)
  if (surface.roughness) {
    material.roughness = 1
    material.roughnessMap = surface.roughness
  }
  if (surface.ambientOcclusion) {
    material.aoMap = surface.ambientOcclusion
    material.aoMapIntensity = 0.82
  }
  material.onBeforeCompile = (shader) => {
    shader.uniforms.surfaceMix = { value: new THREE.Vector3(colorWeight, colorGain, patina) }
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vSurface;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvSurface = position;')
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>',
      '#include <common>\nvarying vec3 vSurface;\nuniform vec3 surfaceMix;')
      .replace('#include <map_fragment>', `
        vec3 pigment = texture2D(map, vMapUv).rgb;
        float damp = mix(1.0-surfaceMix.z,1.0,smoothstep(.04,1.32,vSurface.y));
        diffuseColor.rgb *= mix(vec3(1.0),clamp(pigment*surfaceMix.y,.29,1.55),surfaceMix.x)*damp;`)
  }
}

export function setTidalRock(material, surface, elapsed) {
  material.map = surface.diffuse
  material.normalMap = surface.normal
  material.roughnessMap = surface.roughness
  material.roughness = 1
  material.onBeforeCompile = shader => {
    shader.uniforms.time = elapsed
    const varyings = 'varying vec3 vRockPoint, vRockNormal;'
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\n'+varyings)
      .replace('#include <defaultnormal_vertex>', `#include <defaultnormal_vertex>
        vRockNormal = inverseTransformDirection(transformedNormal,viewMatrix);`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vRockPoint = (modelMatrix * instanceMatrix * vec4(transformed,1.)).xyz;`)
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\n'+varyings+'\n'+shoreMotion)
      .replace('#include <map_fragment>', `
        vec3 nRock=normalize(vRockNormal);
        vec3 weights=pow(abs(nRock),vec3(4.));
        weights/=dot(weights,vec3(1.));
        vec3 pRock=vRockPoint/1.5;
        vec3 side=sign(nRock);
        vec2 uvX=vec2(-side.x*pRock.z,pRock.y);
        vec2 uvY=vec2(side.y*pRock.x,-pRock.z);
        vec2 uvZ=vec2(side.z*pRock.x,pRock.y);
        vec3 pigment=texture2D(map,uvX).rgb*weights.x+texture2D(map,uvY).rgb*weights.y+texture2D(map,uvZ).rgb*weights.z;
        diffuseColor.rgb *= pigment*1.62;`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
        roughnessFactor=dot(weights,vec3(texture2D(roughnessMap,uvX).g,texture2D(roughnessMap,uvY).g,texture2D(roughnessMap,uvZ).g));
        float splash = .14+.12*runupLevel(vRockPoint.xz)+.15*(pigment.r-pigment.b);
        float dampStone = 1.-smoothstep(splash-.12,splash+.36,vRockPoint.y);
        diffuseColor.rgb *= mix(vec3(1.),vec3(.46,.50,.51),dampStone);
        roughnessFactor = mix(max(.63,roughnessFactor),.28+.18*roughnessFactor,dampStone);`)
      .replace('#include <normal_fragment_maps>', `
        vec2 nx=texture2D(normalMap,uvX).xy*2.-1.;
        vec2 ny=texture2D(normalMap,uvY).xy*2.-1.;
        vec2 nz=texture2D(normalMap,uvZ).xy*2.-1.;
        vec3 relief=vec3(0.,nx.y,-side.x*nx.x)*weights.x+vec3(side.y*ny.x,0.,-ny.y)*weights.y
          +vec3(side.z*nz.x,nz.y,0.)*weights.z;
        relief-=nRock*dot(nRock,relief);
        normal=normalize(normal+mat3(viewMatrix)*relief*.72);`)
  }
  material.customProgramCacheKey = () => 'shore-limestone'
}

// Thin leaves pick up sky light on both faces. The outer shoots move a few
// centimetres in world-space wind while their attachment points stay still.
export function setTreeFoliage(material, elapsed, cypress) {
  material.roughness = .87
  // Retain the silver cast of olive leaves and keep the cypress interior dark.
  material.color.r *= cypress ? .90 : .99
  material.color.g *= cypress ? 1.25 : 1.30
  material.color.b *= cypress ? .91 : .96
  material.onBeforeCompile = shader => {
    shader.uniforms.leafTime = elapsed
    shader.vertexShader = shader.vertexShader.replace('#include <common>',
      '#include <common>\nuniform float leafTime;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        #ifdef USE_INSTANCING
          vec2 root=instanceMatrix[3].xz;
          float gust=sin(dot(root,vec2(.19,.31))-leafTime*1.1);
          float flutter=sin(position.y*2.3+position.x*1.15+leafTime*1.9);
          float lever=${cypress ? 'smoothstep(.9,4.8,position.y)' : 'smoothstep(.8,2.7,length(position.xz))'};
          vec3 wind=vec3(.87,0.,.49);
          vec2 localWind=vec2(dot(normalize(instanceMatrix[0].xyz),wind),
                              dot(normalize(instanceMatrix[2].xyz),wind));
          transformed.xz+=localWind*lever*(gust*.040+flutter*.008);
        #endif`)
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_maps>',
      `#include <normal_fragment_maps>
        vec3 skyward=(viewMatrix*vec4(0.,1.,0.,0.)).xyz;
        normal=normalize(normal+skyward*.27);`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        #if NUM_DIR_LIGHTS > 0
          float back=clamp(-dot(normal,directionalLights[0].direction),0.,1.);
          reflectedLight.indirectDiffuse+=diffuseColor.rgb*directionalLights[0].color*
            (.055*back)*vec3(.91,1.,.68);
        #endif`)
  }
  material.customProgramCacheKey = () => cypress ? 'cypress-sprays' : 'olive-leaves'
}
