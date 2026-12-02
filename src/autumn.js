import { addAutumnTerraces, terraceBlocked, terraceStairHeight } from './autumn-terraces.js'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { addAutumnOcean } from './autumn-ocean.js'
import { addAutumnLand } from './autumn-land.js'
import { addAutumnForest, treePlacements } from './autumn-forest.js'
import { landmarks, modelForSite, ferryPose, shoreDistance, lakeDistance, siteDistance, terrainHeight } from './autumn-layout.js'
import { pierHeight, dockDesigns } from './autumn-docks.js'
import { addGulls } from './gulls.js'
import { createCoastalAudio } from './coastal-audio.js'
import './autumn.css'

const $=id=>document.getElementById(id)
const root=$('autumn')
const times={
  dusk:{sun:'#ffdbaf',sky:'#edf1ff',ground:'#a49085',warm:1,power:3.02,minElevation:24,lamps:1.7},
  dawn:{sun:'#ffcdac',sky:'#ede3ed',ground:'#9a8580',warm:.83,power:2.32,minElevation:19,lamps:.9},
  morning:{sun:'#fff5d8',sky:'#e3f0ff',ground:'#a7a186',warm:.04,power:2.6,minElevation:0,lamps:.08},
  afternoon:{sun:'#ffe3b4',sky:'#f3f0e4',ground:'#b19d83',warm:.30,power:2.7,minElevation:0,lamps:.21}
}

