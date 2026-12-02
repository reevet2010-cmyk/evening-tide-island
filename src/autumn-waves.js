import * as THREE from 'three'
import { shoreDistance } from './autumn-layout.js'
import { autumnSwash } from './autumn-surf.js'

// Mesh spacing is measured in metres. The two denser strips cross at the timber harbour.
// Keep shared vertices as the rows stretch offshore so there are no LOD cracks in the surf.
function oceanAxis(min, max, finerMin, finerMax, compact) {
  const points = [min]
  const inner = compact ? 1.1 : .66
  const outer = compact ? 1.95 : 1.38
  for (let x = min; x < max;) {
    const distance = Math.max(finerMin - x, x - finerMax, 0)
    x = Math.min(max, x + THREE.MathUtils.lerp(inner, outer, THREE.MathUtils.smoothstep(distance, 0, 16)))
    points.push(x)
  }
  function offshore(start, sign) {
    let x = start, step = outer
    const extension = []
    while (Math.abs(x) < 2400) {
      x += sign * step
      extension.push(x)
      step *= 1.20
    }
    return extension
  }
  return offshore(min,-1).reverse().concat(points,offshore(max,1))
}

export function createAutumnSeaGeometry(compact = false) {
  const xs = oceanAxis(-97,76,25,43,compact)
  const zs = oceanAxis(-146,72,34,59,compact)
  const nx = xs.length, nz = zs.length, count = nx*nz
  const position = new Float32Array(count*3)
  const submerged = new Uint8Array(count)
  const indices = []
  for (let j=0;j<nz;j++) for (let i=0;i<nx;i++) {
    const k=j*nx+i, x=xs[i], z=zs[j]
    position[k*3]=x
    position[k*3+2]=z
    submerged[k]=shoreDistance(x,z)<4.8 ? 1 : 0
    if (!i || !j) continue
    const a=k-nx-1, b=k-nx, c=k-1
    if (submerged[a] || submerged[b] || submerged[c] || submerged[k]) {
      indices.push(a,c,b,c,k,b)
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position',new THREE.BufferAttribute(position,3))
  geometry.setIndex(indices)
  geometry.computeBoundingSphere()
  geometry.boundingSphere.radius+=2
  return geometry
}

// direction (angle from onshore -Z), wave number, periods per 20 s, amplitude, phase, group drift.
const swellBands = [
  [ .17, .221, 5, .216, .24, 0],
  [-.32, .306, 6, .109, 2.20, 1.06],
  [ .39, .168, 4, .164, 4.12,-1.18],
].map(([angle,k,cycles,amplitude,offset,drift])=>({
  x:Math.sin(angle), z:-Math.cos(angle), k,cycles,amplitude,offset,drift,
}))

const tau = 2*Math.PI
const swellGain = edge => .11+.89*THREE.MathUtils.smoothstep(-edge,.15,10)
export const autumnSpectrumGain = edge => .14+.77*THREE.MathUtils.smoothstep(-edge,.15,6.8)

// Hull samples use the same parameters as the three directional swells in the channel.
// The FFT contribution is available separately from createOceanSpectrum().heightAt.
export function autumnSwellHeight(x,z,edge,seconds) {
  const t=(seconds%20)*tau/20
  let height=0
  for (const band of swellBands) {
    const {k,cycles,amplitude,offset,drift}=band
    const along=x*band.x+z*band.z, cross=-x*band.z+z*band.x
    const shift=drift*Math.sin(t+offset)
    const packet=.81+.19*Math.cos(along*.061+cross*.027+shift*1.8+offset)
    const s=Math.sin(k*along-cycles*t+offset+shift)
    height+=amplitude*packet*(s+.17*(2*s*s-1))
  }
  return height*swellGain(edge)
}

const glsl = n=>n.toFixed(9)
const components = swellBands.map(b=>
  `  addAutumnSwell(w,p,t,vec2(${glsl(b.x)},${glsl(b.z)}),${glsl(b.k)},${glsl(b.cycles)},${glsl(b.amplitude)},${glsl(b.offset)},${glsl(b.drift)});`
).join('\n')

export const autumnWaveGLSL = /* glsl */ `
${autumnSwash}
struct AutumnSwell { float height; vec2 shift; vec2 slope; };
float autumnSpectrumScale(float edge) { return .14+.77*smoothstep(.15,6.8,-edge); }
float autumnSwellGain(float edge) { return .11+.89*smoothstep(.15,10.,-edge); }
void addAutumnSwell(inout AutumnSwell w,vec2 p,float t,vec2 d,float k,float cycles,float amp,float offset,float drift) {
  vec2 perp=vec2(-d.y,d.x);
  float along=dot(p,d);
  float shift=drift*sin(t+offset);
  float groupAngle=along*.061+dot(p,perp)*.027+shift*1.8+offset;
  float envelope=.81+.19*cos(groupAngle);
  float phase=k*along-cycles*t+offset+shift;
  float s=sin(phase), c=cos(phase);
  // The second harmonic sharpens the crest and extends the flatter trough.
  float profile=s+.17*(2.*s*s-1.);
  w.height+=amp*envelope*profile;
  w.shift+=d*(amp*1.06*envelope*c);
  w.slope+=amp*(envelope*k*c*(1.+.68*s)*d-profile*.19*sin(groupAngle)*(.061*d+.027*perp));
}
AutumnSwell autumnSwell(vec2 p,float seconds) {
  float t=mod(seconds,20.)*.31415926536;
  AutumnSwell w=AutumnSwell(0.,vec2(0.),vec2(0.));
${components}
  return w;
}
float autumnShoreHeight(vec2 p,float edge,float sandy,float sec) {
  float band=breakerZone(edge,sandy);
  float phase=breakerPhase(p,edge,sandy,sec);
  float c=cos(phase);
  float ridge=.19*band*(c+.21*(2.*c*c-1.));
  float sheet=smoothstep(-2.5,-.30,edge);
  // The sand slope in autumn-layout is 0.19 m/m at the beach face.
  float reach=washReach(p,sandy,sec);
  float wash=reach*mix(.46,.26,sandy)-.025;
  return mix(ridge,wash,sheet);
}
vec3 autumnWavePosition(vec2 p,float edge,float seconds,float sandy,vec2 shoreNormal) {
  float sec=mod(seconds,20.);
  AutumnSwell w=autumnSwell(p,sec);
  vec3 spectrum=spectralDisplacement(p)*autumnSpectrumScale(edge);
  float gain=autumnSwellGain(edge);
  vec2 shift=w.shift*gain+spectrum.yz;
  float height=w.height*gain+spectrum.x;
  if(edge>-15.) {
    float phase=breakerPhase(p,edge,sandy,sec);
    shift+=shoreNormal*sin(phase)*.23*breakerZone(edge,sandy);
    height+=autumnShoreHeight(p,edge,sandy,sec);
  }
  return vec3(p.x+shift.x,height,p.y+shift.y);
}
vec2 autumnSwellSlope(vec2 p,float edge,float seconds,float sandy,vec2 shoreNormal) {
  float sec=mod(seconds,20.);
  AutumnSwell w=autumnSwell(p,sec);
  vec2 gradient=w.slope*autumnSwellGain(edge);
  if(edge>-15.) {
    // Both draw stages use the same breaker height; take its normal across the local shore.
    const float stepM=.13;
    float below=autumnShoreHeight(p-stepM*shoreNormal,edge-stepM,sandy,sec);
    float above=autumnShoreHeight(p+stepM*shoreNormal,edge+stepM,sandy,sec);
    gradient+=shoreNormal*((above-below)/(2.*stepM));
  }
  return gradient;
}
`
