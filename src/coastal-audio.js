import * as THREE from 'three'
import { coast } from './terrain.js'

const waveURL = `${import.meta.env.BASE_URL}audio/sea-waves.mp3`
const gullURL = `${import.meta.env.BASE_URL}audio/herring-gull.mp3`

export function createCoastalAudio(button, birdPositions, coastAt = coast) {
  const label = document.querySelector('#sound-label')
  const status = document.querySelector('#sound-status')
  let context, master, surfGain, filter, gullSound
  let enabled = false
  let pending = false
  let nextGull = Infinity
  let lastUpdate = -1
  const forward = new THREE.Vector3()
  const listenerUp = new THREE.Vector3()

  async function decode(url) {
    const response = await fetch(url)
    if (!response.ok) throw new Error(`Unable to read sound file (${response.status})`)
    return context.decodeAudioData(await response.arrayBuffer())
  }

  async function start() {
    const Audio = window.AudioContext || window.webkitAudioContext
    if (!Audio) throw new Error('Web Audio is unavailable')
    context = new Audio()
    await context.resume()
    const [wave, gull] = await Promise.all([decode(waveURL), decode(gullURL)])
    gullSound = gull
    master = context.createGain()
    master.gain.value = 0
    master.connect(context.destination)
    surfGain = context.createGain()
    surfGain.gain.value = 0
    filter = context.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = 1200
    filter.Q.value = 0.16
    const source = context.createBufferSource()
    source.buffer = wave
    source.loop = true
    source.connect(filter).connect(surfGain).connect(master)
    source.start()
  }

  function announce(message) {
    status.textContent = message
    status.hidden = !message
  }

  button.addEventListener('click', async () => {
    if (pending) return
    pending = true
    button.setAttribute('aria-busy', 'true')
    announce('')
    try {
      if (!master) await start()
      if (!enabled && context.state !== 'running') await context.resume()
      enabled = !enabled
      master.gain.setTargetAtTime(enabled ? 0.78 : 0, context.currentTime, 0.09)
      nextGull = enabled ? context.currentTime + 2.7 : Infinity
      button.setAttribute('aria-pressed', String(enabled))
      label.textContent = enabled ? '声音开' : '声音关'
    } catch (error) {
      console.warn(error)
      if (!master && context && context.state !== 'closed') await context.close().catch(() => {})
      announce('环境声音暂时无法播放。')
    } finally {
      pending = false
      button.removeAttribute('aria-busy')
    }
  })

  function singAt(position) {
    const voice = context.createBufferSource()
    const place = context.createPanner()
    const gain = context.createGain()
    gain.gain.value = 0.80 + Math.random() * 0.14
    voice.buffer = gullSound
    voice.playbackRate.value = 0.91 + Math.random() * 0.17
    place.panningModel = 'HRTF'
    place.distanceModel = 'inverse'
    place.refDistance = 18
    place.maxDistance = 220
    place.rolloffFactor = 0.83
    if (place.positionX) {
      place.positionX.value = position.x
      place.positionY.value = position.y
      place.positionZ.value = position.z
    } else {
      place.setPosition(position.x, position.y, position.z)
    }
    voice.connect(gain).connect(place).connect(master)
    voice.onended = () => {
      voice.disconnect()
      gain.disconnect()
      place.disconnect()
    }
    voice.start()
  }

  return (camera) => {
    if (!enabled || context.state !== 'running') return
    const now = context.currentTime
    if (now - lastUpdate < 0.085) return
    lastUpdate = now
    const eye = camera.position
    const inland = Math.max(0, coastAt(eye.x, eye.z))
    const proximity = Math.exp(-inland / 20) * Math.exp(-Math.max(0, eye.y - 3) / 56)
    surfGain.gain.setTargetAtTime(0.105 + proximity * 0.62, now, 0.32)
    filter.frequency.setTargetAtTime(790 + 5400 * proximity, now, 0.35)
    const listener = context.listener
    camera.getWorldDirection(forward)
    listenerUp.set(0, 1, 0).applyQuaternion(camera.quaternion)
    if (listener.positionX) {
      listener.positionX.value = eye.x
      listener.positionY.value = eye.y
      listener.positionZ.value = eye.z
      listener.forwardX.value = forward.x
      listener.forwardY.value = forward.y
      listener.forwardZ.value = forward.z
      listener.upX.value = listenerUp.x
      listener.upY.value = listenerUp.y
      listener.upZ.value = listenerUp.z
    } else {
      listener.setPosition(eye.x, eye.y, eye.z)
      listener.setOrientation(forward.x, forward.y, forward.z, listenerUp.x, listenerUp.y, listenerUp.z)
    }
    if (now >= nextGull && birdPositions.length) {
      const spot = birdPositions.reduce((nearest, point) => (
        nearest.distanceToSquared(eye) < point.distanceToSquared(eye) ? nearest : point
      ))
      singAt(spot)
      nextGull = now + 15 + Math.random() * 21
    }
  }
}
