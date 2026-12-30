import * as T from 'three'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

const Z = new T.Vector3(0, 0, 1)
const V = (...v) => new T.Vector3(...v)
const asset = (file) => new URL('./assets/' + file, document.baseURI).href
const clamp = T.MathUtils.clamp
const woodland = ['elm', 'elmLight', 'elmRed', 'timber', 'timberDark', 'timberGrey', 'lacquer']
const cuts = [new T.Plane(V(1, Math.sqrt(3), 0).normalize()), new T.Plane(V(-1, Math.sqrt(3), 0).normalize())]
const deckCut = cuts.map((c) => new T.Plane(c.normal.clone(), 3.24))
const cutParts = new Set([
  'frame',
  'wall',
  'bracket',
  'rail',
  'roof',
  'bells',
  'plaque',
  'deck',
  'truss',
  'lining',
])
const fog = new T.Color(0xccc8be)

const skyVertex = `
varying vec3 p;
void main(){
  p=position;
  gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
}`
const skyFragment = `
varying vec3 p;
uniform float season;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 v){
 vec2 i=floor(v),f=fract(v);f=f*f*(3.-2.*f);
 return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
void main(){
 vec3 ray=normalize(p);
 float h=max(0.,ray.z),s=pow(max(0.,dot(ray,normalize(vec3(-.68,.79,.18)))),6.);
 vec3 warm=mix(vec3(.79,.703,.592),vec3(1.,.693,.39),season);
 vec3 cool=mix(vec3(.073,.177,.317),vec3(.215,.335,.448),season);
 vec3 c=mix(warm,cool,1.-exp(-h*6.3));
 vec2 uv=ray.xy/(h+.09)*vec2(1.7,3.2);
 float n=noise(uv)*.5+noise(uv*2.08)*.26+noise(uv*4.)*.15+noise(uv*9.)*.09;
 c=mix(c,vec3(.9,.79,.68),smoothstep(.4,.86,n)*.38);
 c+=vec3(1.,.70,.4)*(.43*s+3.7*pow(s,110.));
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
}`

