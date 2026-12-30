# YINGXIAN · 1056 (`应县木塔 · 佛宫寺释迦塔`) — V4.0 Award-Winning Director Bible

> **Mandate (达哥 V4.0 Creative Standard)**:
> 1. **Digital Yuanmingyuan (`数字圆明园`) Tactile Patina & Snow Glaze**: Eliminate flat uniform CGI wood and dry grey cement tiles — achieve 970-year weathered Hengshan larch/elm grain, charred under-eave soot, worn oxblood lacquer chamfers, wet dark-slate charcoal tiles vs crisp snow troughs, and basal stone salt/moss patina.
> 2. **Kyoto *In'ei Raisan* (`日本古建筑阴翳光影`) × *Black Myth: Wukong* (`黑神话：悟空`) Chiaroscuro**: Replace polite midday ambient fill (~2.5:1 ratio) with dramatic **8:1–10:1 sunlight-to-shadow contrast**, cross-raking golden winter sun, deep Prussian-indigo shadow bays, golden edge-rim silhouettes, and AgX filmic split-tone color grading.
> 3. **10× Retention Hook & Double-Down Architectural Disassembly (`拆解`)**: Grab viewers in the first **3.0 seconds** visually and verbally; make **Shot 5 (`外五内九` 120° Cutaway)** spotlight the **4 hidden diagonal truss rings (`暗层斜撑环`)** in glowing 3D relief; make **Shot 6 (`黑神话暗房` 57-Piece D05 Dougong)** showcase weightless exploded suspension + snap-locking + a **visible `1.92 mm` seismic damping wave** (`F862–F887`).
> 4. **Museum & Contest Packaging (`表面工作和包装做足 + 单独拎出来加分`)**: Frame our hardest engineering feats (`25,946,062 procedural tris`, `100% Python/Cycles code, 0 AI video`, `0 iron nails`, `54 dougong types / 480 sets`, `1.92 mm clearance`, `outer-5 inner-9`, `40+ earthquakes & 200+ artillery hits`) in razor-sharp museum blueprint callouts for both **Domestic Cultural-Tourism (`cn_award`)** and **OpenAI × YC (`yc_showcase`)**.

---

## 0. Brutal Visual & Storytelling Audit of V3.7 (`v37_verify_16x9.jpg` / `v37_verify_9x16.jpg`)

| Dimension | What Still Feels Polite / Flat / Under-Sold in V3.7 | V4.0 Award-Winning Fix |
| :--- | :--- | :--- |
| **World Sky & Exterior Fill** | `environment()` `lit_str` (`0.28 -> 0.44`) + `Blue bounce` (`620 W`) floods shadow sides with milky beige-grey light (~2.5:1 contrast); `cam_str` (`0.78 -> 1.05`) washes out daytime sky (`F0048`, `F0610`); sun azimuth (`-19° -> -33°`) is too frontal on the South facade. | Cut `lit_str` by **52%** (`0.13 -> 0.21`, dusk `0.095`), cut `Blue bounce` (`620 W -> 190 W`), shift sun `25°` further East (`-42° -> -54°`) for razor-sharp 3/4 cross-raking chiaroscuro, and add a `1,450 W` golden back-rim (`Old lacquer rim`). |
| **Timber & Roof Shaders** | `F0310 / F0420 / F0780 / F1193` wood (`Value 1.06`, `fresh_col`) reads like **fresh peach/terracotta furniture**; zero under-eave soot (`檐下烟炱`); roof tiles (`#383b40`, `roughness 0.55–0.64`) look like dry grey chalk; foreground snow (`d=3.8m, r=0.0175m`) creates giant blurry white Tic-Tac pills (`F0048`). | Desaturate & deepen wood to **aged Shanxi walnut-umber & weathered oxblood** (`Value 0.78`), add `up < 0.22` charred eave soot + `Pointiness` edge rub + `Coat` tung-oil grazing sheen; drop tiles to **wet obsidian-slate (`#1e2228`, `roughness 0.28–0.40`)** vs crisp `#eff5fc` snow troughs; push near-snow to `d >= 6.2m, r <= 0.0088m`. |
| **Shot 5 & 6 Disassembly (`拆解`)** | **Shot 5 (`F0610/F0684`)**: Cutaway opens late (`F590`), `'Cut face wood'` is near-black `(0.055,0.024,0.011)`, and the **4 hidden diagonal truss rings (`暗层斜撑环`)** vanish in shadow while bright outside snow steals focus. **Shot 6 (`F0780`)**: Flat frontal brown-room lighting; pieces sit **100% frozen still for 35 frames (`F853–F888`)** during the earthquake line! | **Shot 5**: Open slice by `F556` (+34f hold!), warm architectural heartwood cut-caps + `3,600 W` copper-amber radial truss spotlights lighting all 4 hidden truss rings! **Shot 6**: *Black Myth* obsidian void + `520 W` copper back-rim + `3,800 W` overhead volumetric shaft + zero-gravity hover breathing + **gate-safe `1.92 mm` seismic shear wave (`F862–F887`)** with friction sawdust puff! |
| **First 3s Hook & Packaging** | `0.28s` narration (*"公元 1056 年，山西应县……"*) is a slow encyclopedia intro; only 4 plain 2-line tags in `cn_award`; **zero** engineering callouts for YC judges (`25.9M tris / 0 nails / 40+ quakes` invisible without reading markdown!). | **0.24s Paradox Hook**: *"没有一颗铁钉，凭什么扛过四十场强震，和两百发炮弹？"* paired with a low-angle `z=1.45m` dynamic surge; upgrade PIL cards to **Museum Blueprint L-Bracket Plaques** (6 cards + `25,946,062 面纯代码` end badge in `cn_award`, plus new English `--edition yc_showcase`!). |

