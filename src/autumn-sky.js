import * as THREE from 'three'

const sunlight={
  dusk:[-.44795,.03843,-.89323],
  dawn:[.99093,.03272,-.13037],
  morning:[.25062,.96378,.09126],
  afternoon:[-.62525,.74198,.24194]
}

export const skySource = /* glsl */ `
uniform sampler2D skyPanorama;
uniform float warmth, horizonDip, skyLodOffset;
uniform vec2 viewBearing;
uniform vec3 sunDirection;
float azimuth(vec3 d){return atan(d.x,-d.z);}
float apparentElevation(vec3 d){
  float groundAngle=atan(d.y,max(.00001,length(d.xz)));
  float portraitAngle=atan(d.y,max(.00001,dot(d.xz,viewBearing)));
  return mix(groundAngle,portraitAngle,smoothstep(.012,.30,horizonDip))+horizonDip;
}
vec2 skyUv(vec3 d,float elevation) {
  return vec2(.25+azimuth(d)*.159154943,clamp(.5+elevation*.318309886,0.,1.));
}
vec3 visibleSky(vec3 d) {
  vec2 uv=skyUv(d,apparentElevation(d));
  vec2 dx=dFdx(uv),dy=dFdy(uv);
  // Wrap the derivatives as well as the texture so the longitude seam
  // does not leak a coarse mip level into the visible clouds.
  dx.x-=round(dx.x);
  dy.x-=round(dy.x);
  return textureGrad(skyPanorama,uv,dx,dy).rgb;
}
vec3 skyColor(vec3 d,float elevation,float blur) {
  return textureLod(skyPanorama,skyUv(d,elevation),clamp(blur+skyLodOffset,0.,8.)).rgb;
}
`

export async function loadAutumnSky(initialPeriod,sharpDusk){
  const loader=new THREE.TextureLoader()
  async function load(period){
    const base=import.meta.env.BASE_URL+'textures/autumn-sky-'+period
    const texture=period==='dusk'&&sharpDusk
      ? await loader.loadAsync(base+'-8k.jpg').catch(()=>loader.loadAsync(base+'.jpg'))
      : await loader.loadAsync(base+'.jpg')
    texture.colorSpace=THREE.SRGBColorSpace
    texture.wrapS=THREE.RepeatWrapping
    return texture
  }
  let active=initialPeriod
  let request=0
  const initialTexture=await load(active)
  const uniforms={
    skyPanorama:{value:initialTexture},
    skyLodOffset:{value:Math.log2(initialTexture.image.width/4096)},
    sunDirection:{value:new THREE.Vector3(...sunlight[active])}
  }
  async function setPeriod(id) {
    const ticket=++request
    if(id===active)return true
    let texture
    try {
      texture=await load(id)
    } catch(error) {
      if(ticket!==request)return false
      throw error
    }
    if(ticket!==request){
      texture.dispose()
      return false
    }
    const previous=uniforms.skyPanorama.value
    uniforms.skyPanorama.value=texture
    uniforms.skyLodOffset.value=Math.log2(texture.image.width/4096)
    uniforms.sunDirection.value.set(...sunlight[id])
    active=id
    previous.dispose()
    return true
  }
  return {uniforms,setPeriod}
}
