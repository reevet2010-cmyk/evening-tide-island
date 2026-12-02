import * as THREE from 'three'

// Orthographic survey of the Blender shelf, in scene metres. At walk height the
// view can be almost horizontal; a world-space atlas also sees behind the piles.
const shelf = { left:-96, right:72, back:-149, front:53, cameraY:7, near:.1, far:15 }
const bottomMeshes = ['AutumnGround', 'SubtidalReef', 'WaveCutOutcrops']

export function createAutumnTransmission(compact) {
  const width=compact ? 896 : 1536
  const height=Math.ceil(width*(shelf.front-shelf.back)/(shelf.right-shelf.left))
  const target=new THREE.WebGLRenderTarget(width,height,{
    minFilter:THREE.LinearFilter,magFilter:THREE.LinearFilter,
    generateMipmaps:false,depthBuffer:true,
    depthTexture:new THREE.DepthTexture(width,height,THREE.UnsignedIntType)
  })
  const camera=new THREE.OrthographicCamera(shelf.left,shelf.right,-shelf.back,-shelf.front,shelf.near,shelf.far)
  camera.position.set(0,shelf.cameraY,0)
  camera.up.set(0,0,-1)
  camera.lookAt(0,0,0)
  const capture=new THREE.Scene()
  const sunlight=new THREE.DirectionalLight()
  const skylight=new THREE.HemisphereLight()
  capture.add(sunlight,sunlight.target,skylight)
  const ready={value:0}
  let lastLight
  const clearColor=new THREE.Color()
  let sun,sky

  function draw(renderer,scene,view,lightKey) {
    if(ready.value && lastLight===lightKey)return
    if(!sun || !sky){
      sun=scene.children.find(o=>o.isDirectionalLight)
      sky=scene.children.find(o=>o.isHemisphereLight)
      if(!sun || !sky)return
    }
    if(!ready.value){
      const sources=bottomMeshes.map(name=>scene.getObjectByName(name))
      if(sources.some(mesh=>!mesh))return
      for(const source of sources){
        source.updateWorldMatrix(true,false)
        const mesh=new THREE.Mesh(source.geometry,source.material)
        mesh.matrixAutoUpdate=false
        mesh.matrix.copy(source.matrixWorld)
        capture.add(mesh)
      }
    }
    sunlight.position.copy(sun.position)
    sunlight.target.position.copy(sun.target.position)
    sunlight.color.copy(sun.color)
    sunlight.intensity=sun.intensity
    skylight.position.copy(sky.position)
    skylight.color.copy(sky.color)
    skylight.groundColor.copy(sky.groundColor)
    skylight.intensity=sky.intensity
    const prevTarget=renderer.getRenderTarget()
    const prevFace=renderer.getActiveCubeFace(), prevMip=renderer.getActiveMipmapLevel()
    const prevAlpha=renderer.getClearAlpha(), prevAutoClear=renderer.autoClear
    renderer.getClearColor(clearColor)
    try {
      renderer.setRenderTarget(target)
      renderer.setClearColor(0x000000,0)
      renderer.autoClear=false
      renderer.clear()
      renderer.render(capture,camera)
    } finally {
      renderer.setRenderTarget(prevTarget,prevFace,prevMip)
      renderer.setClearColor(clearColor,prevAlpha)
      renderer.autoClear=prevAutoClear
    }
    lastLight=lightKey
    ready.value=1
  }
  return {draw,uniforms:{
    bottomRadiance:{value:target.texture},bottomDepth:{value:target.depthTexture},bottomReady:ready,
    bottomRect:{value:new THREE.Vector4(shelf.left,shelf.front,1/(shelf.right-shelf.left),-1/(shelf.front-shelf.back))},
    bottomRange:{value:new THREE.Vector2(shelf.cameraY-shelf.near,shelf.far-shelf.near)}
  }}
}

