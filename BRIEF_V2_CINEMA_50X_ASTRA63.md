# V2 CINEMA UPGRADE BRIEF FOR GPT-6.3 ASTRA — 50× PHOTOREALISM, PRE-BUILT 4K/8K TEXTURE PACK, CINEMATIC CAMERA & NATIVE 9:16
## Project: **YINGXIAN · 1056 (V2 Director's Cut)**
### Repo Root: `./`

> **EXECUTIVE ORDER (READ BEFORE WRITING A SINGLE LINE OF CODE)**
> V1 proved structural authenticity (67.31 m, 54 Liao dougong types, 0 iron nails, 23.2M triangles, working Colab G4 OptiX pipeline & WebGL exhibition) and is safely preserved in `final_deliverables/` as our Jan 5 backup.
> **DO NOT overwrite `final_deliverables/` and DO NOT break `web/`!**
> Your mission in V2 is to elevate `detail='film'` (Blender Cycles 5.2.2 OptiX) to **50× higher visual fidelity** — indistinguishable from IMAX documentary / viral *Yuanmingyuan*-tier photorealistic cinematography — **with ZERO bare plastic far-views, ZERO lollipop trees, ZERO clumsy drone-on-rails camera work, and NATIVE `9:16` (`1080×1920`) + `16:9` (`1920×1080`) support.**

---

## 0. HONEST POST-MORTEM OF V1 DEFECTS (FIX EVERY SINGLE ONE)

1. **Defect #1 — Terrible Distant Environment & Lollipop Trees (`podium_and_courtyard.py`)**:
   - Outside the red courtyard wall (`r > 95 m`), V1 was an empty grey procedural noise tabletop; 490 perimeter trees used low-poly `spray()` meatball lobes; distant Hengshan mountains were 3 bald grey untextured plastic rings.
   - **V2 Fix**: Kill `spray()` completely in `film` mode and replace with **dense crossed/angled alpha-masked photographic botanical branch cards (`cypress_branch_a_rgba.png`, `cypress_branch_b_rgba.png`)**; surround `r = 105–320 m` with **260–380 instanced historical Shanxi grey-brick courtyard houses (`四合院 / 民居`)** using our new 4K `shanxi_grey_brick` + `roof_tiles_snow` textures, courtyard lanes, and bare winter trees; replace bald mountain rings with **2 concentric 360° 8K×2K panoramic matte-painting Hengshan snow-ridge cylinders (`hengshan_skyline_near_rgba.png`, `hengshan_skyline_far_rgba.png`)** seamlessly blended into a displaced 4K `shanxi_winter_ground` outer plain!
2. **Defect #2 — "RGB-Stripped Toy Plastic" Shading (`materials_cc0.py` + `interior_sanctum.py` + `cloud_render/assets.py`)**:
   - V1 threw away the real color richness of every Poly Haven texture by converting `Diffuse` to grayscale (`RGBToBW`) and multiplying it over flat hex colors from `PALETTE`; V1 NEVER downloaded Poly Haven 4K `Displacement` or `AO` maps; V1 NEVER wired `OutputMaterial.Displacement`; V1 built 1F murals out of flat colored cylinders (`_murals()`) and had zero Liao polychrome beam art (`彩画`), weathered red wall streaks/salt, or flaking antique gold-leaf metallic contrast on the Buddhas!
   - **V2 Fix**: Use our **12 pre-built, 1:1 visually QC-verified 4K/8K texture sets already sitting in `textures_v2/`** (see exact manifest table in Section 1!) + upgrade `cloud_render/assets.py` to also fetch **4K `Displacement` and `AO`** from Poly Haven CC0 for all 9 base packs; preserve real RGB diffuse detail; wire real Cycles `ShaderNodeDisplacement` (`midlevel=0.5`) on stone podium, masonry, red walls, roof tiles, bark, and outer ground!
