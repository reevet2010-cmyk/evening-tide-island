import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { lakeDistance, lakeLevel, sandFactor, shoreDistance } from './autumn-layout.js'
import { autumnSwash } from './autumn-surf.js'
import { applyTidalLimestone } from './autumn-limestone.js'

const base = import.meta.env.BASE_URL

async function loadSurface(loader, name, color) {
  const texture=await loader.loadAsync(base+'textures/'+name)
  texture.wrapS=texture.wrapT=THREE.RepeatWrapping
  texture.anisotropy=4
  if (color) texture.colorSpace=THREE.SRGBColorSpace
  return texture
}

// Ambient visibility under the actual planted crowns. Direct sun shadows remain dynamic.
function canopyVisibility(stands) {
  const w=344,h=404, texels=new Uint8Array(w*h).fill(255)
  for(const trees of stands) for(const {x,z,scale,width} of trees){
    const cx=(x+98)*2,cy=(z+147)*2,r=scale*width*5.3
    for(let j=Math.max(0,Math.floor(cy-r));j<=Math.min(h-1,Math.ceil(cy+r));j++){
      for(let i=Math.max(0,Math.floor(cx-r));i<=Math.min(w-1,Math.ceil(cx+r));i++){
        const t=Math.max(0,1-((i+.5-cx)**2+(j+.5-cy)**2)/(r*r))
        texels[i+w*j]*=1-.72*t*t
      }
    }
  }
  const map=new THREE.DataTexture(texels,w,h,THREE.RedFormat)
  map.minFilter=map.magFilter=THREE.LinearFilter
  map.needsUpdate=true
  return map
}

// The metric coordinates are shared by the three Blender terrain meshes and ocean shader.
function tagSwashZone(geometry) {
  const position=geometry.getAttribute('position')
  const profile=new Float32Array(position.count*2)
  for(let i=0;i<position.count;i++){
    const x=position.getX(i),z=position.getZ(i)
    const edge=shoreDistance(x,z)
    profile[2*i]=edge
    if(Math.abs(edge)<4) profile[2*i+1]=sandFactor(x,z)
  }
  geometry.setAttribute('washProfile',new THREE.BufferAttribute(profile,2))
}

