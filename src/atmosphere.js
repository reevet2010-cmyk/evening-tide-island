import * as THREE from 'three'
import { makeShoreTexture } from './terrain.js'
import { createOceanSpectrum, OCEAN_PERIOD, shoreMotion, spectralUniforms } from './ocean-spectrum.js'
import { createSeaReflections } from './sea-reflections.js'
import { makeCloudMap } from './coastal-clouds.js'

const noiseSource = /* glsl */ `
float hash(vec2 p) {
  vec3 q=fract(vec3(p.xyx)*.1031);
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
float noise(vec2 p) {
  vec2 i=floor(p), f=fract(p);
  vec2 u=f*f*(3.0-2.0*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),
             mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),u.x),u.y);
}
float fbm(vec2 p) {
  return .52*noise(p)+.25*noise(p*2.07+19.5)+.13*noise(p*4.09-7.)+.07*noise(p*8.08+3.);
}
`

const airSource = /* glsl */ `
uniform vec3 sun, zenith, horizon, duskGlow, sunColor;
uniform vec3 cloudLit, cloudShadow;
uniform sampler2D coastalClouds;
uniform float warm;
vec3 air(vec3 ray) {
  float y=max(ray.y,0.);
  float phase=max(dot(normalize(vec2(ray.x,ray.z)+vec2(.00001)),normalize(sun.xz)),0.);
  float evening=pow(phase,3.8)*(1.-smoothstep(0.,.49,y))*warm;
  float skyHeight=1.-exp(-4.6*pow(y,.81));
  vec3 marineHaze=mix(horizon,zenith,.21*(1.-warm*.63));
  vec3 airColor=mix(marineHaze,zenith,skyHeight);
  airColor=mix(airColor,duskGlow,evening*.88);
  float solar=max(dot(ray,sun),0.);
  return airColor+sunColor*pow(solar,38.)*(.045+.28*warm);
}
// The sky and its water reflection sample the same atmosphere. The direct solar
// disc is kept separate so its energy only enters the water through the BRDF.
vec3 skyRadiance(vec3 ray, float clock, out float sunVisibility) {
  vec3 color=air(ray);
  float sunward=max(dot(ray,sun),0.);
  color+=sunColor*(.23*pow(sunward,195.)+.27*pow(sunward,1450.));
  float azimuth=atan(ray.x,-ray.z);
  float elevation=asin(clamp(ray.y,-1.,1.));
  float phase=clock*.3141592654;
  vec2 uv=vec2(.5+azimuth*.159154943,elevation/.78)+vec2(.0018*sin(phase),.0011*cos(phase));
  vec2 du=dFdx(uv),dv=dFdy(uv);
  du.x-=floor(du.x+.5); dv.x-=floor(dv.x+.5);
  vec4 clouds=textureGrad(coastalClouds,uv,du,dv);
  float lowAir=smoothstep(.004,.028,elevation);
  float opacity=clouds.r*lowAir*(1.-smoothstep(.73,.78,elevation));
  float haze=1.-smoothstep(.010,.145,elevation);
  opacity*=.96-.25*haze;
  vec2 n=clouds.gb*2.-1.;
  vec3 tangent=vec3(cos(azimuth),0.,sin(azimuth));
  vec3 up=normalize(vec3(0.,1.,0.)-ray*clamp(ray.y,-.9999,.9999));
  float incidence=dot(n,vec2(dot(tangent,sun),dot(up,sun)))+sqrt(max(0.,1.-dot(n,n)))*dot(-ray,sun);
  float lit=smoothstep(-.04,.94,.59+.35*incidence+.23*n.y);
  vec3 shade=mix(cloudShadow,vec3(.36,.53,.72),.40*(1.-warm));
  vec3 bright=mix(cloudLit,vec3(1.,.985,.96),.52-.34*warm)*1.43;
  vec3 cloud=mix(shade,bright,lit);
  cloud+=sunColor*.18*(1.-clouds.r)*pow(sunward,4.)*(.6+.4*warm);
  cloud=mix(cloud,air(ray),haze*.19);
  float cirrus=clouds.a*.11*smoothstep(.11,.26,elevation)*(1.-smoothstep(.55,.78,elevation));
  color=mix(color,bright,cirrus);
  color=mix(color,cloud,opacity);
  sunVisibility=1.-opacity*.93;
  float chain=smoothstep(.13,.39,azimuth)*(1.-smoothstep(.81,1.32,azimuth));
  float ridge=(.004+.020*noise(vec2(azimuth*15.,6.4))+.003*noise(vec2(azimuth*62.,3.)))*chain;
  float outline=(1.-smoothstep(ridge-.0008,ridge+.0016,ray.y))*smoothstep(.001,.007,ridge);
  return mix(color,mix(horizon,cloudShadow,.63),outline*.60);
}
vec3 skyRadiance(vec3 ray, float clock) {
  float visibility;
  return skyRadiance(ray,clock,visibility);
}
`