3. **Defect #3 — Flat Overcast "Studio Grey" Lighting (`materials_cc0.py` + `build_pagoda_cycles.py`)**:
   - V1 used a weak `Strength=0.51` world HDRI with mismatched sun direction — zero dramatic low-angle winter golden dawn rim light, zero chiaroscuro shadow relief under the bracket bays, weak interior sanctum light drama.
   - **V2 Fix**: Synchronize world HDRI rotation with a strong crisp directional **14°–16° winter dawn sun** (Act 1 & Act 9: warm amber key light grazing south-east eaves + deep cool Shanxi winter sky fill in deep bracket shadows + sunlit low-lying valley mist) transitioning smoothly to **22° heroic Liao 1056 golden hour** (Acts 2–8), plus dramatic **high-contrast chiaroscuro inside 1F** (dark soot-stained timber trusses, bright backlit carved wooden lattice windows inspired by `reference_pack/photos/06_interior_buddha_statue.jpg`, sharp diagonal volumetric golden sunbeams cutting through curling incense smoke onto flaking antique gold leaf of the 11 m Buddha & 4K painted Liao wall murals, warm flickering butter-lamp bounce from the altar)!
4. **Defect #4 — Clumsy "Real-Estate Drone" Camera & Flat Pacing (`cinematography.py`)**:
   - V1 had only 3 editorial cuts across 75 s, drifting slowly on rails with awkward wide-to-macro zooms, zero telephoto architectural compression, and zero physical foreground parallax.
   - **V2 Fix**: Rewrite `cinematography.py` into **9 deliberate IMAX documentary shots (8 clean editorial cuts)** featuring **`135–150 mm` telephoto eave stacking**, **foreground frost-cypress & wooden paifang/lattice-door parallax**, rhythmic pacing contrast (5.0 s kinetic hooks vs sweeping awe holds), natural fluid-head deceleration & subtle organic lens breathing!
5. **Defect #5 — Stiff "PowerPoint" Animations (`build_pagoda_cycles.py` + `materials_cc0.py`)**:
   - V1 moved all 30 D05 bracket blocks outward simultaneously along straight radial lines and used a rigid spherical restoration mask.
   - **V2 Fix**:
     - **Authentic Sequential Liao Master-Carpenter Joinery Lock (Shot 6)**: Animate the hero D05 corner bracket pieces seating **in authentic structural order** along true mortise slide axes: Stage 1 `栌斗` base seat → Stage 2 `泥道栱 / 华栱` lower arms → Stage 3 `交互斗 / 散斗` bearings → Stage 4 `下昂` cantilevered levers locking down → Stage 5 `耍头 / 令拱 / 撩檐枋` crown cap, each with staggered ease-out micro-settle and sunlit dust/sawdust puffs synced to `WOOD` foley cues!
     - **Organic Grain-Driven Restoration (Shot 4 & Shot 9)**: Modulate the 2026 ↔ 1056 restoration boundary with 3D wood-grain / masonry noise + frost sublimation + lighting warmth evolution + mist parting (NEVER a razor-sharp geometric sphere line!).
     - **Living Atmosphere**: Depth-blurred foreground falling winter snow motes catching warm sun rim-light in exterior winter shots; visible delicate translucent incense smoke ribbons curling up through sunbeams in 1F; damped wind-bell swings; organic banking swift flock (`麻燕`).

---

## 1. PRE-BUILT & QC-VERIFIED V2 4K/8K TEXTURE LIBRARY (`textures_v2/`)

**ALL 12 bespoke 4K/8K cinema texture sets are ALREADY generated, seamless-verified (2×2 tile & periodic autocorrelation tested), alpha-decontaminated (zero white halos), and saved on disk in `./textures_v2/` with full SHA-256 checksums in `textures_v2/MANIFEST.json`.**

DO NOT regenerate or replace these files — **load them directly from `ROOT / 'textures_v2'`** (and verify integrity against `textures_v2/MANIFEST.json` inside `render_cli.py` `revision()` & `tools/check_kit.py`!):

