import * as THREE from 'three'

export const OCEAN_PERIOD = 20

export const shoreMotion = /* glsl */ `
uniform float time;
float swashClock(vec2 p) {
  return mod(time,20.)*1.256637061+.021*p.x+.024*p.y+sin(p.x*.072+p.y*.028)*.38;
}
float swashReach(float phase) {
  return -1.30+2.95*pow(.5+.5*sin(phase),1.7);
}
float runupLevel(vec2 p) {
  return swashReach(swashClock(p));
}
float runupPhase(vec2 p,float edge) {
  return edge*1.18-swashClock(p)+3.141592654+sin(p.x*.18+p.y*.22)*.34;
}
float nearBreaker(float edge) {return smoothstep(-14.,-4.7,edge)*(1.-smoothstep(-.1,1.35,edge));}
`

function texture(size, float) {
  const data = float ? new Uint16Array(size * size * 4) : new Uint8Array(size * size * 4)
  if (!float) {
    for (let i = 0; i < data.length; i += 4) data[i] = data[i + 1] = 128
  }
  const map = new THREE.DataTexture(data, size, size, THREE.RGBAFormat, float ? THREE.HalfFloatType : THREE.UnsignedByteType)
  map.wrapS = map.wrapT = THREE.RepeatWrapping
  map.minFilter = map.magFilter = THREE.LinearFilter
  map.needsUpdate = true
  return map
}

export const spectralUniforms = /* glsl */ `
uniform sampler2D waveA[3], waveB[3], slopeA[3], slopeB[3];
uniform float spectrumWeight, spectrumFade;
vec4 spectralSample(sampler2D source,sampler2D nextFrame,vec2 uv) {
  return mix(texture2D(source,uv),texture2D(nextFrame,uv),spectrumWeight);
}
vec3 spectralDisplacement(vec2 p) {
  vec3 longWave=spectralSample(waveA[0],waveB[0],p/185.).rgb;
  vec3 shortWave=spectralSample(waveA[1],waveB[1],p/45.).rgb;
  vec3 smallWave=spectralSample(waveA[2],waveB[2],p/9.).rgb;
  return (longWave+shortWave*.85+smallWave*.15)*spectrumFade;
}
vec3 spectralNormalFoam(vec2 p,float footprint) {
  vec3 large=spectralSample(slopeA[0],slopeB[0],p/185.).rgb;
  vec3 mid=spectralSample(slopeA[1],slopeB[1],p/45.).rgb;
  vec3 small=spectralSample(slopeA[2],slopeB[2],p/9.).rgb;
  float screenMid=1.-smoothstep(.38,2.05,footprint);
  float screenSmall=1.-smoothstep(.14,.69,footprint);
  float screenLong=1.-smoothstep(1.25,6.4,footprint);
  vec2 tilt=((large.rg-.5)*screenLong+(mid.rg-.5)*screenMid*.94+(small.rg-.5)*screenSmall*.90)/.64;
  float foam=max(max(large.b,mid.b*screenMid),small.b*screenSmall*.78);
  return vec3(tilt,foam)*spectrumFade;
}
`

export function createOceanSpectrum(compact, onReady) {
  const maps = []
  const waveA = { value: [texture(1, true), texture(1, true), texture(1, true)] }
  const waveB = { value: [texture(1, true), texture(1, true), texture(1, true)] }
  const slopeA = { value: [texture(1, false), texture(1, false), texture(1, false)] }
  const slopeB = { value: [texture(1, false), texture(1, false), texture(1, false)] }
  const spectrumWeight = { value: 0 }
  const spectrumFade = { value: 0 }
  const startTime = { value: null }
  let loaded = 0
  let current = 0
  let next = 1

  const worker = new Worker(new URL('./ocean-spectrum.worker.js', import.meta.url), { type: 'module' })
  worker.onmessage = ({ data }) => {
    const { index, size } = data
    for (const [group, type] of [[waveA, true], [waveB, true], [slopeA, false], [slopeB, false]]) {
      group.value[index].dispose()
      group.value[index] = texture(size, type)
    }
    maps[index] = { ...data, active: -1 }
    loaded++
    if (loaded === 3) {
      startTime.value = performance.now()
      onReady?.()
      worker.terminate()
    }
  }
  worker.onerror = (event) => {
    console.warn('Ocean spectrum is unavailable.', event.message)
    worker.terminate()
  }
  worker.postMessage({ compact })

  function selectFrames(elapsed) {
    if (loaded !== 3) return
    const frames = maps[0].frameCount
    const time = ((elapsed % OCEAN_PERIOD) + OCEAN_PERIOD) % OCEAN_PERIOD
    const frame = time / OCEAN_PERIOD * frames
    current = Math.floor(frame)
    next = (current + 1) % frames
    spectrumWeight.value = frame - current
    spectrumFade.value = Math.min(1, (performance.now() - startTime.value) / 620)
    maps.forEach((map, index) => {
      if (map.active === current) return
      map.active = current
      const length = map.size * map.size * 4
      for (const [store, from, to] of [[map.displacement, waveA, waveB], [map.normal, slopeA, slopeB]]) {
        const a = from.value[index]
        const b = to.value[index]
        a.image.data = store.subarray(current * length, (current + 1) * length)
        b.image.data = store.subarray(next * length, (next + 1) * length)
        a.needsUpdate = true
        b.needsUpdate = true
      }
    })
  }

  function heightAt(x, z) {
    if (loaded !== 3) return 0
    let height = 0
    for (let index = 0; index < maps.length; index++) {
      const { displacement, size, extent } = maps[index]
      const gx = x / extent * size - 0.5
      const gz = z / extent * size - 0.5
      const ix = Math.floor(gx)
      const iz = Math.floor(gz)
      const border = size - 1
      const tx = gx - ix
      const tz = gz - iz
      const pixels = size * size
      const read = (frame, dx, dz) => THREE.DataUtils.fromHalfFloat(
        displacement[(frame * pixels + ((iz + dz) & border) * size + ((ix + dx) & border)) * 4],
      )
      const readFrame = (frame) => THREE.MathUtils.lerp(
        THREE.MathUtils.lerp(read(frame, 0, 0), read(frame, 1, 0), tx),
        THREE.MathUtils.lerp(read(frame, 0, 1), read(frame, 1, 1), tx),
        tz,
      )
      const weight = index === 0 ? 1 : index === 1 ? .85 : .15
      height += THREE.MathUtils.lerp(readFrame(current), readFrame(next), spectrumWeight.value) * weight
    }
    return height * spectrumFade.value
  }

  return { uniforms: { waveA, waveB, slopeA, slopeB, spectrumWeight, spectrumFade }, selectFrames, heightAt }
}