const skyVertex = /* glsl */ `
varying vec3 vWorld;
void main() {
  vec4 world=modelMatrix*vec4(position,1.);
  vWorld=world.xyz;
  gl_Position=projectionMatrix*viewMatrix*world;
}
`

function makeSky(uniforms) {
  const material = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms,
    vertexShader: skyVertex,
    fragmentShader: /* glsl */ `
      uniform float time;
      varying vec3 vWorld;
      ${noiseSource}
      ${airSource}
      void main() {
        vec3 ray=normalize(vWorld-cameraPosition);
        float solar=max(dot(ray,sun),0.);
        float sunVisibility;
        vec3 color=skyRadiance(ray,time,sunVisibility);
        float disk=smoothstep(.999974,.999986,solar);
        color+=sunColor*disk*9.*sunVisibility;
        gl_FragColor=vec4(color,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  })
  const sky = new THREE.Mesh(new THREE.SphereGeometry(1950, 24, 12), material)
  sky.userData.isAtmosphereSky = true
  sky.renderOrder = -10
  sky.frustumCulled = false
  return sky
}

const shoreSource = /* glsl */ `
uniform sampler2D shore;
vec4 sampleShore(vec2 point) {
  vec2 uv=point/vec2(300.,220.)+.5;
  bool inside=all(greaterThan(uv,vec2(0.))) && all(lessThan(uv,vec2(1.)));
  vec4 channel=inside ? texture2D(shore,uv) : vec4(0.,1.,0.,0.);
  return vec4(channel.r*48.-24.,channel.g*14.,channel.b*4.-3.,(channel.a-.5)*5.10);
}
`

const waveSource = /* glsl */ `
${shoreMotion}
const float tau=6.283185307;
struct Swell {float height;vec2 skew;vec2 slope;};
Swell longSea(vec2 p,vec2 flow,float k,float cycles,float amplitude,float offset,float drift) {
  float phase=time*tau/20.;
  float angle=dot(p,flow)*k-cycles*phase+offset+drift*sin(phase+offset);
  float crest=sin(angle)-.17*cos(angle*2.);
  float packet=drift==0. ? phase : sin(phase+offset)*drift*1.48;
  float groups=.81+.19*cos(dot(p,vec2(.019,-.041))+packet+offset);
  vec2 slope=flow*(cos(angle)+.34*sin(angle*2.))*k*amplitude*groups;
  return Swell(crest*amplitude*groups,flow*cos(angle)*amplitude*1.06*groups,slope);
}
Swell swell(vec2 p) {
  Swell first=longSea(p,vec2(.114,-.993),.223,3.,.15,.1,0.);
  Swell second=longSea(p,vec2(-.19,-.982),.278,4.,.104,2.0,.91);
  Swell third=longSea(p,vec2(.277,-.961),.185,3.,.112,4.0,-1.27);
  return Swell(first.height+second.height+third.height,first.skew+second.skew+third.skew,
    first.slope+second.slope+third.slope);
}
`

const oceanVertex = /* glsl */ `
varying vec3 vWorld;
varying vec2 vOceanBase;
varying float vBreakerPhase;
${shoreSource}
${waveSource}
${spectralUniforms}
void main() {
  vec4 world=modelMatrix*vec4(position,1.);
  vec4 coastal=sampleShore(world.xz);
  float flow=nearBreaker(coastal.x);
  float bay=clamp((world.z-10.)/58.,0.,1.)*(1.-smoothstep(32.,91.,abs(world.x-2.)));
  float depth=mix(.28,1.,smoothstep(.3,6.3,coastal.y))*(1.-bay*.24);
  Swell longWave=swell(world.xz);
  vec3 waves=spectralDisplacement(world.xz);
  vOceanBase=world.xz;
  world.xz+=(waves.yz+longWave.skew)*depth;
  vBreakerPhase=runupPhase(vOceanBase,coastal.x);
  float wave=(longWave.height+waves.x)*depth+sin(vBreakerPhase)*flow*.134;
  float swashZone=1.-smoothstep(1.70,5.1,abs(coastal.x));
  float sheet=clamp(coastal.w,-.91,.94)+(runupLevel(vOceanBase)-coastal.x)*.29;
  world.y+=mix(wave,sheet+wave*.13,swashZone);
  vWorld=world.xyz;
  gl_Position=projectionMatrix*viewMatrix*world;
}
`

function oceanGrid(compact) {
  function axis(radius, step) {
    const points = []
    for (let x = step; x < radius; x += step) points.push(x)
    for (let x = radius; x < 4100; x *= 1.22) points.push(x)
    points.push(4100)
    return points.map(x => -x).reverse().concat([0], points)
  }
  const interval = compact ? 2.55 : 1.68
  const xs = axis(158, interval)
  const zs = axis(114, interval)
  const verts = new Float32Array(xs.length * zs.length * 3)
  const indices = []
  for (let j = 0; j < zs.length; j++) {
    for (let i = 0; i < xs.length; i++) {
      const n = j * xs.length + i
      verts[n * 3] = xs[i]
      verts[n * 3 + 2] = zs[j]
      if (i < xs.length - 1 && j < zs.length - 1) {
        const next = n + xs.length
        indices.push(n, next, n + 1, next, next + 1, n + 1)
      }
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(verts, 3))
  geometry.setIndex(indices)
  return geometry
}

function makeSea(uniforms, shoreRocks, compact) {
  const material = new THREE.ShaderMaterial({
    uniforms: { ...uniforms, shore: { value: makeShoreTexture(shoreRocks) } },
    vertexShader: oceanVertex,
    fragmentShader: /* glsl */ `
      uniform vec3 water, shallows;
      uniform float lamps;
      uniform vec3 boatPosition;
      uniform mat4 boatInverse;
      uniform sampler2D reflectedScene;
      uniform mat4 reflectedTransform;
      uniform float reflectionReady;
      uniform vec2 reflectionPixel;
      varying vec3 vWorld;
      varying vec2 vOceanBase;
      varying float vBreakerPhase;
      ${noiseSource}
      ${airSource}
      ${shoreSource}
      ${waveSource}
      ${spectralUniforms}
      vec3 seabed(vec2 p,float depth) {
        float reef=fbm(p*.20+21.)*.72+noise(p*.51-7.4)*.28;
        vec3 sand=vec3(.34,.307,.206);
        vec3 grass=vec3(.065,.126,.077);
        vec3 bed=mix(sand,grass,smoothstep(.31,.68,reef));
        float phase=time*tau/20.;
        float c1=sin(p.x*1.4+p.y*.77+sin(p.y*1.65+phase*2.)*1.48+phase*2.);
        float c2=sin(p.x*.91-p.y*.93+sin(p.x*1.36-phase*2.)*1.36-phase);
        float caustics=pow(1.-abs(c1*c2),9.)*(.55+.45*noise(p*.73));
        bed+=sunColor*caustics*.066*(1.-smoothstep(.4,5.4,depth));
        return bed;
      }
      float sunGlitter(vec3 normal,vec3 view,float roughness) {
        vec3 halfway=normalize(sun+view);
        float nl=max(dot(normal,sun),0.);
        float nv=max(dot(normal,view),.001);
        float nh=max(dot(normal,halfway),0.);
        float hv=max(dot(halfway,view),0.);
        float a=roughness*roughness;
        float a2=a*a;
        float d=nh*nh*(a2-1.)+1.;
        float distribution=a2/max(.000001,3.14159265*d*d);
        float masking=.5/max(.001,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
        float reflection=.0204+.9796*pow(1.-hv,5.);
        return min(5.0,distribution*masking*reflection*nl);
      }
      float boatShade(vec2 world) {
        vec2 axis=normalize(sun.xz+vec2(.0001));
        vec2 keel=vec2(-.80162,.59783);
        mat2 hullSpace=mat2(keel.x/2.67,-keel.y/.96,keel.y/2.67,keel.x/.96);
        vec2 relative=hullSpace*(world-boatPosition.xz);
        vec2 projected=hullSpace*(-axis*max(.14,boatPosition.y+.34-vWorld.y)/max(.06,sun.y));
        float footprint=clamp(dot(relative,projected)/max(.0001,dot(projected,projected)),0.,1.);
        return 1.-smoothstep(.72,1.14,length(relative-projected*footprint));
      }
      vec3 mirrorDetail(vec2 p,vec3 reflected,vec2 tilt,vec3 fallback,float distance) {
        vec4 mirrored=reflectedTransform*vec4(p.x,0.,p.y,1.);
        float reach=mix(3.4,36.,smoothstep(3.,160.,distance));
        vec4 warped=mirrored+reflectedTransform*vec4(reflected*reach,0.);
        vec2 uv=warped.xy/max(.001,warped.w)*.5+.5;
        float bounds=smoothstep(.0,.044,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));
        if(bounds<=0. || mirrored.w<=0.) return fallback;
        vec2 blur=reflectionPixel*(1.+length(tilt)*9.+distance*.005);
        vec4 object=texture2D(reflectedScene,uv)*.48+
          texture2D(reflectedScene,uv+blur)*.26+texture2D(reflectedScene,uv-blur)*.26;
        return mix(fallback,object.rgb+fallback*(1.-object.a),reflectionReady*bounds);
      }
      void main() {
        vec2 p=vWorld.xz;
        vec2 hullOffset=p-boatPosition.xz;
        if(dot(hullOffset,hullOffset)<9.) {
          vec3 local=(boatInverse*vec4(vWorld,1.)).xyz;
          float lengthRatio=local.z/2.42;
          float beam=.85+.058*local.z;
          if(lengthRatio*lengthRatio+local.x*local.x/(beam*beam)<1.) discard;
        }
        vec3 view=normalize(cameraPosition-vWorld);
        float distance=length(cameraPosition-vWorld);
        vec4 coast=sampleShore(p);
        float edge=coast.x, depth=coast.y;
        float shoreFlow=nearBreaker(edge);
        float footprint=max(length(dFdx(p)),length(dFdy(p)));
        Swell broad=swell(vOceanBase);
        vec3 details=spectralNormalFoam(vOceanBase,footprint);
        float waveAngle=vBreakerPhase;
        vec2 towardLand=vec2(0.);
        if(shoreFlow>.001) {
          towardLand=vec2(sampleShore(p+vec2(.65,0.)).x-sampleShore(p-vec2(.65,0.)).x,
            sampleShore(p+vec2(0.,.65)).x-sampleShore(p-vec2(0.,.65)).x)*.77;
        }
        float broadFade=1.-smoothstep(1.25,6.6,footprint);
        vec2 slopes=(broad.slope*broadFade+details.rg)*mix(.37,1.,smoothstep(.48,5.4,depth))
          +towardLand*cos(waveAngle)*shoreFlow*.205;
        float phase=time*tau/20.;
        float fine=1.-smoothstep(.017,.12,footprint);
        vec2 wrinkle=vec2(noise(p*1.83+vec2(sin(phase),cos(phase))*.62),
          noise(p*2.17+vec2(cos(phase),-sin(phase))*.51+17.));
        vec2 bent=p+(wrinkle-.5)*.28;
        vec2 chopNormal=vec2(.81,-.59)*cos(dot(bent,vec2(29.1,-21.3))+phase*33.)
          +vec2(.49,.87)*.61*cos(dot(bent,vec2(20.3,36.1))-phase*43.);
        slopes+=chopNormal*.022*fine*(.4+.6*wrinkle.x);
        slopes*=1.-smoothstep(500.,2400.,distance)*.84;
        vec3 normal=normalize(vec3(-slopes.x,1.,-slopes.y));
        float cosine=max(dot(view,normal),.0);
        vec3 reflected=reflect(-view,normal);
        reflected.y=max(0.,reflected.y);
        float fresnel=.021+.979*pow(1.-cosine,5.);
        // The refracted ray stays relatively steep even when viewed at grazing incidence.
        float refractedCosine=sqrt(1.-(1.-cosine*cosine)/1.777);
        float pathDepth=max(0.,depth+vWorld.y)/refractedCosine;
        vec3 attenuation=exp(-vec3(.59,.255,.21)*pathDepth);
        float downLight=.29+.71*sqrt(max(.0,sun.y));
        vec3 bedLight=mix(vec3(.84,.93,1.),sunColor,.35)*downLight;
        vec3 bottom=seabed(p+slopes*min(1.,depth*.2),depth)*bedLight;
        vec3 scatter=mix(shallows*.44,water,1.-exp(-.17*pathDepth));
        vec3 color=bottom*attenuation+scatter*(1.-attenuation);
        float tone=.95+.05*sin(vWorld.y*7.+.4);
        vec3 skyReflection=skyRadiance(normalize(reflected),time);
        // Unresolved wind ripples broaden reflected clouds near the horizon.
        float angularSpread=.08+.49*smoothstep(.12,3.,footprint)+.15*smoothstep(70.,800.,distance);
        skyReflection=mix(skyReflection,air(normalize(reflected)),angularSpread);
        skyReflection=mirrorDetail(p,reflected,slopes,skyReflection,distance);
        color=mix(color*tone,skyReflection,fresnel);
        float rough=mix(.103,.37,smoothstep(24.,485.,distance))+smoothstep(.22,1.4,footprint)*.032;
        float glint=sunGlitter(normal,view,rough)*mix(1.0,.08,boatShade(p));
        color+=sunColor*glint*(.84+warm*.57);
        float transmission=pow(max(dot(view,normalize(-sun+normal*.34)),0.),3.)*
          smoothstep(.045,.48,vWorld.y)*(.20+.8*shoreFlow);
        color+=mix(shallows,vec3(.11,.30,.17),.48)*transmission*.36;
        float random=fbm(p*.44);
        float surfPhase=waveAngle+(random-.45)*.78;
        float crest=sin(surfPhase);
        float breaking=smoothstep(.52,.94,crest)*shoreFlow*smoothstep(.24,.62,random);
        // The shore-facing lip stays legible as the lacy wake disperses.
        float lipCenter=1.82+(random-.5)*.28;
        float lipDistance=abs(fract((waveAngle-lipCenter)/tau+.5)-.5)*tau;
        float lipAA=clamp(fwidth(waveAngle)*.48,.025,.33);
        float lip=(1.-smoothstep(.15,.36+lipAA,lipDistance))*shoreFlow
          *mix(.35,1.,smoothstep(.22,.67,random));
        float waterThickness=vWorld.y-coast.w;
        float wash=(1.-smoothstep(.025,.26,abs(waterThickness+(random-.46)*.15)))
          *(1.-smoothstep(1.9,4.5,abs(edge)))*smoothstep(.20,.62,random+crest*.16);
        float rockFront=coast.z+.12+max(0.,crest)*.16;
        float reefs=(1.-smoothstep(.03,.54,abs(rockFront+(random-.46)*.30)))
          *smoothstep(.18,.72,random+crest*.34);
        vec2 flow=vec2(sin(phase),cos(phase))*.94;
        float cells=pow(clamp(1.-abs(sin(p.x*3.3+sin(p.y*1.96+phase*2.))+sin(p.y*3.41)*.45),0.,1.),2.4);
        float lace=smoothstep(.22,.76,noise(p*1.43+flow));
        float oldFoam=smoothstep(.13,.57,details.b)*max(.31,lace*cells);
        float denseFoam=smoothstep(.60,.97,details.b)*.81;
        float foam=clamp((breaking*.66+wash*.77+reefs*.61)*mix(.48,.96,lace)*(.74+.26*cells)
          +oldFoam*.65+denseFoam,0.,.94);
        if(foam>.025 && footprint<.18) {
          vec2 scud=p*5.7+vec2(noise(p*1.2+flow),noise(p*.94-flow))*.91+flow*.36;
          float strands=abs(noise(scud)-.51);
          float veil=1.-smoothstep(.035,.19,strands);
          float pinholes=smoothstep(.31,.60,noise(scud*2.43+.32*flow));
          float flecks=mix(.39,1.24,veil)*(.68+.32*pinholes);
          foam=clamp(foam*mix(1.,flecks,(1.-smoothstep(.04,.18,footprint))*(1.-foam*.62)),0.,.97);
        }
        float offshoreTip=smoothstep(.38,.77,details.b)*smoothstep(.03,.28,vWorld.y)
          *smoothstep(5.,13.,-edge)*(1.-smoothstep(.45,1.55,footprint));
        float leading=max(offshoreTip*.85,max(lip,max(wash*.86,reefs*.79)))*(.79+.21*lace);
        foam=max(foam,clamp(leading*1.19,0.,.98));
        vec3 white=mix(vec3(.79,.85,.85),vec3(1.50,1.49,1.42),leading);
        white*=mix(vec3(1.),sunColor,.20*warm)*(.66+.34*downLight);
        color=mix(color,white,foam);
        vec3 dockLamp=vec3(-60.0,3.45,58.9)-vWorld;
        float lamplight=pow(max(dot(normalize(dockLamp),reflected),0.),37.)*exp(-length(dockLamp)*.18)*lamps;
        color+=vec3(1.,.45,.14)*lamplight*.42;
        float distant=smoothstep(680.,3150.,distance);
        if(distant>0.) color=mix(color,skyRadiance(-view,time),distant);
        gl_FragColor=vec4(color,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  })
  const ocean = new THREE.Mesh(oceanGrid(compact), material)
  ocean.frustumCulled = false
  return ocean
}

