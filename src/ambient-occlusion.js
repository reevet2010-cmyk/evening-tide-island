import * as THREE from 'three'

const screenVertex = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv=uv;
  gl_Position=vec4(position.xy,0.,1.);
}
`

const viewDepth = /* glsl */ `
uniform sampler2D depthTex;
uniform mat4 inverseProjection;
vec3 viewPosition(vec2 uv,float z) {
  vec4 point=inverseProjection*vec4(uv*2.-1.,z*2.-1.,1.);
  return point.xyz/point.w;
}
vec3 readPosition(vec2 uv) {return viewPosition(uv,texture2D(depthTex,uv).r);}
`

export function createAmbientOcclusion(renderer, compact) {
  const depth = new THREE.DepthTexture(1, 1, THREE.UnsignedIntType)
  const color = new THREE.WebGLRenderTarget(1, 1, {
    type: THREE.HalfFloatType,
    depthTexture: depth,
    samples: compact ? 0 : Math.min(4, renderer.capabilities.maxSamples),
  })
  const mask = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false })
  const depthTex = { value: depth }
  const inverseProjection = { value: new THREE.Matrix4() }
  const sourcePixel = { value: new THREE.Vector2() }
  const maskPixel = { value: new THREE.Vector2() }
  const viewScale = { value: 1 }
  const size = new THREE.Vector2()
  const occlude = new THREE.ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
    uniforms: { depthTex, inverseProjection, sourcePixel, maskPixel, viewScale },
    vertexShader: screenVertex,
    fragmentShader: /* glsl */ `
      varying vec2 vUv;
      uniform vec2 sourcePixel, maskPixel;
      uniform float viewScale;
      ${viewDepth}
      void main() {
        float z=texture2D(depthTex,vUv).r;
        if(z>=.99995) {gl_FragColor=vec4(1.);return;}
        vec3 center=viewPosition(vUv,z);
        vec3 right=readPosition(vUv+vec2(sourcePixel.x,0.))-center;
        vec3 left=center-readPosition(vUv-vec2(sourcePixel.x,0.));
        vec3 up=readPosition(vUv+vec2(0.,sourcePixel.y))-center;
        vec3 down=center-readPosition(vUv-vec2(0.,sourcePixel.y));
        vec3 dx=abs(right.z)<abs(left.z) ? right : left;
        vec3 dy=abs(up.z)<abs(down.z) ? up : down;
        vec3 normal=normalize(cross(dx,dy));
        normal*=normal.z>=0. ? 1. : -1.;
        float meters=clamp(-center.z*.022, .78, 2.65);
        float radius=clamp(meters*viewScale/max(1.,-center.z),2.,19.);
        float rotation=fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))*15.47)*1.5707963;
        float shadow=0.;
        for(int i=0;i<10;i++) {
          float a=float(i)*2.399963+rotation;
          vec2 direction=vec2(cos(a),sin(a));
          float sampleRadius=radius*sqrt((float(i)+.6)/10.);
          vec2 uv=vUv+direction*sampleRadius*maskPixel;
          float sampleZ=texture2D(depthTex,uv).r;
          vec3 separation=viewPosition(uv,sampleZ)-center;
          float dist=length(separation);
          float horizon=max(dot(separation,normal)/max(.0001,dist)-.095,0.);
          float range=1.-smoothstep(meters*.12,meters*1.45,dist);
          shadow+=horizon*range*step(sampleZ,.99995);
        }
        float result=1.-min(shadow*.16,.59);
        gl_FragColor=vec4(vec3(result),1.);
      }
    `,
  })
  const composite = new THREE.ShaderMaterial({
    depthTest: false,
    depthWrite: false,
    uniforms: { depthTex, inverseProjection, maskPixel, source: { value: color.texture }, shade: { value: mask.texture } },
    vertexShader: screenVertex,
    fragmentShader: /* glsl */ `
      varying vec2 vUv;
      uniform sampler2D source, shade;
      uniform vec2 maskPixel;
      ${viewDepth}
      void main() {
        float z=texture2D(depthTex,vUv).r;
        vec3 rgb=texture2D(source,vUv).rgb;
        float ao=1.;
        if(z<.99995) {
          float distance=-viewPosition(vUv,z).z;
          float depthRange=.12+distance*.009;
          float occlusion=texture2D(shade,vUv).r*2.;
          float total=2.;
          for (int i=0;i<4;i++) {
            float a=float(i)*1.5707963;
            vec2 uv=vUv+vec2(cos(a),sin(a))*maskPixel*1.46;
            float neighbor=-readPosition(uv).z;
            float weight=1.-smoothstep(depthRange*.25,depthRange,abs(distance-neighbor));
            occlusion+=texture2D(shade,uv).r*weight;
            total+=weight;
          }
          ao=max(.66,occlusion/total);
        }
        gl_FragColor=vec4(rgb*ao,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  })
  const screen = new THREE.Scene()
  const camera2D = new THREE.Camera()
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), composite)
  quad.frustumCulled = false
  screen.add(quad)

  function resize() {
    renderer.getDrawingBufferSize(size)
    color.setSize(size.x, size.y)
    const scale = compact ? 0.38 : 0.47
    mask.setSize(Math.max(1, Math.round(size.x * scale)), Math.max(1, Math.round(size.y * scale)))
    sourcePixel.value.set(1 / size.x, 1 / size.y)
    maskPixel.value.set(1 / mask.width, 1 / mask.height)
  }

  function draw(scene, camera) {
    inverseProjection.value.copy(camera.projectionMatrixInverse)
    viewScale.value = camera.projectionMatrix.elements[5] * mask.height * 0.5
    renderer.setRenderTarget(color)
    renderer.render(scene, camera)
    quad.material = occlude
    renderer.setRenderTarget(mask)
    renderer.render(screen, camera2D)
    quad.material = composite
    renderer.setRenderTarget(null)
    renderer.render(screen, camera2D)
  }

  return { resize, draw }
}