function surfaceDetail(mat, bitmap, normal, phase, meadow, meadowNormal, canopy) {
  mat.map=bitmap
  mat.normalMap=normal
  mat.normalScale.setScalar(.33)
  mat.onBeforeCompile=shader=>{
    shader.uniforms.surfSeconds=phase
    shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vCoastPoint, vCoastNormal;')
      .replace('#include <begin_vertex>','#include <begin_vertex>\nvCoastPoint = position; vCoastNormal = normal;')
    shader.uniforms.swardScan={value:meadow}
    shader.uniforms.swardNormal={value:meadowNormal}
    shader.uniforms.canopy={value:canopy}
    shader.vertexShader=shader.vertexShader.replace('#include <common>',
      '#include <common>\nattribute float _ground_cover; attribute vec2 washProfile; varying vec2 vBeach; varying float vCover;')
      .replace('vCoastPoint = position;', 'vCover=_ground_cover; vBeach=washProfile; vCoastPoint = position;')
    shader.fragmentShader=shader.fragmentShader.replace('#include <common>',
      '#include <common>\nuniform sampler2D swardScan,swardNormal,canopy; varying vec2 vBeach; varying float vCover;')
    shader.fragmentShader=shader.fragmentShader.replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
      float openSky=texture2D(canopy,(vCoastPoint.xz+vec2(98.,147.))/vec2(172.,202.)).r;
      reflectedLight.indirectDiffuse*=openSky;`)
    shader.fragmentShader=shader.fragmentShader.replace('#include <common>',`#include <common>
      uniform float surfSeconds; varying vec3 vCoastPoint, vCoastNormal;
      ${autumnSwash}`)
      .replace('#include <map_fragment>',`
        vec3 scan=texture2D(map,vCoastPoint.xz*.29).rgb;
        float grains=dot(scan,vec3(.25,.55,.20));
        float fleck=texture2D(map,vCoastPoint.zx*.67+vec2(.13,.71)).g;
        float sandDetail=clamp(.76+grains*1.18+fleck*.30,.79,1.40);
        vec2 meadowUv=vCoastPoint.xz*vec2(.32,-.32);
        vec3 grass=texture2D(swardScan,meadowUv).rgb;
        float turfDetail=clamp(pow(max(.004,dot(grass,vec3(.24,.61,.15)))/.051,.48),.56,1.59);
        // Draw broad patches from a second, rotated footprint on the grass scan.
        // Meter-scale swathes remain legible from the lookout once stalks reach subpixel size.
        vec2 patchUv=mat2(.047,-.021,.025,.052)*vCoastPoint.xz+vec2(.13,.29);
        float patchLight=texture2D(swardScan,patchUv).g;
        float oldGrass=smoothstep(.026,.093,patchLight+.008*sin(vCoastPoint.x*.55+vCoastPoint.z*.28));
        float turfCover=smoothstep(.12,.87,vCover);
        vec3 turfTint=mix(vec3(.72,.81,.64),vec3(1.37,1.41,1.03),oldGrass);
        diffuseColor.rgb*=mix(vec3(sandDetail),turfTint*turfDetail,turfCover);
        float damp=0.;
        if(vBeach.y>.01 && vBeach.x>-.8 && vBeach.x<2.2){
          float runup=washReach(vCoastPoint.xz,vBeach.y,surfSeconds);
          float recent=washReach(vCoastPoint.xz,vBeach.y,surfSeconds-.85);
          float filmEdge=vBeach.x+(fleck-.5)*.20;
          float nowWet=1.-smoothstep(runup-.10,runup+.12,filmEdge);
          float afterwash=1.-smoothstep(recent-.15,recent+.24,filmEdge);
          // Sand stays damp past the retreating lip, then dries from its landward edge.
          float lastTide=1.-smoothstep(.20,1.71,filmEdge);
          damp=max(nowWet,max(.65*afterwash,.46*lastTide))*vBeach.y;
          diffuseColor.rgb*=mix(vec3(1.),vec3(.52,.64,.73),damp);
        }`)
    shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',
      '#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.17,damp);')
      .replace('#include <normal_fragment_maps>',`
        #include <normal_fragment_maps>
        #ifdef USE_NORMALMAP_TANGENTSPACE
          vec3 stalks=texture2D(swardNormal,meadowUv).xyz*2.-1.;
          stalks.xy*=.56;
          normal=normalize(mix(normal,normalize(tbn*stalks),turfCover));
        #endif`)
  }
  mat.customProgramCacheKey=()=>'autumn-coast-soil'
}

