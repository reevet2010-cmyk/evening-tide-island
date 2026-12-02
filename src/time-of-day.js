import * as THREE from 'three'

const periods = [
  {
    id: 'dawn', time: '06:20', sun: [102, 6], zenith: '#498cce',
    horizon: '#9ecbe8', glow: '#ffbe84', cloud: '#ffe0c6', cloudShadow: '#8597c1',
    sunColor: '#ffcc9b', skyLight: '#e2e9ff', groundLight: '#8e785f',
    sunlight: 1.78, ambient: 1.68, warm: 0.82, lamps: 0.36,
    water: '#183f61', shallows: '#39a89b', fog: '#b6a8bc', exposure: 1.11,
  },
  {
    id: 'morning', time: '10:00', sun: [76, 48], zenith: '#116dc5',
    horizon: '#79c7f1', glow: '#fff4d7', cloud: '#fffdf4', cloudShadow: '#91badb',
    sunColor: '#fff6dd', skyLight: '#e5f4ff', groundLight: '#a2a37b',
    sunlight: 3.18, ambient: 1.53, warm: 0.045, lamps: 0,
    water: '#145786', shallows: '#3fb9a8', fog: '#96c9e4', exposure: 1.11,
  },
  {
    id: 'afternoon', time: '15:30', sun: [-46, 36], zenith: '#166cc1',
    horizon: '#85c2e7', glow: '#ffe4ad', cloud: '#fff6dd', cloudShadow: '#8aaed5',
    sunColor: '#ffe4ba', skyLight: '#e4f1ff', groundLight: '#a29873',
    sunlight: 3.05, ambient: 1.52, warm: 0.22, lamps: 0,
    water: '#12527a', shallows: '#37ad9c', fog: '#a7c8dc', exposure: 1.13,
  },
  {
    id: 'dusk', time: '18:40', sun: [-20.6, 2.45], zenith: '#6065ac',
    horizon: '#a89fc6', glow: '#ffab68', cloud: '#ffb89d', cloudShadow: '#916f9b',
    sunColor: '#ffbe86', skyLight: '#ffe8e6', groundLight: '#8a7358',
    sunlight: 2.38, ambient: 1.56, warm: 1, lamps: 1,
    water: '#173c5d', shallows: '#389a8d', fog: '#ad8798', exposure: 1.14,
  },
]

const colorKeys = ['zenith', 'horizon', 'glow', 'cloud', 'cloudShadow', 'sunColor', 'skyLight',
  'groundLight', 'water', 'shallows', 'fog']
const scalarKeys = ['sunlight', 'ambient', 'warm', 'lamps', 'exposure']

function sunVector([azimuth, elevation]) {
  const angle = THREE.MathUtils.degToRad(azimuth)
  const height = THREE.MathUtils.degToRad(elevation)
  return new THREE.Vector3(Math.sin(angle) * Math.cos(height), Math.sin(height), -Math.cos(angle) * Math.cos(height))
}

function buildState(period) {
  const state = { sun: sunVector(period.sun) }
  for (const key of colorKeys) state[key] = new THREE.Color(period[key])
  for (const key of scalarKeys) state[key] = period[key]
  return state
}

export const timeLabels = Object.fromEntries(periods.map(period => [period.id, period.time]))
export const initialPeriod = 'morning'

export function createDaylight() {
  const options = Object.fromEntries(periods.map(period => [period.id, buildState(period)]))
  const initial = periods.find(period => period.id === initialPeriod)
  const state = buildState(initial)
  const origin = buildState(initial)
  let target = options[initialPeriod]
  let progress = 1

  function select(id, immediate = false) {
    const next = options[id]
    if (!next || target === next) return false
    origin.sun.copy(state.sun)
    for (const key of colorKeys) origin[key].copy(state[key])
    for (const key of scalarKeys) origin[key] = state[key]
    target = next
    progress = 0
    if (immediate) update(2)
    return true
  }

  function update(seconds) {
    if (progress >= 1) return false
    progress = Math.min(1, progress + seconds / 1.22)
    const amount = progress * progress * (3 - 2 * progress)
    state.sun.copy(origin.sun).lerp(target.sun, amount).normalize()
    for (const key of colorKeys) state[key].copy(origin[key]).lerp(target[key], amount)
    for (const key of scalarKeys) state[key] = THREE.MathUtils.lerp(origin[key], target[key], amount)
    return true
  }

  return { state, select, update }
}