| Asset Key | Files in `textures_v2/` | Resolution & Format | Tiling / UV Rule | Exact Architectural Target (`detail='film'`) |
|---|---|---|---|---|
| **`mural_liao`** | `mural_liao_basecolor.jpg` (sRGB), `_normal.jpg`, `_roughness.jpg`, `_disp.jpg`, `_metallic.jpg` (all Non-Color) | `3072×1536` | `clamp_xy` (1:1 panel UV `[0,1]×[0,1]`, centered Bodhisattva per bay) | **`interior_sanctum.py` `_murals()`**: Replace V1's crude stacked flat cylinders (`背光`/`莲座彩绘`) on all 6 octagonal 1F wall bays (`i in (1,2,3,5,6,7)`) with clean rectangular panel meshes (`4.65 m × 7.18 m`, `z = 1.26..8.44`) mapped directly to `[0,1]×[0,1]` with gold halo metallic gleams & plaster craquelure relief! (Keep V1 simplified geometry for `detail='web'`.) |
| **`liao_caisson_ceiling`** | `liao_caisson_ceiling_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg`, `_metallic.jpg` | `2048×2048` | `clamp_xy` (centered octagonal planar UV `[0,1]×[0,1]`) | **`interior_sanctum.py` `_caisson()`**: Apply directly onto 1F octagonal caisson ceiling coffer soffit & recessed lotus centerpiece (`z` crown plane + displacement `0.06 m`) so upward tilt in Shot 7 reveals museum-grade gilded Liao octagonal `藻井`! |
| **`polychrome_beam`** | `polychrome_beam_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg`, `_metallic.jpg` | `3072×768` | `wrap_x_clamp_y` (tile along beam length `4.8 m`, clamp V `0..1` height) | **`timber_frame.py` + `podium_and_courtyard.py`**: Exterior under-eave `阑额` / `普拍枋` friezes, interior lintels, and gate lintel panels — blend with flaking wood/plaster mask in 2026 winter (matching `reference_pack/photos/04_corner_dougong_closeup.jpg`) and heal cleanly into vivid Liao mineral pigment in 1056! |
| **`buddha_gold_patina`** | `buddha_gold_patina_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg`, `_metallic.jpg` | `2048×2048` | `wrap_xy` (`1.5 m` tile scale) | **`materials_cc0.py` (`gold`, `goldDark`, `gesso`, `bole`)**: Drive 1F 11 m Sakyamuni Buddha & 2F–4F gilded robes/lotus pedestals with real flaking-gold-over-red-bole metallic (`0.90` on gold leaf, `0.0` on exposed red clay) + satin-vs-matte roughness contrast (`0.34` vs `0.90`)! In 1056 mode, heal flaking patches smoothly into luminous newly consecrated Liao gold! |
| **`red_wall_weathered`** | `red_wall_weathered_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg` | `2048×2048` | `wrap_x_clamp_y` (`4.5 m` wide × full wall height V=`0..1` bottom→top!) | **`podium_and_courtyard.py` (`围墙`, `北墙`, `配殿` plaster walls)**: Map V strictly `0` at ground → `1` at wall top so powdery white winter salt efflorescence sits along the bottom ground edge and dark rainwater runoff streaks descend under coping tiles! Wire Cycles Displacement (`scale=0.022 m`). |
| **`roof_tiles_snow`** | `roof_tiles_snow_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg` | `2048×2048` | `wrap_xy` (mathematically periodic 4×12 tile grid, `2.4 m` tile scale) | **`podium_and_courtyard.py` (side halls, courtyard wall coping, instanced Shanxi winter town roofs) & `roof_and_spire.py` micro-detail**: Crisp barrel+pan clay tiles with mortar seams, olive lichen, and wind-packed snow tucked in concave tile troughs (desaturate/melt snow troughs cleanly in 1056 mode!). |
| **`shanxi_grey_brick`** | `shanxi_grey_brick_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg` | `2048×2048` | `wrap_xy` (mathematically periodic running-bond courses, `2.6 m` tile scale) | **`podium_and_courtyard.py` (NEW surrounding Shanxi winter town houses `r = 105–320 m`, courtyard plinth bases, masonry arches)**: Authentic Northern Shanxi charcoal-grey clay brickwork with mortar displacement (`scale=0.018 m`). |
| **`shanxi_winter_ground`** | `shanxi_winter_ground_basecolor.jpg`, `_normal.jpg`, `_roughness.jpg`, `_disp.jpg` | `2048×2048` | `wrap_xy` (`8.0 m` tile scale + multi-scale world noise breakup to kill repetition at altitude!) | **`podium_and_courtyard.py` (`院地` outside precinct wall `r > 95 m`)**: Replace flat grey procedural plane with gently undulating terrain mesh (`subdivided radial grid r = 90..950 m` with subtle Shanxi loess ridges/lanes) shaded with frozen loess + limestone pebbles + patchy snow + Displacement (`scale=0.04 m`)! |
| **`cypress_branch_a`** | `cypress_branch_a_rgba.png` (sRGB RGBA, decontaminated!), `_normal.jpg`, `_roughness.jpg`, `_translucency.jpg` | `2048×2048` | `clamp_xy` (`Alpha` → `Principled BSDF.Alpha` + `Translucent BSDF` backlit mix) | **`podium_and_courtyard.py` `tree()` & `precinct()` (`detail='film'`)**: Wide gnarled horizontal spreading ancient temple cypress bough cards! Completely replace `spray()` blobs! Add subtle dynamic upward-facing (`Normal.Z > 0.65`) winter snow dusting in 2026 that melts away in 1056! |
| **`cypress_branch_b`** | `cypress_branch_b_rgba.png` (sRGB RGBA, decontaminated!), `_normal.jpg`, `_roughness.jpg`, `_translucency.jpg` | `2048×2048` | `clamp_xy` | **`podium_and_courtyard.py` `tree()` & `precinct()` (`detail='film'`)**: Dense upright fanning cypress foliage clusters mounted in crossed/layered 3D fans on subdivided displaced ancient trunks + outer temple tree belt! |
| **`hengshan_skyline_near`** | `hengshan_skyline_near_rgba.png` (sRGB RGBA, clean sky cutout, ZERO mirror symmetry!) | `8192×2048` | `wrap_x_clamp_y` (360° open cylinder `r = 780 m`, `z = -20..240 m`) | **`podium_and_courtyard.py` `landscape()` (`detail='film'`)**: Primary 360° layered Hengshan snow-ridge panoramic matte-painting backdrop replacing V1's bald grey cones! Shade with subtle `Principled + Emission` atmospheric blend matching winter dawn / golden hour tint & distance haze (`visible_shadow = False` so it never blocks the low 14° sun!). |
| **`hengshan_skyline_far`** | `hengshan_skyline_far_rgba.png` (sRGB RGBA, cool mist-shifted distant peaks) | `4096×1024` | `wrap_x_clamp_y` (360° open cylinder `r = 1280 m`, `z = -10..380 m`) | **`podium_and_courtyard.py` `landscape()` (`detail='film'`)**: Secondary distant atmospheric Hengshan peak silhouette behind the near ridge for true aerial parallax in Shots 1, 2, 8, and 9 (`visible_shadow = False`!). |

