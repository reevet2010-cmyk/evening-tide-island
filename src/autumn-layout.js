import { terraceGrade } from './autumn-terrace-sites.js'
// Metres, with +Z towards the forked landing pier in the foreground.
const clamp = x => Math.min(1, Math.max(0, x))
export function smooth(a,b,x) {
  const t=clamp((x-a)/(b-a))
  return t*t*(3-2*t)
}
function spline(points, loop, steps=5) {
  const path=[]
  const at=i=>points[loop ? (i+points.length)%points.length : Math.max(0,Math.min(i,points.length-1))]
  for(let i=0; i<points.length-(loop?0:1); i++){
    const a=at(i-1), b=at(i), c=at(i+1), d=at(i+2)
    for(let j=0;j<steps;j++){
      const t=j/steps
      path.push([0,1].map(k=>.5*((2*b[k])+(-a[k]+c[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(-a[k]+3*b[k]-3*c[k]+d[k])*t*t*t)))
    }
  }
  if(!loop) path.push(points[points.length-1])
  return path
}
// Trace coordinates on the 941 x 1672 reference, then intersect the portrait camera ray
// with the relevant horizontal plane. Model origins are on terraces, coastlines at sea level.
export function referencePoint(px,py,level=0) {
  const dx=.4-11.3,dz=-21-84,horizontal=Math.hypot(dx,dz)
  const distance=Math.hypot(horizontal,103), fx=dx/horizontal,fz=dz/horizontal
  const lens=Math.tan(76*Math.PI/360),u=(2*px-941)/1672*lens,v=(1-2*py/1672)*lens
  const depth=(103-level)/(103/distance-v*horizontal/distance)
  const forward=(horizontal+v*103)/distance
  return [11.3+depth*(fx*forward-fz*u),84+depth*(fz*forward+fx*u)]
}
const trace=(points,level=0)=>points.map(([x,y])=>referencePoint(x,y,level))
function boundsOf(points,margin=0) {
  const xs=points.map(p=>p[0]),zs=points.map(p=>p[1])
  return [Math.min(...xs)-margin,Math.max(...xs)+margin,Math.min(...zs)-margin,Math.max(...zs)+margin]
}
function island(id,waterline) {
  const outline=spline(trace(waterline),true,4)
  return {id,outline,bounds:boundsOf(outline,1)}
}
export const islands=[
  island('main',[[45,871],[70,843],[115,821],[152,811],[176,782],[201,766],[256,743],[312,733],[365,734],[396,746],[444,735],[485,722],[525,718],[572,723],[603,738],[636,748],[661,765],[666,785],[688,792],[738,804],[783,826],[819,848],[836,880],[819,902],[797,925],[828,946],[850,974],[875,998],[868,1020],[843,1034],[847,1063],[872,1091],[888,1121],[890,1151],[905,1181],[893,1214],[863,1250],[822,1273],[792,1301],[755,1316],[735,1312],[714,1300],[680,1293],[666,1278],[619,1265],[589,1250],[556,1234],[534,1209],[497,1189],[460,1167],[413,1149],[373,1131],[327,1114],[285,1102],[257,1090],[221,1093],[185,1091],[154,1077],[132,1064],[126,1043],[158,1028],[152,1014],[124,1000],[113,983],[130,960],[160,948],[148,937],[114,929],[74,921],[83,908],[99,897],[78,885],[50,883]]),
  island('crescent',[[60,558],[82,541],[118,526],[156,518],[192,511],[213,495],[240,484],[270,473],[303,461],[341,460],[386,464],[433,463],[479,465],[531,462],[564,472],[579,486],[589,498],[565,505],[520,514],[483,515],[455,520],[420,524],[397,535],[373,544],[351,555],[332,560],[320,571],[328,586],[350,597],[381,603],[410,614],[420,623],[410,634],[384,639],[337,646],[296,645],[263,650],[223,644],[183,642],[164,632],[131,630],[109,623],[89,612],[98,602],[124,595],[117,582],[97,576],[69,572]]),
  island('chapel',[[686,606],[696,589],[711,580],[731,573],[759,569],[783,570],[807,577],[824,588],[834,602],[842,613],[828,619],[795,628],[755,629],[729,628],[703,623]])
]
function segments(points,loop) {
  return points.slice(0,loop?points.length:-1).map(([x,z],i)=>{
    const p=points[(i+1)%points.length], dx=p[0]-x, dz=p[1]-z
    return {x,z,dx,dz,k:1/(dx*dx+dz*dz || 1)}
  })
}
const edges=islands.map(i=>segments(i.outline,true))
function signedEdge(lines,x,z) {
  let best=Infinity, inside=false
  for(const e of lines) {
    const px=x-e.x,pz=z-e.z,t=clamp((px*e.dx+pz*e.dz)*e.k)
    best=Math.min(best,(px-t*e.dx)**2+(pz-t*e.dz)**2)
    if((e.z>z)!==(e.z+e.dz>z) && px<e.dx*pz/e.dz) inside=!inside
  }
  return (inside?1:-1)*Math.sqrt(best)
}
// Cache the distance field. The surf, rocks, and planted vegetation all use the same coast.
function field(bounds,spacing,fn) {
  const [x0,x1,z0,z1]=bounds, nx=Math.ceil((x1-x0)/spacing)+1, nz=Math.ceil((z1-z0)/spacing)+1
  const values=new Float32Array(nx*nz)
  for(let j=0;j<nz;j++) for(let i=0;i<nx;i++) values[i+j*nx]=fn(x0+i*spacing,z0+j*spacing)
  return (x,z)=>{
    const px=Math.max(0,Math.min(nx-1.00001,(x-x0)/spacing)), pz=Math.max(0,Math.min(nz-1.00001,(z-z0)/spacing))
    const i=Math.floor(px),j=Math.floor(pz),u=px-i,v=pz-j,k=i+j*nx
    return (values[k]*(1-u)+values[k+1]*u)*(1-v)+(values[k+nx]*(1-u)+values[k+nx+1]*u)*v
  }
}
const localField=islands.map((isle,i)=>field(isle.bounds.map((v,k)=>v+(k%2?12:-12)),.70,(x,z)=>signedEdge(edges[i],x,z)))
export function shoreDistance(x,z) {
  let value=-Infinity
  for(let i=0;i<islands.length;i++) {
    const [l,r,b,t]=islands[i].bounds, far=Math.hypot(Math.max(l-x,0,x-r),Math.max(b-z,0,z-t))
    value=Math.max(value, far<11 ? localField[i](x,z) : -far-3)
  }
  const beach=z>17 && x>-21 && x<27 ? .28 : 1
  return value+beach*(.28*Math.sin(x*.91+z*.48)+.26*Math.sin(z*.57-x*.24)+.43*Math.cos(z*.29+x*.33))
}
// Distinct mown clearings preserve the architectural silhouettes above the surrounding woods.
function site(id,asset,px,py,rotation,scale,width,depth,elevation){
  const [x,z]=referencePoint(px,py,elevation)
  return {id,asset,x,z,rotation,scale,width,depth,radius:Math.max(width,depth)/2,elevation}
}
export const landmarks=[
  site('villa','villa',327,786,-.13,1.09,13.7,10,5.85),
  site('barn','barn',552,770,-.23,.92,12.4,9.8,4.95),
  site('cafe','cafe',201,866,.11,1.04,11.5,9.7,3.02),
  site('lighthouse','lighthouse',260,985,.12,1.02,7.9,8,5.14),
  site('pool','pool',652,881,-.35,1.02,10,13,3.02),
  site('cinema','cinema',778,986,-.25,.96,11,10,3.17),
  site('pavilion','pavilion',388,1071,-.21,.95,10,8.2,2.76),
  site('camp','camp',758,1135,-.15,.94,12,10,3.24),
  site('energy','energy',700,1215,-.25,.87,12,8,2.89),
  site('crescent-villa','villa',204,570,-.08,1.14,14,10,4.52),
  site('reservoir','reservoir',340,518,-.17,1.02,14,10,3.22),
  site('garden','garden',509,489,-.19,1.03,11,8,2.72),
  site('chapel','pavilion',767,600,-.26,1.13,11.5,9,2.57)
]
const buildingModels={villa:'BlueVilla',barn:'RedBarn',cafe:'CafeTerrace',lighthouse:'Lighthouse',
  pool:'PoolCourt',cinema:'OutdoorCinema',pavilion:'SeaPavilion',camp:'TentCamp',energy:'WindStation',
  reservoir:'BlueBasins',garden:'GardenGazebo','crescent-villa':'CrescentMansion',chapel:'IslandTrattoria'}
export const modelForSite=site=>buildingModels[site.id]
const ferryStart=referencePoint(545,671,.18)
export function ferryPose(time) {
  const angle=time*.027
  // Tangent to a continuous route between the main island and the two northern quays.
  const dx=-13*Math.cos(angle),dz=3.8*Math.cos(angle)-2.8*Math.sin(angle)
  return {x:ferryStart[0]-13*Math.sin(angle),z:ferryStart[1]+3.8*Math.sin(angle)+2.8*(Math.cos(angle)-1),
    y:.19+.041*Math.sin(time*1.6),yaw:Math.atan2(-dz,dx)}
}
export const lakeLevel=1.54
const pond=spline(trace([[357,860],[374,844],[396,839],[414,842],[432,832],[454,834],[468,826],[488,830],[509,841],[505,850],[490,859],[507,865],[498,875],[515,884],[516,894],[536,906],[557,916],[575,921],[591,938],[617,945],[637,958],[657,960],[675,967],[697,975],[706,990],[698,1005],[715,1010],[715,1021],[699,1034],[678,1042],[652,1043],[637,1034],[624,1037],[608,1027],[611,1013],[591,1007],[602,994],[617,980],[599,970],[574,961],[556,946],[529,938],[514,928],[488,921],[473,910],[450,904],[440,893],[423,890],[404,899],[399,888],[387,885],[375,873],[385,865]],lakeLevel),true,4)
const pondEdges=segments(pond,true)
const waterBounds=boundsOf(pond,3)
const waterfield=field(waterBounds,.24,(x,z)=>-signedEdge(pondEdges,x,z))
const shoals=[
  [[407,853],[422,848],[443,850],[455,857],[449,863],[424,861],[411,865]],
  [[451,872],[464,868],[482,871],[489,876],[482,882],[465,879]],
  [[400,880],[411,874],[422,875],[420,881],[410,886]],
  [[639,1000],[649,994],[661,996],[669,1004],[659,1009],[645,1007]]
].map(points=>segments(spline(trace(points,lakeLevel),true,3),true))
export function lakeDistance(x,z) {
  const [l,r,b,t]=waterBounds
  const outside=Math.hypot(Math.max(l-x,0,x-r),Math.max(b-z,0,z-t))
  const d=waterfield(x,z)+outside
  if(d>2) return d
  const margin=.16*Math.sin(x*2.8+z*.61)+.12*Math.sin(z*2.95+x*.41)
  return Math.max(d,...shoals.map(edges=>signedEdge(edges,x,z)))+margin
}
const trail=(pixels,width,height=3)=>({points:spline(trace(pixels,height),false,8),width})
export const paths=[
  trail([[730,1261],[723,1253],[707,1244],[673,1234],[632,1216],[607,1196],[580,1176],[554,1153],[521,1139],[485,1122],[447,1108],[403,1096],[378,1096],[353,1087],[323,1071],[306,1045],[298,1029],[274,1016],[248,1014],[222,993],[209,970],[203,940],[188,913],[160,893],[150,873],[156,848],[183,827],[219,823],[253,822],[279,817],[306,822],[339,822],[374,813],[400,802],[412,789],[416,775],[429,761]],.84),
  trail([[410,790],[439,803],[473,811],[505,818],[546,828],[583,816],[607,802],[619,787],[594,778]],.89),
  trail([[550,829],[586,835],[603,847],[588,864],[572,884],[566,900],[596,917],[629,926],[672,935],[711,947],[726,963],[717,983],[727,1008],[733,1029],[715,1045],[686,1055],[651,1059],[620,1060],[599,1076],[588,1095],[573,1115],[568,1136],[581,1158],[609,1179],[632,1193]],.80),
  trail([[711,1048],[749,1058],[776,1074],[802,1096],[820,1124],[813,1150],[788,1167],[751,1178],[726,1188]],.74),
  trail([[309,1046],[333,1019],[364,1008],[399,1007],[434,1016],[467,1035],[498,1053],[538,1065],[581,1077],[600,1081]],.66),
  trail([[370,611],[353,604],[327,595],[296,586],[261,580],[223,583],[187,585],[158,573],[164,546],[192,532],[223,530],[251,527],[275,531],[299,540],[328,544],[354,541],[379,527],[398,512],[422,502],[454,496],[476,495],[494,494],[519,496],[547,490]],.78,2.5),
  trail([[699,601],[714,608],[737,610],[767,611],[792,614],[813,605],[807,593],[791,586]],.67,2.2)
]
const pathsEdges=paths.map(p=>segments(p.points,false))
function rawRoadDistance(x,z) {
  let closest=Infinity
  for(let i=0;i<pathsEdges.length;i++) {
    for(const e of pathsEdges[i]){
      const px=x-e.x,pz=z-e.z
      if(Math.abs(px)>16||Math.abs(pz)>16)continue
      const t=clamp((px*e.dx+pz*e.dz)*e.k)
      closest=Math.min(closest,Math.hypot(px-e.dx*t,pz-e.dz*t)-paths[i].width*.5)
    }
  }
  return Math.min(closest,15)
}
const pathField=field(boundsOf(paths.flatMap(p=>p.points),3),.52,rawRoadDistance)
export function roadDistance(x,z){return pathField(x,z)}
export function siteDistance(x,z,s) {
  const dx=x-s.x,dz=z-s.z, c=Math.cos(s.rotation),r=Math.sin(s.rotation)
  return Math.max(Math.abs(c*dx-r*dz)-s.width*.5,Math.abs(r*dx+c*dz)-s.depth*.5)
}
// Distance to the four beaches painted in the reference. Headlands between them keep their rock.
const beaches=[
  {points:[[249,1093],[305,1105],[369,1130],[423,1152],[478,1176],[525,1204],[557,1234],[600,1254],[659,1280]],width:5.2},
  {points:[[417,740],[448,734],[475,728]],width:2.7},
  {points:[[392,534],[358,545],[329,561],[322,577],[337,592],[369,604]],width:3.5},
  {points:[[694,620],[719,625],[738,626]],width:1.4}
].map(({points,width})=>({edges:segments(trace(points),false),width}))
export function sandFactor(x,z) {
  let sandy=0
  for(const {edges,width} of beaches) for(const e of edges){
    const dx=x-e.x,dz=z-e.z,t=clamp((dx*e.dx+dz*e.dz)*e.k)
    sandy=Math.max(sandy,1-smooth(width*.45,width*2.2,Math.hypot(dx-t*e.dx,dz-t*e.dz)))
  }
  return sandy
}
export function terrainHeight(x,z) {
  const d=shoreDistance(x,z)
  const sand=sandFactor(x,z)
  if(d<0) {
    const offshore=-d,inner=(.54-.33*sand)*Math.min(offshore,7)
    return -Math.min(8.0,inner+Math.max(0,offshore-7)*(.70-.26*sand))
  }
  const broad=.48*Math.sin(.13*x+z*.03)+.31*Math.sin(z*.19-.05*x)+.18*Math.cos(x*.41+z*.22)
  const hill=3.17+broad+.77*Math.sin(x*.067-z*.055)
  // Low, gently shelving strand interrupted by grass-topped rock promontories.
  const ridge=(cx,cz,rx,rz)=>Math.exp(-(((x-cx)/rx)**2+((z-cz)/rz)**2))
  const upland=hill+2.35*ridge(-23,7,14,13)+2.1*ridge(-20,-27,18,14)+1.7*ridge(15,-37,17,10)
    +2.3*ridge(-55,-92,23,24)+1.2*ridge(46,-90,13,11)
  const rockFace=(.21*d+(upland-.65)*smooth(.35,2.75,d))*(1-smooth(3,9,d))+upland*smooth(3,9,d)
  const sandSlope=.19*Math.min(d,3.5)+smooth(3.1,8.4,d)*(upland-.665)
  let y=rockFace+(sandSlope-rockFace)*sand
  if(z>-50){
    const lake=lakeDistance(x,z)
    const bank=lakeLevel+Math.max(-1.12,Math.min(1.8,lake*.58))
    y=bank+(y-bank)*smooth(0,4.4,lake)
  }
  for(const s of landmarks){
    if(Math.abs(s.x-x)>14||Math.abs(s.z-z)>14)continue
    const influence=(1-smooth(-.35,4.0,siteDistance(x,z,s)))*smooth(.4,2.2,d)
    y+=(s.elevation-y)*influence
  }
  // Cut the back pier's stair landing into the rocky shoulder of the crescent.
  const dx=x+22.23,dz=z+71.92,along=Math.max(0,Math.min(8.39,.889*dx+.457*dz))
  const cross=Math.hypot(dx-along*.889,dz-along*.457)
  const cut=2.5-1.35*smooth(0,3.1,along)-1.52*smooth(3.1,7.8,along)
  y+=(Math.min(y,cut)-y)*(1-smooth(1.52,3.45,cross))
  // Keep each harbour stairhead flush with the ground as the inland ridges rise.
  for(const q of docks){
    const [a,b]=q.points,dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz)
    const t=clamp(((x-a[0])*dx+(z-a[1])*dz)/(len*len))
    const distance=Math.hypot(x-a[0]-t*dx,z-a[1]-t*dz)
    if(distance>q.width*.5+1.6)continue
    const level=q.startHeight-.075+(q.level-q.startHeight)*t
    y+=(Math.min(y,level)-y)*(1-smooth(q.width*.5,q.width*.5+1.6,distance))
  }
  return terraceGrade(x,z,y)
}
export function plantable(x,z,clearance=0){
  const d=shoreDistance(x,z)
  return d>1.65+sandFactor(x,z)*2.9+clearance*.64 && lakeDistance(x,z)>1.2+clearance &&
    roadDistance(x,z)>.6+clearance && landmarks.every(s=>siteDistance(x,z,s)>.9+clearance)
}
export const docks=[
  {id:'Harbour',points:[[31.242,37.079],[33.76,41.16],[34.56,42.75],[34.75,49.97]],
    fingers:[[30.35,53.81],[40.11,51.95]],width:2.52,fingerWidth:1.56,level:1.50,startHeight:2.97,steps:9},
  {id:'CrescentQuay',points:[[-22.23,-71.92],[-19.5,-70.36],[-14.78,-68.06]],
    width:2.90,level:1.45,startHeight:2.52,steps:6},
  {id:'DiningQuay',points:[[34.148,-81.127],[30.87,-78.62],[25.31,-73.60]],
    width:2.22,level:1.38,startHeight:2.20,steps:5},
  {id:'BarnLanding',points:[[25.374,-34.138],[27.05,-35.72],[31.739,-40.923]],
    width:2.05,level:1.40,startHeight:2.10,steps:4}
]
