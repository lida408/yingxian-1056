// The listener follows the camera. Bells are deliberately aperiodic and
// inharmonic. No playback until a visitor activates the sound control.
export class SoundField {
  constructor(world) {
    this.world = world
    this.on = false
    this.timer = 0
  }
  async toggle() {
    if (!this.ctx) {
      const a = (this.ctx = new AudioContext())
      this.main = a.createGain()
      this.main.gain.value = 0
      this.main.connect(a.destination)
      const r = await fetch('./assets/wind.mp3')
      if (!r.ok) throw Error('Missing wind stem')
      const sample = await a.decodeAudioData(await r.arrayBuffer())
      this.wind = a.createBufferSource()
      this.wind.buffer = sample
      this.wind.loop = true
      this.filter = a.createBiquadFilter()
      this.filter.type = 'lowpass'
      this.wind.connect(this.filter).connect(this.main)
      this.wind.start()
    }
    const a = this.ctx
    await a.resume()
    this.on = !this.on
    this.main.gain.setTargetAtTime(this.on ? 0.49 : 0, a.currentTime, 0.16)
    clearTimeout(this.timer)
    if (this.on) this.chime()
    return this.on
  }
  chime() {
    if (!this.on) return
    const a = this.ctx,
      t = a.currentTime
    const pan = a.createPanner()
    pan.panningModel = 'HRTF'
    pan.refDistance = 8
    pan.rolloffFactor = 0.55
    const c = this.world.camera.position
    const alpha =
      (Math.round(((Math.atan2(c.x, -c.y) - Math.PI / 8) * 4) / Math.PI) * Math.PI) / 4 + Math.PI / 8
    const e = this.world.graph.eaves.reduce((p, q) => (Math.abs(p.z - c.z) < Math.abs(q.z - c.z) ? p : q))
    const x = e.outer * Math.sin(alpha),
      y = -e.outer * Math.cos(alpha)
    pan.positionX.value = x
    pan.positionY.value = y
    pan.positionZ.value = e.z - 0.8
    pan.connect(this.main)
    const f = 473 + 17 * Math.random()
    for (const [m, g, d] of [
      [1, 0.125, 1.1],
      [2.64, 0.068, 0.81],
      [4.39, 0.052, 0.52],
      [6.82, 0.023, 0.27],
      [9.63, 0.012, 0.12],
    ]) {
      const o = a.createOscillator(),
        gain = a.createGain()
      o.frequency.value = f * m
      gain.gain.setValueAtTime(0, t)
      gain.gain.linearRampToValueAtTime(g, t + 0.004)
      gain.gain.exponentialRampToValueAtTime(0.00001, t + d * 3.1)
      o.connect(gain).connect(pan)
      o.start(t)
      o.stop(t + d * 3.15)
    }
    this.timer = setTimeout(() => this.chime(), 3700 + Math.random() * 9000)
  }
  update() {
    if (!this.on) return
    const a = this.ctx,
      l = a.listener,
      c = this.world.camera,
      p = c.position
    const v = c.getWorldDirection(c.position.clone())
    const up = c.up.clone().set(0, 1, 0).applyQuaternion(c.quaternion)
    for (const [prefix, vec] of [
      ['position', p],
      ['forward', v],
      ['up', up],
    ]) {
      for (const ax of ['x', 'y', 'z'])
        l[prefix + ax.toUpperCase()]?.setTargetAtTime(vec[ax], a.currentTime, 0.031)
    }
    this.filter.frequency.setTargetAtTime(Math.hypot(p.x, p.y) < 11 ? 650 : 9100, a.currentTime, 0.34)
  }
}