### Also Upgrade Poly Haven CC0 Base Packs (`cloud_render/assets.py` + `materials_cc0.py`):
- Extend `cloud_render/assets.py` to download **`Displacement`** (`4k .jpg`) AND **`AO`** (`4k .jpg`) for all 9 existing Poly Haven CC0 sets (`wood`, `lacquer`, `clay`, `stone`, `paving`, `plaster`, `metal`, `bark`, `snow`) — verified live: all 9 Poly Haven slugs carry both `Displacement` and `AO` at 4K!
- In `materials_cc0.py`: **STOP converting `Diffuse` to grayscale via `RGBToBW`!** Blend real RGB diffuse chromaticity with `PALETTE` tint (`Mix` / `MULTIPLY` + subtle `Hue/Saturation` tuning) so wood grain shows warm-to-silver sun-bleaching, stone ashlar shows real mineral flecking, and bronze wind-bells show real patina verdigris & worn highlights!
- Wire `ShaderNodeDisplacement` (`Midlevel=0.5`, `Space='OBJECT'`, controlled `Scale=0.004..0.035`) to `OutputMaterial.Displacement` and set `mat.displacement_method = 'BUMP'` (fast bump-plus-normal on fine brackets) and `'BOTH'` (True Displacement + Bump on subdivided stone podium stairs, red courtyard walls, gnarled ancient cypress trunks, and outer Shanxi terrain)!

