import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { landmarks, terrainHeight, roadDistance, shoreDistance, lakeDistance } from './autumn-layout.js'
import { esplanade, beachStairs, stairCoordinates, stairHeight } from './autumn-terrace-sites.js'

const walls=[],posts=[],planters=[],benches=[]
const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t)
function line(a,b,group,width,height,retain=false){
  walls.push({a,b,group,width,height,retain})
}
function inGateway(x,z){
  return beachStairs.some(s=>{
    const [along,side]=stairCoordinates(s,x,z)
    return Math.abs(along)<.8 && Math.abs(side)<s.width/2+.20
  })
}
// Cut the seaward retaining wall through at each stair flight, using the same openings for walking.
for(let i=1;i<esplanade.length;i++){
  const a=esplanade[i-1],b=esplanade[i]
  const length=Math.hypot(b[0]-a[0],b[1]-a[1]),count=Math.ceil(length/.12)
  let start=null
  for(let j=0;j<=count;j++){
    const middle=lerp(a,b,(j+.5)/count)
    if(j<count && !inGateway(middle[0],middle[1])){
      if(start===null)start=lerp(a,b,j/count)
    }else if(start!==null){
      line(start,lerp(a,b,j/count),'Strand promenade',.40,.43,true)
      start=null
    }
  }
}
for(const s of beachStairs){
  for(const sign of [-1,1]){
    const side=(s.width/2+.16)*sign
    const x=s.x+s.dz*side,z=s.z-s.dx*side
    const ex=x+s.dx*s.length,ez=z+s.dz*s.length
    line([x,z,s.top],[ex,ez,s.bottom],'Beach stair cheeks',.27,.33)
    posts.push({x,z,y:s.top,h:.76,group:'Strand promenade',lamp:true})
    posts.push({x:ex,z:ez,y:s.bottom,h:.48,group:'Strand promenade'})
  }
}
for(const i of [3,7,9]){
  const [x,z,y]=esplanade[i],a=esplanade[i-1],b=esplanade[i+1]
  const len=Math.hypot(b[0]-a[0],b[1]-a[1]),dx=(b[0]-a[0])/len,dz=(b[1]-a[1])/len
  planters.push({x:x-.33*dz,z:z+.33*dx,y:y-.25,dx,dz,l:1.74,w:.77,group:'Strand promenade'})
}

// Garden walls follow each foundation. Front gates and all intersections with the walking paths stay open.
const roundSites=new Set(['cafe','lighthouse','cinema','camp','garden'])
for(const s of landmarks){
  const group=s.id+' garden'
  const c=Math.cos(s.rotation),sn=Math.sin(s.rotation)
  const rx=s.width*.5+.84,rz=s.depth*.5+.87
  const h= s.id==='barn'?.39:s.id==='lighthouse'?.49:.69
  const exponent=roundSites.has(s.id)?1:.48
  const n=roundSites.has(s.id)?36:52
  let open=true,previous=null
  for(let j=0;j<=n;j++){
    const t=j/n*2*Math.PI
    const a=Math.sin(t),b=Math.cos(t)
    const u=rx*Math.sign(a)*Math.abs(a)**exponent,v=rz*Math.sign(b)*Math.abs(b)**exponent
    const x=s.x+c*u+sn*v,z=s.z-sn*u+c*v
    const y=terrainHeight(x,z)
    const point=[x,z,y]
    if(previous){
      const mid=lerp(previous,point,.5)
      const keep=!(v>0&&Math.abs(u)<1.65) && roadDistance(mid[0],mid[1])>.49
        && shoreDistance(mid[0],mid[1])>1.48 && lakeDistance(mid[0],mid[1])>.77
        && !beachStairs.some(st=>Math.hypot(mid[0]-st.x,mid[1]-st.z)<2.25)
      if(keep){
        line(previous,point,group,.32,h)
        if(open || j%9===0)posts.push({x:previous[0],z:previous[1],y:previous[2],h:h+.19,group,lamp:open&&j%2===0})
      }else if(!open){
        posts.push({x:previous[0],z:previous[1],y:previous[2],h:h+.19,group})
      }
      open=!keep
    }
    previous=point
  }
  if(!['villa','lighthouse','pool','crescent-villa','chapel','cafe'].includes(s.id))continue
  for(const sign of [-1,1]){
    const u=sign*Math.min(rx-1.17,3.1),v=rz-.85
    const x=s.x+c*u+sn*v,z=s.z-sn*u+c*v
    if(roadDistance(x,z)<.68 || shoreDistance(x,z)<2)continue
    const prop={x,z,y:terrainHeight(x,z),dx:c,dz:-sn,group}
    if(sign>0)benches.push(prop)
    else planters.push({...prop,l:1.54,w:.66})
  }
}

export const terraceDesign={walls,posts,planters,benches,stairs:beachStairs}

const wallCells=new Map()
const cellKey=(x,z)=>Math.floor(x/4)+','+Math.floor(z/4)
function addBarrier(a,b,r){
  const dx=b[0]-a[0],dz=b[1]-a[1], barrier={x:a[0],z:a[1],dx,dz,k:1/(dx*dx+dz*dz||1),r}
  for(let x=Math.floor((Math.min(a[0],b[0])-r-1)/4);x<=Math.floor((Math.max(a[0],b[0])+r+1)/4);x++){
    for(let z=Math.floor((Math.min(a[1],b[1])-r-1)/4);z<=Math.floor((Math.max(a[1],b[1])+r+1)/4);z++){
      const key=x+','+z
      if(!wallCells.has(key))wallCells.set(key,[])
      wallCells.get(key).push(barrier)
    }
  }
}
walls.forEach(w=>addBarrier(w.a,w.b,w.width/2))
posts.forEach(p=>addBarrier([p.x,p.z],[p.x,p.z],.21))
for(const p of [...planters,...benches]){
  const half=(p.l??1.38)/2-.20
  addBarrier([p.x-half*p.dx,p.z-half*p.dz],[p.x+half*p.dx,p.z+half*p.dz],(p.w??.52)/2)
}
export function terraceBlocked(x,z,radius=.16){
  const barriers=wallCells.get(cellKey(x,z))
  if(!barriers)return false
  return barriers.some(b=>{
    const dx=x-b.x,dz=z-b.z,t=Math.min(1,Math.max(0,(dx*b.dx+dz*b.dz)*b.k))
    return (dx-t*b.dx)**2+(dz-t*b.dz)**2<(b.r+radius)**2
  })
}
export function terraceStairHeight(x,z){
  for(const stair of beachStairs){
    const [along,side]=stairCoordinates(stair,x,z)
    if(along>=-.43 && along<=stair.length+.43 && Math.abs(side)<=stair.width/2)
      return stairHeight(stair,along)
  }
  return null
}
export async function addAutumnTerraces(scene){
  const gltf=await new GLTFLoader().loadAsync(import.meta.env.BASE_URL+'models/autumn-terraces.glb')
  gltf.scene.traverse(mesh=>{if(mesh.isMesh){mesh.castShadow=true;mesh.receiveShadow=true}})
  scene.add(gltf.scene)
  return gltf.scene
}
