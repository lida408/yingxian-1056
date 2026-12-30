# PERSISTENT-MODE MASTER BRIEF — GPT-6.3 ASTRA
## Project: **YINGXIAN 1056 — The 67-Meter Nail-less Wooden Skyscraper (应县木塔 · 佛宫寺释迦塔)**
### Target Event: OpenAI × Y Combinator **"12 Days of Astra"** (`astra-games.ycombinator.com`, Deadline: Jan 5, 2027 EOD PST)

---

## 0. MISSION & WINNING BAR (READ FIRST)

Rebuild China's **Sakyamuni Pagoda of Fogong Temple (Yingxian Wooden Pagoda / 应县木塔, built 1056 CE, 67.31 m tall, 7,400 metric tons, 0 iron nails, 54 distinct types of `斗拱` interlocking brackets, 5 visible + 4 hidden structural stories)** with **100× the geometric, structural, and photorealistic precision** of typical AI 3D city fly-throughs.

**The Bar**:
- **Zero "gamey" or "CG" look.** Every exterior wide shot, interior sanctuary shot, and **5 cm macro close-up of a `斗拱` mortise-and-tenon joint** must pass as **real National Geographic / IMAX documentary footage** of a real millennium-old architectural miracle.
- **Zero video-generation models** (no Sora / text-to-video / img2video). 100% of 3D geometry, structural physics, animation, and shaders must be built in clean, reproducible code written by GPT-6.3 Astra.
- **Dual-Medium Gold Standard** (matching & surpassing Jared Friedman's *SF 1915* and *Growing Up in India*):
  1. **A 75-second, 1440p/4K Blender Cycles path-traced documentary film** (`src/blender/` + turnkey Colab G4 render package in `cloud_render/`) featuring:
     - **Today's weathered 970-year-old winter monument (2026)** → **time-reversal restoration back to 1056 CE Liao Dynasty completion**,
     - **5 cm macro dive into authentic beveled interlocking `斗拱` timber joinery**,
     - **Architectural X-ray cutaway revealing the 4 hidden structural truss stories (`暗层斜戗`) closed to the public**,
     - **Sunlit 1F sanctum with the 11-meter gilded Sakyamuni Buddha and volumetric incense light shafts**,
     - **Dramatic vertical climb up the 6 octagonal curved tiled eaves to the 11.11 m iron spire & 8 wind chains piercing the Shanxi winter sky**.
  2. **An Interactive 3D Browser World (`web/`, Three.js / WebGL, GitHub Pages ready)** driven by the **EXACT SAME single-source-of-truth millimeter geometry & measurement kernel**, letting judges and visitors:
     - **Walk & fly through all 5 visible + 4 hidden structural stories** (impossible in real life — upper floors have been sealed to the public for decades!),
     - **Toggle `1056 CE Completion` ↔ `2026 Weathered Reality` ↔ `X-Ray Structural Cutaway (外五内九暗层)`**,
     - **Inspect & Explode the 54-type `斗拱` Museum in 3D** (interactive bracket viewer where each `栌斗 / 华拱 / 下昂 / 泥道拱 / 瓜子拱 / 慢拱 / 令拱 / 耍头 / 交互斗 / 散斗` separates smoothly with millimeter architectural annotations),
     - **Trigger a Real-Time 7.0M Earthquake Seismic Damping Simulation**, visualizing how the nail-less tube-in-tube column rings and `斗拱` friction joints flex and dissipate horizontal shear energy.
  3. **Layered Stereo Soundscape (`audio/`)**: Using Codex/Astra stereo audio generation + deterministic impact/wind-bell cue sheet (`cues.json`) aligned to exact frame timestamps (Shanxi winter wind, bronze eave wind-bells `风铎`, aged larch timber creaking under snow & wind load, resonant Liao temple bell, gentle footstep/ambient sanctum hush).

---

## 1. GROUND-TRUTH REFERENCE PACK (STUDY BEFORE WRITING LINE 1 OF CODE)

Everything in `reference_pack/` is mandatory architectural ground truth. **Inspect every photo in `reference_pack/photos/` visually before designing modules, and continuously compare your rendered views against them:**

- `reference_pack/ARCHITECTURAL_GROUND_TRUTH.md` — Verified measurements from Liang Sicheng (1933), Chen Mingda (1966), and modern LiDAR surveys (`67.31 m` total height, `30.27 m` base octagonal diameter, `5明4暗` 9-level elevations, `材分` millimeter module, `54` dougong taxonomy, roof & spire anatomy, plaques `峻极神工` / `释迦塔` / `天下奇观`).
- `reference_pack/yingxian_measurements.json` — Machine-readable millimeter/meter structural specification (Single Source of Truth!).
- `reference_pack/polyhaven_cc0_catalog.json` — Verified live CC0 Poly Haven 4K PBR texture & HDRI slugs (no guessed/broken slugs!).
- `reference_pack/photos/` — 14 curated high-resolution Wikimedia Commons photographs of the real Yingxian Wooden Pagoda (full exterior, 1963 archival view, dusk drone view, top-down roof/podium view, **close-up corner `斗拱`**, **close-up `下昂` cantilevered bracket**, **4F interior Liao statues & diagonal `斜戗` braces**, temple gate & courtyard).

### Mandatory Photo-Verified Visual Ground Truth (Observed 1:1 in `reference_pack/photos/` — DO NOT HALLUCINATE!)
1. **1F Veranda Columns & Wall (`01_full_exterior_2025.jpg`, `03_exterior_dusk.jpg`)**: Outer 1F veranda columns are **raw weathered silver-grey aged timber** (NOT bright shiny red!), standing in front of a **muted earthy terracotta-oxblood plastered wall (`#8F433B`)** resting on rough-coursed yellowish-grey sandstone ashlar masonry (`月台`).
2. **Podium Footprint (`08_from_top_spire_view.jpg`)**: The lower square stone terrace has **cruciform projecting central stairways on all 4 cardinal sides**, topped by the concentric octagonal upper terrace (`月台`).
3. **Roof Tiles & Rafters (`04_corner_dougong_closeup.jpg`, `05_ang_bracket_closeup.jpg`, `08_from_top_spire_view.jpg`)**: Weathered **light-to-medium silver-grey cylindrical clay roof tiles (`灰筒瓦`)** with carved round lotus `瓦当` end-caps, resting on **two distinct exposed rafter layers underneath** — circular lower rafters (`圆椽`) topped by square-section outer flying rafters (`飞椽`).
4. **Macro `斗拱` & `下昂` Anatomy (`04_corner_dougong_closeup.jpg`, `05_ang_bracket_closeup.jpg`)**: Note the **stacked razor-beveled projecting `下昂` cantilever beaks**, dramatic longitudinal wood-grain fissures on aged elm end-grain, faint **faded cinnabar-red primer peeking deep inside shadowed bracket mortises**, small dark pyramid decorative bosses along the `阑额` architraves, and **double-stacked hanging aged hexagonal bronze wind-bells (`风铎`)** with dangling clapper plates at every octagonal eave corner!
5. **Interior Structural Braces (`06_interior_buddha_statue.jpg`)**: Note the massive slanted **diagonal timber braces (`斜戗`)** wedged visibly between inner columns, dense dark smoke-patina ceiling brackets overhead, sunlit backlit wooden lattice doors (`格子门`), and vibrant Liao painted lotus pedestals (Manjusri on lion, Samantabhadra on white elephant on 4F; 11m gilded Sakyamuni on 1F).
6. **Historic Plaques & Living Wildlife (`01_full_exterior_2025.jpg`, `12_detail_2013_a.jpg`, `14_detail_2013_c.jpg`, `10_exterior_2025_alt1.jpg`)**: Historic plaques are **tilted slightly forward under the eaves** with pale-cream / pale-blue weathered wooden boards and bold dark carved ink calligraphy — exact verified positions on the South elevation: **1F `天柱地轴`**, **2F `天宫高耸`**, **3F vertical `释迦塔`** (Jin original; flanking SE face **`峻极于天`**), **4F `天下奇观`**, **5F directly under top roof eave `峻极神工`** (North 1F **`永镇金城`**, 2F **`中立不倚`**). NEVER glossy modern black-and-gold signs! Include subtle circling **Shanxi swifts (`麻燕`)** gliding around the upper eaves in exterior shots — one of Yingxian Pagoda's most iconic real-life visual signatures!
7. **Cast-Iron Spire Filigree (`12_detail_2013_a.jpg`)**: Build the spire strictly from `12_detail_2013_a.jpg` — octagonal grey-brick lotus drum base → ribbed openwork filigree iron bowl (`覆钵`) → fluted iron `相轮` cage → pierced circular filigree disc (`圆光`) → crescent moon (`仰月`) → slender finial mast with graduated iron pearls (`宝珠`), braced by 8 taut catenary `铁链` chains anchored right below the `圆光` disc down to the 8 roof corner ridges!

If any minor historical detail (e.g., exact bracket jump combinations for specific `补间铺作` or `内槽铺作` across stories 1–5, or specific Liao mural/lattice patterns) needs deeper confirmation, use web search to verify against scholarly Yingxian/Yingzao Fashi sources before coding.

---

## 2. CRITICAL HARDWARE & CLOUD GPU BOUNDARY (DO NOT VIOLATE)

- **Local Machine (Mac)**:
  - **NO local Blender binary is installed**, and you MUST **NEVER** run heavy CPU video encoding (`libx264 -preset slow`) or try to install/run local Cycles rendering on the Mac.
  - **DO NOT touch, modify, start, or stop any Google Colab / `cloudgpu` sessions** (e.g., existing `g4-promo-c` belongs to another workflow — the user will coordinate our Colab G4 `RTX PRO 6000 Blackwell 96 GB` session when we are ready for Phase B cloud lookdev & rendering!).
  - **Use healthy Node 22** (`/opt/homebrew/opt/node@22/bin`) for all web/Three.js tooling and headless Chrome visual checks.
- **How You Visually Self-Critique Locally BEFORE G4 Rendering**:
  - Build a **pure-Python single-source-of-truth parametric geometry kernel (`src/geometry_kernel/`)** with **ZERO `bpy` dependency**!
  - Export real millimeter-accurate hero assemblies & full pagoda LODs (`.glb` / `.obj` + JSON scene graph) directly from `src/geometry_kernel/` into `web/` AND into `tools/local_visual_check.mjs` (headless Chrome + Three.js PBR renderer with real studio/dawn lighting & shadows).
  - After every major architectural milestone, render **multi-angle diagnostic screenshots** locally via headless Chrome (`renders_local_check/`): full South elevation, 45° hero 3/4 view, 5 cm macro of `1F 七铺作转角斗拱`, cutaway cross-section of `2F 暗层斜戗`, 1F Buddha sanctum, and 5F roof + iron spire — and **run an adversarial visual subagent comparing those screenshots side-by-side against `reference_pack/photos/`** until every proportion, silhouette, roof curve, and bracket joint matches reality!

---

## 3. MANDATORY 100× PRECISION ARCHITECTURE (NO SHORTCUTS, NO SPAGHETTI)

Organize the repository cleanly so it earns the **Open Source (`Code`)** and **Prompt (`Read the prompt`)** judging boosts on `astra-games.ycombinator.com`:

```text
Astra12Days_Yingxian1056/
├── README.md                           # Clear technical showcase, architecture diagram, reproduction guide
├── STATE.md                            # Persistent-mode live checkpoint (update after every milestone!)
├── reference_pack/                     # Ground-truth measurements, CC0 catalog, Wikimedia photos
├── src/
│   ├── geometry_kernel/                # Pure Python (zero bpy!) millimeter structural engine
│   │   ├── specs.py                    # Loads yingxian_measurements.json + 54-type dougong taxonomy
│   │   ├── mortise_tenon.py            # True beveled wood blocks,卷杀 curves, tenon/mortise profiles, 0 fused boxes!
│   │   ├── dougong_54.py               # Complete parametric generator for all 54 Liao dougong types (柱头/补间/转角/平座/内槽)
│   │   ├── timber_frame.py             # Tube-in-tube 24+8 octagonal columns, 侧脚 lean, 生起 rise, 4 hidden 暗层斜戗 trusses, 格子门, 平座勾栏
│   │   ├── roof_and_spire.py           # 举折 curved rafters, 翼角起翘 upturned corners, individual 筒瓦/板瓦/瓦当/滴水 tiles, 脊兽, 风铎 bells, 11.11m 铁刹 + 8 catenary 铁链
│   │   ├── interior_sanctum.py         # 11m gilded Sakyamuni Buddha, octagonal lotus Sumeru throne, 藻井 caisson ceiling, 1F–5F altars, high-res calligraphic plaques (峻极神工 / 释迦塔 / 天下奇观)
│   │   ├── podium_and_courtyard.py     # Two-tier square+octagonal stone 月台, carved stairs, grey-brick courtyard, ancient gnarled cypresses, distant Hengshan ridges
│   │   ├── glb_exporter.py             # Exports clean instanced .glb packages for Three.js web + local visual verification
│   │   └── verify_geometry.py          # Strict pure-Python verifier: height=67.31m ±0.05m, 54 distinct dougong types, 0 floating parts, 0 column/bracket collisions, 0 inverted normals, camera clearance
│   └── blender/                        # Blender 5.2 LTS Cycles OptiX scene builder (consumes geometry_kernel!)
│       ├── build_pagoda_cycles.py      # Collection instancing (15M–40M+ effective tris inside G4 96GB VRAM), micro-bevels, realistic wood/stone weathering variation per instance
│       ├── materials_cc0.py            # Auto-downloads Poly Haven 4K CC0 PBR textures + HDRIs, builds layered Cycles shader graphs (AO dirt, edge wear, peeling cinnabar lacquer, roof-trough frost, 1056↔2026 animated shader mix)
│       ├── cinematography.py           # 75s (1800 frames @ 24fps) 6-act camera choreography, Focus Empty rack focus, time-reversal wave, live X-ray architectural cutaway, swaying bronze wind-bells, drifting incense & fine Shanxi snow
│       ├── plaques_bake.py             # Generates crisp vector-sharp gold-on-black calligraphy bump/albedo masks for 峻极神工, 释迦塔, 天下奇观
│       └── render_cli.py               # CLI: --mode lookdev | animatic | final --frames ... --res ... --samples ... --save-blend --resume
├── cloud_render/                       # Turnkey Colab G4 (RTX PRO 6000 Blackwell 96GB) render kit
│   ├── setup_g4.sh                     # Installs Blender 5.2.2 LTS headless + downloads Poly Haven CC0 4K pack + verifies OptiX GPU
│   ├── lookdev_6shots.sh               # Renders 6 diagnostic 1440p stills (incl. 5cm dougong macro & cutaway) for visual critique
│   ├── animatic_540p.sh                # Renders fast full 75s 540p animatic (every 2nd frame) for pacing review
│   ├── final_pool_manifest.txt         # Shot-by-shot queue for code-animation-film render_pool.py (4 parallel G4 workers)
│   └── pack_and_verify.py              # Frames integrity check + nvenc bt709 packing + denoiser crawl measurement
├── web/                                # Interactive 3D Browser World (Three.js + Vite/static, zero backend, GitHub Pages ready)
│   ├── index.html
│   ├── src/                            # Walk/Fly 9-story explorer, 1056↔2026↔X-Ray toggle, 54-type Dougong Exploder, 7.0M Earthquake Seismic Damping Sim, spatial WebAudio soundscape
│   └── dist/                           # Verified production static build ready for GitHub Pages
├── audio/                              # Layered stereo soundscape & frame-accurate cue sheet
│   ├── cues.json                       # Tied directly to cinematography.py frame numbers
│   └── build_soundscape.py             # Generates/mixes layered stereo audio (-14 LUFS / -1.5 dBTP)
└── tools/
    └── local_visual_check.mjs          # Headless Chrome multi-angle renderer comparing our build against reference_pack/photos/
```

---

## 4. ANTI-SLOP & 100× PRECISION QUALITY GATES (HARD RED LINES)

Your work will be ruthlessly rejected if ANY of these occur:
1. **NO Fused-Box Dougong**: Every `斗拱` piece (`栌斗`, `华拱`, `下昂`, `泥道拱`, `瓜子拱`, `慢拱`, `令拱`, `耍头`, `交互斗`, `齐心斗`, `散斗`) MUST be a distinct beveled solid with authentic `卷杀` curves and 1–3 mm dark contact shadow seams. At 5 cm macro, it must look like hand-carved elm timber slotted together by Liao master carpenters.
2. **NO Flat Extruded Roof Slabs**: Every roof slope across all 6 eave bands must have real Liao `举折` downward curve, upturned octagonal corners (`翼角起翘`), visible exposed underside rafters (`椽子` & `飞椽`), and **individually instanced `板瓦` + `筒瓦` + `瓦当` + `滴水` clay tiles** + heavy mortared hip ridges (`垂脊`) + hanging bronze wind-bells (`风铎`).
3. **NO Empty Hollow Box Inside**: All 4 hidden structural stories (`暗层`) must contain genuine dense diagonal timber trusses (`斜戗`), scissor bracing, and ring beams (`圈梁`). When the X-ray cutaway peels away half the facade in Act 3, engineers must gasp at the real structural complexity inside.
4. **NO Plastic / Neon Colors / Clean CG Surfaces**: No bright Disneyland red, no flat uniform wood brown, no mirror-like plastic specular. Use authentic Shanxi mineral pigments, per-piece hue/roughness jitter (via Blender `Object Info -> Random`), crevice AO grime, weathered lacquer edge flaking, and subtle frost/dust accumulation on upward-facing normals (`Normal.Z > 0.72`).
5. **OptiX Render Discipline (Proven on Colab G4)**:
   - AgX color management (`Medium High Contrast`), `use_adaptive_sampling = True`, `denoiser = 'OPENIMAGEDENOISE'`, `use_persistent_data = True`.
   - `caustics_reflective = False`, `sample_clamp_indirect = 10.0`, `blur_glossy = 0.45` (prevents metal/bell firefly render spikes while preserving volumetric sunbeams & soft wood/stone GI!).
   - Compatible with **Blender 5.2 LTS** (handle Blender 5.x `scene.compositing_node_group` + `ShaderNodeMix` gracefully alongside 4.x fallback).
6. **Zero Garbled Chinese Calligraphy**: The plaques (South: 1F **`天柱地轴`**, 2F **`天宫高耸`**, 3F vertical **`释迦塔`**, 4F **`天下奇观`**, 5F **`峻极神工`**; North: 1F **`永镇金城`**) must be rendered crisp and authentic on weathered pale-wood/pale-blue boards with dark carved strokes (use real system CJK serif/calligraphy font or vector paths baked cleanly to high-res height/albedo PNGs — inspect them visually!).

---

## 5. FILM CHOREOGRAPHY (75 SECONDS · 1,800 FRAMES @ 24 FPS · 6 SEAMLESS ACTS)

1. **Act 1 (`0:00–0:10`, Frames 1–240) — "970 Years Standing" (2026 Winter Dawn)**:
   - Open at human eye level inside the quiet snow-dusted Fogong Temple stone courtyard at blue-gold Shanxi dawn, framing the towering 67.31 m weathered pagoda against cold mountain mist (`50 mm` cinematic lens). Hold long enough to establish documentary reality (compare against `01_full_exterior_2025.jpg` & `03_exterior_dusk.jpg`).
2. **Act 2 (`0:10–0:22`, Frames 241–528) — "5 cm Macro: Zero Nails"**:
   - Glide seamlessly up to a **5 cm macro close-up** of a `1F 七铺作转角斗拱` bracket complex (`85 mm f/2.8` shallow DOF): frost-rimmed carved `下昂` beaks, weathered elm wood grain, mortise seams, a bronze wind-bell swaying in the breeze.
   - **Time-Reversal Wave**: Starting from a single mortise joint and rippling outward across the facade, 970 years of weathering rewind — peeling lacquer heals into rich 1056 CE mineral vermilion, darkened wood glows warm larch, tarnished wind-bells gleam bronze, dawn warms into crisp Liao golden hour!
3. **Act 3 (`0:22–0:38`, Frames 529–912) — "The Secret Inside: Five Visible, Four Hidden" (Signature Technical Climax!)**:
   - Camera orbits smoothly at 2F–3F height as a **razor-clean architectural section plane** slices open 120° of the pagoda's octagonal shell in real time — revealing the **tube-in-tube double column ring (`24 + 8`)**, the **hidden structural mezzanine (`暗层`) packed with interlocking diagonal `斜戗` trusses**, and an **animated floating micro-explosion of one hero 7-tier `斗拱` bracket** pulling apart by 15 cm to prove zero iron nails, then snapping smoothly back into place!
4. **Act 4 (`0:38–0:51`, Frames 913–1224) — "The 11-Meter Heart" (1F Sanctum Interior)**:
   - Camera glides through the carved lattice doors (`格子门`) into the hushed 1st-floor sanctuary: towering inner columns, low-angle volumetric morning light shafts cutting through slow-rising incense smoke, illuminating the **11-meter gilded Sakyamuni Buddha** on its octagonal lotus Sumeru throne (compare against `06_interior_buddha_statue.jpg`).
5. **Act 5 (`0:51–1:04`, Frames 1225–1536) — "Ascent Through 54 Brackets to the Iron Spire"**:
   - Sweeping rising camera outside the octagonal eaves, skimming past the vertical Jin plaque **`释迦塔`** (3F), **`天下奇观`** (4F), and **`峻极神工`** (5F), past upturned tiled roof corners (`翼角`) and double-stacked chiming bronze wind-bells with circling Shanxi swifts (`麻燕`), cresting the 5th-story curved octagonal grey-tile roof to the **11.11 m openwork filigree cast-iron spire (`塔刹`)** and its **8 taut iron wind chains (`铁链`)** glittering against winter clouds.
6. **Act 6 (`1:04–1:15`, Frames 1537–1800) — "1056 – 2026"**:
   - Slow majestic aerial pull-back revealing the entire 67.31 m wooden skyscraper standing luminous in the Shanxi dawn valley, subtle wind-blown snow motes drifting across lens, clean minimal end-title fade: **`YINGXIAN · 1056`** / *`67.31 m · 54 Dougong Types · Zero Iron Nails · Rebuilt in Code`*.

---

## 6. EXECUTION PROTOCOL FOR THIS PERSISTENT-MODE RUN (PHASE A — LOCAL BUILD & SELF-CRITIQUE)

Work autonomously and methodically through these milestones, updating `STATE.md` after each one, spinning up parallel subagents for independent modules and adversarial visual reviews:

1. **Milestone 1 — Architectural Audit & Spec Lock**: Inspect all 14 photos in `reference_pack/photos/` and `ARCHITECTURAL_GROUND_TRUTH.md`. Produce `docs/dougong_54_catalog.json` defining all 54 distinct Yingxian `斗拱` types with exact `材分` dimensions and story assignments.
2. **Milestone 2 — Single-Source-of-Truth Millimeter Geometry Kernel (`src/geometry_kernel/`)**: Implement `specs.py`, `mortise_tenon.py`, `dougong_54.py`, `timber_frame.py`, `roof_and_spire.py`, `interior_sanctum.py`, `podium_and_courtyard.py`, `glb_exporter.py`, and `verify_geometry.py`. Run `verify_geometry.py` until **100% PASS** (exact height `67.31 m ± 0.05 m`, all 54 dougong types verified distinct, 0 floating components, 0 fatal intersections, clean manifold geometry).
3. **Milestone 3 — Local Multi-Angle Visual Critique Loop (Headless Chrome + Adversarial Critic Subagent)**: Export `.glb` assemblies, render 8 diagnostic camera angles via `tools/local_visual_check.mjs`, and spawn an **adversarial critic subagent** comparing every screenshot side-by-side against `reference_pack/photos/` (especially `01_full_exterior_2025.jpg`, `04_corner_dougong_closeup.jpg`, `05_ang_bracket_closeup.jpg`, `06_interior_buddha_statue.jpg`, `08_from_top_spire_view.jpg`). Fix every proportion, silhouette, roof pitch, or bracket flaw until the critic approves **>= 9.2/10 geometric fidelity**.
4. **Milestone 4 — Blender 5.2 Cycles Photorealistic Suite & Colab G4 Render Kit (`src/blender/` + `cloud_render/`)**: Write the complete modular Cycles scene builder (`build_pagoda_cycles.py`, `materials_cc0.py`, `cinematography.py`, `plaques_bake.py`, `render_cli.py`) + static Python `py_compile` + pure-Python kinematics/camera-gate dry-run check + turnkey `cloud_render/setup_g4.sh`, `lookdev_6shots.sh`, `animatic_540p.sh`, and `final_pool_manifest.txt`.
5. **Milestone 5 — Interactive 3D Browser World (`web/`) + Headless Visual & UX Verification**: Build the production Three.js interactive experience (9-story walkthrough + free orbit, `1056 CE` ↔ `2026 Reality` ↔ `X-Ray Cutaway` toggle, interactive **54-Type `斗拱` Joinery Exploder**, **7.0M Earthquake Seismic Damping Simulation**, keyboard/mouse controls, spatial WebAudio, clean museum-grade minimal HUD). Build production `web/dist/` and verify visually with headless Chrome screenshots (desktop 1440×900 + zero console errors).
6. **Milestone 6 — Layered Stereo Soundscape (`audio/`) & Open-Source Polish (`README.md`)**: Generate frame-synced stereo soundscape (`cues.json` + layered audio mix, mastering check `-14 LUFS / -1.5 dBTP`), write publication-ready `README.md` + draft `How I made it` engineering summary.
7. **STOP AT GATE A (DO NOT LAUNCH COLAB)**: Summarize all verified metrics, attach paths to local visual verification renders & `web/dist/`, and hand off `cloud_render/` cleanly so the user can coordinate the Colab G4 GPU session for Phase B (6-shot Cycles lookdev critique → 540p animatic → 1440p final render).