---

## 2. SURROUNDING SHANXI WINTER TOWN & FOREGROUND RICHNESS (`podium_and_courtyard.py`, `detail='film'`)

Keep `detail='web'` fast and unchanged (`verify_geometry.py --detail both` MUST PASS!).
For `detail='film'` (and Blender instancing in `build_pagoda_cycles.py` using `COLLECTION` instances so memory stays lean on G4!):
1. **Instanced Historical Shanxi Winter Town (`r = 108 m – 330 m`)**:
   - Author 5–6 compact reusable architectural house prototypes (courtyard `四合院` main hall, side wing, L-shaped shop-house, grey-brick gatehouse, walled courtyard compound) built with `shanxi_grey_brick` walls, dark timber lintels/lattice windows, pitched grey tiled roofs (`roof_tiles_snow`), roof ridges, and tiny brick chimneys.
   - Instance ~260–340 compounds cleanly around the temple precinct along a subtle historical grid of narrow snow-dusted lanes (`东/西/北街` + open ceremonial approach avenue south of the Paifang gate so Shot 1 & Shot 9 keep unobstructed axial sightlines!). Use Blender Collection Instancing so 300+ houses cost `< 100 MB` VRAM!
2. **Real Ancient Cypresses & Forecourt Detail**:
   - Every courtyard hero cypress (12 foreground/midground ancient trees, especially framing Shot 1 left/right near `y = -62..-42`) gets: subdivided gnarled trunk with `bark` 4K displacement + twisting roots gripping stone curbs + 45–80 angled/crossed botanical cards (`cypress_branch_a` & `cypress_branch_b`) oriented outward with natural droop & variation (ZERO `spray()` blobs in `film` mode!).
   - Replace the 490 outer lollipop perimeter trees with **instanced botanical cypress/poplar card clusters** (180–260 varied instances integrated into the town lanes and temple perimeter, `visible_shadow=True` with clean alpha transparency!).
3. **Temple Courtyard Storytelling Props (`detail='film'`)**:
   - Upgrade the 7 side halls (`配殿`) with real `red_wall_weathered` walls, carved wooden lattice doors/windows (`隔扇`), `polychrome_beam` under-eave friezes, and `roof_tiles_snow` roofs with subtle icicle tips along shaded north eaves!
   - Add carved stone incense burner (`香炉`) on the south axial approach, snow drifts nestled naturally along stone step corners (`踏跺`) and plinth bases, and subtle carved timber detailing on the Paifang (`浮图宝刹` gate) so Shot 1 can glide dramatically past both frost-rimmed cypress needles and the wooden gate frame!

---

## 3. DUAL-ASPECT NATIVE CINEMATOGRAPHY (`16:9` LANDSCAPE + `9:16` VERTICAL)