function surfaceSwell(x, z, time) {
  const phase = time * 2 * Math.PI / OCEAN_PERIOD
  const train = (dx, dz, frequency, cycles, height, offset, drift) => {
    const a = (x * dx + z * dz) * frequency - cycles * phase + offset + drift * Math.sin(phase + offset)
    const packet = drift === 0 ? phase : Math.sin(phase + offset) * drift * 1.48
    return (Math.sin(a) - .17 * Math.cos(a * 2)) * height *
      (.81 + .19 * Math.cos(x * .019 - z * .041 + packet + offset))
  }
  return train(.114, -.993, .223, 3, .15, .1, 0) + train(-.19, -.982, .278, 4, .104, 2, .91) +
    train(.277, -.961, .185, 3, .112, 4, -1.27)
}

// Boat buoyancy uses the same bathymetry, surf phase and swash level as the
// vertex shader, sampled at the bow, stern and both sides of the hull.
function waterlineHeight(map,x,z,time,offshore) {
  const { data,width,height } = map.image
  const gx = (x/300+.5)*width-.5, gz = (z/220+.5)*height-.5
  const ix = Math.floor(gx), iz = Math.floor(gz)
  if (ix<0 || iz<0 || ix+1>=width || iz+1>=height) return offshore
  const uv = (iz*width+ix)*4
  const read = c => THREE.MathUtils.lerp(
    THREE.MathUtils.lerp(data[uv+c],data[uv+4+c],gx-ix),
    THREE.MathUtils.lerp(data[uv+width*4+c],data[uv+(width+1)*4+c],gx-ix),gz-iz)/255
  const smooth = THREE.MathUtils.smoothstep
  const edge = read(0)*48-24, depth = read(1)*14
  const bay = THREE.MathUtils.clamp((z-10)/58,0,1)*(1-smooth(Math.abs(x-2),32,91))
  const phase = time*1.256637061+.021*x+.024*z+Math.sin(x*.072+z*.028)*.38
  const surf = Math.sin(edge*1.18-phase+Math.PI+Math.sin(x*.18+z*.22)*.34)
  const wave = offshore*(.28+.72*smooth(depth,.3,6.3))*(1-bay*.24)
    +surf*.134*smooth(edge,-14,-4.7)*(1-smooth(edge,-.1,1.35))
  const reach = -1.3+2.95*(.5+.5*Math.sin(phase))**1.7
  const bed = THREE.MathUtils.clamp((read(3)-.5)*5.1,-.91,.94)
  return THREE.MathUtils.lerp(wave,bed+(reach-edge)*.29+wave*.13,1-smooth(Math.abs(edge),1.7,5.1))
}

