import * as T from 'three'
import { Quake } from './mechanics.js'
import { SoundField } from './hearing.js'
import { views } from './views.js'

const $ = (id) => document.getElementById(id)
const all = (selector) => [...document.querySelectorAll(selector)]
const clamp = T.MathUtils.clamp
const art = {
  section: 'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10M8 20V10l9-5',
  mute: 'M3 9h4l5-4v14l-5-4H3zM16 10l5 5m0-5-5 5',
  sound: 'M3 9h4l5-4v14l-5-4H3zM15 8q4 4 0 8m3-11q7 7 0 14',
  reset: 'M3 4v6h6M4 10a8.5 8.5 0 1 1 2 8',
  arch: 'M4 21V11a8 8 0 0 1 16 0v10M1 21h22M8 21V11a4 4 0 0 1 8 0v10M12 7v14',
  arrow: 'M3 12h17M14 6l6 6-6 6',
  orbit: 'M4 6Q-2 10 12 16T20 6M3 19Q-1 14 12 9T21 14M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  steps:
    'M4 13l-.4-4C2.5 2 8.8 1 9.8 8l.2 4zM4.4 16l5.3-.5c1 5-4.8 5.4-5.3.5M15 14l-.2-4c.2-7 6.4-6 6 .9l-.6 4zM14.7 17.4l5.1.7c-.7 4.6-6.2 4-5.1-.7',
  fly: 'M2 11L22 2l-8 20-3-8-9-3ZM11 14L22 2',
  split: 'M3 7l9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5',
  wave: 'M1 12h4l2-6 4 14 3-17 3 13 2-4h4',
  drag: 'M9 12V5a3 3 0 0 1 6 0v7m-6-1-3-1q-3-1-2 2l4 8q1 2 4 2h4q4 0 4-5v-5l-5-2',
  ground: 'M3 17h18M5 14h14M7 11h10M9 8h6',
}
const icon = (key) => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + art[key] + '"/></svg>'
const stops = [
  [
    'First sanctuary',
    'The seated Sakyamuni and lotus throne rise eleven meters, framed by a second ring of eight columns.',
    'sanctum',
  ],
  ['Behind the balcony', 'The first concealed level ties the two octagons together with crossed braces.'],
  [
    'Painted guardians',
    'The lion and elephant carry the lotus seats of Manjusri and Samantabhadra.',
    'statuary',
  ],
  [
    'Scissor braces',
    'Look along the aisle. Offset pairs of diagonals cross without passing through one another.',
  ],
  [
    'Four directions',
    'Four seated Buddhas face the cardinal points from a shared octagonal platform.',
    'third',
  ],
  ['The third diaphragm', 'Radial ties connect the outer walls to an inner ring of short columns.'],
  [
    'The fourth sanctuary',
    'Two animal mounts, two guides and two attendants flank the central figure.',
    'fourth',
  ],
  [
    'Upper timber ring',
    'Here the floor narrows. Shorter brackets support the last balcony beneath the crown.',
  ],
  [
    'Under the crown',
    'Vairocana sits among eight bodhisattvas beneath the rising octagonal ceiling.',
    'fifth',
  ],
]
const modes = {
  today: [
    '12 DAYS OF ASTRA  /  SHANXI, CHINA',
    'Yingxian',
    'Wooden Pagoda',
    'Five stories rise above the courtyard.<br>Four more lie hidden in the timber frame.',
  ],
  1056: [
    'LIAO DYNASTY  /  1056',
    'Fresh timber',
    '& vermilion',
    'An imagined opening day in mineral color.<br>Later inscriptions remain as landmarks.',
  ],
  cut: [
    'STRUCTURAL SECTION  /  120°',
    'Five stories,',
    'nine levels',
    'The cut reveals four hidden truss floors<br>between two rings of timber columns.',
  ],
}
const directions = {
  KeyW: [0, 1],
  KeyA: [-1, 0],
  KeyS: [0, -1],
  KeyD: [1, 0],
  ArrowUp: [0, 1],
  ArrowDown: [0, -1],
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
}
const levelLabel = (i) => (i % 2 ? 'H' + (i + 1) / 2 : (i + 2) / 2 + 'F')
const select = (selector, attr, value) =>
  all(selector).forEach((b) => b.setAttribute('aria-pressed', String(b.dataset[attr] === value)))