Yingxian Pagoda's aspect ratio is **`2.22:1` (`67.31 m / 30.27 m`)** — naturally iconic in vertical `9:16`! **NEVER crop 16:9 to 9:16!**
1. **CLI & Validation (`src/blender/render_cli.py` + `tools/check_kit.py`)**:
   - Add `--aspect` flag (`choices=('16x9', '9x16')`, default `'16x9'`) to `render_cli.py`.
   - Update `resolution()` to accept BOTH `16:9` (e.g., `1920x1080`, `2560x1440`, `960x540`, `1080p`) AND `9:16` (e.g., `1080x1920`, `1440x2560`, `540x960`, `1080v` or `--aspect 9x16 --res 1080x1920`). Include `aspect` in `settings.json` params!
   - In `build_pagoda_cycles.py` `place_camera()`: set `sensor_fit = 'HORIZONTAL'` (`sensor_width = 36`) for `16x9`, and **`sensor_fit = 'VERTICAL'` (`sensor_height = 36`, or calibrated vertical framing keys in `cinematography.py`)** for `9x16`, AND adapt end-title font scale & vertical placement cleanly so titles stay centered and legible inside mobile `9:16` safe margins!
2. **Native Vertical Framing Keys (`cinematography.py`)**:
   - `timeline(anchors, aspect='16x9')`: shares the EXACT same 1,800-frame clock (`75.0 s @ 24 fps`), same 8 editorial cut frames, same sound cues (`audio/cues.json`), same joinery/bell/restoration animation timing — while adjusting camera distance/focal length/tilt per shot in `aspect='9x16'` so the full 67.31 m pagoda fills 80–88% of phone height from stone terrace to iron spire, 11 m Buddha fills the full vertical frame in Shot 7, vertical plaques (`释迦塔`) & stacked 6-eave telephoto tilt fill every pixel cleanly!
3. **High-Velocity 45–50 s Vertical Social Cut Manifest (`cloud_render/short45_edl.json`)**:
   - Export a machine-readable EDL JSON (`cloud_render/short45_edl.json`) listing exact frame intervals + audio segment trim timestamps to assemble a punchy **48 s social edit** (hook right on Shot 2 telephoto eave sweep → Shot 1 cypress reveal → Shot 3–4 restoration surge → Shot 6 sequential joinery lock → Shot 7 11 m Buddha & murals → Shot 8 spire crest → Shot 9 snow return) directly on G4 from the same rendered `9x16` frames with zero re-rendering!

---

## 4. UPGRADED 9-SHOT IMAX DIRECTORIAL SHOT LIST (75.0 s · 1,800 FRAMES · 8 EDITORIAL CUTS)

Replace V1's sluggish 3-cut drone rail with rhythmic, purposeful IMAX cinematography (natural fluid-head easing + subtle handheld/wind micro-breathing `±1.5–4 mm`, NEVER mechanical linear splines!). **Keep the exact `TEMPLE`, `WIND_BELLS`, `WOOD`, and `STEPS` cue sync consistent (update `audio/cues.json` & re-verify audio sync if any cue frame shifts, or align shots cleanly to existing musical beats!)**:

1. **Shot 1 (`F001–F120`, 5.0 s) — Frost Cypress & Paifang Parallax Reveal (`70–85 mm`)**:
   - Low eye-level lateral truck gliding behind frost-dusted gnarled cypress boughs (`cypress_branch_a/b` in shallow foreground bokeh) and through the silhouette of the wooden `浮图宝刹` Paifang gate, unveiling the full 67.31 m pagoda catching low 14° golden winter dawn light against drifting valley mist and layered snowy Hengshan peaks. Deep temple bell strikes at `F022`.
2. **Shot 2 (`F121–F240`, 5.0 s) — Telephoto Stacked-Eave Compression (`145 mm`)**:
   - Sharp editorial cut! Low-angle `145 mm` telephoto upward tilt compressing all 6 upturned corner eaves, stacked carved rafters, corroded swaying bronze wind-bells, and wheeling `麻燕` swifts tightly against sunlit winter peaks & clouds!
3. **Shot 3 (`F241–F360`, 5.0 s) — Tactile Frost-to-Mortise Macro (`85 mm, f/2.8`)**:
   - Crisp cut to intimate macro tracking across frost-crusted elm end-grain, weathered under-eave `polychrome_beam` pigment, and a 1.92 mm mortise shadow seam on hero bracket D05 while a foreground bronze wind-bell drifts softly in warm golden bokeh.
