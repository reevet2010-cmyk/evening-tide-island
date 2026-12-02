import { terraceBlocked, terraceStairHeight } from './autumn-terraces.js'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { islands, landmarks, plantable, terrainHeight, lakeDistance, shoreDistance, referencePoint } from './autumn-layout.js'

export const species = ['AmberMaple','CopperOak','GoldenBirch','CoastalFir','TallSpruce','ScarletMaple']
const isConifer = index => index===3 || index===4

// Mature evergreen groves frame the lighthouse and the east side of the marsh.
// The pixel anchors correspond to tree tops in the portrait reference. Keep them on
// the canopy plane during projection so each stand remains on its original headland.
const placeGrove=([px,py,rx,rz])=>[...referencePoint(px,py,5.8),rx,rz]
const groves = [[311,935,8,6],[550,860,6,9],[525,727,9,5],[230,750,8,6],
  [181,927,5,7],[812,933,5,7],[821,1060,5,7],[584,1101,7,4],[751,810,6,6],
  [103,536,9,6],[289,481,9,6],[433,463,9,5],[757,568,6,4]].map(placeGrove)
const scarletStands=[[207,808,6,6],[287,884,5,7],[341,1027,6,6],[543,1098,9,6],
  [619,823,6,6],[808,1029,5,6],[164,588,8,6],[278,605,8,5],[361,462,9,5]].map(placeGrove)
const birchStands=[[128,854,9,6],[328,990,7,6],[616,858,7,5],[687,1156,10,7],
  [818,1081,5,6],[462,461,11,5],[274,544,8,6]].map(placeGrove)

function groveCover(stands,x,z) {
  let cover=0
  for (const [cx,cz,rx,rz] of stands) {
    const radius=((x-cx)/rx)**2+((z-cz)/rz)**2
    if (radius<1) cover=Math.max(cover,1-radius)
  }
  return cover
}

// The architectural clearings open toward the main view, with their taller trees on the flanks.
function overlooksEntrance(x,z) {
  return landmarks.some(site => {
    const dx=x-site.x, dz=z-site.z, c=Math.cos(site.rotation), s=Math.sin(site.rotation)
    const front = dx*s+dz*c-site.depth*.5
    return front>0 && front<4 && Math.abs(dx*c-dz*s)<site.width*.34
  })
}

