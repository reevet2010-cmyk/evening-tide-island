import { createAutumnSeaGeometry, autumnWaveGLSL, autumnSwellHeight, autumnSpectrumGain } from './autumn-waves.js'
import { autumnSurf } from './autumn-surf.js'
import { createAutumnTransmission, autumnTransmissionGLSL } from './autumn-transmission.js'
import { createSeaReflections } from './sea-reflections.js'
import * as THREE from 'three'
import { islands, shoreDistance, sandFactor } from './autumn-layout.js'
import { createOceanSpectrum, spectralUniforms } from './ocean-spectrum.js'

import { skySource, loadAutumnSky } from './autumn-sky.js'

function shorelineMap(){
  const width=512,height=560
  const data=new Uint8Array(width*height*4)
  const edges=new Float32Array(width*height)
  // Beyond the walking area the gameplay distance uses an island bounding box.
  // Rasterize a narrow strip around each traced segment for the optical shelf.
  const shelfLimit=23,dx=184/width,dz=221/height
  const outer=new Float32Array(width*height).fill(shelfLimit*shelfLimit)
  for(const {outline} of islands)for(let s=0;s<outline.length;s++){
    const [x,z]=outline[s],[endX,endZ]=outline[(s+1)%outline.length]
    const vx=endX-x,vz=endZ-z,invLength=1/Math.max(.00001,vx*vx+vz*vz)
    const i0=Math.max(0,Math.floor((Math.min(x,endX)-shelfLimit+100)/dx)),i1=Math.min(width-1,Math.ceil((Math.max(x,endX)+shelfLimit+100)/dx))
    const j0=Math.max(0,Math.floor((Math.min(z,endZ)-shelfLimit+154)/dz)),j1=Math.min(height-1,Math.ceil((Math.max(z,endZ)+shelfLimit+154)/dz))
    for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++){
      const px=(i+.5)*dx-100-x,pz=(j+.5)*dz-154-z,k=j*width+i
      const u=Math.max(0,Math.min(1,(px*vx+pz*vz)*invLength))
      outer[k]=Math.min(outer[k],(px-u*vx)**2+(pz-u*vz)**2)
    }
  }
  for(let j=0;j<height;j++) for(let i=0;i<width;i++){
    const x=-100+(i+.5)*184/width,z=-154+(j+.5)*221/height,k=i+j*width
    const coast=shoreDistance(x,z),offshore=Math.sqrt(outer[k])
    const d=edges[k]=coast>=0?coast:THREE.MathUtils.lerp(coast,-offshore,THREE.MathUtils.smoothstep(offshore,7.5,11.))
    data[k*4]=Math.round(255*THREE.MathUtils.clamp((d+23)/27,0,1))
    data[k*4+1]=Math.round(sandFactor(x,z)*255)
  }
  for(let j=1;j<height-1;j++) for(let i=1;i<width-1;i++){
    const k=i+j*width,dx=(edges[k+1]-edges[k-1])*width/184,dz=(edges[k+width]-edges[k-width])*height/221
    const norm=Math.max(.01,Math.hypot(dx,dz))
    data[k*4+2]=Math.round((.5+.5*dx/norm)*255)
    data[k*4+3]=Math.round((.5+.5*dz/norm)*255)
  }
  const map=new THREE.DataTexture(data,width,height,THREE.RGBAFormat)
  map.magFilter=map.minFilter=THREE.LinearFilter
  map.needsUpdate=true
  return map
}

const shoreGLSL=`
uniform sampler2D shore;
vec4 coastAt(vec2 p){
  vec2 uv=(p-vec2(-100.,-154.))/vec2(184.,221.);
  if(any(lessThan(uv,vec2(0.)))||any(greaterThan(uv,vec2(1.))))return vec4(-23.,0.,0.,0.);
  vec4 c=texture2D(shore,uv);
  return vec4(c.r*27.-23.,c.g,c.ba*2.-1.);
}
`