4. **Shot 4 (`F361–F504`, 6.0 s) — Organic 970-Year Restoration Surge (`55 mm → 35 mm`)**:
   - Seamless continuation pulling back from the D05 joint as frost sublimates into sunlit vapor, cracks & peeling mineral lacquer heal organically along wood-grain masks (`2026 → 1056`), sun climbs/warms to heroic 22° golden hour, unveiling newly glowing Liao `彩画` polychrome beams and red lacquered columns.
5. **Shot 5 (`F505–F684`, 7.5 s) — Dramatic Architectural Section Reveal (`40 mm`)**:
   - Crisp editorial cut to monumental 3/4 elevation as the 120° south cutaway opens smoothly with dark cedar architectural section caps, exposing the 4 hidden structural diagonal-truss mezzanine floors (`暗层斜戗`) and sunlit interior Buddha sanctuaries in dramatic side-raking golden light.
6. **Shot 6 (`F685–F888`, 8.5 s) — Master-Carpenter Sequential Joinery Lock (`65 mm`)**:
   - Cut tight to the isolated hero D05 7-tier corner bracket! Pieces start hovered along their true mortise-and-tenon assembly axes, then **seat sequentially in authentic Liao carpentry order** (`栌斗` → `泥道栱/华栱` → `交互斗/散斗` → `下昂` → `耍头/令拱`), each click damped cleanly with tiny sunlit wood-dust motes synced to crisp wooden impact foley!
7. **Shot 7 (`F889–F1128`, 10.0 s) — Threshold to the 11 m Sanctuary (`35 mm → 22 mm`)**:
   - Cut to eye-level slow glide passing right through backlit carved wooden lattice doors (`隔扇` foreground parallax!) into the hushed, dramatic chiaroscuro 1F sanctum: diagonal volumetric golden dust-mote sunbeams slicing across curling translucent incense smoke onto the 11 m Sakyamuni Buddha (gleaming antique gold leaf over matte red bole clay!), flanked by our 4K `mural_liao` Bodhisattva wall frescoes, tilting slowly up into the gilded 4K `liao_caisson_ceiling` (`八角藻井`) as the deep temple bell resonates (`F1127`).
8. **Shot 8 (`F1129–F1392`, 11.0 s) — High-Velocity Eave, Plaque & Spire Ascent (`60 mm` + `110 mm`, 1 energetic match-cut at `F1260`)**:
   - Dynamic upward ascent skimming close past carved weathered plaques (`释迦塔` → `天下奇观` → `峻极神工`), snow-free 1056 upturned roof corners and chiming wind-bells, match-cutting at `F1260` to a `110 mm` telephoto crest over the octagonal tile roof straight to the filigree iron spire (`塔刹`) and 8 taut iron chains glistening against sunlit winter clouds.
9. **Shot 9 (`F1393–F1800`, 17.0 s) — Monumental Retreat over Shanxi Winter Town & Time Return (`35 mm → 55 mm`)**:
   - Sweeping aerial retreat over the snow-dusted historical Shanxi grey-brick town roofs (`四合院`), ancient temple courtyard cypresses, and 360° layered snowy Hengshan peaks as 1056 golden warmth gently weathers back into 2026 winter dawn stillness, soft snow bokeh drifting past the lens, clean end-title fade (`YINGXIAN · 1056` / `Built with GPT-6.3 Astra · 12 Days of Astra`).

---

## 5. DIAGNOSTIC LOOKDEV STILLS & PERFORMANCE GUARDRAILS FOR COLAB G4

