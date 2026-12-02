// Supply Blender with the same metric coastline, marsh and walking grades used at runtime.
import { islands, landmarks, paths, docks, lakeDistance, lakeLevel, shoreDistance, terrainHeight, sandFactor, roadDistance, siteDistance } from '../src/autumn-layout.js'

const round = value=>Math.round(value*1000)/1000
const grids=islands.map(({id,bounds})=>{
  const spacing=.53, [x0,x1,z0,z1]=bounds
  const skirt=15, nx=Math.ceil((x1-x0+skirt*2)/spacing)+1, nz=Math.ceil((z1-z0+skirt*2)/spacing)+1
  const samples=[]
  for(let j=0;j<nz;j++) for(let i=0;i<nx;i++) {
    const x=x0-skirt+i*spacing,z=z0-skirt+j*spacing
    samples.push(...[terrainHeight(x,z),shoreDistance(x,z),lakeDistance(x,z),sandFactor(x,z)].map(round))
  }
  return {id,x0:x0-skirt,z0:z0-skirt,spacing,nx,nz,samples}
})
let seed=54879
function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
const stonePoses=[]
const cliffBlocks=[]
const shingle=[]
const reefPoses=[]
const quays=docks.flatMap(dock=>{
  const lines=dock.points.slice(1).map((b,i)=>[dock.points[i],b,dock.width/2])
  for(const tip of dock.fingers??[])lines.push([dock.points.at(-1),tip,dock.fingerWidth/2])
  return lines
})
function clearsQuay([x,z,,,sx,,sz]){
  return quays.every(([[ax,az],[bx,bz],width])=>{
    const dx=bx-ax,dz=bz-az
    const t=Math.max(0,Math.min(1,((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz)))
    return Math.hypot(x-ax-t*dx,z-az-t*dz)>width+1.18*Math.max(sx,sz)
  })
}
for(const isle of islands){
  const {outline}=isle
  for(let i=0;i<outline.length;i++){
    const a=outline[i],b=outline[(i+1)%outline.length],dx=b[0]-a[0],dz=b[1]-a[1]
    const length=Math.hypot(dx,dz), tx=dx/length,tz=dz/length
    // Group the cut limestone joints on rocky points. Their tops emerge through
    // a continuous turf shelf, while their feet flare outward into the wash.
    const yaw=Math.atan2(tz,tx)
    for(let u=.43;u<length;u+=1.72){
      const bx=a[0]+u*tx,bz=a[1]+u*tz,sand=sandFactor(bx,bz)
      if(sand>.36 || Math.sin(bx*.24+bz*.31)+.60*Math.cos(bz*.43-bx*.19)<-.69)continue
      const nx=-tz,nz=tx
      const core=1.48+random()*.78,x=bx+nx*core,z=bz+nz*core
      const top=terrainHeight(x+nx*.87,z+nz*.87)-.08
      if(top<1.85 || !clearsQuay([x,z,0,0,2.1,0,1.55]))continue
      cliffBlocks.push([x,z,yaw,1.24+random()*1.02,core+.50,top,random()])
    }
    for(let t=random()*.35;t<1;t+=(.72+random()*.94)/length){
      let x=a[0]+dx*t,z=a[1]+dz*t
      const sandy=sandFactor(x,z)
      const patch=Math.sin(x*.26-z*.32)+.52*Math.sin(z*.71+x*.44)
      if(patch>-.3 && random()<.73){
        // Colonies sit together on the submerged shelf, with sandy channels between them.
        const offset=2.6+random()**.82*(sandy>.55?10.5:7.3)
        const centreX=x+tz*offset,centreZ=z-tx*offset
        const length=.59+random()**1.2*1.16
        for(let q=0;q<2+Math.floor(length*3);q++){
          const across=(random()-.5)*2.5,along=(random()-.5)*4.8
          const px=centreX+tz*across+tx*along,pz=centreZ-tx*across+tz*along
          if(shoreDistance(px,pz)>-1.35)continue
          const radius=length*(.38+random()*.64)
          reefPoses.push([px,pz,terrainHeight(px,pz)+radius*.19,Math.atan2(tz,tx)+random()*.91,radius*1.29,radius*.92,radius*.88,random()])
        }
      }
      // The high-tide wrack line carries small dark shingle even on the smooth beach.
      if(sandy>.52) {
        for(let n=0;n<2;n++){
          const landward=.12+random()*2.1, along=(random()-.5)*2.7
          const px=x-tz*landward+tx*along,pz=z+tx*landward+tz*along
          const size=.028+random()**2*.088
          shingle.push([px,pz,terrainHeight(px,pz)+.012,size,random()])
        }
      }
      if(sandy>.65 || random()<.10)continue
      const size=(.48+random()**1.25*1.14)*(1-.32*sandy)*(1+.19*patch)
      const yaw=Math.atan2(tz,tx)+(random()-.5)*.8, stagger=.18+random()*.95
      // CCW in plan; point into the island and embed the large stones at cliff foot.
      x-=tz*stagger;z+=tx*stagger
      stonePoses.push([x,z,terrainHeight(x,z)-size*.12,yaw,size*(.8+random()*.57),size*(1.04+random()*.98),size*(.66+random()*.64),random()])
      const pieces=random()<.49?2:1
      for(let p=0;p<pieces;p++){
        const outward=.95+random()*1.9, along=(random()-.5)*2
        const xx=x+tz*outward+tx*along, zz=z-tx*outward+tz*along
        const s=size*(.24+random()*.50)
        stonePoses.push([xx,zz,terrainHeight(xx,zz)-s*.05,yaw+random(),s*1.3,s*.73,s*.78,random()])
      }
    }
  }
}
// Lobed skerries step down the offshore side of the southern strand. Keep the
// first two metres of sand clear, then grade blocks into gravels and isolated heads.
const reefLine=paths[0].points.filter(([x,z])=>x>-17&&x<27&&z>15)
let previousBed=null
for(const [x,z] of reefLine){
  if(shoreDistance(x,z)>8.2 || sandFactor(x,z)<.15)continue
  if(previousBed && Math.hypot(x-previousBed[0],z-previousBed[1])<3.2)continue
  previousBed=[x,z]
  const vx=shoreDistance(x-.28,z)-shoreDistance(x+.28,z),vz=shoreDistance(x,z-.28)-shoreDistance(x,z+.28)
  const len=Math.hypot(vx,vz)
  if(len<.2)continue
  const nx=vx/len,nz=vz/len
  const alongshore=1.20+random()*2.65,range=shoreDistance(x,z)+3.4+random()*6.6
  const ox=x+nx*range,oz=z+nz*range
  const strike=Math.atan2(-nx,nz)+random()*.55
  for(let k=0;k<24;k++){
    const t=random()*Math.PI*2,r=Math.sqrt(random())
    const a=r*Math.cos(t)*alongshore,b=r*Math.sin(t)*1.75
    const px=ox+nz*a+nx*b,pz=oz-nx*a+nz*b
    const depth=-terrainHeight(px,pz)
    if(depth<.65||depth>6.3)continue
    const rad=(.28+random()*.8)*(1.5-r*.74)
    const h=Math.min(1.8*rad,depth*.84)
    reefPoses.push([px,pz,-depth+h*.28,strike+(random()-.5)*.9,rad*1.28,h,rad*.96,random()])
  }
}
const ribbons=paths.map(path=>path.points.map(([x,z],i,points)=>{
  const a=points[Math.max(0,i-1)],b=points[Math.min(points.length-1,i+1)]
  const dx=b[0]-a[0],dz=b[1]-a[1],length=Math.hypot(dx,dz)
  return [-.6,-.46,.46,.6].map(f=>{
    const xx=x-dz/length*f*path.width,zz=z+dx/length*f*path.width
    return [xx,zz,terrainHeight(xx,zz)+.072+.018*(.6-Math.abs(f))]
  })
}))
// The three strand stair flights are built with the promenade in autumn-terraces.
const meadow=[]
const turf=[]
const mainBounds=islands[0].bounds
for(let i=0;i<93000;i++){
  const x=mainBounds[0]+(mainBounds[1]-mainBounds[0])*random(),z=mainBounds[2]+(mainBounds[3]-mainBounds[2])*random(),l=lakeDistance(x,z)
  const patches=Math.sin(x*.92+z*.51)+.53*Math.sin(z*1.2-x*.37)
  if(l<-.62||l>2.35||patches<-.65||random()<.20||roadDistance(x,z)<.12 || landmarks.some(s=>siteDistance(x,z,s)<.28))continue
  meadow.push([x,z,terrainHeight(x,z)-.033,.16+random()*.29+(1-Math.abs(l)/2)*.13,random()])
}
for(const {bounds:[left,right,back,front]} of islands){
  for(let i=0;i<(right-left)*(front-back)*2.8;i++){
    const x=left+random()*(right-left),z=back+random()*(front-back)
    const lake=lakeDistance(x,z),edge=shoreDistance(x,z),road=roadDistance(x,z)
    if(edge<2.5+sandFactor(x,z)*3 || lake<1.8 || road<.14 || landmarks.some(s=>siteDistance(x,z,s)<.28))continue
    const patch=Math.sin(x*.56+z*.43)+.51*Math.cos(z*.78-x*.25)+.39*Math.sin(x*1.55+z*.07)
    if(patch < (road<1.1?.30:.84))continue
    turf.push([x,z,terrainHeight(x,z)-.016,.11+random()*.19,lake,random()])
  }
}
// Fallen cobbles collect in pockets along exposed bedding and taper down into
// shingle. Follow the existing grade so the small stones sit in the sand.
const talus=[]
for(const [x,z,strike,width,depth,,key] of cliffBlocks){
  if(key>.65)continue
  const tx=Math.cos(strike),tz=Math.sin(strike)
  for(let k=0;k<8;k++){
    const along=(random()-.5)*width*3.1
    const outward=depth*(.66+random()*1.55)
    const px=x+tx*along+tz*outward,pz=z+tz*along-tx*outward
    const r=(.105+random()**1.6*.35)*(1-.14*Math.abs(along)/width)
    const py=terrainHeight(px,pz)
    if(py<-.60 || roadDistance(px,pz)<r || !clearsQuay([px,pz,0,0,r,0,r]))continue
    talus.push([px,pz,py+r*.15,strike+random()*1.7,r*1.24,r*(.74+random()*.42),r,random()])
  }
}
// At the southwest bluff the limestone bed continues into the sandy cove.
// Trace the actual zero contour, including shoreDistance's local undulations.
function southwestWaterline(x){
  let sea=26,land=18
  for(let j=0;j<15;j++){
    const z=(sea+land)/2
    if(shoreDistance(x,z)>0)land=z
    else sea=z
  }
  return (sea+land)/2
}
const inBluff=(x,z)=>x>-34.5 && x< -22 && z>southwestWaterline(x)-4.7 && z<southwestWaterline(x)+3.3
const tiltedBeds=[],stormCobble=[]
const stations=[[-34.15,1.02,3.38],[-32.65,.99,2.80],[-31.1,1.23,3.18],[-29.42,1.12,3.75],
                [-27.78,.94,2.98],[-26.25,.88,3.63],[-24.91,.81,3.90],[-23.8,.55,3.57]]
for(const [x,width,rise] of stations){
  const z=southwestWaterline(x),dz=(southwestWaterline(x+.35)-southwestWaterline(x-.35))/.70
  const len=Math.hypot(1,dz),tx=1/len,tz=dz/len
  const place=(u,v)=>[x+tx*u+tz*v,z+tz*u-tx*v]
  const topAt=(u,v)=>terrainHeight(...place(u,v))
  const throwDip=(.55+random()*.42)*width
  const toe=-.28+random()*.63
  const top=topAt(throwDip,rise)+.21+random()*.28
  tiltedBeds.push([x,z,Math.atan2(tz,tx),width,toe,rise,top,throwDip])
  // Adjacent slabs overlap under the surface. Calved, flatter blocks project
  // from every second foot, separated by gravel-filled joints.
  if(random()<.65){
    const [bx,bz]=place(-width*.25,-.53-random()*.54)
    tiltedBeds.push([bx,bz,Math.atan2(tz,tx)+.09,width*.60,-.23,1.44,top*(.28+random()*.23),throwDip*.64])
  }
  for(let k=0;k<34;k++){
    const v=-2.20+random()*3.76,u=(random()-.5)*2.28*width
    const [px,pz]=place(u,v),py=terrainHeight(px,pz)
    const rad=.062+random()**1.75*(Math.abs(u)<width*.74?.36:.23)
    if(py<-.90)continue
    stormCobble.push([px,pz,py+.12*rad,Math.atan2(tz,tx)+(random()-.5)*1.25,
      rad*(1.12+random()*.45),rad*(.81+random()*.48),rad*(.71+random()*.31),random()])
  }
  // The larger blocks shelter smaller shingle from the swash. Keep them
  // outboard of the plate toes so they remain visible after the beds are joined.
  const spill=(random()-.5)*width
  for(let k=0;k<17;k++){
    const [px,pz]=place(spill+(random()-.5)*width*1.9,-.33-random()*1.46)
    const py=terrainHeight(px,pz)
    const rad=.14+random()**1.3*(k<4?.65:.32)
    if(py<-.69)continue
    stormCobble.push([px,pz,py+rad*.24,Math.atan2(tz,tx)+random()*1.5,
      rad*(1.16+random()*.45),rad*(.85+random()*.42),rad*(.77+random()*.35),random()])
  }
}
process.stdout.write(JSON.stringify({grids,ribbons,tiltedBeds,cliffBlocks:cliffBlocks.filter(([x,z])=>!inBluff(x,z)),
  stonePoses:[...stonePoses.filter(clearsQuay),...talus].filter(([x,z])=>!inBluff(x,z)).concat(stormCobble),
  reefPoses:reefPoses.filter(clearsQuay),shingle,meadow,turf,landmarks,lakeLevel}))
