// The outer edge of the tiled promenade. Heights are absolute metres above sea.
// Anchors follow the front path in the portrait reference.
export const esplanade=[
  [-.18,23.62,2.68],[2.32,24.19,2.34],[4.43,24.77,2.14],[6.42,25.42,2.06],
  [8.37,26.19,2.18],[10.30,27.00,2.28],[12.16,27.59,2.38],[13.67,28.19,2.57],
  [14.94,29.19,2.54],[16.32,30.41,2.37],[17.75,31.41,2.22],[19.07,32.30,2.04],
  [20.19,33.22,2.26],[21.64,34.21,2.70]
]
const smooth=(lo,hi,x)=>{const f=Math.max(0,Math.min(1,(x-lo)/(hi-lo)));return f*f*(3-2*f)}
export const beachStairs=[
  {name:'Pavilion strand',index:1,length:2.29,width:2.56,count:9,bottom:.42},
  {name:'Lantern steps',index:5,length:2.68,width:2.68,count:10,bottom:.43},
  {name:'East strand',index:11,length:2.50,width:2.52,count:9,bottom:.39}
].map(s=>{
  const [x,z,top]=esplanade[s.index],a=esplanade[s.index-1],b=esplanade[s.index+1]
  const len=Math.hypot(b[0]-a[0],b[1]-a[1])
  return {...s,x,z,top,dx:(a[1]-b[1])/len,dz:(b[0]-a[0])/len}
})
export function stairCoordinates(s,x,z){
  const dx=x-s.x,dz=z-s.z
  return [dx*s.dx+dz*s.dz,dx*s.dz-dz*s.dx]
}
export function stairHeight(s,along){
  const tread=Math.min(s.count,Math.max(0,Math.floor(along/s.length*s.count)))
  return s.top+(s.bottom-s.top)*tread/s.count
}
export function terraceGrade(x,z,height){
  if(x< -2 || x>24 || z<20 || z>39)return height
  let nearest=Infinity,platform=height,cross=0
  for(let i=1;i<esplanade.length;i++){
    const a=esplanade[i-1],b=esplanade[i],dx=b[0]-a[0],dz=b[1]-a[1],length=Math.hypot(dx,dz)
    const t=Math.min(1,Math.max(0,((x-a[0])*dx+(z-a[1])*dz)/(length*length)))
    const ox=x-a[0]-t*dx,oz=z-a[1]-t*dz,dist=Math.hypot(ox,oz)
    if(dist<nearest){nearest=dist;cross=(oz*dx-ox*dz)/length;platform=a[2]+t*(b[2]-a[2])}
  }
  const inside=cross<0
  const influence=1-smooth(inside?.72:.28,inside?2.2:1.4,nearest)
  const desired=inside?platform-.065:Math.min(height,platform-.86)
  let y=height+(desired-height)*influence
  for(const s of beachStairs){
    const [run,side]=stairCoordinates(s,x,z)
    const fit=(1-smooth(s.width/2+.14,s.width/2+.58,Math.abs(side)))*
      smooth(-1.1,-.37,run)*(1-smooth(s.length+.45,s.length+1.10,run))
    if(fit){
      const t=Math.min(1,Math.max(0,run/s.length))
      const bed=s.top+(s.bottom-s.top)*t-.095
      y+=(bed-y)*fit
    }
  }
  return y
}