export async function exhibit(world) {
  const { camera, controls, canvas, graph } = world
  const sounds = new SoundField(world)
  const ray = new T.Raycaster()
  const held = new Set()
  const reduced = matchMedia('(prefers-reduced-motion:reduce)').matches
  let mode = 'today',
    view = 'orbit',
    floor = 0,
    fly = false,
    dirty = true,
    drag = null,
    epoch = 0
  let yaw = 0,
    pitch = 0,
    quake = null,
    origin = 0,
    spread = 0,
    target = 0,
    selected = null,
    index = 4
  let busy = false,
    frameId,
    prev = performance.now(),
    airTime = 0,
    airUntil = 0,
    airTimer
  function stir() {
    airUntil = performance.now() + 6500
    changed()
  }
  const isNarrow = () => innerWidth <= 760
  const changed = () => {
    dirty = true
    if (!frameId) frameId = requestAnimationFrame(update)
  }
  const note = (message) => {
    $('status').textContent = message
  }
  all('[data-icon]').forEach((el) => (el.innerHTML = icon(el.dataset.icon)))
  const hideIntro = () => {
    $('intro').hidden = true
    document.body.classList.add('moved')
    if (view === 'orbit') offset()
  }
  const fill = (select, items) =>
    select.replaceChildren(...items.map((label, i) => new Option(label, String(i))))
  const profileLabels = graph.profiles.map((p) => p.id + ' · ' + p.name)
  fill($('profile'), profileLabels)
  stops.forEach(([title], i) => {
    const b = document.createElement('button')
    b.textContent = levelLabel(i)
    b.dataset.floor = i
    b.title = b.textContent + ' · ' + title
    b.setAttribute('aria-label', b.title)
    if (i % 2) b.className = 'concealed'
    b.onclick = () => setView('walk', i)
    $('floors').append(b)
  })

  function offset() {
    const w = canvas.clientWidth,
      h = canvas.clientHeight
    const narrow = isNarrow()
    let sx = 0,
      sy = 0
    if (view === 'joinery') {
      sx = narrow ? 0 : 0.106
      sy = narrow ? -0.116 : 0
    } else if (view === 'quake' || (view === 'orbit' && !$('intro').hidden)) {
      sx = narrow ? -0.032 : 0.096
      sy = narrow ? -0.084 : -0.013
    } else if (view === 'walk' && narrow) sy = -0.078
    camera.clearViewOffset()
    if (sx || sy) camera.setViewOffset(w, h, -sx * w, -sy * h, w, h)
  }
  function outside() {
    const [tag, name, sub, copy] = modes[mode]
    $('kicker').textContent = tag
    $('title').innerHTML = name + '<br><em>' + sub + '</em>'
    $('description').innerHTML = copy
    $('enter').querySelector('span').textContent =
      mode === 'cut' ? 'Visit a hidden floor' : 'Enter the pagoda'
    $('intro').hidden = view !== 'orbit'
    document.body.classList.remove('moved')
    const cut = mode === 'cut'
    const pos = cut ? [20, -99, 32] : [32, -109, 38]
    world.pose(pos, [0, 0, 32.8], isNarrow() ? 61 : cut ? 48 : 44)
    world.shadow([0, 0, 27], 45)
    world.lamp.position.set(-2, -4.9, 11.65)
    world.lamp.intensity = 83
    offset()
  }
  function look() {
    const forward = new T.Vector3(
      Math.sin(yaw) * Math.cos(pitch),
      Math.cos(yaw) * Math.cos(pitch),
      Math.sin(pitch),
    )
    camera.lookAt(camera.position.clone().add(forward))
    controls.target.copy(camera.position).addScaledVector(forward, 3)
    changed()
  }
  function go(i) {
    floor = i
    const d = graph.levels[i],
      z = d.z_base_m
    const [title, story, key] = stops[i]
    const aisle = (d.inner_diameter_m + d.outer_diameter_m) * 0.23
    const [eye, at, fov] = key
      ? views[key]
      : [[-0.53, -aisle, z + 1.43], [0.91, -d.inner_diameter_m * 0.46, z + 1.49], 74]
    camera.position.set(...eye)
    camera.fov = isNarrow() ? Math.max(72, fov) : fov
    yaw = Math.atan2(at[0] - eye[0], at[1] - eye[1])
    pitch = Math.atan2(at[2] - eye[2], Math.hypot(at[0] - eye[0], at[1] - eye[1]))
    world.shadow(at, 12)
    world.sun.shadow.normalBias = 0.008
    world.lamp.position.set(
      i % 2 ? -0.55 : -2,
      i % 2 ? eye[1] + 1.5 : -4.22,
      z + (i === 0 ? 7.25 : i % 2 ? 1.68 : 3.38),
    )
    world.lamp.intensity = i === 0 ? 72 : i % 2 ? 16 : 48
    world.hemi.intensity = i % 2 ? 1.64 : 1.23
    offset()
    look()
    select('[data-floor]', 'floor', String(i))
    $('levelNumber').textContent =
      levelLabel(i) + '  /  ' + (i % 2 ? 'HIDDEN' : 'VISIBLE') + '  ·  ' + z.toFixed(2) + ' M'
    $('levelTitle').textContent = title
    $('levelStory').textContent = story
    note(title)
    setFlight(false, true)
  }
  function setFlight(value, arriving = false) {
    fly = value
    $('free').innerHTML =
      '<i>' + icon(fly ? 'steps' : 'fly') + '</i>' + (fly ? 'Walk this floor' : 'Free flight')
    all('[data-key="KeyQ"],[data-key="KeyE"]').forEach((b) => (b.hidden = !fly))
    $('hint').lastElementChild.textContent = fly
      ? 'W A S D · Q / E for height'
      : 'Drag to look · W A S D to move'
    if (!arriving && !fly) {
      // Free flight can leave the building. Re-enter at the nearest valid stop.
      const z = camera.position.z
      const stop = graph.levels.findLastIndex((l) => l.z_base_m <= z)
      go(Math.max(0, stop))
      return
    }
    look()
  }
  function walk(dt) {
    const v = new T.Vector3()
    held.forEach((k) => {
      const [x, y] = directions[k] || [0, 0]
      v.x += x * Math.cos(yaw) + y * Math.sin(yaw)
      v.y += -x * Math.sin(yaw) + y * Math.cos(yaw)
      if (fly) v.z += (k === 'KeyE') - (k === 'KeyQ') + y * Math.sin(pitch)
    })
    if (v.lengthSq() === 0) return
    v.normalize().multiplyScalar(dt * (fly ? 6 : 2.1) * (held.has('ShiftLeft') ? 2 : 1))
    const p = camera.position.clone().add(v)
    if (!fly) {
      const d = graph.levels[floor],
        edge = d.outer_diameter_m * 0.46194 - 0.42
      const absX = Math.abs(p.x),
        absY = Math.abs(p.y)
      if (Math.max(absX, absY, (absX + absY) / Math.SQRT2) > edge) return
      if (floor === 0) {
        // Match the setback and footprint of the octagonal Sumeru throne.
        if (Math.hypot(p.x, p.y - 1.49) < 3.97) return
        if (Math.hypot(p.x + 1.25, p.y + 4.1) < 0.41) return
        // The six mural bays are closed. Leave the two axial doors accessible.
        const ring = Math.max(absX, absY, (absX + absY) / Math.SQRT2)
        if (Math.abs(ring - 5.58) < 0.27 && absX > 1.78) return
        if (absY > 5.38 && absY < 7.72 && Math.abs(absX - 2.04) < 0.27) return
      } else if (floor % 2 === 0 && Math.hypot(p.x, p.y) < 3.56) return
      for (let i = 0; i < 8; i++) {
        const a = ((i + 0.5) * Math.PI) / 4,
          r = d.inner_diameter_m / 2
        if (Math.hypot(p.x - r * Math.sin(a), p.y + r * Math.cos(a)) < 0.46) return
      }
    }
    p.z = clamp(p.z, 0.65, 99)
    if (p.length() < 237) camera.position.copy(p)
    look()
  }

  function focusPart(n) {
    if (selected) {
      selected.material = selected.userData.original
    }
    selected = world.parts[n]
    if (!selected) return
    const data = selected.userData
    if (!data.original) {
      data.original = selected.material
      data.active = data.original.clone()
      data.active.onBeforeCompile = data.original.onBeforeCompile
      data.active.customProgramCacheKey = data.original.customProgramCacheKey
      data.active.emissive.set(0x63230b)
    }
    selected.material = data.active
    $('member').value = String(n)
    $('dimensions').textContent =
      data.dimensions.map((x) => Number(x.toFixed(1))).join(' × ') + ' mm · local bounds'
    $('pin').textContent = data.part + '  /  ' + String(n + 1).padStart(2, '0')
    $('pin').hidden = false
    changed()
  }
  function targetSpread(t) {
    target = clamp(t, 0, 1)
    if (reduced) spread = target
    $('spread').value = String(Math.round(target * 100))
    $('spreadValue').value = Math.round(target * 100) + '%'
    $('explode').querySelector('span').textContent = target > 0.03 ? 'Reassemble' : 'Separate pieces'
    if (reduced) world.explode(spread)
    changed()
  }
  async function choose(n) {
    const id = ++epoch
    if (selected) selected.material = selected.userData.original
    selected = null
    index = (n + 54) % 54
    const p = graph.profiles[index]
    $('profile').value = String(index)
    busy = true
    await world.showStudy(p.id)
    if (id !== epoch) {
      if (view !== 'joinery') world.leaveStudy()
      return
    }
    busy = false
    world.parts.sort((a, b) => a.userData.piece - b.userData.piece)
    fill(
      $('member'),
      world.parts.map((o, j) => String(j + 1).padStart(2, '0') + '  ·  ' + o.userData.part),
    )
    $('grammar').innerHTML =
      p.tiers +
      ' tiers · ' +
      p.chao +
      ' 抄 · ' +
      p.ang +
      ' 昂 · ' +
      world.parts.length +
      ' pieces<br>1 分 = ' +
      p.fen_mm +
      ' mm · Stock ' +
      p.mm.cai_height +
      ' × ' +
      p.mm.cai_width +
      ' mm'
    offset()
    if (isNarrow()) camera.fov = 73
    camera.updateProjectionMatrix()
    spread = 0
    targetSpread(0)
    focusPart(
      Math.max(
        0,
        world.parts.findIndex((o) => o.userData.part === '下昂'),
      ),
    )
    note(profileLabels[index])
  }
  function startQuake() {
    origin = performance.now()
    quake = new Quake(graph.levels, graph.massTons, graph.stock)
    $('replay').querySelector('span').textContent = 'Restart M 7.0'
    changed()
  }
  async function setView(next, i = floor) {
    epoch++
    busy = false
    held.clear()
    drag = null
    if (quake) {
      quake.apply(world, 0)
      quake = null
    }
    if (selected) selected.material = selected.userData.original
    selected = null
    $('pin').hidden = true
    world.leaveStudy()
    view = next
    document.body.dataset.view = view
    controls.enabled = view !== 'walk'
    controls.maxDistance = view === 'joinery' ? 17 : 240
    $('tour').hidden = view !== 'walk'
    $('cabinet').hidden = view !== 'joinery'
    $('quake').hidden = view !== 'quake'
    $('touch').hidden = view !== 'walk'
    $('intro').hidden = view !== 'orbit'
    $('ground').setAttribute('aria-pressed', String(view === 'orbit'))
    select('[data-floor]', 'floor', '')
    select('button[data-view]', 'view', view)
    $('hint').lastElementChild.textContent = 'Drag to orbit · Scroll to zoom'
    if (view === 'joinery') {
      await choose(index)
      $('hint').lastElementChild.textContent = 'Select timber · Drag to rotate'
    } else if (view === 'walk') go(i)
    else {
      outside()
      if (view === 'quake') startQuake()
    }
    changed()
  }
  function setMode(next) {
    mode = next
    world.setMode(mode)
    select('[data-mode]', 'mode', mode)
    note(modes[mode][0])
    if (view === 'orbit') outside()
    if (view === 'walk') go(floor)
    stir()
  }
  async function toggleSound() {
    const button = $('sound')
    button.disabled = true
    try {
      const on = await sounds.toggle()
      button.setAttribute('aria-pressed', String(on))
      button.firstElementChild.innerHTML = icon(on ? 'sound' : 'mute')
      sounds.update()
      stir()
    } finally {
      button.disabled = false
    }
  }
  function update(now) {
    frameId = 0
    const dt = Math.min(0.1, (now - prev) / 1000)
    prev = now
    if (view === 'walk' && held.size) walk(dt)
    if (!reduced && (view === 'orbit' || view === 'quake') && (now < airUntil || sounds.on || quake)) {
      airTime += dt
      world.animate(airTime)
      if (!document.hidden) {
        clearTimeout(airTimer)
        airTimer = setTimeout(changed, 56)
      }
    }
    if (view === 'joinery' && !busy && Math.abs(target - spread) > 0.0001) {
      spread += (target - spread) * (1 - Math.exp(-dt * 9))
      if (Math.abs(target - spread) < 0.002) spread = target
      world.explode(spread)
      dirty = true
    }
    if (quake) {
      const t = Math.min((now - origin) / 1000, 13)
      quake.step(t)
      quake.apply(world, 6 * (1 - clamp(t - 12, 0, 1)))
      quake.plot($('trace'))
      $('clock').textContent = t.toFixed(1) + ' s'
      $('loss').textContent = (quake.energy / 1000).toFixed(1) + ' kJ'
      $('drift').textContent = Math.round(quake.drift * 1000) + ' mm'
      dirty = true
      if (t === 13) {
        $('replay').querySelector('span').textContent = 'Replay M 7.0'
        $('clock').textContent = 'Peak ' + Math.round(quake.max * 1000) + ' mm'
        quake = null
      }
    }
    if (dirty) {
      dirty = false
      world.draw()
      sounds.update()
      if (selected) {
        const v = new T.Box3().setFromObject(selected).getCenter(new T.Vector3()).project(camera)
        const pin = $('pin')
        pin.hidden = Math.abs(v.x) > 1 || Math.abs(v.y) > 1 || v.z > 1
        pin.style.transform =
          'translate(' +
          clamp((v.x + 1) * innerWidth * 0.5 + 14, 8, innerWidth - 148) +
          'px,' +
          clamp((1 - v.y) * innerHeight * 0.5 - 29, 8, innerHeight - 87) +
          'px)'
      }
    }
    if (quake || held.size || (Math.abs(target - spread) > 0.0001 && view === 'joinery' && !busy)) changed()
  }
  function cast(e, objects) {
    ray.setFromCamera({ x: (e.clientX / innerWidth) * 2 - 1, y: 1 - (e.clientY / innerHeight) * 2 }, camera)
    return ray.intersectObjects(objects, false)[0]
  }
  canvas.addEventListener('dblclick', (e) => {
    if (view !== 'orbit') return
    const parts = []
    world.tower.traverse((o) => {
      if (
        o.visible &&
        o.isMesh &&
        o.userData.group &&
        !['tree', 'landscape', 'swift'].includes(o.userData.group)
      )
        parts.push(o)
    })
    const hit = cast(e, parts)
    if (!hit) return
    hideIntro()
    camera.position.lerp(hit.point, 0.62)
    controls.target.copy(hit.point)
    controls.update()
    changed()
  })
  canvas.addEventListener('pointerdown', (e) => {
    drag = { x: e.clientX, y: e.clientY, yaw, pitch, id: e.pointerId }
    if (view === 'walk') canvas.setPointerCapture(e.pointerId)
    else if (view === 'orbit') stir()
  })
  canvas.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerId !== drag.id) return
    const dx = e.clientX - drag.x,
      dy = e.clientY - drag.y
    if (view === 'walk') {
      yaw = drag.yaw + dx * 0.004
      pitch = clamp(drag.pitch - dy * 0.004, -1.44, 1.44)
      look()
    } else if (view === 'orbit' && Math.hypot(dx, dy) > 6) hideIntro()
  })
  canvas.addEventListener('pointerup', (e) => {
    if (view === 'joinery' && drag && !busy && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) {
      const hit = cast(e, world.parts)
      if (hit) focusPart(world.parts.indexOf(hit.object))
    }
    drag = null
  })
  canvas.addEventListener('pointercancel', () => (drag = null))
  canvas.addEventListener(
    'wheel',
    () => {
      if (view === 'orbit') hideIntro()
    },
    { passive: true },
  )
  controls.addEventListener('change', changed)
  for (const b of all('button[data-view]')) b.onclick = () => setView(b.dataset.view)
  for (const b of all('[data-mode]')) b.onclick = () => setMode(b.dataset.mode)
  for (const b of all('[data-key]')) {
    b.onpointerdown = (e) => {
      b.setPointerCapture(e.pointerId)
      held.add(b.dataset.key)
      changed()
    }
    b.onlostpointercapture = () => held.delete(b.dataset.key)
  }
  $('sound').onclick = toggleSound
  $('info').onclick = () => {
    $('guide').showModal()
    held.clear()
  }
  $('guide').querySelector('.close').onclick = () => $('guide').close()
  $('home').onclick = () => {
    setMode('today')
    setView('orbit')
  }
  $('reset').onclick = () => setView(view)
  $('ground').onclick = $('exitTour').onclick = () => setView('orbit')
  $('enter').onclick = () => setView('walk', mode === 'cut' ? 3 : 0)
  $('free').onclick = () => setFlight(!fly)
  $('member').onchange = (e) => focusPart(+e.target.value)
  $('profile').onchange = (e) => choose(+e.target.value)
  $('prev').onclick = () => choose(index - 1)
  $('next').onclick = () => choose(index + 1)
  $('explode').onclick = () => targetSpread(target > 0.03 ? 0 : 0.69)
  $('spread').oninput = (e) => targetSpread(+e.target.value / 100)
  $('replay').onclick = startQuake
  addEventListener('keydown', (e) => {
    if ($('guide').open || e.ctrlKey || e.altKey || e.metaKey) return
    if (e.code === 'Escape') {
      setView('orbit')
      return
    }
    if (['INPUT', 'SELECT'].includes(e.target.tagName)) return
    if (e.code === 'KeyM' && !e.repeat) toggleSound()
    if (e.code === 'KeyR' && !e.repeat) setView(view)
    if (/^Digit[1-9]$/.test(e.code)) setView('walk', Number(e.code.at(-1)) - 1)
    if (view === 'walk' && (directions[e.code] || ['ShiftLeft', 'KeyQ', 'KeyE'].includes(e.code))) {
      held.add(e.code)
      e.preventDefault()
      changed()
    }
  })
  addEventListener('keyup', (e) => held.delete(e.code))
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) stir()
  })
  addEventListener('blur', () => {
    held.clear()
    drag = null
  })
  addEventListener('resize', () => {
    world.resize()
    offset()
    changed()
  })
  await document.fonts.ready
  setMode('today')
  await setView('orbit')
  world.draw()
  $('load').hidden = true
  window.ready = true
}
