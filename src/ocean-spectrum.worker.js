const PERIOD = 20
const FRAMES = 120
const TAU = Math.PI * 2
const G = 9.81

function randomGenerator(initial) {
  let state = initial
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0
    return (state + 0.5) / 4294967296
  }
}

function gaussian(random) {
  const magnitude = Math.sqrt(-2 * Math.log(random()))
  const angle = TAU * random()
  return [magnitude * Math.cos(angle), magnitude * Math.sin(angle)]
}

function smooth(lo, hi, value) {
  const t = Math.min(1, Math.max(0, (value - lo) / (hi - lo)))
  return t * t * (3 - 2 * t)
}

function makeInverseFFT(size) {
  const cos = new Float32Array(size / 2)
  const sin = new Float32Array(size / 2)
  const swap = new Uint16Array(size)
  for (let i = 0; i < cos.length; i++) {
    const angle = TAU * i / size
    cos[i] = Math.cos(angle)
    sin[i] = Math.sin(angle)
  }
  for (let i = 1, bits = 0; i < size; i++) {
    let bit = size >> 1
    for (; bits & bit; bit >>= 1) bits ^= bit
    bits ^= bit
    swap[i] = bits
  }

  return (real, imaginary) => {
    function line(base, stride) {
      for (let i = 1; i < size; i++) {
        if (swap[i] <= i) continue
        const a = base + i * stride
        const b = base + swap[i] * stride
        const r = real[a]
        const y = imaginary[a]
        real[a] = real[b]
        imaginary[a] = imaginary[b]
        real[b] = r
        imaginary[b] = y
      }
      for (let width = 2; width <= size; width <<= 1) {
        const half = width >> 1
        const twiddleStride = size / width
        for (let start = 0; start < size; start += width) {
          for (let i = 0; i < half; i++) {
            const a = base + (start + i) * stride
            const b = a + half * stride
            const c = cos[i * twiddleStride]
            const s = sin[i * twiddleStride]
            const pr = real[b] * c - imaginary[b] * s
            const pi = real[b] * s + imaginary[b] * c
            real[b] = real[a] - pr
            imaginary[b] = imaginary[a] - pi
            real[a] += pr
            imaginary[a] += pi
          }
        }
      }
    }
    for (let row = 0; row < size; row++) line(row * size, 1)
    for (let column = 0; column < size; column++) line(column, size)
  }
}

const conversionFloat = new Float32Array(1)
const conversionBits = new Uint32Array(conversionFloat.buffer)
function half(value) {
  conversionFloat[0] = value
  const raw = conversionBits[0]
  const sign = (raw >>> 16) & 0x8000
  const exponent = ((raw >>> 23) & 255) - 112
  const mantissa = raw & 0x7fffff
  if (exponent <= 0) {
    if (exponent < -10) return sign
    const shift = 14 - exponent
    return sign | (((mantissa | 0x800000) + (1 << (shift - 1))) >>> shift)
  }
  return sign | ((exponent << 10) + ((mantissa + 0x1000) >>> 13))
}