export async function addAutumnLand(scene,stands) {
  const textures=new THREE.TextureLoader()
  const [asset,piers,sand,sandNormal,rock,rockNormal,shoreMask,meadow,meadowNormal]=await Promise.all([
    new GLTFLoader().loadAsync(base+'models/autumn-ground.glb'),
    new GLTFLoader().loadAsync(base+'models/autumn-docks.glb'),
    loadSurface(textures,'sand-diff.jpg',true),loadSurface(textures,'sand-nor_gl.jpg',false),
    loadSurface(textures,'autumn-limestone-diff.jpg',true),loadSurface(textures,'autumn-limestone-nor_gl.jpg',false),
    loadSurface(textures,'autumn-limestone-shore.jpg',false),
    loadSurface(textures,'meadow-diff.jpg',true),loadSurface(textures,'meadow-nor_gl.jpg',false),
  ])
  const root=asset.scene
  root.name='AutumnArchipelagoLand'
  root.traverse(obj=>{
    if(!obj.isMesh)return
    obj.receiveShadow=true
    obj.castShadow=obj.name==='WaveCutOutcrops'
  })
  piers.scene.traverse(obj=>{if(obj.isMesh){obj.castShadow=true;obj.receiveShadow=true}})
  root.add(piers.scene)
  const phase={value:0}
  const ground=root.getObjectByName('AutumnGround')
  tagSwashZone(ground.geometry)
  const canopy=canopyVisibility(stands)
  surfaceDetail(ground.material,sand,sandNormal,phase,meadow,meadowNormal,canopy)
  applyTidalLimestone(root.getObjectByName('WaveCutOutcrops').material,rock,rockNormal,shoreMask,phase)
  const water=root.getObjectByName('MarshWater')
  const position=water.geometry.getAttribute('position')
  const bankDistance=new Float32Array(position.count)
  for(let i=0;i<position.count;i++)bankDistance[i]=lakeDistance(position.getX(i),position.getZ(i))
  water.geometry.setAttribute('bankDistance',new THREE.BufferAttribute(bankDistance,1))
  let skyPanorama={value:null}
  water.material.onBeforeCompile=shader=>{
    shader.uniforms.marshTime=phase
    shader.uniforms.marshSky=skyPanorama
    shader.uniforms.marshCanopy={value:canopy}
    shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\nattribute float bankDistance; varying float vBank; varying vec3 vMarsh;')
      .replace('#include <begin_vertex>','#include <begin_vertex>\nvMarsh = position; vBank=bankDistance;')
    shader.fragmentShader=shader.fragmentShader.replace('#include <common>','#include <common>\nuniform float marshTime; uniform sampler2D marshSky,marshCanopy; varying float vBank; varying vec3 vMarsh;')
      .replace('#include <color_fragment>',`#include <color_fragment>
        float sheltered=smoothstep(.18,2.7,-vBank);
        vec2 bed=vMarsh.xz;
        float silt=.50+.27*sin(bed.x*1.37+bed.y*.67+.75*sin(bed.y*1.06))+.23*sin(bed.x*.6-bed.y*.91);
        vec3 shallows=mix(vec3(.12,.153,.078),vec3(.332,.293,.143),silt);
        diffuseColor.rgb=mix(shallows,diffuseColor.rgb*vec3(.65,.90,1.01),.10+.90*sheltered);`)
      .replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
        vec2 p=vMarsh.xz;
        float clock=marshTime*.3141593;
        vec2 breeze=p+.22*vec2(sin(p.y*1.15+clock),sin(p.x*.92-clock));
        vec2 slope=vec2(.039,.063)*cos(dot(breeze,vec2(2.54,4.21))-4.*clock)
          +vec2(.036,-.018)*cos(dot(breeze,vec2(5.18,-2.65))+7.*clock)
          +vec2(.013,.024)*sin(dot(breeze,vec2(8.1,13.4))-11.*clock);
        slope*=.36+.64*sheltered;
        normal=normalize(normal+mat3(viewMatrix)*vec3(slope.x,0.,slope.y));`)
      .replace('#include <opaque_fragment>',`
        vec3 V=normalize(cameraPosition-vMarsh);
        vec3 worldNormal=normalize(vec3(slope.x,1.,slope.y));
        vec3 mirror=reflect(-V,worldNormal);
        vec2 skyUv=vec2(.25+atan(mirror.x,-mirror.z)*.15915494,.5+asin(clamp(mirror.y,-1.,1.))*.31830989);
        vec3 reflection=textureLod(marshSky,skyUv,2.1).rgb;
        float canopyLight=texture2D(marshCanopy,(vMarsh.xz+vec2(98.,147.))/vec2(172.,202.)).r;
        float fresnel=.032+.89*pow(1.-clamp(dot(V,worldNormal),0.,1.),5.);
        float skyWeight=fresnel+.13*sheltered;
        outgoingLight=mix(outgoingLight,reflection,skyWeight)*mix(.58,1.,canopyLight);
        #include <opaque_fragment>`)
  }
  root.getObjectByName('ReedBeds').material.side=THREE.DoubleSide
  scene.add(root)
  return {root,lake:water,lakeLevel,setMarshSky(uniform){skyPanorama=uniform},update(time){phase.value=time}}
}
