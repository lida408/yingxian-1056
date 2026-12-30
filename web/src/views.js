import * as T from 'three'
// All views use world metres, +Z up. Keep this suite independent of the public HUD.
export const views = {
  south: [[0, -143, 44], [0, 0, 31], 33],
  oblique: [[95, -95, 54], [0, 0, 31.4], 34],
  corner: [[9.22, -16.42, 13.23], [5.22, -12.69, 14.36], 29, 3.5],
  veranda: [[8.99, -21.71, 7.55], [6.23, -15.05, 9.76], 28, 4.4],
  beaks: [[2.8, -3.1, 0.06], [0, -1.26, 1.13], 29, 2.9],
  location: [[1.46, -2.4, 0.97], [0.083, -1.137, 0.936], 51, 2.5],
  cradle: [[0.419, -1.675, 1.476], [0.011, -1.101, 0.953], 31, 1.7],
  released: [[0.419, -1.675, 1.476], [0.011, -1.101, 0.953], 31, 1.7],
  saddle: [[0.36, -1.48, 1.101], [0.042, -1.112, 0.944], 19, 1.2],
  separated: [[0.36, -1.48, 1.101], [0.042, -1.112, 0.944], 19, 1.2],
  shoulder: [[0.128, -1.335, 0.934], [0.083, -1.137, 0.936], 0, 0.29],
  macro: [[0.086, -0.406, 0.403], [0.08096, -0.288, 0.319], 0, 0.26],
  lap: [[0.57, -0.921, 0.853], [0.0, -0.205, 0.34], 45, 1.25],
  angSlot: [[0.202, -1.86, 1.369], [0.08192, -1.712, 1.263], 8.196225, 0.36],
  notch: [[0.244, -1.974, 1.654], [0.082, -2.031, 1.614], 10.127646, 0.28],
  mortise: [[0.571, -2.06, 1.758], [0.034, -1.649, 1.234], 27, 1.7],
  truss: [[9.23, -15.54, 30.38], [3.13, -0.2, 28.49], 23, 20],
  section: [[-10.6, -11.84, 30.74], [-4.3, -0.9, 28.59], 27, 15],
  hidden: [[0.44, -6.33, 28.45], [0.25, -10.15, 28.54], 60, 8],
  sanctum: [[0, -10.18, 6.03], [0, 0, 9.28], 69, 12],
  crown: [[7, -35, 56.4], [0, 0, 58.2], 33, 14],
  overhead: [[0, -0.036, 108], [0, 0, 0], 37, 39],
  fourth: [[0.89, -5.37, 41.35], [0, 0.04, 42.06], 56, 8],
  statuary: [[3.09, -5.16, 21.325], [-0.53, 0, 21.595], 49.9, 7],
  detail: [[16, -35, 39], [3, -9.7, 37.6], 27, 16],
  xray: [[24, -69, 36], [0, 0, 32.6], 55, 45],
  plaque: [[12, -36, 34.7], [2.6, -9.6, 38.1], 30, 19],
  drum: [[2.35, -13, 61.45], [0, 0, 61.63], 48, 10],
  fifth: [[1.35, -4.07, 50.48], [0, 0.1, 50.97], 70, 6],
  third: [[0.87, -4.82, 31.62], [0, 0, 32.16], 68, 7],
  approach: [[0, -74.2, 1.68], [0, 0, 30.21], 54, 42],
  landing: [[0, 23.5, 3.6], [0, 1, 18.2], 89, 28],
  balcony: [[3, -22.3, 39.6], [2.2, -8.7, 39.85], 30, 12],
  diagonal: [[0.11, -8.27, 28.31], [0.1, -5.35, 28.37], 68, 8],
  bellProfile: [[1, -138, 51], [0, 0, 58.7], 7.8, 15],
  portrait: [[0, -4.0, 5.96], [0, 1.35, 11.55], 58, 7],
  blade: [[-6.32, -1.93, 0.54], [0, -0.965, 0.98], 22.3, 4.7],
  lowerFan: [[8.5, -20.54, 7.99], [6.144, -14.85, 9.75], 32, 5],
  wing: [[7.7, -18.59, 12.72], [5.32, -12.84, 14.18], 35, 6],
  crosses: [[0, -7.81, 28.24], [0, -5.28, 28.43], 65, 7],
  altar: [[1.36, -5.2, 6.9], [0, 0.42, 11.6], 49, 9],
  torso: [[0, -4.85, 6.24], [0, 0.2, 11.75], 72, 8],
  northUpper: [[0, 19.55, 5.96], [0, 7.2, 10.16], 66, 14],
  entireGate: [[0, -87.1, 1.47], [0, -77.4, 5.04], 84, 24],
  freshDrone: [[0, -155, 43.73], [0, 0, 30.6], 32.72, 47, 1],
  structure: [[0, -9.15, 28.61], [0, -4.8, 28.38], 60, 9],
  hipReturn: [[10.23, -17.9, 13.34], [5.25, -12.72, 14.5], 33, 4],
  fullSide: [[-5.32, -1.62, 0.48], [0, -1, 0.958], 26.9, 3.8],
  upper: [[1, -36, 48.5], [0, 0, 50.7], 24, 18],
  lowerSet: [[11.09782, -26.792506, 7.7], [6.122935, -14.782073, 10.31], 15, 3.8],
  figure: [[0, -3.59, 5.93], [0, 1.42, 11.73], 54, 6],
  hand: [[-1.96, -5.14, 9.1], [-0.82, -1.4, 11.52], 47, 5],
  lever: [[-4.815, -2.55, 0.24], [0, -1.02, 1.05], 25, 3.9],
  braceBay: [[0.42, -8.61, 28.45], [0.18, -5.34, 28.45], 55, 8],
  sectionAxial: [[0, -22.4, 28.61], [0, 0, 28.59], 24, 20],
  finial: [[1, -138, 32], [0, 0, 58.7], 7.8, 15],
  facade: [[21.4, -49.8, 33.6], [3.7, -9.4, 37.4], 17.1, 17],
  groundNorth: [[0, 30.15, 2.15], [0, 0, 22.78], 78, 41],
  arch: [[0, -83.35, 1.18], [0, -72.6, 6.84], 77, 35],
  north: [[0, 44, 2.1], [0, 0, 20.5], 71, 39],
  study: [[3.45, -4.6, 2.6], [0, -0.89, 0.94], 36, 3.5],
  portal: [[0, -83.64, 1.01], [0, -72, 6.82], 82, 32],
  restored: [[43, -96, 15], [0, 0, 29.5], 41],
}

