import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import assert from 'node:assert/strict'
const root = fileURLToPath(new URL('../', import.meta.url))
const require = createRequire(join(root, 'web/package.json'))
const { validateBytes } = require('gltf-validator')
const out = join(root, 'web/public/assets')
const graph = JSON.parse(await readFile(join(out, 'scene.json')))
const result = {}
for (const name of ['pagoda', 'museum', 'corner']) {
  const bytes = await readFile(join(out, name + '.glb'))
  const glb = JSON.parse(bytes.toString('utf8', 20, 20 + bytes.readUInt32LE(12)))
  const report = await validateBytes(new Uint8Array(bytes), {
    uri: name + '.glb',
    maxIssues: 10000,
    ignoredIssues: ['UNUSED_OBJECT', 'UNSUPPORTED_EXTENSION', 'BUFFER_VIEW_TARGET_MISSING'],
  })
  if (report.issues.numErrors > 0) console.log(report.issues.messages.slice(0, 4))
  const shapes = new Set(),
    pieces = new Map()
  let count = 0,
    triangles = 0
  for (const n of glb.nodes.slice(1)) {
    const attr = n.extensions?.EXT_mesh_gpu_instancing?.attributes
    const copies = attr ? glb.accessors[attr.TRANSLATION].count : 1
    if (attr) {
      for (const index of Object.values(attr)) assert.equal(glb.accessors[index].count, copies)
    }
    for (const prim of glb.meshes[n.mesh].primitives) {
      const num = glb.accessors[prim.indices].count
      assert.equal(num % 3, 0)
      triangles += (copies * num) / 3
      count += copies
    }
    if (n.extras?.type_id) {
      const { type_id, piece } = n.extras
      shapes.add(type_id)
      const key = type_id + '-' + piece
      assert(!pieces.has(key))
      pieces.set(key, n.extras.part)
    }
  }
  if (name === 'pagoda') {
    assert.equal(
      count,
      Object.values(graph.counts).reduce((a, b) => a + b, 0),
    )
    assert.equal(triangles, graph.triangles)
    assert.equal(Object.keys(graph.assemblies).length, 480)
  } else {
    assert.equal(shapes.size, name === 'museum' ? 54 : 1)
    assert.equal(pieces.get('D05-21'), '交互斗')
    assert.equal(pieces.get('D05-22'), '下昂')
    assert.equal(pieces.get('D05-24'), '瓜子拱')
  }
  result[name] = {
    bytes: bytes.length,
    instances: count,
    triangles,
    errors: report.issues.numErrors,
    warnings: report.issues.numWarnings,
  }
  assert.equal(report.issues.numErrors, 0)
}
console.log(result)
await writeFile(join(root, 'docs/glb_checks.json'), JSON.stringify(result, null, 2) + '\n')