async function start(){
  const renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'})
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.65))
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=THREE.PCFSoftShadowMap
  renderer.shadowMap.autoUpdate=false
  renderer.toneMapping=THREE.NeutralToneMapping
  renderer.toneMappingExposure=1.12
  const canvas=renderer.domElement
  canvas.setAttribute('aria-label','秋汐群岛三维场景')
  $('scene').append(canvas)
  const scene=new THREE.Scene()
  const camera=new THREE.PerspectiveCamera(75,1,.12,3800)
  const orbit=new OrbitControls(camera,canvas)
  orbit.minDistance=8
  orbit.maxDistance=245
  orbit.maxPolarAngle=Math.PI*.485
  orbit.screenSpacePanning=false
  orbit.enableDamping=false
  orbit.panSpeed=.82
  const sun=new THREE.DirectionalLight(0xffffff,2.5)
  sun.castShadow=true
  sun.shadow.mapSize.setScalar(matchMedia('(pointer:coarse)').matches?2048:4096)
  Object.assign(sun.shadow.camera,{left:-106,right:106,top:114,bottom:-102,near:3,far:400})
  sun.shadow.camera.updateProjectionMatrix()
  sun.shadow.normalBias=.067
  sun.shadow.bias=-.00013
  const ambient=new THREE.HemisphereLight(0xffeed5,0x998c78,1.45)
  // Broad light returned by the open water reaches the seaward face of the
  // cliffs, sand and white verandas even with the setting sun behind them.
  const seaFill=new THREE.DirectionalLight(0xffedda,0)
  seaFill.position.set(-.42,.60,.81)
  scene.add(sun,sun.target,ambient,seaFill)
  const loader=new GLTFLoader(), model=id=>loader.loadAsync(import.meta.env.BASE_URL+'models/'+id+'.glb')
  const stands=treePlacements()
  const rockFace=location.hash==='#rock-face'
  const initialPeriod=rockFace?'afternoon':'dusk'
  const [land,ocean,forest,architecture,gull]=await Promise.all([
    addAutumnLand(scene,stands),addAutumnOcean(scene,initialPeriod,renderer.capabilities.maxTextureSize),
    addAutumnForest(scene,stands),model('autumn-landmarks'),model('seagull'),addAutumnTerraces(scene)
  ])
  const library=architecture.scene
  land.setMarshSky(ocean.uniforms.skyPanorama)
  const lamps=new Set()
  for(const root of [library,land.root])root.traverse(obj=>{
    if(obj.isMesh && obj.material.emissive?.getHex()>0)lamps.add(obj.material)
  })
  for(const site of landmarks){
    const name=modelForSite(site)
    const asset=library.getObjectByName(name).clone()
    asset.position.set(site.x,site.elevation,site.z)
    asset.rotation.y=site.rotation
    asset.scale.setScalar(site.scale)
    asset.name=site.id
    asset.traverse(m=>{if(m.isMesh){m.castShadow=true;m.receiveShadow=true}})
    scene.add(asset)
  }
  const boat=library.getObjectByName('Ferry').clone()
  scene.add(boat)
  const gulls=addGulls(scene,gull.scene)
  const audio=createCoastalAudio($('sound'),gulls.positions,shoreDistance)
  function light(id){
    const t=times[id]
    sun.color.set(t.sun);sun.intensity=t.power
    sun.target.position.set(-4,0,-42)
    const direction=ocean.uniforms.sunDirection.value
    // Follow the panorama's compass bearing. An elevated key keeps the low-sun
    // architectural relief readable in this high oblique, miniature-scale view.
    const rise=Math.max(Math.asin(direction.y),THREE.MathUtils.degToRad(t.minElevation))
    const bearing=Math.atan2(direction.x,direction.z)
    sun.position.set(Math.cos(rise)*Math.sin(bearing),Math.sin(rise),Math.cos(rise)*Math.cos(bearing))
      .multiplyScalar(178).add(sun.target.position)
    for(const material of lamps)material.emissiveIntensity=t.lamps
    seaFill.intensity=.14+1.06*t.warm*t.warm
    ambient.color.set(t.sky);ambient.groundColor.set(t.ground)
    ocean.uniforms.warmth.value=t.warm
    renderer.shadowMap.needsUpdate=true
    root.dataset.period=id
  }
  const timeSelector=$('time')
  timeSelector.value=initialPeriod
  light(initialPeriod)
  timeSelector.onchange=async ()=>{
    const period=timeSelector.value
    try {
      if(await ocean.setPeriod(period))light(period)
    } catch(error) {
      console.error('Could not load the sky for '+period,error)
      timeSelector.value=root.dataset.period
    }
  }
  let walking=false,yaw=0,pitch=0,walkZoom=1,homeView=true
  const keys=new Set(),fingers=new Map(), eye=new THREE.Vector2()
  const saved={position:new THREE.Vector3(),target:new THREE.Vector3(),fov:75}
  const touch=matchMedia('(pointer:coarse)')
  function updateMode(){
    orbit.enabled=!walking
    $('walk').textContent=walking?'俯瞰':'步行'
    $('walk').setAttribute('aria-pressed',String(walking))
    $('steps').hidden=!walking||!touch.matches||$('hide').closest('.tools').hidden
    root.dataset.mode=walking?'walk':'orbit'
  }
  function home(){
    walking=false;keys.clear();fingers.clear();updateMode()
    const wide=THREE.MathUtils.smoothstep(camera.aspect,.69,1.65)
    camera.position.set(11.3+wide*8,103-wide*25,84+wide*6)
    orbit.target.set(.4,0,-21-wide*18)
    camera.fov=76-wide*17;camera.zoom=1;camera.updateProjectionMatrix()
    orbit.update();homeView=true;$('visit').value=''
  }
  function resize(){
    const w=innerWidth,h=innerHeight
    renderer.setSize(w,h,false);camera.aspect=w/h
    if(homeView&&!walking)home()
    else camera.updateProjectionMatrix()
  }
  addEventListener('resize',resize)
  orbit.addEventListener('start',()=>{homeView=false})
  function eyeHeight(x,z){
    if(terraceBlocked(x,z))return null
    const step=terraceStairHeight(x,z)
    if(step!==null)return step
    const deck=pierHeight(x,z)
    if(deck!==null)return Math.max(deck,terrainHeight(x,z))
    if(shoreDistance(x,z)<.55||lakeDistance(x,z)<.25)return null
    if(landmarks.some(s=>siteDistance(x,z,s)<-.65))return null
    return terrainHeight(x,z)
  }
  function sync(){
    const h=eyeHeight(eye.x,eye.y)
    camera.position.set(eye.x,(h??terrainHeight(eye.x,eye.y))+1.68,eye.y)
    camera.rotation.set(pitch,yaw,0,'YXZ')
    camera.zoom=walkZoom;camera.updateProjectionMatrix()
  }
  function enterWalk(id,targetX,targetZ,targetHeight){
    if(!walking){saved.position.copy(camera.position);saved.target.copy(orbit.target);saved.fov=camera.fov}
    walking=true;homeView=false;updateMode()
    camera.fov=61;walkZoom=1
    yaw=Math.atan2(eye.x-targetX,eye.y-targetZ)
    pitch=Math.atan2(targetHeight-eyeHeight(eye.x,eye.y)-1.68,Math.hypot(eye.x-targetX,eye.y-targetZ))
    sync()
    $('visit').value=id
  }
  function visit(id){
    if(id==='strand-view'||id==='cliff-view'||id==='rock-face'){
      walking=false;homeView=false;keys.clear();fingers.clear();updateMode()
      if(id==='strand-view'){
        camera.position.set(17,16,48);orbit.target.set(9,.35,29)
      }else if(id==='cliff-view'){
        camera.position.set(-39,12.2,33.5);orbit.target.set(-29,1.7,17)
      }else{
        camera.position.set(-30.8,6.55,30.8);orbit.target.set(-28.7,1.55,20.35)
      }
      camera.fov=id==='rock-face'?44:53;camera.zoom=1;camera.updateProjectionMatrix();orbit.update()
      $('visit').value=id
      return
    }
    if(id==='harbour'){
      const quay=dockDesigns.find(d=>d.id==='Harbour')
      const [entry,lower]=quay.points
      eye.set(entry[0]*.84+lower[0]*.16,entry[1]*.84+lower[1]*.16)
      enterWalk(id,...quay.points.at(-1),quay.level+.22)
      return
    }
    const s=landmarks.find(i=>i.id===id)
    const subjectH=s.asset==='lighthouse'?5.6:s.asset==='villa'||s.asset==='barn'?3.3:1.8
    let best=Infinity
    for(const dist of [7,5,3.5,9,2])for(let i=0;i<16;i++){
      const a=s.rotation+.22+(i%2===0?1:-1)*Math.ceil(i/2)*Math.PI/8
      const x=s.x+Math.sin(a)*(s.depth/2+dist),z=s.z+Math.cos(a)*(s.depth/2+dist)
      const floor=eyeHeight(x,z)
      if(floor===null)continue
      const dx=s.x-x,dz=s.z-z,len2=dx*dx+dz*dz
      let score=i*.18+Math.abs(dist-7)*.20
      for(const stand of stands)for(const tree of stand){
        const u=THREE.MathUtils.clamp(((tree.x-x)*dx+(tree.z-z)*dz)/len2,0,1)
        const rayY=THREE.MathUtils.lerp(floor+1.68,s.elevation+subjectH,u)
        if(rayY<tree.y || rayY>tree.y+6.3*tree.scale)continue
        const offset=Math.hypot(x+u*dx-tree.x,z+u*dz-tree.z)
        score+=Math.max(0,tree.scale*tree.width*1.85+.38-offset)*(1-u)*9
      }
      if(score<best){eye.set(x,z);best=score}
    }
    if(!Number.isFinite(best))return
    enterWalk(id,s.x,s.z,s.elevation+subjectH)
  }
  function exitWalk(){
    walking=false;updateMode();camera.position.copy(saved.position);orbit.target.copy(saved.target)
    camera.fov=saved.fov;camera.zoom=1;camera.updateProjectionMatrix();orbit.update();$('visit').value=''
  }
  $('visit').onchange=e=>{if(e.target.value)visit(e.target.value)}
  $('walk').onclick=()=>walking?exitWalk():visit('lighthouse')
  $('home').onclick=home
  function move(side,forward){
    const steps=Math.max(1,Math.ceil(Math.hypot(side,forward)/.16))
    const dx=(side*Math.cos(yaw)-forward*Math.sin(yaw))/steps,dz=(-side*Math.sin(yaw)-forward*Math.cos(yaw))/steps
    for(let i=0;i<steps;i++){
      if(eyeHeight(eye.x+dx,eye.y)!==null)eye.x+=dx
      if(eyeHeight(eye.x,eye.y+dz)!==null)eye.y+=dz
    }
    sync()
  }
  const keymap={ArrowUp:'w',ArrowDown:'s',ArrowLeft:'a',ArrowRight:'d',KeyW:'w',KeyS:'s',KeyA:'a',KeyD:'d'}
  function chrome(hidden){
    document.querySelector('header').hidden=hidden;document.querySelector('.tools').hidden=hidden
    $('show').hidden=!hidden;updateMode()
  }
  $('hide').onclick=()=>chrome(true);$('show').onclick=()=>chrome(false)
  addEventListener('keydown',e=>{
    if(e.code==='Escape')chrome(false)
    if(walking&&keymap[e.code]&&e.target.tagName!=='SELECT'){keys.add(keymap[e.code]);e.preventDefault()}
  })
  addEventListener('keyup',e=>keys.delete(keymap[e.code]))
  addEventListener('blur',()=>{keys.clear();fingers.clear()})
  document.querySelectorAll('[data-step]').forEach(el=>{
    el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);keys.add(el.dataset.step)}
    el.onlostpointercapture=()=>keys.delete(el.dataset.step)
  })
  canvas.oncontextmenu=e=>e.preventDefault()
  canvas.addEventListener('pointerdown',e=>{
    if(!walking)return
    canvas.setPointerCapture(e.pointerId);fingers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan:e.button===2})
  })
  canvas.addEventListener('pointermove',e=>{
    const p=fingers.get(e.pointerId);if(!walking||!p)return
    const dx=e.clientX-p.x,dy=e.clientY-p.y
    if(fingers.size===2){
      const other=[...fingers.values()].find(v=>v!==p)
      const before=Math.hypot(p.x-other.x,p.y-other.y),after=Math.hypot(e.clientX-other.x,e.clientY-other.y)
      if(before>2&&after>2)walkZoom=THREE.MathUtils.clamp(walkZoom*after/before,.7,3)
    }else if(p.pan)move(-dx*.014,dy*.014)
    else{yaw-=dx*.0043;pitch=THREE.MathUtils.clamp(pitch-dy*.0043,-1.25,1.25)}
    p.x=e.clientX;p.y=e.clientY;sync()
  })
  canvas.addEventListener('lostpointercapture',e=>fingers.delete(e.pointerId))
  canvas.addEventListener('wheel',e=>{if(walking){e.preventDefault();walkZoom=THREE.MathUtils.clamp(walkZoom*Math.exp(-e.deltaY*.0016),.7,3);sync()}},{passive:false})
  resize()
  if(rockFace)visit('rock-face')
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
  let last=performance.now(),elapsed=0
  renderer.setAnimationLoop(now=>{
    const interval=Math.max(0,(now-last)/1000),dt=Math.min(.08,interval);last=now
    if(!reduced)elapsed+=interval
    if(walking&&keys.size){
      const side=Number(keys.has('d'))-Number(keys.has('a')),fwd=Number(keys.has('w'))-Number(keys.has('s'))
      const speed=dt*2.65/Math.max(1,Math.hypot(side,fwd));move(side*speed,fwd*speed)
    }
    const ferry=ferryPose(elapsed)
    const fx=Math.cos(ferry.yaw),fz=-Math.sin(ferry.yaw)
    const sample=(forward,side)=>ocean.heightAt(ferry.x+forward*fx-side*fz,ferry.z+forward*fz+side*fx,elapsed)
    const bow=sample(1.85,0),stern=sample(-1.85,0)
    boat.position.set(ferry.x,.19+(bow+stern)*.5,ferry.z)
    boat.rotation.set(-Math.atan2(sample(0,.60)-sample(0,-.60),1.2)*.64,ferry.yaw,Math.atan2(bow-stern,3.7),'YXZ')
    land.update(elapsed);gulls.update(elapsed);ocean.update(elapsed,camera,boat);audio(camera)
    ocean.capture(renderer,camera)
    renderer.render(scene,camera)
    if(!$('loading').hidden){$('loading').hidden=true;root.dataset.ready='true'}
  })
}
start().catch(error=>{console.error(error);$('loading').textContent='场景载入失败，请刷新后重试。'})