1. **8-Frame Diagnostic V2 LookDev Set (`STILLS_V2`)**:
   Update `STILLS` (or `STILLS_V2`) to cover ALL critical visual gates for BOTH `--aspect 16x9` and `--aspect 9x16`:
   - `F048` (Shot 1: foreground frost cypress + Paifang parallax + pagoda + Hengshan peaks)
   - `F180` (Shot 2: 145 mm telephoto stacked eaves + wind-bells + swifts + mountain backdrop)
   - `F310` (Shot 3: close-up D05 frost wood grain + under-eave `polychrome_beam` + bokeh bell)
   - `F445` (Shot 4: active grain-driven 2026→1056 restoration wave across beams)
   - `F610` (Shot 5: 120° cutaway revealing 4 dark truss mezzanine floors + side sunlight)
   - `F780` (Shot 6: mid-assembly sequential D05 Liao joinery lock)
   - `F1040` (Shot 7: 1F sanctum 11 m Buddha flaking gold + 4K `mural_liao` + sunbeams + incense + `liao_caisson_ceiling` tilt)
   - `F1680` (Shot 9: wide aerial retreat over Shanxi winter grey-brick town + weathered red courtyard wall + 8K layered Hengshan peaks)
2. **G4 Render Speed & Memory Guardrails**:
   - Keep Cycles OptiX fast on RTX PRO 6000 Blackwell (`max_bounces=6`, `diffuse_bounces=3`, `glossy_bounces=3`, `volume_bounces=0`, `transparent_max_bounces=220` for alpha foliage cards + cutaway, `adaptive_threshold=0.020`, `64 samples` @ 1080p, `use_persistent_data=True`, `sample_clamp_indirect=10.0`).
   - Use **Blender Collection Instancing** for all 54 dougong types, all 260+ Shanxi town houses, and all repeated cypress trees so 4 parallel strided Blender workers stay well under `45 GB / 96 GB VRAM` and average `≤ 18 s/frame`!
   - Update `cloud_render/lookdev_v2.sh` (renders `STILLS_V2` in BOTH `16x9` and `9x16` + builds `<600 KB` JPEG contact sheets + 1:1 crops via `make_tiny_previews.py` — NEVER dump raw PNGs over VPS!) and `cloud_render/run_final_v2.sh` (4-worker strided render supporting `--aspect 16x9` and `--aspect 9x16`, writing strictly to `cloud_render/output/v2_final_16x9/` & `v2_final_9x16/`, NEVER touching `final_deliverables/`!).

---

## 6. VERIFICATION CHECKLIST BEFORE DECLARING PHASE A V2 COMPLETE

Before finishing your autonomous session, verify ALL of the following locally (macOS, no Blender required):
1. `.venv/bin/python -m src.geometry_kernel.verify_geometry --detail both` → **PASS** (`0` disconnected envelopes, `0` bracket/column clashes, `0` bad prototypes).
2. `.venv/bin/python tools/check_kit.py` → **PASS** (including updated negative controls for BOTH `16:9` and `9:16` resolutions, `textures_v2/MANIFEST.json` verification, and executable permissions `chmod +x` on all `cloud_render/*.sh`).
3. `.venv/bin/python src/blender/render_cli.py --mode lookdev --aspect 16x9 --dry-run` AND `--mode lookdev --aspect 9x16 --res 1080x1920 --dry-run` AND `--mode final --aspect 9x16 --res 1080x1920 --dry-run` → ALL **PASS**.
4. Verify `audio/cues.json` and `audio/render_audio.py` still align cleanly with the new 9-shot cut frames (if cue frames updated, re-render & verify `audio/yingxian_master.wav` stays `-14.0 LUFS` / `-1.5 dBTP` / exact `75.000 s`).
5. Package clean G4 V2 handoff bundle `handoff/Yingxian1056-G4-V2.zip` (including `src/`, `cloud_render/`, `textures_v2/*.jpg`, `textures_v2/*.png`, `textures_v2/MANIFEST.json`, `audio/`, `reference_pack/`, `docs/dougong_54_catalog.json`, `web/public/assets/signs/`, **EXCLUDING `textures_v2/raw/`, `textures_v2/qc/`, `final_deliverables/`, `.venv/`, `web/node_modules/`** to keep upload lean for VPS bandwidth!).
6. Report concise diff summary, exact V2 geometry/instance counts, `STILLS_V2` frame list, and `Yingxian1056-G4-V2.zip` size so Phase B Colab G4 LookDev Gate can start immediately!