export function addAtmosphere(scene, state, shoreRocks, boat, compact, onSpectralReady) {
  const uniforms = {
    time: { value: 0 }, sun: { value: state.sun }, sunColor: { value: state.sunColor },
    zenith: { value: state.zenith }, horizon: { value: state.horizon }, duskGlow: { value: state.glow },
    cloudLit: { value: state.cloud }, cloudShadow: { value: state.cloudShadow },
    coastalClouds: { value: makeCloudMap() },
    water: { value: state.water }, shallows: { value: state.shallows },
    warm: { value: state.warm }, lamps: { value: state.lamps },
    boatPosition: { value: boat.position }, boatInverse: { value: new THREE.Matrix4() },
  }
  const spectrum = createOceanSpectrum(compact, onSpectralReady)
  const reflections = createSeaReflections(compact)
  const sky = makeSky(uniforms)
  const sea = makeSea({ ...uniforms, ...spectrum.uniforms, ...reflections.uniforms }, shoreRocks, compact)
  scene.add(sky, sea)
  return {
    update(elapsed, camera) {
      uniforms.time.value = elapsed % OCEAN_PERIOD
      uniforms.warm.value = state.warm
      uniforms.lamps.value = state.lamps
      spectrum.selectFrames(elapsed)
      sky.position.copy(camera.position)
    },
    reflection(renderer, camera) {
      boat.updateWorldMatrix(true,false)
      uniforms.boatInverse.value.copy(boat.matrixWorld).invert()
      reflections.draw(renderer, scene, camera, sea)
    },
    heightAt(x,z) {
      const time = uniforms.time.value
      return waterlineHeight(sea.material.uniforms.shore.value,x,z,time,surfaceSwell(x,z,time)+spectrum.heightAt(x,z))
    },
  }
}