export const autumnTransmissionGLSL=/* glsl */`
uniform sampler2D bottomRadiance,bottomDepth;
uniform vec4 bottomRect;
uniform vec2 bottomRange;
uniform float bottomReady;
vec2 bottomUv(vec2 worldXZ){return (worldXZ-bottomRect.xy)*bottomRect.zw;}
float bottomY(vec2 uv){return bottomRange.x-texture2D(bottomDepth,uv).r*bottomRange.y;}

float bottomCaustic(vec2 p,float phase,float footprint,float depth){
  vec2 q=mat2(1.19,-.67,.60,1.57)*p;
  q+=.87*vec2(surfNoise(q*.63+.15*sin(phase)),surfNoise(q.yx*.71+.22*cos(phase)));
  q+=vec2(.48*sin(q.y*1.31+phase)+.17*cos(q.x*2.13-phase*2.),
           .36*cos(q.x*1.65-phase)+.16*sin(q.y*1.51+phase*2.));
  vec2 cell=floor(q),f=fract(q);
  float nearest=8.,second=8.;
  for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
    vec2 b=vec2(float(i),float(j)),id=cell+b;
    vec2 random=fract(sin(vec2(dot(id,vec2(94.3,47.1)),dot(id,vec2(67.7,127.1))))*43758.5453);
    vec2 delta=b+.5+.29*sin(6.28318*random+phase*vec2(1.,-2.))-f;
    float r=dot(delta,delta);
    second=min(second,max(nearest,r));nearest=min(nearest,r);
  }
  float ridge=sqrt(second)-sqrt(nearest);
  float focus=.43*sin(.74*q.x-.38*q.y+.62*sin(phase))+.34*cos(q.y*.86+q.x*.29+phase)
              +.23*sin(q.x*1.86+.7*q.y-phase*2.);
  // Fragmentary, slightly soft arcs at the crossings of converging ray bundles.
  float width=.035+.018*(1.-smoothstep(-.35,.64,focus))+.008*min(depth,3.)+min(.14,footprint*.46);
  return exp(-ridge*ridge/(width*width))*(.060/width)*smoothstep(-.61,.63,focus);
}

vec3 autumnRefractBed(vec3 water,vec3 point,vec3 normal,vec3 incident,vec3 sunDir,float sec,float footprint){
  vec2 uv=bottomUv(point.xz);
  if(bottomReady<.5 || any(lessThan(uv,vec2(0.))) || any(greaterThan(uv,vec2(1.))))return water;
  float y=bottomY(uv);
  float depth=point.y-y;
  if(depth<-.06 || depth>6.6)return water;
  // Snell refraction, followed by two intersections with the actual height field.
  vec3 ray=refract(incident,normal,1./1.333);
  vec2 lateral=ray.xz/max(.27,-ray.y);
  for(int i=0;i<2;i++){
    vec2 candidate=bottomUv(point.xz+lateral*max(.0,depth));
    float nextDepth=point.y-bottomY(candidate);
    if(nextDepth<.0 || nextDepth>6.6 || any(lessThan(candidate,vec2(0.))) || any(greaterThan(candidate,vec2(1.))))break;
    uv=candidate;
    depth=nextDepth;
  }
  float column=max(.0,depth)/max(.27,-ray.y);
  vec3 sampleColor=texture2D(bottomRadiance,uv).rgb;
  vec2 seabedPoint=uv/bottomRect.zw+bottomRect.xy;
  float phase=sec*.314159265;
  float caustic=bottomCaustic(seabedPoint+sunDir.xz*depth*.48,phase,footprint,depth);
  float sunlit=.15+.85*smoothstep(.035,.72,sunDir.y);
  // Red daylight is lost on the way down to the sand, then again on its way back up.
  // These separate paths leave pale warm sand only at the lip of the swash.
  float downPath=max(.0,depth)/sqrt(.437+.563*sunDir.y*sunDir.y);
  float bottomLight=dot(sampleColor,vec3(.23,.61,.16));
  // Dark holdfasts occupy scattered lenses of gravel among the sand windows.
  // Anchor them to the refracted bed coordinates, clear of the beach's swash.
  vec2 reefUv=mat2(.69,-.30,.37,1.03)*seabedPoint;
  reefUv+=.81*vec2(surfNoise(reefUv*.37),surfNoise(reefUv*.29+9.7));
  float colony=surfNoise(reefUv*.39)*.41+surfNoise(reefUv*1.32)*.42+surfNoise(reefUv*3.61)*.17;
  float weed=smoothstep(.49,.635,colony)*smoothstep(.62,1.66,depth);
  sampleColor*=mix(vec3(1.),vec3(.12,.25,.26),weed);
  vec2 towardLight=normalize(sunDir.xz+vec2(.0001))*bottomRect.zw;
  float obstruction=max(bottomY(uv+towardLight*.52)-(point.y-depth)-.22,
                        bottomY(uv+towardLight*1.15)-(point.y-depth)-.58);
  float occlusion=1.-.49*smoothstep(.0,.54,obstruction);
  // Preserve the reference's jade lip over pale sand and the dark faces of the submerged limestone.
  vec3 floorResponse=mix(vec3(.71,.85,.78),vec3(1.),smoothstep(.024,.24,bottomLight));
  sampleColor*=floorResponse*occlusion;
  // Converging rays illuminate both olive rock and sand. Ease the lowest
  // albedos toward their diffuse response so a sunlit reef still reads below water.
  sampleColor+=sqrt(max(sampleColor,vec3(0.)))*vec3(.45,.62,.32)*caustic*sunlit*occlusion*exp(-.25*depth);
  sampleColor*=exp(-downPath*vec3(1.46,.36,.125));
  vec3 transmittance=exp(-column*vec3(1.05,.36,.225));
  vec3 scatter=mix(vec3(.0017,.342,.427),water,smoothstep(2.4,6.3,column));
  scatter*=mix(.29,1.,smoothstep(.016,.25,bottomLight))*mix(1.,.50,weed)*mix(.69,1.,occlusion);
  vec3 through=sampleColor*transmittance+scatter*(1.-transmittance);
  // Fade the physical shelf into the open ocean before its mesh ends at -5m.
  return mix(water,through,(1.-smoothstep(3.1,6.2,depth))*.96);
}
`