export function diagnostics(world) {
  window.inspectView = async (name) => {
    const film = name.startsWith('F')
    // The 1963 comparator suppresses modern context along its long sightline.
    world.tower.traverse((o) => {
      if (o.isMesh && ['site', 'tree', 'landscape'].includes(o.userData.group)) {
        if (!o.geometry.boundingBox) o.geometry.computeBoundingBox()
        const context = o.userData.group !== 'site' || Math.abs(o.position.y) > 59
        o.visible = name !== 'archive07' || !context
      }
    })
    if (!film && !views[name]) Object.assign(views, await (await fetch('./assets/comparisons.json')).json())
    if (film && !views[name]) Object.assign(views, await (await fetch('./assets/views-film.json')).json())
    const [eye, at, angle, span, season = 0, wedge = 0] = views[name]
    const d = Math.hypot(...eye.map((v, i) => v - at[i]))
    const fov = angle || (360 / Math.PI) * Math.atan(0.025 / d / world.camera.aspect)
    if (world.filmHero) world.filmHero.visible = false
    world.leaveStudy()
    world.setMode(
      wedge > 0.5
        ? 'cut'
        : season > 0.5
          ? '1056'
          : ['section', 'sectionAxial', 'truss', 'xray'].includes(name)
            ? 'cut'
            : name === 'restored'
              ? '1056'
              : 'today',
    )
    if (
      [
        'fullSide',
        'blade',
        'lever',
        'cradle',
        'released',
        'location',
        'saddle',
        'separated',
        'shoulder',
        'macro',
        'lap',
        'angSlot',
        'notch',
        'study',
        'beaks',
        'mortise',
      ].includes(name)
    )
      await world.showStudy('D05')
    if (
      (film && Number(name.slice(1)) >= 913 && Number(name.slice(1)) <= 1224) ||
      [
        'figure',
        'portrait',
        'altar',
        'torso',
        'hand',
        'sanctum',
        'statuary',
        'fourth',
        'fifth',
        'third',
      ].includes(name)
    ) {
      world.hemi.intensity = 1.27
      world.lamp.position.set(
        -2,
        -4.5,
        film || ['figure', 'portrait', 'altar', 'torso', 'hand', 'sanctum'].includes(name)
          ? 11.65
          : name === 'fourth'
            ? 43.32
            : name === 'third'
              ? 33.45
              : name === 'fifth'
                ? 51.8
                : 22.93,
      )
      world.lamp.intensity =
        film || ['figure', 'portrait', 'altar', 'torso', 'hand', 'sanctum'].includes(name) ? 72 : 47
    } else world.lamp.position.set(-2, -4.9, 11.65)
    if (film && wedge > 0.5) {
      if (!world.filmHero) {
        const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js')
        world.filmHero = world.prepare(await new GLTFLoader().loadAsync('./assets/corner.glb'), true)
        world.filmHero.position.set(...world.graph.anchors.hero.origin)
        world.filmHero.rotation.z = world.graph.anchors.hero.angle
        world.scene.add(world.filmHero)
        world.filmHero.traverse((p) => {
          if (p.isMesh) p.userData.home = p.position.clone()
        })
      }
      world.filmHero.visible = true
      world.filmHero.traverse((p) => {
        if (p.isMesh) {
          const v = p.userData.home.clone()
          v.y += 1
          v.z += -1 + 0.12 * Math.sin(p.userData.piece * 1.9)
          p.position.copy(p.userData.home).addScaledVector(v.normalize(), views[name][6])
        }
      })
    }
    if (name === 'archive07') {
      for (const mat of world.materials.values()) {
        if (mat.userData.group === 'site') mat.clippingPlanes = [new T.Plane(new T.Vector3(0, 1, 0), 35)]
      }
    }
    if (name === 'lap') world.explode(0.175)
    if (['cradle', 'released', 'saddle', 'separated'].includes(name)) {
      // Match the same crossing, lift the two tenoned arms off the 交互斗.
      for (const p of world.parts) {
        const n = p.userData.piece
        p.visible = [19, 21, 22, 24].includes(n)
        if (name === 'separated' || name === 'released') {
          if (n === 22) {
            p.position.z += name === 'released' ? 0.34 : 0.155
            p.position.x += name === 'released' ? -0.134 : 0
          }
          if (n === 24) p.position.z += name === 'released' ? 0.148 : 0.081
        }
      }
    }
    if (span) world.shadow(at, span)
    if (
      ['structure', 'crosses', 'braceBay', 'truss', 'hidden', 'diagonal', 'section', 'sectionAxial'].includes(
        name,
      )
    ) {
      world.lamp.position.set(-1, -6.4, 28.14)
      world.lamp.intensity = ['structure', 'diagonal', 'braceBay', 'crosses'].includes(name) ? 12 : 54
      world.hemi.intensity = 2.34
    }
    if (
      [
        'fullSide',
        'blade',
        'lever',
        'cradle',
        'released',
        'location',
        'saddle',
        'separated',
        'shoulder',
        'macro',
        'lap',
        'angSlot',
        'notch',
        'beaks',
        'mortise',
        'study',
        'corner',
        'veranda',
        'hipReturn',
        'wing',
        'lowerFan',
        'lowerSet',
      ].includes(name)
    ) {
      world.sun.position.set(43, -71, 35)
      world.bounce.intensity = 0.88
      world.sun.shadow.normalBias = 0.00034
      world.sun.shadow.bias = -0.000001
    } else {
      world.bounce.intensity = 0.48
      world.sun.shadow.bias = -0.00011
    }
    if (['saddle', 'shoulder', 'cradle', 'released', 'separated', 'location'].includes(name)) {
      world.hemi.intensity = 0.85
      world.sun.position.set(7, -85, 25)
      world.bounce.intensity = 0.48
    }
    world.camera.near = ['macro', 'shoulder', 'angSlot', 'notch'].includes(name) ? 0.002 : 0.035
    if (['fullSide', 'blade', 'lever'].includes(name)) {
      world.sun.position.set(-60, -51, 16)
      world.bounce.intensity = 1.18
    }
    if (film && span < 3) {
      world.camera.near = 0.002
      world.sun.shadow.normalBias = 0.00045
    }
    world.pose(eye, at, fov)
    if (['crown', 'drum', 'finial', 'bellProfile'].includes(name)) {
      world.hemi.intensity = 2.53
      world.bounce.intensity = 1.84
    }
    if (name === 'northUpper' || name === 'north' || name === 'groundNorth' || name === 'landing') {
      world.hemi.intensity = 2.27
      world.bounce.intensity = 1.42
      world.bounce.position.set(8, 41, 18)
    } else world.bounce.position.set(12, -50, -8)
    world.draw()
    const frameWidth =
      2 *
      world.camera.position.distanceTo(world.controls.target) *
      Math.tan((fov * Math.PI) / 360) *
      world.camera.aspect
    return {
      name,
      widthAtTargetMm: Math.round(frameWidth * 10000) / 10,
      draws: world.renderer.info.render.calls,
      triangles: world.renderer.info.render.triangles,
    }
  }
  window.ready = true
}
