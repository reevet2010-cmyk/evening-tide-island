import { autumnSwash } from './autumn-surf.js'

// Triplanar projection in metres keeps stone grain continuous around fractured faces
// and avoids stretching across the steep sides of the cliffs.
export function applyTidalLimestone(material,albedo,normalMap,shoreMask,phase) {
  material.map=albedo
  material.normalMap=normalMap
  material.color.set(0xffffff)
  material.roughness=1
  material.metalness=0
  material.vertexColors=true
  material.onBeforeCompile=shader=>{
    shader.uniforms.tidalMask={value:shoreMask}
    shader.uniforms.surfSeconds=phase
    shader.vertexShader=shader.vertexShader.replace('#include <common>',`
      #include <common>
      varying vec3 vRockPos, vRockNormal;`).replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vRockPos=position; vRockNormal=normal;`)
    shader.fragmentShader=shader.fragmentShader.replace('#include <common>',`
      #include <common>
      varying vec3 vRockPos, vRockNormal; uniform sampler2D tidalMask; uniform float surfSeconds;
      ${autumnSwash}
      vec3 tidalSample(sampler2D t,vec2 x,vec2 y,vec2 z,vec3 w){
        return texture2D(t,x).rgb*w.x+texture2D(t,y).rgb*w.y+texture2D(t,z).rgb*w.z;
      }`).replace('#include <map_fragment>',`
      vec3 tideNormal=normalize(vRockNormal), orient=sign(tideNormal);
      vec3 weight=pow(abs(tideNormal),vec3(5.));
      weight/=max(.0001,dot(weight,vec3(1.)));
      vec3 metric=vRockPos/3.15;
      vec2 uSide=vec2(-orient.x*metric.z,metric.y);
      vec2 uTop=vec2(metric.x,-orient.y*metric.z);
      vec2 uFront=vec2(orient.z*metric.x,metric.y);
      vec3 grain=tidalSample(map,uSide,uTop,uFront,weight);
      vec3 patina=tidalSample(tidalMask,uSide,uTop,uFront,weight);
      float warmthField=sin(.67*vRockPos.x+.54*vRockPos.z+1.18*patina.b);
      float waterline=.28+.13*warmthField+.47*(patina.b-.50);
      float spray=.055*cos(surfPhase(vRockPos.xz,surfSeconds));
      float wet=1.-smoothstep(waterline-.22,waterline+.54+spray,vRockPos.y);
      float saltBand=smoothstep(waterline-.11,waterline+.17,vRockPos.y)*
             (1.-smoothstep(waterline+.25,waterline+.79,vRockPos.y));
      float seaweed=(1.-smoothstep(.13,.69,vRockPos.y)) * smoothstep(.48,.69,patina.b);
      float lichen=smoothstep(.54,.82,tideNormal.y)*smoothstep(1.,1.8,vRockPos.y)*smoothstep(.59,.72,patina.b);
      `).replace('#include <color_fragment>',`
      #include <color_fragment>
      // Keep the warm, cool and shaded variation in the stone mesh's pigment.
      vec3 dryStone=grain*mix(vec3(.90,.90,.92),vec3(.12,.13,.17)+1.32*diffuseColor.rgb,.76);
      dryStone=mix(dryStone,vec3(.23,.18,.062),.32*lichen);
      vec3 soaked=dryStone*mix(vec3(.33,.30,.30),vec3(.15,.17,.078),seaweed);
      diffuseColor.rgb=mix(dryStone,soaked,wet);
      diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.75,.69,.60),saltBand*patina.r*.58);
      `).replace('#include <roughnessmap_fragment>',`
      #include <roughnessmap_fragment>
      roughnessFactor=mix(patina.g,.22+.14*patina.b,wet);
      `).replace('#include <normal_fragment_maps>',`
      vec2 bx=texture2D(normalMap,uSide).xy*2.-1.;
      vec2 by=texture2D(normalMap,uTop).xy*2.-1.;
      vec2 bz=texture2D(normalMap,uFront).xy*2.-1.;
      vec3 relief=weight.x*vec3(0.,bx.y,-orient.x*bx.x)
                +weight.y*vec3(by.x,0.,-orient.y*by.y)
                +weight.z*vec3(orient.z*bz.x,bz.y,0.);
      vec3 offset=mat3(viewMatrix)*(relief-tideNormal*dot(relief,tideNormal));
      normal=normalize(normal+mix(1.08,.65,wet)*offset);
      `)
  }
  material.customProgramCacheKey=()=>'tidal-limestone'
  material.needsUpdate=true
}
