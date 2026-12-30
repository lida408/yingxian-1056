import { Quake } from '../web/src/mechanics.js'
import { readFile, writeFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
const file = (rel) => new URL('../' + rel, import.meta.url)
const spec = JSON.parse(await readFile(file('reference_pack/yingxian_measurements.json')))
const results = []
for (const updatesPerSecond of [7, 24, 60]) {
  const q = new Quake(spec.stories, spec.monument.estimated_mass_tons, spec.cai_fen_module_mm)
  let prior = 0,
    maxDifferential = 0
  for (let i = 0; i < 13 * updatesPerSecond; i++) {
    q.step((i + 1) / updatesPerSecond)
    assert(q.energy >= prior - 1e-7)
    prior = q.energy
    maxDifferential = Math.max(maxDifferential, Math.abs(q.axes[0].x[17] - q.axes[0].x[8]))
  }
  assert(q.max > 0.001 && q.max < 1 && q.drift < q.max / 5)
  assert(q.energy > 0 && maxDifferential > 0.00005)
  results.push({
    updatesPerSecond,
    peak_mm: q.max * 1000,
    friction_kJ: q.energy / 1000,
    residual_mm: q.drift * 1000,
    maxDifferential,
  })
}
for (const row of results) {
  assert(Math.abs(row.peak_mm - results[0].peak_mm) < 1e-6)
  assert(Math.abs(row.friction_kJ - results[0].friction_kJ) < 1e-6)
}
const report = {
  status: 'PASS',
  scope: 'Numerical consistency of illustrative mechanics, synthetic input only.',
  results,
}
await writeFile(file('docs/motion_checks.json'), JSON.stringify(report, null, 2) + '\n')
console.log(report)
