// Node 22 only. The HTTP server is loopback-only and closes with Chrome.
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'
import { mkdir, writeFile } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import path from 'node:path'
const base = fileURLToPath(new URL('../', import.meta.url))
const dir = path.join(base, 'web')
const require = createRequire(path.join(dir, 'package.json'))
const { chromium } = require('playwright-core')
const { createServer, preview } = await import(require.resolve('vite'))
if (process.versions.node.split('.')[0] !== '22') throw Error('Use Node 22')
const dest = path.join(base, 'renders_local_check')
const prod = process.argv.includes('--dist')
const views = process.argv.slice(2).filter((k) => !k.startsWith('--'))
const defaults = [
  'south',
  'oblique',
  'corner',
  'macro',
  'truss',
  'sanctum',
  'crown',
  'overhead',
  'statuary',
  'detail',
  'north',
  'study',
  'portal',
  'restored',
  'veranda',
  'beaks',
  'mortise',
  'fourth',
  'angSlot',
  'notch',
  'section',
  'hidden',
  'xray',
  'plaque',
  'drum',
  'lap',
  'fifth',
  'third',
  'approach',
  'saddle',
  'separated',
  'shoulder',
  'cradle',
  'released',
  'location',
  'landing',
  'balcony',
  'diagonal',
  'finial',
  'facade',
  'groundNorth',
  'arch',
  'bellProfile',
  'torso',
  'hand',
  'lever',
  'braceBay',
  'sectionAxial',
  'drone02',
  'drone03',
  'archive07',
  'portrait',
  'blade',
  'lowerFan',
  'wing',
  'crosses',
  'altar',
  'northUpper',
  'entireGate',
  'freshDrone',
  'structure',
  'lowerSet',
  'figure',
  'hipReturn',
  'fullSide',
]
const browserPath =
  process.env.CHROME_PATH ||
  [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
  ].find(existsSync)
const options = { host: '127.0.0.1', port: 0, strictPort: false }
const service = prod
  ? await preview({ root: dir, preview: options })
  : await createServer({
      root: dir,
      server: options,
      optimizeDeps: {
        include: [
          'three',
          'three/addons/loaders/GLTFLoader.js',
          'three/addons/controls/OrbitControls.js',
          'three/addons/postprocessing/EffectComposer.js',
          'three/addons/postprocessing/RenderPass.js',
          'three/addons/postprocessing/OutputPass.js',
          'three/addons/postprocessing/GTAOPass.js',
        ],
      },
    })
let browser
const errors = [],
  metrics = []
try {
  if (!prod) await service.listen()
  const url = 'http://127.0.0.1:' + service.httpServer.address().port + '/'
  await mkdir(dest, { recursive: true })
  browser = await chromium.launch({
    executablePath: browserPath,
    headless: true,
    args: ['--enable-webgl', '--enable-unsafe-swiftshader', '--disable-background-timer-throttling'],
  })
  const page = await browser.newPage({
    viewport: { width: 1440, height: views.some((v) => v.startsWith('F')) ? 810 : 900 },
    deviceScaleFactor: 1,
  })
  page.on('pageerror', (e) => {
    errors.push(e.message)
    console.error(e)
  })
  page.on('console', (m) => {
    if (m.type() === 'error') {
      errors.push(m.text())
      console.error(m.text().slice(0, 2000))
    }
  })
  page.on('response', (r) => {
    if (r.status() >= 400) errors.push(r.url() + ' ' + r.status())
  })
  await page.goto(url + (prod ? '' : '?diagnostic=1'))
  await page.waitForFunction(() => window.ready === true, null, { timeout: 90000 })
  if (prod) {
    const { checkUI } = await import('./check_ui.mjs')
    await checkUI(page, dest, metrics)
  } else
    for (const name of views.length ? views : defaults) {
      const data = await page.evaluate((n) => window.inspectView(n), name)
      await page.screenshot({ path: path.join(dest, name + '.png'), timeout: 60000 })
      metrics.push(data)
      console.log(data)
      if (errors.length) break
    }
  await writeFile(
    path.join(dest, (prod ? 'ux' : views[0]?.startsWith('F') ? 'film-views' : 'views') + '.json'),
    JSON.stringify({ errors, metrics, browser: browser.version() }, null, 2) + '\n',
  )
  if (errors.length) throw Error(errors.join('\n').slice(0, 1800))
} finally {
  if (browser) await browser.close()
  if (prod) await new Promise((resolve) => service.httpServer.close(resolve))
  else await service.close()
}