export class World {
  constructor(canvas, diagnostic = false) {
    this.canvas = canvas
    this.diag = diagnostic
    this.scene = new T.Scene()
    this.renderer = new T.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: diagnostic,
    })
    const r = this.renderer
    r.toneMapping = T.ACESFilmicToneMapping
    r.toneMappingExposure = 1.02
    r.outputColorSpace = T.SRGBColorSpace
    r.setPixelRatio(diagnostic ? 1 : Math.min(devicePixelRatio, 1.5))
    r.localClippingEnabled = true
    r.shadowMap.enabled = true
    r.shadowMap.type = T.PCFSoftShadowMap
    r.shadowMap.autoUpdate = false
    this.scene.fog = new T.FogExp2(fog, 0.00295)
    this.scene.background = fog
    this.camera = new T.PerspectiveCamera(38, 1, 0.045, 1600)
    this.camera.up.copy(Z)
    this.camera.position.set(38, -102, 29)
    this.controls = new OrbitControls(this.camera, canvas)
    this.controls.target.set(0, 0, 30)
    this.controls.maxDistance = 240
    this.controls.minDistance = 0.045
    this.controls.enableDamping = false
    this.controls.screenSpacePanning = true
    this.controls.zoomSpeed = 0.85
    this.controls.update()
    this.sun = new T.DirectionalLight(0xffdbb0, 3.55)
    this.sun.castShadow = true
    this.sun.shadow.mapSize.setScalar(diagnostic ? 4096 : 2048)
    this.sun.shadow.normalBias = 0.024
    this.sun.shadow.bias = -0.00011
    this.hemi = new T.HemisphereLight(0xe5eefe, 0x9e9083, 1.39)
    this.hemi.position.copy(Z)
    this.bounce = new T.DirectionalLight(0xffead5, 0.48)
    this.bounce.position.set(12, -50, -8)
    this.lamp = new T.PointLight(0xffcf8e, 83, 20, 2)
    this.lamp.position.set(-2, -4.9, 11.65)
    this.scene.add(this.hemi, this.sun, this.sun.target, this.bounce, this.lamp)
    this.sky = new T.Mesh(
      new T.SphereGeometry(1160, 32, 16),
      new T.ShaderMaterial({
        side: T.BackSide,
        depthWrite: false,
        vertexShader: skyVertex,
        fragmentShader: skyFragment,
        uniforms: { season: { value: 0 } },
      }),
    )
    this.sky.renderOrder = -10
    this.scene.add(this.sky)
    this.shadow([0, 0, 27], 46)
    this.season = { value: 0 }
    this.closed = { value: 1 }
    this.materials = new Map()
    this.glb = new GLTFLoader()
    this.coreMotion = { value: Array.from({ length: 11 }, () => new T.Vector2()) }
    this.motion = { value: Array.from({ length: 11 }, () => new T.Vector2()) }
    this.elapse = { value: 0 }
    this.mode = 'today'
    this.resize()
  }

  resize() {
    const w = this.canvas.clientWidth || innerWidth,
      h = this.canvas.clientHeight || innerHeight
    this.renderer.setSize(w, h, false)
    this.composer?.setSize(w, h)
    this.camera.aspect = w / h
    this.camera.updateProjectionMatrix()
  }

  shadow(target, span) {
    this.sun.target.position.set(...target)
    this.sun.position.copy(this.sun.target.position).add(V(-65, -56, 44))
    const cam = this.sun.shadow.camera
    Object.assign(cam, { left: -span, right: span, top: span, bottom: -span, near: 1, far: 215 })
    cam.updateProjectionMatrix()
    this.renderer.shadowMap.needsUpdate = true
  }

  async init() {
    const textures = {},
      loader = new T.TextureLoader()
    const keys = ['wood', 'paving', 'plaster'].flatMap((k) => [k + '_Diffuse', k + '_nor_gl'])
    const [graph, model, sections] = await Promise.all([
      fetch(asset('scene.json')).then((r) => r.json()),
      this.glb.loadAsync(asset('pagoda.glb')),
      fetch(asset('section.json')).then((r) => r.json()),
      ...keys.map(async (key) => {
        const tex = await loader.loadAsync(asset('pbr/' + key + '.jpg'))
        tex.wrapS = tex.wrapT = T.RepeatWrapping
        tex.anisotropy = 4
        if (key.endsWith('Diffuse')) tex.colorSpace = T.SRGBColorSpace
        textures[key] = tex
      }),
      ...Array.from({ length: 12 }, async (_, i) => {
        const key = 'sign' + i,
          tex = await loader.loadAsync(asset('signs/' + key + '.png'))
        tex.colorSpace = T.SRGBColorSpace
        tex.flipY = false
        tex.anisotropy = 8
        textures[key] = tex
      }),
    ])
    this.textures = textures
    this.graph = graph
    const bounds = [...graph.levels.map((l) => l.z_base_m), graph.eaves.at(-1).top, 67.31]
    this.layerIndex = (xyz) =>
      bounds
        .slice(1)
        .map(
          (b, i) =>
            'clamp((' + xyz + '.z-' + bounds[i].toFixed(5) + ')/' + (b - bounds[i]).toFixed(5) + ',0.,1.)',
        )
        .join('+')
    this.tower = this.prepare(model)
    this.flock = new T.Group()
    this.flock.name = 'Swifts'
    this.bellPivots = new Map()
    this.sculptures = []
    for (const o of [...this.tower.children]) {
      const g = o.userData.group
      if (g === 'swift') this.flock.add(o)
      if (g === 'interior') this.sculptures.push(o)
      if (g === 'bells' && o.userData.pivot) {
        const i = o.userData.bell_id
        if (!this.bellPivots.has(i)) {
          const pivot = new T.Group()
          pivot.position.set(...o.userData.pivot)
          this.tower.add(pivot)
          this.bellPivots.set(i, pivot)
        }
        const pivot = this.bellPivots.get(i)
        o.position.sub(pivot.position)
        pivot.add(o)
      }
      o.updateMatrix()
      o.matrixAutoUpdate = false
    }
    this.tower.add(this.flock)
    this.section = new T.Group()
    for (const [key, { positions, indices }] of Object.entries(sections)) {
      const g = new T.BufferGeometry()
      g.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
      g.setIndex(indices)
      g.computeVertexNormals()
      const m = new T.MeshStandardMaterial({
        color: key === 'wood' ? 0xa66d3c : 0xb7b4aa,
        side: T.DoubleSide,
        roughness: 0.9,
      })
      m.onBeforeCompile = (shader) => {
        shader.uniforms.shifts = this.motion
        shader.uniforms.coreShifts = this.coreMotion
        shader.vertexShader =
          'uniform vec2 shifts[11]; uniform vec2 coreShifts[11];\n' +
          shader.vertexShader.replace(
            '#include <begin_vertex>',
            `
          vec3 transformed=position;
          float u=min(9.999,${this.layerIndex('position')});
          int k=int(floor(u));
          transformed.xy+=mix(mix(coreShifts[k],coreShifts[k+1],fract(u)),mix(shifts[k],shifts[k+1],fract(u)),smoothstep(4.8,9.65,length(position.xy)));
        `,
          )
      }
      this.section.add(new T.Mesh(g, m))
    }
    this.tower.add(this.section)
    this.scene.add(this.tower)
    this.setMode('today')
    this.pose([42, -112, 32], [0, 0, 30], 36)
    return this
  }

  // Retain Z-up internally. Ordinary glTF viewers get the file's Y-up transform.
  prepare(model, study = false) {
    const root = model.scene.children[0]
    root.quaternion.identity()
    root.traverse((o) => {
      if (!o.isMesh) return
      const group = o.userData.group
      const name = o.material.name
      if (group === 'landscape') {
        // Haze on the folded slopes is altitude dependent. The horizon
        // profile remains the silhouette of the actual mesh.
        o.material = new T.ShaderMaterial({
          vertexShader: `varying vec3 ridge;void main(){ridge=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
          fragmentShader: `varying vec3 ridge;
          void main(){
            float d=length(ridge.xy);
            float haze=clamp(.38+smoothstep(220.,600.,d)*.60-.29*smoothstep(0.,26.,ridge.z),.03,.96);
            float mist=.024*sin(ridge.x*.034+ridge.y*.051)+.023*sin(ridge.y*.07+ridge.x*.018);
            vec3 c=mix(vec3(.208,.237,.24),vec3(.704,.629,.540),haze+mist);
            gl_FragColor=vec4(c,1.);
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }`,
        })
        return
      }
      const key = name + '/' + group + '/' + study
      if (!this.materials.has(key)) {
        const [aged, fresh, rough, metal] = this.graph.palette[name]
        const isSign = name.startsWith('sign')
        const wood = woodland.includes(name),
          paving = name === 'paving'
        const detail = wood
          ? 'wood'
          : paving
            ? 'paving'
            : [
                  'stone',
                  'ashlar',
                  'plaster',
                  'brick',
                  'tile',
                  'tileLight',
                  'tileDark',
                  'iron',
                  'gold',
                  'bronze',
                  'bark',
                ].includes(name)
              ? 'plaster'
              : null
        const mat = new T.MeshStandardMaterial({
          name,
          color: '#' + aged,
          roughness: rough,
          metalness: metal,
          clipIntersection: true,
          clipShadows: true,
        })
        mat.userData = { aged, fresh, group, study }
        if (isSign) mat.map = this.textures[name]
        if (detail) {
          mat.map = this.textures[detail + '_Diffuse']
          mat.normalMap = this.textures[detail + '_nor_gl']
          mat.normalScale.setScalar(wood ? 0.62 : paving ? 0.64 : 0.29)
        }
        // PBR grain follows each piece's local basis, including instanced transforms.
        mat.onBeforeCompile = (shader) => {
          shader.uniforms.shifts = this.motion
          shader.uniforms.coreShifts = this.coreMotion
          shader.uniforms.windTime = this.elapse
          shader.uniforms.season = this.season
          shader.uniforms.closedShell = this.closed
          shader.vertexShader =
            `uniform vec2 shifts[11]; uniform vec2 coreShifts[11]; uniform float season; uniform float closedShell; uniform float windTime;
          varying float stain; varying vec3 place; varying vec3 surface;\n` + shader.vertexShader
          shader.vertexShader = shader.vertexShader.replace(
            '#include <uv_vertex>',
            `
            #include <uv_vertex>
            mat4 localWorld=modelMatrix;
            #ifdef USE_INSTANCING
              localWorld=modelMatrix*instanceMatrix;
            #endif
            vec3 metric=vec3(length(localWorld[0].xyz),length(localWorld[1].xyz),length(localWorld[2].xyz));
            stain=fract(sin(dot(localWorld[3].xyz,vec3(12.9898,78.233,19.764)))*4387.5453);
            place=(localWorld*vec4(position,1.)).xyz;
            surface=mat3(localWorld)*(normal/(metric*metric));
            ${
              detail
                ? `
            vec3 q=position*metric;
            vec3 n=abs(normal);
            vec2 tu=n.z>=max(n.x,n.y)?q.xy:n.x>=n.y?q.yz:q.xz;
            ${wood ? `if(metric.z>metric.x*2.&&metric.z>metric.y*2.)tu=tu.yx;` : ''}
            vMapUv=tu*${wood ? 'vec2(.56,1.1)' : paving ? 'vec2(.31)' : 'vec2(.48)'}+stain;
            vNormalMapUv=vMapUv;`
                : ''
            }
          `,
          )
          if (!study && !['tree', 'landscape', 'site', 'swift'].includes(group)) {
            shader.vertexShader = shader.vertexShader.replace(
              '#include <project_vertex>',
              `
              vec4 mvPosition=vec4(place,1.);
              float u=min(9.999,${this.layerIndex('place')});
              int k=int(floor(u));
              mvPosition.xy+=mix(mix(coreShifts[k],coreShifts[k+1],fract(u)),mix(shifts[k],shifts[k+1],fract(u)),smoothstep(4.8,9.65,length(place.xy)));
              // Localised second-floor drift. Smooth return before the third eave.
              float t=clamp((place.z-19.65)/7.2,0.,1.)*(1.-smoothstep(26.85,36.8,place.z));
              mvPosition.x-=closedShell*(1.-season)*t*.2263*smoothstep(-2.,7.,-place.x);
              mvPosition=viewMatrix*mvPosition;
              gl_Position=projectionMatrix*mvPosition;
            `,
            )
          }
          shader.fragmentShader =
            `uniform float season; uniform float closedShell; varying float stain; varying vec3 place; varying vec3 surface;
          float hash21(vec2 v){
            vec3 p3=fract(vec3(v.xyx)*vec3(.1031,.1030,.0973));
            p3+=dot(p3,p3.yzx+33.33);
            return fract((p3.x+p3.y)*p3.z);
          }
          float fb(vec2 p){
            vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
            return mix(mix(hash21(i),hash21(i+vec2(1.,0.)),f.x),mix(hash21(i+vec2(0.,1.)),hash21(i+1.),f.x),f.y);
          }
          ` + shader.fragmentShader
          shader.fragmentShader = shader.fragmentShader.replace(
            '#include <map_fragment>',
            `
            ${
              detail
                ? `vec3 grain=texture2D(map,vMapUv).rgb;
            float val=dot(grain,vec3(.28,.56,.16));
            diffuseColor.rgb*=clamp(${wood ? '0.50+val*4.95' : paving ? '0.33+val*2.6' : '0.64+val*.77'},.32,1.58);`
                : '#include <map_fragment>'
            }
            diffuseColor.rgb*=.915+.17*stain;
            ${
              wood
                ? `
              // Spatially correlated oxidation, sharp fibres and deep longitudinal checks.
              vec2 t=vMapUv;
              float flake=fb(t*vec2(12.,28.))*.40+fb(t*vec2(18.,53.))*.33+fb(t*vec2(42.,144.))*.27;
              float knot=fb(t*vec2(5.,14.));
              t.y+=.006*fb(t*32.)+.013*knot;
              float fine=fb(t*vec2(95.,850.));
              float split=1.-smoothstep(.008,.114,abs(fb(t*vec2(6.,192.))-.49));
              float nearView=1.-smoothstep(2.,15.,distance(cameraPosition,place));
              diffuseColor.rgb*=.84+.24*flake+.10*knot;
              diffuseColor.rgb*=1.+nearView*((fine-.5)*.45-split*smoothstep(.48,.65,flake)*.78);
              float macroShade=1.-smoothstep(.25,1.75,distance(cameraPosition,place));
              if(macroShade>0.){
                vec2 f=t*vec2(502.,4930.);
                float fiber=fb(f+fb(t*140.)*2.);
                float micro=fb(t*vec2(3210.,13900.));
                float crack=smoothstep(.83,.96,fb(t*vec2(84.,1070.)+.285*fiber));
                diffuseColor.rgb*=1.+macroShade*(.53*(fiber-.5)+.55*(micro-.5)-.68*crack);
              }
              diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.30,.23,.177),.20*smoothstep(.45,.66,flake));
            `
                : ''
            }
            ${
              group === 'interior'
                ? `
              vec2 uvA=place.xz+place.yy*.45;
              float patina=fb(uvA*4.)*.51+fb(uvA*23.)*.31+fb(uvA*134.)*.18;
              diffuseColor.rgb*=.44+patina*.74;
              diffuseColor.rgb=mix(diffuseColor.rgb,vec3(dot(diffuseColor.rgb,vec3(.30,.52,.18))),.179);
              diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.26,.164,.082),.46*smoothstep(.59,.78,patina));
              float exterior=smoothstep(13.,22.,length(cameraPosition.xy));
              diffuseColor.rgb*=1.-.964*exterior*closedShell;
            `
                : ''
            }
            ${
              group === 'lining'
                ? `
              diffuseColor.rgb*=1.-.91*smoothstep(13.,24.,length(cameraPosition.xy))*closedShell;
            `
                : ''
            }
            ${
              group === 'tree'
                ? `
              float fleck=fb(place.xz*16.+place.y*3.);
              float deep=smoothstep(91.,150.,length(place.xy));
              diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.264,.273,.233),deep*.53);
              diffuseColor.rgb*=.42+.94*fleck;
            `
                : ''
            }
            ${
              ['tile', 'tileDark', 'tileLight', 'stone', 'ashlar', 'paving', 'walk'].includes(name)
                ? `
              float frost=smoothstep(.73,.92,normalize(surface).z)*smoothstep(12.,16.,length(place.xy)+place.z*.49);
              float dust=fb(place.xy*.61)*.48+fb(place.xy*2.5)*.32+fb(place.xy*18.)*.2;
              diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.83,.86,.9),(1.-season)*.25*frost*smoothstep(.57,.83,dust));
            `
                : ''
            }
            ${
              !study && !isSign && group !== 'interior'
                ? `
            float ambient=clamp(dot(normalize(surface),vec3(0.,0.,1.))*.185+.91,.685,1.);
            diffuseColor.rgb*=ambient;
            `
                : ''
            }
          `,
          )
        }
        mat.customProgramCacheKey = () => [detail || 'none', group, study, isSign, name === 'walk'].join('/')
        this.materials.set(key, mat)
      }
      o.material = this.materials.get(key)
      o.receiveShadow = true
      o.castShadow = !['landscape', 'swift'].includes(group)
      if (o.isInstancedMesh) o.computeBoundingSphere()
    })
    return root
  }

  setMode(mode) {
    this.mode = mode
    const cut = mode === 'cut',
      fresh = mode === '1056'
    for (const mat of this.materials.values()) {
      const { aged, fresh: clean, group, study } = mat.userData
      mat.color.set('#' + (fresh ? clean : aged))
      mat.clippingPlanes = cut && !study && cutParts.has(group) ? (group === 'deck' ? deckCut : cuts) : null
      mat.needsUpdate = true
    }
    this.season.value = +fresh
    this.closed.value = cut ? 0 : 1
    this.section.visible = cut
    this.sky.material.uniforms.season.value = +fresh
    this.sun.color.set(fresh ? 0xffdfa8 : 0xffdbb0)
    this.hemi.intensity = cut ? 2.17 : 1.6
    this.renderer.shadowMap.needsUpdate = true
  }

  pose(eye, target, fov = 38) {
    this.camera.position.set(...eye)
    this.camera.fov = fov
    this.camera.updateProjectionMatrix()
    this.controls.target.set(...target)
    this.controls.update()
  }

  async showStudy(id) {
    if (!this.museum) {
      this.museumRequest ??= this.glb.loadAsync(asset('museum.glb'))
      const loaded = await this.museumRequest
      if (!this.museum) this.museum = this.prepare(loaded, true)
      this.scene.add(this.museum)
      this.museum.traverse((o) => {
        if (o.isMesh && !o.userData.home) o.userData.home = o.position.clone()
      })
    }
    this.tower.visible = false
    this.museum.visible = true
    this.sky.visible = false
    this.scene.background = new T.Color(0x292522)
    this.scene.fog = null
    this.museum.updateMatrixWorld(true)
    const bounds = new T.Box3()
    this.parts = []
    this.museum.traverse((o) => {
      if (!o.isMesh) return
      const data = o.userData
      o.visible = data.type_id === id
      o.position.copy(data.home)
      if (o.visible) {
        o.updateMatrix()
        if (!o.geometry.boundingBox) o.geometry.computeBoundingBox()
        const box = o.geometry.boundingBox.clone().applyMatrix4(o.matrix)
        data.centroid = box.getCenter(new T.Vector3())
        bounds.union(box)
        this.parts.push(o)
      }
    })
    if (!this.parts.length) throw Error('Unknown profile ' + id)
    this.center = bounds.getCenter(new T.Vector3())
    this.shadow(this.center.toArray(), 3.6)
    this.lamp.intensity = 0
    this.hemi.intensity = 1.96
    this.sun.shadow.normalBias = 0.002
    const extent = bounds.getSize(new T.Vector3()).length()
    this.lastSpread = 0
    this.pose(
      this.center
        .clone()
        .addScaledVector(V(0.71, -0.81, 0.35), extent * 1.12)
        .toArray(),
      this.center.toArray(),
      39,
    )
  }

  explode(t) {
    if (!this.diag) {
      const v = this.camera.position.clone().sub(this.controls.target)
      this.camera.position
        .copy(this.controls.target)
        .addScaledVector(v, (1 + t * 0.85) / (1 + this.lastSpread * 0.85))
      this.lastSpread = t
    }
    this.parts.forEach((p, i) => {
      const u = p.userData.centroid.clone().sub(this.center)
      // The separation follows the vertical bearing stack and radial throw.
      u.x += Math.sign(u.x) * 0.16
      u.y -= 0.05 * (i % 3)
      u.z += 0.017 * (i - this.parts.length / 2)
      p.position.copy(p.userData.home).addScaledVector(u, t)
    })
    this.renderer.shadowMap.needsUpdate = true
  }

  leaveStudy() {
    if (this.museum) this.museum.visible = false
    this.tower.visible = true
    this.sky.visible = true
    this.scene.background = fog
    this.scene.fog = new T.FogExp2(fog, 0.00295)
    this.lamp.intensity = 83
    this.sun.shadow.normalBias = 0.024
    this.shadow([0, 0, 27], 46)
    this.setMode(this.mode)
  }

  animate(t) {
    this.flock.rotation.z = t * 0.297
    for (const [id, p] of this.bellPivots) {
      p.rotation.x = 0.051 * Math.sin(t * 3.3 + id * 0.8) + 0.021 * Math.sin(t * 4.6 + id * 0.55)
      p.rotation.y = p.rotation.x * 0.42
    }
  }

  draw() {
    this.sky.position.copy(this.camera.position)
    if (!this.diag && this.tower.visible) {
      // While orbiting at a distance there is no direct sightline into the
      // darkened upper shrines. Keep the walls and their backing intact.
      const show = this.mode === 'cut' || Math.hypot(this.camera.position.x, this.camera.position.y) < 26
      if (this.shrinesVisible !== show) {
        this.shrinesVisible = show
        for (const mesh of this.sculptures) mesh.visible = show
      }
    }
    this.renderer.info.autoReset = false
    this.renderer.info.reset()
    const study = this.museum?.visible
    if (
      study ||
      (this.diag && this.mode !== 'cut' && this.camera.position.distanceTo(this.controls.target) < 12)
    ) {
      if (!this.composer) {
        const { scene, camera, renderer } = this
        this.composer = new EffectComposer(renderer)
        this.ao = new GTAOPass(scene, camera, this.canvas.width, this.canvas.height)
        this.composer.addPass(new RenderPass(scene, camera))
        this.composer.addPass(this.ao)
        this.composer.addPass(new OutputPass())
      }
      const d = this.camera.position.distanceTo(this.controls.target)
      const r = clamp(d * Math.tan((this.camera.fov * Math.PI) / 360) * 0.47, 0.006, 0.76)
      this.ao.updateGtaoMaterial({
        radius: r,
        thickness: r * 1.15,
        distanceExponent: 1.56,
        samples: this.diag ? 32 : 16,
        scale: study ? 2.4 : 1.65,
      })
      this.ao.blendIntensity = study ? 0.93 : 0.72
      this.composer.render()
    } else this.renderer.render(this.scene, this.camera)
  }
}
