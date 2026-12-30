import { World } from './world.js'
const debug = new URLSearchParams(location.search).has('diagnostic')
const launch = async () => {
  if (debug) document.body.classList.add('diagnostic')
  const world = await new World(document.querySelector('#space'), debug).init()
  if (debug) {
    const { diagnostics } = await import('./views.js')
    diagnostics(world)
  } else {
    const { exhibit } = await import('./exhibit.js')
    await exhibit(world)
  }
  world.draw()
}
launch().catch((e) => {
  console.error(e)
  document.querySelector('#load').textContent = 'The model could not open. Please enable WebGL 2 and reload.'
})
