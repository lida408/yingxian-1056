// Two shear chains, joined by radial diaphragms. Positions are relative to the
// stone base. Each storey has a parallel elastic and frictional slider branch.
// This educational excitation specifies acceleration independently of magnitude.
export class Quake {
  constructor(
    levels,
    massTons = 7400,
    module = { column_dia_1f_outer: 580, column_dia_5f_outer: 460, column_dia_1f_inner: 620 },
  ) {
    this.h = levels.map((l) => l.height_m)
    // Relative lateral stiffness for equal lengths is proportional to the
    // number of posts times diameter to the fourth power. Divide by the
    // ring mass ratio because k below is first expressed per unit mass.
    this.coreRatio = levels.map((l, i) => {
      const d =
        module.column_dia_1f_outer + ((module.column_dia_5f_outer - module.column_dia_1f_outer) * i) / 8
      const inner = d + module.column_dia_1f_inner - module.column_dia_1f_outer
      return (8 / 24) * (0.66 / 0.34) * (inner / d) ** 4
    })
    const areas = levels.map((l) => l.outer_diameter_m ** 2 * (l.kind === 'hidden_pingzuo' ? 0.64 : 1))
    const sum = areas.reduce((a, b) => a + b)
    this.masses = [0.66, 0.34].flatMap((f) => areas.map((a) => (massTons * 1000 * f * a) / sum))
    this.axes = [0, 1].map(() => ({
      x: new Float64Array(18),
      v: new Float64Array(18),
      slip: new Float64Array(18),
      force: new Float64Array(18),
    }))
    this.time = 0
    this.energy = 0
    this.peaks = []
    this.max = 0
  }
  input(t, axis) {
    const pulse = (f, p) => Math.sin(2 * Math.PI * t * f + p + axis * 1.25)
    const env = Math.min(1, t * 0.85) * Math.exp(-Math.max(t - 4.6, 0) * 0.95)
    return (
      (axis ? 0.69 : 1) *
      2.8 *
      env *
      (0.53 * pulse(0.72, 0.31) + 0.31 * pulse(2.74, 1.3) + 0.24 * pulse(4.77, 0))
    )
  }
  tick(dt) {
    for (const [axis, { x, v, slip, force }] of this.axes.entries()) {
      const input = this.input(this.time, axis)
      for (let i = 0; i < 18; i++) force[i] = -this.masses[i] * input
      for (let i = 0; i < 18; i++) {
        const level = i % 9,
          bottom = level === 0
        const dx = x[i] - (bottom ? 0 : x[i - 1])
        const dv = v[i] - (bottom ? 0 : v[i - 1])
        const mass = this.masses[i],
          k =
            mass *
            (i >= 9 ? this.coreRatio[level] : 1) *
            (level % 2 ? 3200 : 1520) *
            Math.sqrt(5 / this.h[level])
        const slider = 0.28 * k,
          limit = 0.021 * mass * 9.81
        const forceTrial = slider * (dx - slip[i])
        const f = Math.max(-limit, Math.min(limit, forceTrial))
        const plastic = dx - f / slider
        this.energy += Math.abs(f * (plastic - slip[i]))
        slip[i] = plastic
        const shear = k * dx + 0.145 * Math.sqrt(k * mass) * dv + f
        force[i] -= shear
        if (!bottom) force[i - 1] += shear
        if (i < 9) {
          const tie = mass * ((level % 2 ? 1060 : 194) * (x[i] - x[i + 9]) + 3.6 * (v[i] - v[i + 9]))
          force[i] -= tie
          force[i + 9] += tie
        }
      }
      for (let i = 0; i < 18; i++) {
        v[i] += (dt * force[i]) / this.masses[i]
        x[i] += dt * v[i]
      }
    }
    this.time += dt
    this.max = Math.max(this.max, this.drift)
  }
  step(target) {
    const dt = 1 / 240
    while (this.time + dt <= target + 1e-8) this.tick(dt)
    this.peaks.push(this.axes[0].x[8])
    if (this.peaks.length > 220) this.peaks.shift()
  }
  get drift() {
    return Math.hypot(this.axes[0].x[8], this.axes[1].x[8])
  }
  apply(world, scale = 6) {
    for (let i = 0; i < 9; i++) {
      for (const [k, buf] of [world.motion, world.coreMotion].entries()) {
        buf.value[i + 1].set(this.axes[0].x[i + 9 * k] * scale, this.axes[1].x[i + 9 * k] * scale)
      }
    }
    for (const buf of [world.motion, world.coreMotion]) buf.value[10].copy(buf.value[9]).multiplyScalar(1.06)
  }
  plot(canvas) {
    const ctx = canvas.getContext('2d')
    const { width: w, height: h } = canvas
    ctx.clearRect(0, 0, w, h)
    ctx.strokeStyle = '#997a4c40'
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(0, h / 2)
    ctx.lineTo(w, h / 2)
    ctx.stroke()
    ctx.strokeStyle = '#9b3d28'
    ctx.lineWidth = 3
    ctx.beginPath()
    const scale = (h * 0.44) / Math.max(this.max, 0.025)
    this.peaks.forEach((v, k) => ctx.lineTo(w * (k / 220), h / 2 - scale * v))
    ctx.stroke()
  }
}