---

## 1. Handoff for `@shader-patina`
**Owned Files**: `src/blender/materials_cc0.py`, `tools/build_textures_v2.py`, `textures_v2/`

### 1.1 Hard Gate Invariants (Verify Before Posting `[done]`)
1. **ZERO (`0`) Animated Nodes on Displacement**: `wave`, `winter`, `pano_warm`, `pano_dusk`, `dusk_power`, and `l_power` come from keyframed `Value` (`g.control(...)`) nodes. **NEVER wire any animated socket into `height` or `Displacement.inputs['Height' / 'Scale']`** across all 138 material variants (preserves 2× persistent OptiX BVH speed on G4!).
2. **Exact Displacement Scale Contract (`tools/check_shaders_v2.py` L154)**: When `asset` is non-null, `dis.inputs['Scale'].default_value` MUST remain `0.004 if micro else DISPLACEMENT[asset]`.
3. **100% Map Reachability & Manifest Integrity**: `tools/check_shaders_v2.py` must pass (`54/54` V2 maps & `41/41` CC0 maps reaching output). If `tools/build_textures_v2.py` modifies any map in `textures_v2/`, let it rewrite `textures_v2/MANIFEST.json` so `checked_files()` SHA-256 & byte-length checks pass 100%.

### 1.2 Kyoto *In'ei Raisan* World Sky & Panorama Grading (`materials_cc0.py`)
- **`environment(scene)` (`L880–927`)**:
  - `day_tint`: `g.mix(day, rgba('5e8fd4'), rgba('ffd494'))` *(deeper cold Prussian winter dawn -> richer golden-amber sunbreak; replaces `'7fb0eb' / 'ffe0ae'`)*.
  - `twilight_tint`: `g.mix(g.math('POWER', horizon_band, 2.3), rgba('102247'), rgba('d4723c'))` *(deep Kyoto obsidian-indigo zenith + warm WSW sunset ember band; replaces `'1c3566' / 'c97848'`)*.
  - `lit_str` *(diffuse world shadow fill — #1 chiaroscuro lever)*:
    - Replace `g.lerp(dusk, g.lerp(day, 0.28, 0.44), 0.18)` with **`g.lerp(dusk, g.lerp(day, 0.13, 0.21), 0.095)`** (multiplied by `indoor_dim`, keeping `685..1128` at `0.03`). Drops ambient shadow wash by >50% so deep eaves hold velvety shadow!
  - `cam_str` *(camera-visible sky dome)*:
    - Replace `g.lerp(dusk, g.lerp(day, 0.78, 1.05), 0.34)` with **`g.lerp(dusk, g.lerp(day, 0.54, 0.72), 0.24)`** so snow ridges, spindrift, and the iron spire pop cleanly against a rich winter sky.
- **Hengshan Panoramas (`asset in PANORAMAS`, `L454–489`)**:
  - `day_mist`: `g.mix(pano_warm, rgba('6d87a6'), rgba('b8aa98'))`; `mist` dusk target: `rgba('192a45')`.
  - `mtn_val`: `g.lerp(pano_dusk, 0.68 if far else 0.78, 0.32 if far else 0.40)`.
  - `emit_str`: `g.lerp(pano_dusk, 0.36 if far else 0.48, 0.14 if far else 0.20)` *(eliminates flat bright-grey mountain wallpaper in `F0048` & `F0610`)*.

### 1.3 970-Year Weathered Shanxi Timber, Eave Soot & Tung-Oil Sheen (`surface()` Wood/Lacquer)
- **Kill Salmon/Peach Wood (`L557–576`)**:
  - In `'Scanned chroma'`: change `wood` `Saturation` `0.64 -> 0.50`, `Value` `1.06 -> 0.80`.
  - For `wood and key in ('elm', 'elmLight', 'elmRed', 'timber', 'timberGrey', 'timberDark')`:
    - Deepen `old_col = g.mix(0.35, rgba(old), rgba('2e1f16'))`.
    - Deepen `fresh_col`: for `key in ('elmRed',)` use `g.mix(0.58, rgba(new), rgba('541f18'))` (aged Liao oxblood); for `('elm', 'elmLight', 'timber', 'timberGrey', 'timberDark')` use `g.mix(0.62, rgba(new), rgba('4c2f1d'))` (aged Hengshan larch / dark walnut — **zero peach-orange**!).
  - For exterior `key in ('lacquer', 'red') and not indoor`: tint `fresh_col` `0.45` toward deep imperial oxblood-cinnabar `rgba('5a1c15')` (`old_col` toward `rgba('3d1712')`).
- **Under-Eave Soot & Sheltered Shadow Patina (`檐下烟炱`, `not indoor and wood`)**:
  - Compute `soot_up = M('MULTIPLY', M('SUBTRACT', 0.22, up), 2.3, True)` (activates on downward/sheltered eave undersides `up < 0.22`), modulated by `soot_n = M('ADD', 0.65, M('MULTIPLY', g.noise(pos, 1.85, 4), 0.35))`.
  - Mix `color` toward charred soot-umber `rgba('1b110b')` by `M('MULTIPLY', M('MULTIPLY', soot_up, soot_n), 0.24 if hero else 0.44)` *(keeps `hero` D05 darkroom timber rich and readable while giving exterior eaves deep *Black Myth* overhang darkness!)*.
- **Chamfer Edge Wear & Tight Crevice AO (`Pointiness` + `AmbientOcclusion`)**:
  - On `wood and not asset`: use `pt = geo.outputs['Pointiness']` -> `edge_rub = M('MULTIPLY', M('SUBTRACT', pt, 0.518), 15.0, True)` × `g.noise(g.vec('MULTIPLY', grain_uv, (4.0, 18.0, 1.0)), 6.0, 3)`:
    - Subtly rub `color` (`0.26` weight) toward dry oxidized heartwood `rgba('7d5c41')` on worn arrises, and drop `roughness` on rubbed edges by `-0.10`.
  - In `'Tight contacts'` `AmbientOcclusion` (`L789–793`): increase `Distance: 0.065 -> 0.090`, `samples: 5 if hero else 3`, lower floor `0.30 -> 0.18`, and raise multiply factor `0.46 -> 0.58` so mortise pockets hold deep *In'ei* shadow.
- **Aged Tung-Oil Grazing Specular Sheen**:
  - Set `wood` base `roughness = g.lerp(0.66, max(0.46, rough - 0.14), base['Rough'])` (range `0.48–0.72` along grain instead of flat `0.86` clay), and feed `BsdfPrincipled` `'Coat Weight': 0.20 if (hero or key in ('lacquer', 'red', 'elmRed')) else 0.14`, `'Coat Roughness': 0.36` (verify Blender 5.2 socket names `'Coat Weight'` / `'Coat Roughness'` with `hasattr`/`in bs.inputs` guard so `check_shaders_v2.py` mock `Ports` also passes cleanly!).

### 1.4 Wet Dark-Slate Roof Tiles vs Crisp Snow Glaze + Stone Moss/Salt + Museum Metals
- **Hero Pagoda Micro-Tiles (`asset == 'roof_tiles_snow' and micro`, `L654–685`)**:
  - `tileDark` (convex barrel tiles): drop `HueSaturation` `Value: 0.52 -> 0.32`, `Saturation: 0.25 -> 0.18`; blend `0.78` with wet charcoal-slate `rgba('1e2228')`; lower bare-tile `roughness` from `lerp(0.45, 0.62)` to **`g.lerp(0.28, 0.40, roughness)`** (frost-wet specular glaze catching cold sky & golden sun rims!) transitioning to `0.86` on `rime_amt` (`rgba('edf4fc')`).
  - `tile` / `tileLight` (concave pan valleys): drop bare pan tile to `Value: 0.34`, `rgba('22262c')`, bare `roughness` `g.lerp(0.30, 0.42, roughness)` vs boosted bright snow ribbon `rgba('eff5fc')` (`snow_ribbon` weight `g.lerp(wave, 0.86, 0.70)`, snow `roughness 0.85`).
- **Town Compound Snow Roofs (`asset == 'roof_tiles_snow' and not micro` + `tools/build_textures_v2.py`)**:
  - In `materials_cc0.py` (and/or `build_textures_v2.py` `roof_tiles_snow` builder): darken exposed charcoal tile ribs by `0.72×` (`roughness 0.30–0.42`) while keeping snow troughs crisp `0.88–0.94` (`roughness 0.84`) so Shot 5 & Shot 9 aerial snow roofs exhibit *Digital Yuanmingyuan* high-contrast black-rib / white-snow calligraphy.
- **Basal Stone Moisture, Salt Efflorescence (`返碱`) & Dormant Winter Moss (`not indoor and kind == 'stone'`)**:
  - Using world `z_w = g.inputs(g.node('SeparateXYZ'), {0: pos}).outputs['Z']`:
    - Capillary damp base (`0 <= z_w <= 0.75m`): darken `color` by `×0.70` and lower `roughness` by `-0.14`.
    - Salt efflorescence band (`0.55 <= z_w <= 1.25m`): wavy `noise(pos, 2.6, 5)` mask mixing `0.20` chalky mineral salt `rgba('cfc9be')`.
    - Sheltered winter moss/lichen (`z_w <= 2.4m` and `up > 0.25` and `base['AO'] < 0.62`): `0.22` mix toward muted olive-lichen `rgba('3a4430')`.
- **11m Wrought-Iron Spire & Bronze Hardware + Twilight Windows**:
  - `key == 'iron'`: boost `metal = 0.86` (from `0.68`), lower `roughness = g.lerp(0.30, 0.45, base['Rough'])`, base `rgba('181a1e')` + `0.24` warm oxidized rust-bronze `rgba('3d2718')` in `1 - base['AO']` recesses so the spire gleams with metallic rim highlights in Shots 2 & 8.
  - `key in ('bronze', 'copper')`: `metal = 0.88`, `roughness = g.lerp(0.26, 0.38, base['Rough'])` + `0.18` antique verdigris `rgba('3b594e')` in `1 - base['AO']`.
  - `key == 'windowGlow'` (`L801–819`): warm emission color to deep oiled-paper candle-amber `(1.0, 0.42, 0.09, 1.0)`, peak `dusk_power` at `11.5` (`F1680..1800`), modulated by subtle paper grain `M('ADD', 0.76, M('MULTIPLY', g.noise(g.vec('MULTIPLY', uv, (14.0, 14.0, 1.0)), 3.0, 3), 0.34))`.

---

## 2. Handoff for `@disassembly-cine`
**Owned Files**: `src/blender/build_pagoda_cycles.py`, `src/blender/cinematography.py`, `src/geometry_kernel/section.py` *(Note: D05 kinematics `COURSES`, `LOCKS`, `STAGE_Z`, and `travel()` live directly in `src/blender/cinematography.py` L390–423 — edit them in place rather than creating unimported files!)*

### 2.1 Hard Gate Invariants (`tools/camera_gate.py`, `tools/check_assembly_v2.py`, `tools/check_kit.py`)
1. **Timeline & Lens Locks**: Keep `LAST = 1800`, `ACTS` (exact 9 frame intervals), `CUTS` (`121,241,361,505,685,889,1129,1393`), `MATCH = 1260`, `SEATS = (716, 740, 764, 805, 850)`, `STILLS = (48, 180, 310, 445, 610, 780, 1040, 1680)`, and per-shot locked lenses (`85, 105, 85, 50, 38, 65, 18/24, 60->110, 50`) 100% unchanged!
2. **Framing & Margin Locks (`camera_gate.py`)**:
   - Shots `1, 5, 9`: entire tower (`terrace` base `a[1]` to `67.31m` spire `b[1]`) must satisfy `0 < a[1] < b[1] < 1`, spire center `|b[0] - 0.5| < 0.04`, AND in `9x16` **`0.78 <= fill_measured <= 0.89`** *(remember: real `terrace` steps measure ~2.6% taller than `full_frame()`'s nominal `fill` parameter, so keep `9x16` `full_frame(..., fill=...)` `<= 0.856`!)*.
   - Shot `2` (`F240`): `0.25 < spire_xy[0] < 0.75` and `0.45 < spire_xy[1] < 0.96`.
   - Shot `3` (`F241–360`): `2.8 <= aperture <= 5.6`.
   - Shot `5`: `keys[609].wedge == 1` (`SECTION_KEYS <= 0` at `F610`) and `keys[684].wedge == 0` (`SECTION_KEYS == 21.0` at `F685`).
   - Shot `6` (`F685–888`): all 57 D05 vertices across `range(685, 889, 4)` must project inside `0 <= x, y <= 1`, and camera `stage_dist > 0.30m`.
   - Shot `8`: `F1148->sign2`, `F1193->sign4`, `F1233->sign5` centers inside `(0.44, 0.56)` in X & Y; `dist(keys[1258].aim, keys[1259].aim) < 1e-6`.
3. **D05 Assembly Gate Locks (`camera_gate.py` L138–143 & `check_assembly_v2.py` L31–51)**:
   - At `f == seat`: `travel(part, hero, seat) == (0.0, 0.0, STAGE_Z)`.
   - For `f in range(seat - 13, seat + 12)`: `delta[:2] == (0.0, 0.0)` and `delta[2] >= STAGE_Z`.
   - For ALL `f in range(685, 889)`: `moves[i][2] >= STAGE_Z` AND `_pair(...) != 2` (zero mesh penetration!).
   - At `f == 888`: `travel(part, hero, 888) == (0.0, 0.0, STAGE_Z)` for all 57 parts!

### 2.2 10× Visual Hook Camera Drama & Cross-Raking Sun (`cinematography.py`)
1. **3/4 Cross-Raking Chiaroscuro Sun Path (`sun_angles(frame)`, `L374–384`)**:
   - Shift solar azimuth Eastward so sunlight slices across the octagonal eaves at a dramatic 3/4 raking angle instead of flat frontal illumination:
     - `day_az = -42.0 - 12.0 * warm` *(Dawn `-42.0°` -> Golden Sunbreak `-54.0°`; replaces `-19.0° -> -33.0°`)*.
     - `day_alt = 9.4 + 6.4 * warm` *(Dawn `9.4°` low winter raker -> Golden `15.8°`; replaces `11.2° -> 18.5°`)*.
     - Dusk (`dusk=1`): `az = -158.0°`, `alt = 3.2°` (fiery low WSW sunset rim).
2. **Shot 1 (`F0001–F0120`, 85mm) — 3-Second Black-Myth Monumental Low-Angle Surge**:
   - Drop starting camera elevation closer to the snow-swept ceremonial axis (`z = 1.48m -> 2.22m -> 3.18m`) and double the forward dolly push (`fill` expansion) past the glowing Mountain Gate lanterns:
     - `16x9`: `reveal(1, -3.8, 1.48, 85, 0.762, 4.0, bias=0.45)` -> `reveal(60, -0.9, 2.22, 85, 0.822, 4.5, bias=0.35)` -> `reveal(120, 1.8, 3.18, 85, 0.872, 5.2, bias=0.25)`.
     - `9x16`: `reveal(1, -2.8, 1.48, 85, 0.788, 4.0, bias=0.45)` -> `reveal(60, -0.6, 2.22, 85, 0.824, 4.5, bias=0.35)` -> `reveal(120, 1.5, 3.18, 85, 0.854, 5.2, bias=0.25)` *(measured `tower_percent` stays ~`81.4% -> 88.1%`, safely inside `[78%, 89%]`!)*.
3. **Shots 2, 3 & 5 Kinetic Upgrades**:
   - **Shot 2 (`F0121–F0240`, 105mm)**: Start lower (`z = 7.8m`, `aim_z = 15.6m`) for stronger upward architectural parallax past the corner wind-bells before arriving at the identical clean centered spire framing at `F240`.
   - **Shot 3 (`F0241–F0360`, 85mm macro)**: Open aperture on close macro keyframes (`F310..F360`) from `5.0 / 5.6` to **`3.4 / 3.8`** (inside `[2.8, 5.6]`) for shallower Leica macro DOF isolating the `1.92 mm` mortise seam.
   - **Shot 5 (`F0505–F0684`, 38mm cutaway)**:
     - Accelerate `SECTION_KEYS` (`L74`): `((1, 21.0), (505, 21.0), (556, 0.0), (684, 0.0), (685, 21.0), (LAST, 21.0))` *(slices wide open in **2.1s** instead of 3.5s, giving **5.33s** of full open 9-tier inspection! Also update `visible_during(..., 556, 684)` for `'Section ' + name` caps in `build_pagoda_cycles.py` L1585!)*.
     - Heroic low-elevation arc (`z = 14.8m -> 21.2m`) with fuller `16:9` presence (`fill: 0.820 -> 0.865 -> 0.875 -> 0.845`; `9x16` keep `0.822 -> 0.842 -> 0.852 -> 0.832` so `tower_percent <= 88.5%`).

### 2.3 Double-Down Spectacle on Shot 5 (`外五内九` Hidden Truss Rings) & Shot 6 (`黑神话暗房` + `1.92 mm` Seismic Wave)
1. **Shot 5 (`F0505–F0684`) — Illuminate the 4 Hidden Diagonal Truss Rings (`暗层斜撑环`) (`build_pagoda_cycles.py`)**:
   - **Architectural Blueprint Cut-Plane Caps (`L1576–1585`)**: Upgrade `'Cut face wood'` from pitch-black `(0.055, 0.024, 0.011)` to **warm museum-section heartwood-ochre**: `Base Color: (0.28, 0.12, 0.042, 1.0)`, `Roughness: 0.58`, PLUS subtle `'Emission Color': (1.0, 0.54, 0.18, 1.0), 'Emission Strength': 0.24` (and `'Cut face clay'` to `(0.15, 0.16, 0.18, 1.0)`), `visible_during(..., 556, 684)`. Every sliced column, beam, and diagonal strut now reads crisply like a museum section model!
   - **4 Hidden Mezzanine Truss Ring Spotlights (`L732–745`)**:
     - Boost `Cutaway truss mezzanine {tz}` (`tz in (17.6, 28.5, 38.4, 47.6)`) from `1400 W` to **`3,600 W`**, warm copper-amber `(1.0, 0.56, 0.18)`, `size = 0.95`.
     - Add **2 lateral raking POINT/AREA accents per hidden truss ring** at `(-3.6, -2.8, tz)` and `(3.6, -2.8, tz)` (`energy = 1,800 W`, color `(1.0, 0.62, 0.22)`, `visible_volume_scatter = False`, `visible_during(..., 505, 684)`) raking across the octagonal diagonal bracing (`内槽斜戗`) so all **4 concealed structural stories** glow unmistakably between the 5 golden Buddha floors!
2. **Shot 6 (`F0685–F0888`) — *Black Myth* Darkroom Rig + Weightless Breathing + `1.92 mm` Seismic Wave**:
   - **Camera Safety Margin (`cinematography.py` L224–236)**: Slightly widen `16:9` Shot 6 `radius` from `13.7` to **`14.35`** (`9x16`: `13.4 -> 13.85`) so `hero_bounds` in `16:9` gains comfortable top/bottom margin (`[0.03, 0.96]`) for wider hover & seismic motion without ever clipping `y=1.0`!
   - **Darkroom Chiaroscuro Lighting (`build_pagoda_cycles.py` L858–920)**:
     - `Joinery backdrop`: darken center pool `(0.072, 0.052, 0.038)` -> deep smoked obsidian **`(0.020, 0.016, 0.013, 1.0)`**, `Emission Strength: 0.92 -> 0.52` (velvety black void, zero muddy brown wall!).
     - Replace the 3 `Carpenter` AREA lights with high-contrast 3-point chiaroscuro:
       - `Carpenter 0` (3/4 Steep Side-Top Key): `(-3.5, -2.4, 4.3)`, **`350 W`**, `(1.0, 0.72, 0.42)`, `size = 1.6`, `spread = 0.48`.
       - `Carpenter 1` (Blazing Copper-Gold Back-Rim): `(2.8, 3.4, 3.2)`, **`540 W`** (up from `175 W`!), `(1.0, 0.56, 0.20)`, `size = 1.4`, `spread = 0.45` — carves razor-sharp golden edges around every mortise & tenon!
       - `Carpenter 2` (Cool Winter-Slate Shadow Rim): `(3.8, -2.4, 0.5)`, **`115 W`**, `(0.42, 0.65, 1.0)`, `size = 2.2`, `spread = 0.68`.
     - `Darkroom overhead cone` (`SPOT`): boost `2400 W -> 3,800 W`, `spot_size = 0.84`, and raise `Joinery darkroom air` density `0.016 -> 0.022` for a dramatic *Black Myth* golden volumetric light cone.
   - **Gate-Verified Exploded Breathing + `1.92 mm` Seismic Damping Wave (`travel()` in `cinematography.py` L412–423)**:
     - **Hover Breathing (`685 <= frame < hit`)**:
       - `stage, hit = LOCKS[idx]`; `t = frame - hit`.
       - Base exploded height: `hover = 0.31 + (hit - 716) * 0.0072`.
       - Weightless zero-gravity breathing (strictly `>= 0` and fading cleanly to `0` by `t = -14` so `range(hit-13, hit+12)` is pure vertical drop!):
         `breathe = 0.022 * (0.5 + 0.5 * sin(0.19 * frame + stage * 1.1 + idx * 0.17)) * (1.0 - ramp(t, -26, -14))`
       - Snap-lock descent: `dz = hover * (1.0 - ramp(t, -17, 0)) + breathe`.
     - **Impact Micro-Rebound (`0 <= t < 3`)**:
       - `dz = 0.0022 * exp(-0.86 * t) * sin(pi * t / 3) ** 2` (`0.0` at `t == 0` and `t >= 3`).
     - **`1.92 mm` Seismic Shear & Elastic Damping Wave (`862 <= frame <= 887`, strictly AFTER `max(SEATS)+11 = 861` and returning to `(0, 0, STAGE_Z)` at `frame == 888`!)**:
       - Envelope: `env = sin(pi * (frame - 862) / 26.0) ** 2` (`0` at `862` and `888`, smooth peak at `F875`).
       - Ground S-wave (shared rigid translation across all 57 pieces -> `0` inter-piece penetration):
         `base_dx = 0.016 * env * sin(0.68 * (frame - 862))` (`±16 mm` visible horizontal seismic oscillation!)
         `base_dy = 0.009 * env * cos(0.68 * (frame - 862))`
       - Course-progressive `1.92 mm` mortise-tenon elastic slip & non-penetrating micro-lift (`stage` in `1..5`):
         `tier_dz = (stage - 1) * 0.00080 * env * (0.5 + 0.5 * sin(0.96 * (frame - 862)))` *(always `>= 0` and monotonically non-decreasing with `stage`, preventing vertical penetration!)*
         `tier_dx = (stage - 1) * 0.00032 * env * sin(0.68 * (frame - 862))` *(`0.32 mm` inter-course elastic shear, safely `< 1.92 mm` saddle clearance — verify `check_assembly_v2.py` reports `detected_piercings: 0`; if `_pair` flags any tight cheek, set `tier_dx = 0.0` while keeping `base_dx + base_dy + tier_dz`!)*
       - Return `(base_dx + tier_dx, base_dy, STAGE_Z + tier_dz)`.
     - **Seismic Friction Sawdust Puff (`build_pagoda_cycles.py` `particles()`)**: Add a 60-mote golden sawdust micro-burst spawned from saddle joints at `hit_quake = 865` (`visible_during(o, 865, 887)`) as the mortise-tenon friction absorbs the quake!

### 2.4 Exterior Chiaroscuro Light Balance, Near-Snow Fix & AgX Filmic Compositor (`build_pagoda_cycles.py`)
1. **Exterior Light Ratios (`atmosphere()`, `L618–655`)**:
   - `South-east dawn` (`SUN`): boost daytime `day_e = 12.4 + 0.5 * t` (from `10.4 + 0.4 * t`), `angle = 0.0084` rad crisp winter sun shadows; dusk `5.2`.
   - `Blue bounce` (`AREA`): drop daytime energy `620.0 -> 190.0` (`+ 240.0 * d_v` at dusk, deeper indigo `(0.26, 0.46, 1.0)`).
   - `Old lacquer rim` (`AREA`): move to `(-18, 24, 30)` aiming at `(0, 0, 22)` and boost `680.0 -> 1450.0` (`(1.0, 0.56, 0.24)`) to carve a glowing golden *Black Myth* silhouette edge along the pagoda's shadowed flank!
   - **Preserve Shot 7 100% Untouched**: Do NOT alter `Sanctum bounce` `(-1.05, -3.50, 10.80)`, elevated Tyndall `SPOT` shafts, or `add_hero_buddha_25d` (`SUBSURF=3`, direct `disp.png`).
2. **Fix Foreground Snow Pills (`particles()` Layer 1 `Hero near snow`, `L997–1060`)**:
   - Change `d = rng.uniform(6.2, 14.5)` (was `3.8..12.0`), `r_sz = rng.uniform(0.0042, 0.0088) * ...` (was `0.0085..0.0175`), and center keep-out `if d < 9.5 and abs(ux) < 0.22: ux = 0.26 if ux >= 0 else -0.26` so `F0048` never has giant blurry white pills across the pagoda!
3. **AgX Filmic Darkroom Compositor (`configure()`, `L92–160`)**:
   - Upgrade compositor chain (`RLayers -> ColorBalance (split-tone) -> Glare (FOG_GLOW, threshold=1.08, strength=0.22) -> Vignette (gentle 12% optical corner falloff) -> Output`), wrapped in `try/except` for Blender 5.2 `compositing_node_group` compatibility:
     - **Filmic Split-Tone (`CompositorNodeColorBalance` Offset/Power/Slope or Lift/Gamma/Gain)**: subtle Prussian-cool deep shadows `(0.975, 0.988, 1.028)`, neutral-rich midtones `(1.015, 1.00, 0.982)`, warm antique-gold highlights `(1.045, 1.010, 0.955)`.

---

## 3. Handoff for `@packaging-story`
**Owned Files**: `tools/build_cn_narration_and_ass.py`, `tools/add_titles_v3.py`, `audio/narration_v4_*`, `audio/yingxian_v4_*` *(NEVER touch `audio/yingxian_master.wav`!)*

### 3.1 Audio & Copy Guardrails
- Keep 100% unified `zh-CN-YunyangNeural` (`--pitch=-2Hz`), **`atempo = 1.000x` on every cue** (zero DSP speed-up!), `-14.0 ± 0.3 LUFS`, `<= -1.5 dBTP`, inter-cue gap `>= 0.55s`, anti-pumping bridged raised-cosine ducking, `-58dB` reverse silence trim + `0.14s` trailing pad.
- Zero AI-marketing clichés (`谁能想到/全程高能/离谱反转/视觉盛宴` strictly banned per `AGENTS.md` §5).
- Explicit `PRONUNCIATION_MAP` additions: `('1056 年', '一零五六年')`, `('1.92', '一点九二')`, `('塔刹', '塔岔')`, and keep spoken override `'千年脊良'` on final clause `c07c`.
- Mandatory ear-check: inspect generated `audio/yingxian_v4_cn_narrated_preview.mp3` via `read_file` to verify zero clipped tails and zero polyphone errors!

### 3.2 V4.0 Instant 3-Second Hook & 7-Cue Popular-Science Script (`tools/build_cn_narration_and_ass.py`)

| Cue ID | Start (s) | Max Dur (s) | Clause ID | Rate | Gap (s) | On-Screen Subtitle (`display_text`) | Visual Sync Beat |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **`c01_s12`** | `0.24` | `10.15` | `c01a` | `-3%` | `0.22` | `没有一颗铁钉，凭什么扛过四十场强震，和两百发炮弹？` | **0–3s Instant Paradox Hook** over low-angle snow surge! |
| | | | `c01b` | `-5%` | `0.00` | `公元 1056 年，六十七米应县木塔拔地而起，比巴黎圣母院还早一百零七年。` | Shot 2 upward sweep to centered 11m iron spire. |
| **`c02_s34`** | `10.95` | `8.35` | `c02a` | `-6%` | `0.22` | `秘诀不在蛮力，而在檐下五十四种、四百八十朵斗拱：` | Shot 3 macro glide across polychrome beam & frosted elm. |
| | | | `c02b` | `-7%` | `0.00` | `每道榫卯预留 1.92 毫米余量，把整座巨塔变成柔性避震器。` | Macro lock on `1.92 mm` seam -> Shot 4 golden sunbreak crane! |
| **`c03_s5`** | `20.85` | `7.35` | `c03a` | `-6%` | `0.22` | `外看只有五层，切开却是九层乾坤：` | Shot 5 `F505–556` rapid 120° architectural slice opens! |
| | | | `c03b` | `-7%` | `0.00` | `四道暗层斜撑环咬成八角双套筒，死死锁住七千吨木骨。` | Spotlights the 4 glowing hidden diagonal truss rings! |
| **`c04_s6`** | `28.95` | `8.05` | `c04a` | `-7%` | `0.24` | `五十七件老榆木凌空咬合，大震来时不硬扛，` | Shot 6 *Black Myth* darkroom 5-course snap-lock (`SEATS`). |
| | | | `c04b` | `-9%` | `0.00` | `全靠榫卯毫厘滑移，吞掉千钧震波。` | Lands directly on **`F862–F887` seismic damping wave**! |
| **`c05_s7`** | `37.65` | `9.55` | `c05a` | `-9%` | `0.30` | `推门入殿，十一米辽代彩塑释迦牟尼静坐微光之中。` | Shot 7 portal crossing into golden Mie Tyndall sunbeams. |
| | | | `c05b` | `-10%` | `0.00` | `雁北匠人仅凭斧凿与墨斗，把恒山落叶松化作传世殿堂。` | Gaze rises into 8-sided Liao caisson ceiling (`藻井`). |
| **`c06_s8`** | `48.05` | `8.15` | `c06a` | `-9%` | `0.26` | `从金代《释迦塔》，到明武宗《天下奇观》、明成祖《峻极神工》，` | Exact bottom-to-top camera pass (`F1148 -> F1193 -> F1233`). |
| | | | `c06b` | `-10%` | `0.00` | `九百七十年惊叹，尽数悬于飞檐塔刹之下。` | `MATCH=1260` telephoto soar to gleaming wrought-iron spire! |
| **`c07_s9`** | `57.45` | `13.20` | `c07a` | `-8%` | `0.26` | `木头终会老去，可它为何能屹立近千年？` | Shot 9 blue-hour dusk transition over snowy Shanxi roofs. |
| | | | `c07b` | `-10%` | `0.30` | `因为风雪落满恒山时，山脚总有一代代人，为它守着万家灯火。` | Warm 2200K oiled-paper mullion windows & hearth smoke ignite! |
| | | | `c07c` | `-12%` | `0.00` | `它是雁门塞北，仍在呼吸的千年脊梁。` | Spoken override: `'它是雁门塞北，仍在呼吸的千年脊良。'` Ends `~70.55s` before `70.70s` title card! |

*(Note: If any cue's raw duration approaches `max_dur_s`, tighten `post_gap` by `0.04s` or adjust rate by `1–2%` so `tempo == 1.0000` strictly holds across all 7 cues!)*

### 3.3 Museum Blueprint Spotlight Packaging (`tools/add_titles_v3.py` — 2× Supersampled PIL, Zero `libass`)
1. **Elevated Museum Blueprint Graphic Design (`render_gold_callout_png`)**:
   - Backdrop: Deep translucent obsidian-lacquer glass card (`rgba(8, 11, 16, 158)`, corner radius `10px` at 2×, soft outer shadow blur `12px`) + thin hairline outer border `rgba(232, 198, 122, 58)`.
   - Architectural CAD Accents: Crisp antique-gold (`#E8C67A`, `rgba(236, 204, 130, 248)`) **4-corner L-brackets** (`16px` arm × `2.5px` stroke at 2×) + left vertical graduated scale rule (`3px` bar with top/mid/bottom `7px` horizontal surveyor ticks) + **eyebrow micro-header** (`Avenir Next DemiBold` / `PingFang SC`, `62%` of Line 1 size, letter-spaced warm gold `rgba(218, 184, 112, 225)` with thin horizontal divider rule).
   - Safe Placement Zones (Zero Hero Occlusion!):
     - **`16:9` (`1920×1080`)**: Upper-left margin (`x0 = 3.6% W`, `y0 = 5.0% H`), compact width `<= 35% W` (clears centered spire & Buddha 100%).
     - **`9:16` (`1080×1920`)**: Lower-third shelf (`x0 = 5.5% W`, `y0 = 75.5% H`), sitting cleanly above the `y = 88.5% H` subtitle pill and below the tower base / lotus throne / D05 cluster, avoiding Douyin/XHS top & right UI chrome!

2. **`--edition cn_award` — 6 Timed Spotlight Badges + Procedural Craft Closing Card**:
   - **Card 1 (`0.55–4.80s`, Shot 1)**: Eyebrow `LIAO DYNASTY · 辽清宁二年` | L1: `公元 1056 年 · 通高 67.31 米` | L2: `全塔 0 颗铁钉 · 早于巴黎圣母院 107 年`
   - **Card 2 (`10.85–17.65s`, Shot 3–4)**: Eyebrow `SEISMIC JOINERY · 斗拱博物馆` | L1: `54 种 · 480 朵全木斗拱` | L2: `1.92 mm 榫卯抗震弹性余量`
   - **Card 3 (`21.00–27.85s`, Shot 5 Cutaway)**: Eyebrow `ARCHITECTURAL SECTION · 剖面透视` | L1: `外五内九 · 4 层暗层斜撑环` | L2: `全木八角双套筒 · 承重逾 7,400 吨`
   - **Card 4 (`29.15–36.20s`, Shot 6 Darkroom)**: Eyebrow `CODE DISASSEMBLY · 纯代码拆解` | L1: `57 件老榆木构件逐层凌空咬合` | L2: `扛过 40+ 强震 · 200+ 炮弹轰击不倒`
   - **Card 5 (`38.20–45.80s`, Shot 7 Sanctum)**: Eyebrow `1F SANCTUM · 一层大殿` | L1: `11 米辽代彩塑释迦牟尼 · 八角斗八藻井` | L2: `历时九百七十年辽构原物留存`
   - **Card 6 (`48.05–52.30s`, Shot 8 Plaques)**: Eyebrow `IMPERIAL CALLIGRAPHY · 历代题匾` | L1: `金明昌《释迦塔》· 明武宗《天下奇观》` | L2: `明成祖御笔《峻极神工》`
   - **Closing Title (`70.70–74.90s`)**:
     - `应 县 木 塔 · 1056`
     - `佛 宫 寺 释 迦 塔  ·  YINGXIAN WOODEN PAGODA`
     - Antique-Gold Craft Badge: `25,946,062 面纯代码程序化 3D 复原  ·  零 AI 视频生成`

3. **`--edition yc_showcase` — International / YC Judge Technical Telemetry Edition (Alongside Pure Clean `--edition yc`)**:
   - Keeps `audio/yingxian_master.wav` (no voiceover) + renders 6 ultra-crisp English museum/engineering telemetry cards (`Avenir Next` eyebrow + `Baskerville` / `Avenir Next Medium` lines inside the same antique-gold L-bracket obsidian card) so YC & international judges immediately recognize the procedural engineering tour-de-force:
     1. `0.60–4.80s`: Eyebrow `LIAO DYNASTY · SHANXI, CHINA` | L1: `1056 AD · 67.31m TALL · ZERO IRON NAILS` | L2: `Built 107 Years Before Notre-Dame · World's Tallest Wooden Pagoda`
     2. `10.90–17.65s`: Eyebrow `PARAMETRIC JOINERY · 54 CATALOG TYPES` | L1: `480 INTERLOCKING DOUGONG BRACKET SETS` | L2: `1.92 mm Engineered Mortise-Tenon Seismic Clearance`
     3. `21.00–27.85s`: Eyebrow `120° BOOLEAN SECTION · OUTER 5 / INNER 9` | L1: `4 CONCEALED DIAGONAL TRUSS MEZZANINES` | L2: `Octagonal Double-Tube Timber Core · 7,400-Ton Load`
     4. `29.15–36.20s`: Eyebrow `PROCEDURAL KINEMATICS · ZERO COLLISIONS` | L1: `57-PIECE D05 CORNER BRACKET DISASSEMBLY` | L2: `Survived 40+ Major Earthquakes & 200+ Artillery Hits`
     5. `38.20–45.80s`: Eyebrow `1F SANCTUM · CYCLES VOLUMETRIC OPTICS` | L1: `11m LIAO GILDED SHAKYAMUNI · TRUE 2.5D RELIEF` | L2: `Octagonal Caisson Ceiling · Dual-Lobe Mie Tyndall Shafts`
     6. `48.05–52.30s`: Eyebrow `HISTORICAL EPIGRAPHY · 1194–1517 AD` | L1: `1:1 CARVED IMPERIAL CALLIGRAPHY PLAQUES` | L2: `11m Forged Wrought-Iron Lotus Spire & Wind-Chains`
     7. **Closing Title (`70.70–74.90s`)**:
        - `Y I N G X I A N  ·  1 0 5 6`
        - `25,946,062 Procedural Triangles  ·  100% Python + Cycles Code  ·  Zero AI Video`
        - `Built with GPT-6.3 Astra  ·  12 Days of Astra`
