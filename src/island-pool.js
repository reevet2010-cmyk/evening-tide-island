import * as THREE from 'three'

export const poolSite = { x: 40, z: 30, elevation: 5.68, halfDeckX: 5.4, halfDeckZ: 3.5 }
export const poolVisit = { x: 35, z: 27.12, lookX: 40, lookZ: 30 }

export function nearPool(x, z, margin = 0) {
  return Math.abs(x-poolSite.x) <= poolSite.halfDeckX+margin && Math.abs(z-poolSite.z) <= poolSite.halfDeckZ+margin
}

export function poolWalkingSurface(x, z) {
  if (!nearPool(x,z)) return undefined
  const dx = Math.abs(x-poolSite.x), dz = Math.abs(z-poolSite.z)
  if (dx < 4.16 && dz < 2.16) return null
  // Raised limestone coping is flush enough with the surround to walk across.
  return poolSite.elevation + (dx <= 4.35 && dz <= 2.35 ? .033 : 0)
}

export function excavatePool(x, z, naturalGround) {
  if (!nearPool(x,z,2.45)) return naturalGround
  const dx = Math.abs(x-poolSite.x), dz = Math.abs(z-poolSite.z)
  const pit = Math.max(dx-4, dz-2)
  // The wall lies on the one-metre terrain lattice. The first vertices
  // outside the vessel sit on the level bench supporting the deck.
  const bench = THREE.MathUtils.lerp(poolSite.elevation-2.08, poolSite.elevation-.10,
    THREE.MathUtils.smoothstep(pit,0,.97))
  const rim = Math.max(dx-poolSite.halfDeckX,dz-poolSite.halfDeckZ)
  return THREE.MathUtils.lerp(bench,naturalGround,THREE.MathUtils.smoothstep(rim,.04,2.45))
}

export function addIslandPool(scene, template, elapsed) {
  const pool = template
  pool.position.set(poolSite.x,poolSite.elevation,poolSite.z)
  const surface = pool.getObjectByName('QuietWater')
  const sun = scene.children.find(part => part.isDirectionalLight)
  const uniforms = {
    poolTime: elapsed,
    poolSun: { value: new THREE.Vector3(0,1,0) },
    poolSky: { value: new THREE.Color() },
    poolSunColor: { value: new THREE.Color() },
  }
  surface.material = new THREE.ShaderMaterial({
    uniforms, transparent: true, depthWrite: false,
    vertexShader: `
      uniform float poolTime;
      varying vec3 vPool;
      void main() {
        vec4 world = modelMatrix*vec4(position,1.);
        world.y += .004*sin(world.x*4.+world.z*3.+poolTime*1.4);
        vPool=world.xyz;
        gl_Position=projectionMatrix*viewMatrix*world;
      }`,
    fragmentShader: `
      uniform float poolTime;
      uniform vec3 poolSun, poolSky, poolSunColor;
      varying vec3 vPool;
      void main() {
        vec2 p=vPool.xz;
        float t=poolTime;
        vec2 ripple=vec2(.021,.041)*cos(dot(p,vec2(2.8,5.4))+t*1.34)
          +vec2(-.041,.022)*cos(dot(p,vec2(-6.5,3.5))-t*1.64)
          +vec2(.012,.007)*cos(dot(p,vec2(10.3,5.6))+t*1.23);
        vec3 normal=normalize(vec3(-ripple.x,1.,-ripple.y));
        vec3 view=normalize(cameraPosition-vPool);
        vec3 reflected=reflect(-view,normal);
        float fresnel=.022+.978*pow(1.-max(dot(normal,view),0.),5.);
        vec3 sky=mix(poolSky,poolSky*vec3(.53,.72,.92),smoothstep(0.,.8,reflected.y));
        float sun=pow(max(dot(normal,normalize(view+poolSun)),0.),460.);
        float reflectedLight=fresnel*(.83+.17*fresnel);
        float opacity=reflectedLight+(1.-reflectedLight)*.08;
        vec3 body=vec3(.066,.33,.32);
        vec3 radiance=mix(body,sky,reflectedLight/opacity)+poolSunColor*sun*1.45;
        gl_FragColor=vec4(radiance,opacity);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  })
  surface.castShadow = false
  surface.receiveShadow = false
  surface.renderOrder = 2
  const tiled = new Set()
  pool.traverse(part => {
    if (!part.isMesh || part === surface || tiled.has(part.material)) return
    const mat = part.material
    if (mat.name === 'Glazed mosaic') {
      // The ceramic surface retains grout and receives the island's sun and
      // shadows. Refracted light moves slowly across its shallow and deep end.
      mat.onBeforeCompile = shader => {
        shader.uniforms.poolTime = elapsed
        shader.vertexShader = shader.vertexShader.replace('#include <common>',
          '#include <common>\nvarying vec3 poolTile;')
          .replace('#include <begin_vertex>','#include <begin_vertex>\npoolTile=position;')
        shader.fragmentShader = shader.fragmentShader.replace('#include <common>',
          '#include <common>\nuniform float poolTime; varying vec3 poolTile;')
          .replace('#include <color_fragment>',`#include <color_fragment>
            vec2 p = poolTile.xz + vec2(.37,.46)*poolTile.y;
            float a=sin(p.x*7.+sin(p.y*3.2+poolTime*.32)+poolTime*.57);
            float b=sin(p.y*6.2+sin(p.x*4.-poolTime*.29)-poolTime*.47);
            float l=1.-smoothstep(.008,.23,abs(a+b*.72));
            diffuseColor.rgb*=vec3(.88,1.,1.01)*(1.+l*.28);`)
      }
    }
    tiled.add(mat)
  })
  scene.add(pool)
  return () => {
    if (sun) {
      uniforms.poolSun.value.copy(sun.position).sub(sun.target.position).normalize()
      uniforms.poolSunColor.value.copy(sun.color)
    }
    uniforms.poolSky.value.copy(scene.fog?.color ?? uniforms.poolSunColor.value)
  }
}