export function treePlacements() {
  let seed = 74231
  const random = () => {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0
    return seed/4294967296
  }
  const planted = species.map(() => [])
  for (const island of islands) {
    const [left,right,back,front] = island.bounds
    const occupied = new Map()
    const spacing = island.id === 'chapel' ? 1.98 : 2.58
    const cellsWide = Math.ceil((right-left)/spacing) + 2
    for (let col=0; left+col*spacing<right; col++) {
      for (let row=0; back+row*spacing<front; row++) {
        const x = left + (col+.06+.88*random())*spacing
        const z = back + (row+.06+.88*random())*spacing
        const patch = .5 + .19*Math.sin(x*.26+z*.14) + .23*Math.sin(z*.30-x*.055) + .08*Math.cos(x*.85)
        const grove=groveCover(groves,x,z)
        const coast=shoreDistance(x,z)
        const scale = (.76+.32*random()+patch*.17)*(island.id==='chapel' ?.80:1)
        if (!plantable(x,z,.31*scale) || overlooksEntrance(x,z)) continue
        const inlet=lakeDistance(x,z)
        // Open water and a low orchard edge let the two shorelines read as different places.
        const opening = island.id==='main' && inlet<4 && grove<.25 ? .51 : .035
        if (random() < opening+.19*(1-patch)**2) continue
        let near = false
        for (let a=col-1; a<=col+1 && !near; a++) {
          for (let b=row-1; b<=row+1; b++) {
            const other = occupied.get(a+b*cellsWide)
            if (other && Math.hypot(x-other.x,z-other.z)<(scale+other.scale)*.81) near=true
          }
        }
        if (near) continue
        // Saplings on the marsh bank preserve the view across the central inlet.
        const heightScale = scale*(island.id==='main' && inlet<3.6 ?.72:1)
        const tree = {island:island.id,x,z,y:terrainHeight(x,z)-.055,scale:heightScale,width:.97+.23*random(),yaw:random()*Math.PI*2,
          tone:.89+random()*.22, cooler:random()}
        occupied.set(col+row*cellsWide,tree)
        const r=random()
        let kind
        if (r<.20+.54*grove+.07*Math.sin(x*.13-z*.12)) kind = random()>.41 ? 3 : 4
        else {
          const warmth = random() + .42*groveCover(scarletStands,x,z) + .15*Math.sin(z*.22+x*.12) + .09*Math.sin(x*.11-z*.25)
          kind = warmth<.20 ? 2 : warmth>.86 ? 5 : warmth>.61 ? 1 : 0
        }
        if (isConifer(kind)) tree.scale*=1.03+grove*.14
        else if(coast<7.6) tree.width*=1.07
        planted[kind].push(tree)
      }
    }
  }
  const stands=species.map(()=>[])
  planted.forEach((stand,originalKind)=>{
    for(const tree of stand){
      const {x,z,cooler}=tree
      if(terraceBlocked(x,z,.70)||terraceStairHeight(x,z)!==null)continue
      let kind=originalKind
      if(!isConifer(kind)){
        const fir=groveCover(groves,x,z),birch=groveCover(birchStands,x,z),maple=groveCover(scarletStands,x,z)
        if(fir>.23 && cooler<.24+.48*fir) kind=tree.yaw>Math.PI ? 3 : 4
        else if(birch>.16 && cooler<.30+.59*birch) kind=2
        else if(maple>.36 && cooler<.28+.49*maple) kind=5
      }
      // Mature canopies punctuate lower, younger trees near the garden paths.
      const age=.5+.5*Math.sin(tree.yaw*2.3+x*.13+z*.21)
      tree.scale*=isConifer(kind) ? .88+.17*age : .75+.23*age
      tree.width*=isConifer(kind) ? .88+.10*cooler : .80+.15*cooler
      stands[kind].push(tree)
    }
  })
  return stands
}

export async function addAutumnForest(scene,stands) {
  const {scene:library} = await new GLTFLoader().loadAsync(`${import.meta.env.BASE_URL}models/autumn-forest.glb`)
  const forest = new THREE.Group()
  forest.name = 'Autumn woodland'
  const placement = new THREE.Object3D(), shade = new THREE.Color()
  library.updateMatrixWorld(true)
  species.forEach((name,i) => {
    const trees = stands[i]
    if (!trees.length) return
    const specimen = library.getObjectByName(name)
    for (const part of specimen.children) {
      const material = part.material
      const isLeaf = !part.name.endsWith('_Wood')
      if (isLeaf) {
        // Preserve the silhouette of distant, subpixel foliage against the sea.
        material.alphaTest = isConifer(i) ? .19 : .24
        material.side = THREE.DoubleSide
        material.map.anisotropy = 4
        material.shadowSide = THREE.DoubleSide
      }
      const batch = new THREE.InstancedMesh(part.geometry, material, trees.length)
      batch.name = `Autumn ${part.name}`
      batch.castShadow = true
      batch.receiveShadow = true
      trees.forEach((tree,n) => {
        placement.position.set(tree.x,tree.y,tree.z)
        placement.rotation.set(0,tree.yaw,0)
        placement.scale.set(tree.scale*tree.width,tree.scale,tree.scale*tree.width)
        placement.updateMatrix()
        batch.setMatrixAt(n, placement.matrix.multiply(part.matrixWorld))
        const green = isConifer(i) ? .92+.10*tree.cooler : .84+.25*tree.cooler
        shade.setRGB(tree.tone,tree.tone*(isLeaf?green:1),tree.tone*(isLeaf?.88+.14*tree.cooler:1))
        batch.setColorAt(n,shade)
      })
      batch.computeBoundingSphere()
      forest.add(batch)
    }
  })
  scene.add(forest)
  return forest
}
