import { fileURLToPath, pathToFileURL } from 'node:url'
import { createRequire } from 'node:module'
import assert from 'node:assert/strict'
import path from 'node:path'
const root = fileURLToPath(new URL('../', import.meta.url))
const { chromium } = createRequire(path.join(root, 'web/package.json'))('playwright-core')
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
})
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  await page.goto(pathToFileURL(path.join(root, 'renders_local_check/index.html')).href)
  const n = await page.locator('nav button').count()
  assert(n >= 12)
  for (const v of ['photo', 'round1', 'round2', 'round3', 'round4', 'round5']) {
    await page.selectOption('select', v)
    for (let i = 0; i < n; i++) {
      await page.locator('nav button').nth(i).click()
      const sizes = await page.locator('figure img').evaluateAll(async (imgs) =>
        Promise.all(
          imgs.map(async (im) => {
            await im.decode()
            return im.naturalWidth
          }),
        ),
      )
      assert(sizes.every((w) => w > 900))
      if (v === 'photo' && i === 2)
        await page.screenshot({ path: path.join(root, 'renders_local_check/compare.png') })
    }
  }
  console.log('Verified', n * 6, 'pairs of images')
} finally {
  await browser.close()
}