export async function addAutumnOcean(scene,initialPeriod,maxTextureSize){
  const compact=matchMedia('(pointer:coarse)').matches
  const skyPreset=await loadAutumnSky(initialPeriod,!compact && maxTextureSize>=8192 && (navigator.deviceMemory??8)>=6)
  const spectrum=createOceanSpectrum(compact)
  const reflections=createSeaReflections(compact)
  const transmission=createAutumnTransmission(compact)
  const uniforms={horizonDip:{value:.31},warmth:{value:1},viewBearing:{value:new THREE.Vector2(0,-1)},
    ...skyPreset.uniforms,clock:{value:0},
    shore:{value:shorelineMap()},ferry:{value:new THREE.Vector2()},ferryForward:{value:new THREE.Vector2()},...spectrum.uniforms,...reflections.uniforms,...transmission.uniforms}
  const sky=new THREE.Mesh(new THREE.SphereGeometry(1800,36,24),new THREE.ShaderMaterial({
    side:THREE.BackSide,depthWrite:false,toneMapped:false,uniforms,
    vertexShader:`varying vec3 ray; void main(){ray=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:skySource+`varying vec3 ray;void main(){
      vec3 d=normalize(ray); gl_FragColor=vec4(visibleSky(d),1.);
      #include <colorspace_fragment>
    }`
  }))
  sky.userData.isAtmosphereSky=true
  sky.renderOrder=-5
  scene.add(sky)
  const sea=new THREE.Mesh(createAutumnSeaGeometry(compact),new THREE.ShaderMaterial({
    uniforms,toneMapped:false,
    vertexShader:spectralUniforms+autumnWaveGLSL+shoreGLSL+`
      uniform float clock;
      varying vec3 waterPoint;
      varying vec2 waveCoord;
      void main(){
        waveCoord=position.xz;
        vec4 coast=coastAt(waveCoord);
        waterPoint=autumnWavePosition(waveCoord,coast.x,clock,coast.y,coast.zw);
        gl_Position=projectionMatrix*viewMatrix*vec4(waterPoint,1.);
      }`,
    fragmentShader:skySource+spectralUniforms+autumnWaveGLSL+autumnSurf+shoreGLSL+autumnTransmissionGLSL+`
      uniform sampler2D reflectedScene;
      uniform mat4 reflectedTransform;
      uniform float reflectionReady,clock;
      uniform vec2 reflectionPixel,ferry,ferryForward;
      varying vec3 waterPoint;
      varying vec2 waveCoord;
      vec3 reflectObjects(vec3 radiance, vec3 refl,vec3 flatRay,float distance){
        vec4 planar=reflectedTransform*vec4(waterPoint.x,0.,waterPoint.z,1.);
        float reach=clamp(distance*.13,1.1,14.);
        vec4 warped=planar+reflectedTransform*vec4((refl-flatRay)*reach,0.);
        vec2 uv=warped.xy/max(.001,warped.w)*.5+.5;
        float margin=min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y));
        if(margin<=0. || warped.w<=0.)return radiance;
        vec2 blur=reflectionPixel*(.68+min(3.,distance*.015));
        vec4 object=texture2D(reflectedScene,uv)*.50+texture2D(reflectedScene,uv+blur)*.25+texture2D(reflectedScene,uv-blur)*.25;
        return mix(radiance,object.rgb+radiance*(1.-object.a),smoothstep(0.,.04,margin)*reflectionReady);
      }
      // GGX specular lobe for water (IOR 1.333). Screen footprint widens the distant glints.
      float sunFacet(vec3 n,vec3 v,vec3 l,float rough){
        vec3 h=normalize(v+l);
        float nv=max(.001,dot(n,v)),nl=max(.0,dot(n,l)),nh=max(.0,dot(n,h));
        float a2=pow(rough,4.),den=1.-nh*nh*(1.-a2);
        float dist=a2/max(1.e-8,3.14159*den*den);
        float visibility=.5/max(.001,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
        return min(4.6,nl*dist*visibility*(.0204+.9796*pow(1.-max(.0,dot(v,h)),5.)));
      }
      float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
      float noise(vec2 p){vec2 k=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(k),hash(k+vec2(1,0)),f.x),mix(hash(k+vec2(0,1)),hash(k+1.),f.x),f.y);}
      void main(){
        vec2 p=waterPoint.xz;
        vec3 d=normalize(waterPoint-cameraPosition);
        float alt=apparentElevation(d);
        if(alt>.014)discard;
        vec4 coast=coastAt(waveCoord);
        float edge=coast.x;
        float area=max(length(dFdx(waveCoord)),length(dFdy(waveCoord)));
        vec3 fft=spectralNormalFoam(waveCoord,area);
        float sec=mod(clock,20.), phase=sec*.314159265;
        vec2 slope=(fft.xy*autumnSpectrumScale(edge)+autumnSwellSlope(waveCoord,edge,sec,coast.y,coast.zw))
          *(1.-smoothstep(1.4,7.0,area));
        float ripple=noise(p*.47);
        vec2 bent=p+vec2(noise(p*1.75+vec2(cos(phase),sin(phase))*.18),
          noise(p*1.37+vec2(sin(phase),cos(phase))*.23+13.))*.29;
        vec2 rippleSlope=vec2(.71,-.70)*cos(dot(bent,vec2(19.3,-18.6))-phase*18.)
          +vec2(.39,.92)*.65*cos(dot(bent,vec2(16.4,39.2))-phase*24.)
          +vec2(.85,.53)*.32*cos(dot(bent,vec2(53.1,33.7))+phase*31.);
        slope+=rippleSlope*(.027+.024*ripple)*(1.-smoothstep(.02,.14,area));
        vec3 n=normalize(vec3(-slope.x,1.,-slope.y));
        vec3 refl=reflect(d,n);
        float deepShade=noise(p*.23)*.48+noise(p*.76)*.30+noise(p*.062)*.22;
        // Tidal channels and pockets of pale sand interrupt the edge of the shelf.
        float beachShelf=smoothstep(7.,22.,p.y)*(1.-smoothstep(25.,43.,abs(p.x-4.)));
        float atoll=smoothstep(mix(-9.8,-15.7,beachShelf),-.9,edge+5.8*(deepShade-.5));
        vec3 deep=mix(vec3(.00018,.016,.049),vec3(.0004,.065,.166),smoothstep(-1.08,-.24,alt))*(.69+.56*deepShade);
        float sandWindows=smoothstep(.32,.64,deepShade);
        vec3 shoal=mix(vec3(.0013,.079,.13),vec3(.006,.442,.54),sandWindows);
        vec3 base=autumnRefractBed(mix(deep,shoal,atoll),waterPoint,n,d,sunDirection,sec,area);
        float fresnel=.0204+.9796*pow(1.-clamp(dot(-d,n),0.,1.),5.);
        float horiz=smoothstep(-.16,.0,alt);
        vec3 mirrored=skyColor(refl,max(.002,asin(clamp(refl.y,-1.,1.))),1.2+min(2.,area));
        vec3 reflected=reflectObjects(mirrored,refl,reflect(d,vec3(0.,1.,0.)),length(waterPoint-cameraPosition));
        base=mix(base,reflected,clamp(fresnel+horiz*.49,0.,.97));
        float spec=sunFacet(n,-d,sunDirection,.13+.17*smoothstep(.07,1.15,area));
        vec2 aft=ferry-p,side=vec2(-ferryForward.y,ferryForward.x);
        vec2 hull=vec2(dot(aft,ferryForward)/2.9,dot(aft,side)/.89);
        spec*=smoothstep(.76,1.56,length(hull));
        float grazingSun=1.-smoothstep(.085,.42,sunDirection.y);
        // The distant sun occupies a finite horizontal strip. A second, broader
        // microfacet lobe carries softer glints between the sharply resolved crests.
        float sheen=sunFacet(n,-d,sunDirection,.31+.11*smoothstep(.1,1.,area))*
          grazingSun*smoothstep(.76,1.56,length(hull));
        base+=mix(vec3(1.04,1.12,1.24),vec3(1.56,.85,.37),warmth)*(spec*(1.-.43*grazingSun)+.28*sheen);
        float lee=smoothstep(.045,.31,dot(slope,normalize(sunDirection.xz)));
        base+=vec3(.004,.027,.034)*lee*(.32+.68*atoll);
        vec2 surf=autumnFoam(waveCoord,edge,coast.y,fft.z,sec,area,ferry,ferryForward);
        // A small broken collar forms where shallow submerged ledges pierce the surface.
        vec2 bedUv=bottomUv(p);
        if(edge<0. && edge>-10. && bottomReady>.5){
          float clearance=waterPoint.y-bottomY(clamp(bedUv,0.,1.));
          // Flat shallow ledges still transmit sunlight. Churn clings to the
          // exposed, sloping sides of actual stones and drains through clear gaps.
          if(abs(clearance)<.52){
            vec2 probe=vec2(.22);
            vec2 bedSlope=vec2(bottomY(bedUv+vec2(probe.x*bottomRect.z,0.))-bottomY(bedUv-vec2(probe.x*bottomRect.z,0.)),
                               bottomY(bedUv+vec2(0.,probe.y*bottomRect.w))-bottomY(bedUv-vec2(0.,probe.y*bottomRect.w)))/(.44);
            float impact=smoothstep(.16,.83,length(bedSlope));
            vec2 washDrift=vec2(.41*sin(phase),.46*cos(phase));
            float pocket=noise(p*1.9+washDrift);
            float film=surfFilm(p+washDrift*.19,washDrift,area);
            float wetLip=1.-smoothstep(.035,.40,abs(clearance));
            float contact=wetLip*impact*(.08+.92*film)*(.35+.65*smoothstep(.16,.64,pocket));
            surf=max(surf,vec2(contact,contact*.86));
          }
        }
        base=mix(base,mix(vec3(.56,.74,.75),vec3(.98,1.02,.99),surf.y),surf.x);
        base=mix(base,skyColor(d,.002,2.),smoothstep(-.006,.009,alt));
        gl_FragColor=vec4(base,1.);
        #include <colorspace_fragment>
      }`
  }))
  sea.renderOrder=-4
  scene.add(sea)
  const heading=new THREE.Vector3()
  return {uniforms,setPeriod:skyPreset.setPeriod, heightAt(x,z,time){
    const edge=shoreDistance(x,z)
    return autumnSwellHeight(x,z,edge,time)+autumnSpectrumGain(edge)*spectrum.heightAt(x,z)
  },capture(renderer,camera){
    transmission.draw(renderer,scene,camera,uniforms.warmth.value)
    reflections.draw(renderer,scene,camera,sea)
  },update(time,camera,boat){
    camera.getWorldDirection(heading)
    uniforms.viewBearing.value.set(heading.x,heading.z).normalize()
    sky.position.copy(camera.position)
    uniforms.horizonDip.value=.325*THREE.MathUtils.smoothstep(camera.position.y,12,98)
    uniforms.clock.value=time
    uniforms.ferry.value.set(boat.position.x,boat.position.z)
    uniforms.ferryForward.value.set(Math.cos(boat.rotation.y),-Math.sin(boat.rotation.y))
    spectrum.selectFrames(time)
  }}
}
