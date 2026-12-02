import { docks } from './autumn-layout.js'

// These deck polygons are also read by the Blender builder. Each flight shares
// its exact tread count, top elevations and mitred corners with walking mode.
const lerp=(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]
function direction(a,b) {
  const length=Math.hypot(b[0]-a[0],b[1]-a[1])
  return [(b[0]-a[0])/length,(b[1]-a[1])/length]
}
function offset(p,d,s){return [p[0]+d[0]*s,p[1]+d[1]*s]}
function frames(line,width){
  const headings=line.slice(1).map((p,i)=>direction(line[i],p))
  return line.map((p,i)=>{
    const a=headings[Math.max(0,i-1)],b=headings[Math.min(i,headings.length-1)]
    const n=[-a[1]-b[1],a[0]+b[0]]
    const half=width/(2*(n[1]*b[0]-n[0]*b[1]))
    return [offset(p,n,-half),offset(p,n,half)]
  })
}

function assemble(dock){
  const runs=[],surfaces=[]
  function run(points,width,stairs,type){
    const sections=frames(points,width)
    for(let i=1;i<points.length;i++){
      const [a,b]=sections[i-1],[d,c]=sections[i]
      const stepped=stairs&&i===1, count=stepped?dock.steps:1
      for(let j=0;j<count;j++){
        const f=j/count,t=(j+1)/count
        const height=stepped?dock.startHeight+(dock.level-dock.startHeight)*j/count:dock.level
        const shape=[lerp(a,d,f),lerp(b,c,f),lerp(b,c,t),lerp(a,d,t)]
        surfaces.push({shape,height})
      }
      runs.push({start:sections[i-1],end:sections[i],type,steps:stepped?dock.steps:0,
        shore:stairs&&i===1,terminal:i===points.length-1})
    }
  }
  let junction=[]
  if(dock.fingers){
    const hub=dock.points.at(-1),landward=direction(hub,dock.points.at(-2))
    const stem=dock.points.slice(0,-1).concat([offset(hub,landward,1.45)])
    run(stem,dock.width,true,'stem')
    const rims=[runs.at(-1).end]
    for(const tip of dock.fingers){
      const head=offset(hub,direction(hub,tip),1.65)
      run([head,tip],dock.fingerWidth,false,'finger')
      rims.push(runs.at(-1).start)
    }
    junction=rims.flat().sort((a,b)=>Math.atan2(a[1]-hub[1],a[0]-hub[0])-Math.atan2(b[1]-hub[1],b[0]-hub[0]))
    surfaces.push({shape:junction,height:dock.level})
  }else run(dock.points,dock.width,true,'jetty')
  return {...dock,runs,junction,surfaces}
}
export const dockDesigns=docks.map(assemble)
const deckFaces=dockDesigns.flatMap(d=>d.surfaces).map(face=>{
  const xs=face.shape.map(p=>p[0]),zs=face.shape.map(p=>p[1])
  return {...face,minX:Math.min(...xs),maxX:Math.max(...xs),minZ:Math.min(...zs),maxZ:Math.max(...zs)}
})
export function pierHeight(x,z){
  for(const face of deckFaces){
    if(x<face.minX||x>face.maxX||z<face.minZ||z>face.maxZ)continue
    let positive=false,negative=false
    for(let i=0;i<face.shape.length;i++){
      const [ax,az]=face.shape[i],[bx,bz]=face.shape[(i+1)%face.shape.length]
      const cross=(bx-ax)*(z-az)-(bz-az)*(x-ax)
      if(cross>1e-6)positive=true
      if(cross< -1e-6)negative=true
    }
    if(!(positive&&negative))return face.height
  }
  return null
}