function buildCascade({ size, extent, min, max, height, chop, seed, windX, windZ, foamOnset = .79, denseFoam = .28 }) {
  const count = size * size
  const border = size - 1
  const interval = extent / size
  const densityReal = new Float32Array(count)
  const densityIm = new Float32Array(count)
  const chopX = new Float32Array(count)
  const chopZ = new Float32Array(count)
  const mirror = new Uint32Array(count)
  const cycles = new Uint8Array(count)
  const random = randomGenerator(seed)
  let energy = 0
  let maxCycles = 0
  const cap = Math.min(max, (Math.PI / interval) * 0.88)

  for (let z = 0; z < size; z++) {
    for (let x = 0; x < size; x++) {
      const i = z * size + x
      const fx = TAU * (x <= size / 2 ? x : x - size) / extent
      const fz = TAU * (z <= size / 2 ? z : z - size) / extent
      const k = Math.hypot(fx, fz)
      mirror[i] = ((size - z) & border) * size + ((size - x) & border)
      if (k < 0.0001 || k >= cap) continue
      const dot = (fx * windX + fz * windZ) / k
      const direction = (0.18 + 0.82 * Math.abs(dot) ** 4) * (0.41 + 0.59 * Math.max(dot, 0))
      const band = smooth(min * 0.58, min * 1.08, k) * (1 - smooth(cap * 0.71, cap, k))
      const spectrum = Math.exp(-1 / ((k * (1.65 / min)) ** 2)) * direction * band ** 2 / (k ** 3.9)
      const [gr, gi] = gaussian(random)
      const amplitude = Math.sqrt(spectrum * 0.5)
      densityReal[i] = gr * amplitude
      densityIm[i] = gi * amplitude
      energy += (gr * gr + gi * gi) * amplitude * amplitude
      chopX[i] = fx / k * chop
      chopZ[i] = fz / k * chop
      cycles[i] = Math.max(1, Math.round(Math.sqrt(G * k) * PERIOD / TAU))
      maxCycles = Math.max(maxCycles, cycles[i])
    }
  }
  const scale = count * height / Math.sqrt(energy * 2)
  for (let i = 0; i < count; i++) {
    densityReal[i] *= scale
    densityIm[i] *= scale
  }

  const normal = new Uint8Array(FRAMES * count * 4)
  const displacement = new Uint16Array(FRAMES * count * 4)
  const births = new Uint8Array(FRAMES * count)
  const columnA = new Float32Array(count)
  const columnB = new Float32Array(count)
  const columnC = new Float32Array(count)
  const columnD = new Float32Array(count)
  const inverse = makeInverseFFT(size)
  const sin = new Float32Array(maxCycles + 1)
  const cos = new Float32Array(maxCycles + 1)
  const inverseCount = 1 / count
  const slopeScale = inverseCount / (2 * interval)

  function byte(value) { return Math.min(255, Math.max(0, Math.round(value * 255))) }

  for (let frame = 0; frame < FRAMES; frame++) {
    for (let w = 0; w <= maxCycles; w++) {
      // The inverse FFT uses exp(+ikx), so a wave moving with +k uses -omega*t.
      const angle = -TAU * ((w * frame) % FRAMES) / FRAMES
      cos[w] = Math.cos(angle)
      sin[w] = Math.sin(angle)
    }
    for (let i = 0; i < count; i++) {
      const opposite = mirror[i]
      const c = cos[cycles[i]]
      const s = sin[cycles[i]]
      const hR = (densityReal[i] + densityReal[opposite]) * c - (densityIm[i] + densityIm[opposite]) * s
      const hI = (densityReal[i] - densityReal[opposite]) * s + (densityIm[i] - densityIm[opposite]) * c
      // Two real fields fit in the first complex IFFT: H + i*(i*kx/|k|*chop*H).
      columnA[i] = hR - chopX[i] * hR
      columnB[i] = hI - chopX[i] * hI
      columnC[i] = -chopZ[i] * hI
      columnD[i] = chopZ[i] * hR
    }
    inverse(columnA, columnB)
    inverse(columnC, columnD)
    const rowOffset = frame * count
    for (let z = 0; z < size; z++) {
      const nextZ = ((z + 1) & border) * size
      const prevZ = ((z - 1) & border) * size
      const start = z * size
      for (let x = 0; x < size; x++) {
        const i = start + x
        const nextX = start + ((x + 1) & border)
        const prevX = start + ((x - 1) & border)
        const gx = (columnA[nextX] - columnA[prevX]) * slopeScale
        const gz = (columnA[nextZ + x] - columnA[prevZ + x]) * slopeScale
        const xdx = (columnB[nextX] - columnB[prevX]) * slopeScale
        const xdz = (columnB[nextZ + x] - columnB[prevZ + x]) * slopeScale
        const zdx = (columnC[nextX] - columnC[prevX]) * slopeScale
        const zdz = (columnC[nextZ + x] - columnC[prevZ + x]) * slopeScale
        const jacobian = (1 + xdx) * (1 + zdz) - xdz * zdx
        const slot = (rowOffset + i) * 4
        displacement[slot] = half(columnA[i] * inverseCount)
        displacement[slot + 1] = half(columnB[i] * inverseCount)
        displacement[slot + 2] = half(columnC[i] * inverseCount)
        // Cross the displaced tangents: the original grid gradient misses
        // the steep, compressed face of a crest. Folded tips carry whitewater.
        const upward = Math.max(0.08, jacobian)
        normal[slot] = byte(0.5 + (gx * (1 + zdz) - gz * zdx) / upward * 0.64)
        normal[slot + 1] = byte(0.5 + (gz * (1 + xdx) - gx * xdz) / upward * 0.64)
        births[rowOffset + i] = byte(1 - smooth(denseFoam, foamOnset, jacobian))
      }
    }
  }
  const previous = new Float32Array(count)
  const decay = Math.exp(-(PERIOD / FRAMES) / 0.85)
  // One warm-up lap gives exactly the steady periodic foam state. After
  // four seconds less than one percent of a breaking crest remains.
  for (let step = -FRAMES; step < FRAMES; step++) {
    const index = ((step + FRAMES) % FRAMES) * count
    for (let i = 0; i < count; i++) {
      previous[i] = Math.max(previous[i] * decay, births[index + i] / 255)
      if (step >= 0) normal[(index + i) * 4 + 2] = byte(previous[i])
    }
  }
  return { size, extent, displacement, normal }
}

self.onmessage = ({ data: { compact } }) => {
  const configurations = [
    { size: compact ? 64 : 128, extent: 185, min: 0.175, max: 1.07, height: 0.205, chop: 2.1, seed: 8492, windX: 0.24, windZ: -0.97 },
    { size: 64, extent: 45, min: 0.77, max: 4.1, height: 0.073, chop: 4.25, seed: 842, windX: 0.39, windZ: -0.92,
      foamOnset: .54, denseFoam: .04 },
    { size: 64, extent: 9, min: 3.22, max: 17.4, height: 0.016, chop: 1.61, seed: 17201, windX: 0.64, windZ: -0.77 },
  ]
  for (const [index, configuration] of configurations.entries()) {
    const map = buildCascade(configuration)
    self.postMessage({ index, frameCount: FRAMES, ...map }, [map.displacement.buffer, map.normal.buffer])
  }
}
