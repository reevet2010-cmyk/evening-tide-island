import * as THREE from 'three'
import { surfaceHeight } from './terrain.js'

// Coordinates follow the inner curve of the west beach and frame the rose house.
const planting = {
  CoconutA: [[-58,53,.72,.91],[-47,33,-1.13,1.02],[-99,51,.23,.88]],
  CoconutB: [[-51,43,-.62,.85],[-85,61,-1.31,.92]],
  CherryA: [[-4,-12,.63,.92],[10,-24,1.93,.97]],
  CherryB: [[15,-15,-.78,.98],[-5,-21,.19,.83]],
}

function foliage(material, elapsed, palm, flower) {
  const leaf = material.clone()
  leaf.side = THREE.DoubleSide
  if (!flower) {
    leaf.color.r *= .94
    leaf.color.g *= palm ? 1.30 : 1.18
    leaf.color.b *= .93
  }
  if (flower) {
    leaf.transparent = true
    leaf.opacity = .93
    leaf.forceSinglePass = true
  }
  leaf.onBeforeCompile = shader => {
    shader.uniforms.coastalWindTime = elapsed
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>
      uniform float coastalWindTime;`).replace('#include <begin_vertex>', `#include <begin_vertex>
      vec3 treeRoot = instanceMatrix[3].xyz;
      float location = dot(treeRoot.xz,vec2(.19,.33));
      float gust = sin(coastalWindTime*1.14 + location + position.y*.26);
      float ripple = sin(coastalWindTime*2.38 + position.x*.78 + position.z*1.13 + location);
      float lever = ${palm ? 'smoothstep(6.4,9.1,position.y)*.51+.49*smoothstep(.44,2.9,length(position.xz))'
        : 'smoothstep(1.9,5.4,position.y)'};
      vec3 direction = vec3(.87,-.08,.49);
      vec3 localWind = vec3(dot(normalize(instanceMatrix[0].xyz),direction),
        dot(normalize(instanceMatrix[1].xyz),direction),dot(normalize(instanceMatrix[2].xyz),direction));
      transformed += localWind*lever*(gust*.086+ripple*.028);
      transformed.y += ripple * lever * ${palm ? '.046' : '.013'};`)
    // Soft backlighting on the underside of thin leaves and petals.
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>',
      '#include <normal_fragment_begin>\nnormal=normalize(normal + (viewMatrix*vec4(0.,1.,0.,0.)).xyz*.28);')
  }
  leaf.customProgramCacheKey = () => palm ? 'coconut-fronds' : 'cherry-foliage'
  return leaf
}

export function addCoastalTrees(scene, template, elapsed) {
  const trunks = []
  const placement = new THREE.Object3D()
  const matrix = new THREE.Matrix4()
  const toRoot = new THREE.Matrix4(), local = new THREE.Matrix4()
  template.updateMatrixWorld(true)
  for (const [name, plants] of Object.entries(planting)) {
    const root = template.getObjectByName(name)
    const palm = name.startsWith('Coconut')
    const matrices = plants.map(([x,z,heading,scale]) => {
      trunks.push({x,z})
      placement.position.set(x,surfaceHeight(x,z)-.045,z)
      placement.rotation.y = heading
      placement.scale.setScalar(scale)
      placement.updateMatrix()
      return placement.matrix.clone()
    })
    toRoot.copy(root.matrixWorld).invert()
    root.traverse(part => {
      if (!part.isMesh) return
      const flower = part.name.endsWith('_Petal')
      const flexible = flower || part.name.endsWith('_Leaf')
      const mat = flexible ? foliage(part.material, elapsed, palm, flower) : part.material
      const mesh = new THREE.InstancedMesh(part.geometry,mat,plants.length)
      mesh.name = part.name
      if (palm) mesh.userData.destination = 'palms'
      local.multiplyMatrices(toRoot,part.matrixWorld)
      matrices.forEach((world,i) => mesh.setMatrixAt(i,matrix.multiplyMatrices(world,local)))
      mesh.castShadow = true
      mesh.receiveShadow = true
      mesh.computeBoundingSphere()
      mesh.boundingSphere.radius += flexible ? .2 : 0
      scene.add(mesh)
    })
  }
  return trunks
}
