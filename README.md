# Yingxian · 1056 (`应县木塔 · 佛宫寺释迦塔`)

**Pure-Code 3D Reconstruction & 73-Second Blender Cycles Film of the 1056 CE Nail-less Wooden Skyscraper**  
*Built with **GPT-6.3 Astra** for OpenAI × Y Combinator **"12 Days of Astra"** — Zero Iron Nails. Zero Video-Generation AI.*

[![Live 3D Interactive Exhibition](https://img.shields.io/badge/Live_3D_Exhibition-GitHub_Pages_(5.87M_Tris)-d4a656?style=for-the-badge)](https://lida408.github.io/yingxian-1056/)
[![Watch V5.1 1080p Film](https://img.shields.io/badge/%E2%96%B6_Watch_73s_1080p_Film-V5.1_Showcase_MP4-9c402c?style=for-the-badge)](https://github.com/lida408/yingxian-1056/releases/download/v5.1/03_yingxian_1056_yc_showcase_final.mp4)
[![Watch V5.1 Clean Cinema Edition](https://img.shields.io/badge/%E2%96%B6_Clean_Cinema_Print-Zero_Overlays_MP4-29241f?style=for-the-badge)](https://github.com/lida408/yingxian-1056/releases/download/v5.1/04_yingxian_1056_yc_clean_final.mp4)
[![GPT-6.3 Astra Transcript](https://img.shields.io/badge/Verifiable_CLI_Transcripts-6_GPT--6.3_Astra_Sessions-39342d?style=for-the-badge)](./docs/YINGXIAN_1056_ASTRA63_TRANSCRIPT_PUBLIC.md)

![Yingxian 1056 — 120-Degree Architectural Cutaway Revealing Four Concealed Diagonal Truss Rings](./docs/stills/hero_cutaway.jpg)

---

## Live Links & Final Film Releases (`v5.1`)

- **Interactive 3D Browser Exhibition (Three.js / WebGL, zero backend)**: **<https://lida408.github.io/yingxian-1056/>**
  - Walk or fly freely through **all 5 visible stories + 4 concealed structural truss mezzanines (`外五内九`)** — levels closed to visitors in real life.
  - Switch live between **`2026 Today`**, **`1056 Restored`**, and **`120° X-Ray Structural Cutaway`**.
  - Inspect & explode all **54 distinct Liao Dynasty *dougong* (`斗拱`) bracket types** (`1,257` individually selectable timbers with millimeter dimensions).
  - Trigger an illustrative **M 7.0 seismic ground-motion simulation** demonstrating tube-in-tube column drift and mortise-tenon friction damping.
- **73.0-Second 1080p Path-Traced Documentary Film (Blender 5.2.2 Cycles OptiX + C++ 10-Bit Finishing)**:
  - **[`03_yingxian_1056_yc_showcase_final.mp4`](https://github.com/lida408/yingxian-1056/releases/download/v5.1/03_yingxian_1056_yc_showcase_final.mp4)** — *Technical Showcase Edition* (4 live 3D-tracked architectural highlights + 74-beat physical acoustics & waveguide score, `-14.0 LUFS / -2.2 dBTP`).
  - **[`04_yingxian_1056_yc_clean_final.mp4`](https://github.com/lida408/yingxian-1056/releases/download/v5.1/04_yingxian_1056_yc_clean_final.mp4)** — *Pure Cinema Clean Edition* (zero mid-film overlays, pure path-traced imagery & physical soundscape).
- **Verifiable GPT-6.3 Astra Engineering Transcript**: **[`docs/YINGXIAN_1056_ASTRA63_TRANSCRIPT_PUBLIC.md`](./docs/YINGXIAN_1056_ASTRA63_TRANSCRIPT_PUBLIC.md)**

---

## Why Yingxian 1056?

Erected in **1056 CE** (Liao Dynasty, Qingning Year 2) in Ying County, Shanxi, the **Sakyamuni Pagoda of Fogong Temple (`佛宫寺释迦塔`)** is the world's tallest and oldest surviving pure-timber skyscraper-scale structure. Rising **67.310 meters** (`~7,400` metric tons) without a single iron nail, it has endured **40+ recorded earthquakes** (including a multi-day M 6.5+ quake directly beneath the region during the Yuan Dynasty) and direct 1926 artillery strikes.

Instead of prompting any text-to-video or image-to-video generative model, **100% of this project — geometry, joinery physics, shaders, 15-shot camera choreography, 74-beat physical-modeling sound synthesis, C++ 16-bit-to-Float32 photochemical color grading, and the interactive Three.js museum — was written as deterministic code with GPT-6.3 Astra** from architectural survey archives (*Liang Sicheng 1933*, *Chen Mingda 1966*, and CACH / Shanxi Heritage measurements).

| Courtyard & Frost Cypresses (`F0048`) | 1F 11m Liao Shakyamuni Sanctum (`F1040`) | 5-Tier `2200K` Twilight Vigil (`F1680`) |
| :---: | :---: | :---: |
| ![Courtyard](./docs/stills/hero_courtyard.jpg) | ![Sanctum](./docs/stills/hero_buddha.jpg) | ![Twilight](./docs/stills/hero_twilight.jpg) |

---

## Verified Architectural & Technical Telemetry

| Parameter | Verified Measurement / Metric | Verification Source |
| :--- | :--- | :--- |
| **Total Structural Height** | **`67.310 m`** (`11.11 m` wrought-iron lotus finial & 8 catenary wind chains) | `src/geometry_kernel/verify_geometry.py` |
| **Structural Section (`外五内九`)** | **5 visible stories + 4 concealed diagonal-truss mezzanine rings (`暗层斜戗`)** | `src/geometry_kernel/timber_frame.py` |
| **Dougong Taxonomy** | **`54` distinct parametric bracket profiles · `480` installed assemblies** | `tools/check_joints.py` · `docs/dougong_54_catalog.json` |
| **Mortise-Tenon Cheek Tolerance** | **`1.92 mm` per cheek** (`(163.84 − 160.00) / 2 mm`), `0` inter-solid piercings across `57` parts × `204` frames | `tools/check_assembly_v2.py` |
| **Film Scene Complexity** | **`25,946,062` procedural triangles · `247,807` collection instances · `138` Cycles shader variants** (`0` animated displacement nodes) | `src/blender/build_pagoda_cycles.py` · `tools/check_shaders_v2.py` |
| **WebGL Exhibition Complexity** | **`5,873,164` effective triangles** (`22 MB` instanced GLB package, 60 fps WebGL) | `web/` · `src/geometry_kernel/glb_exporter.py` |
| **Cinema Path-Tracing & Finishing** | **`73.000 s` (`1,752` frames @ `24 fps`, `1920×1080`)**, 15 shots, cut-safe Cycles motion blur (`shutter=0.35`, `0.0` on 30 cut boundaries), C++ `RGB48 -> Float32` grade + dual-scale halation + 35mm grain | `src/blender/cinematography.py` · `tools/final_print_v51.cpp` · `docs/FINAL_CUT_EDL.json` |
| **Physical Acoustics & Score** | **100% pure-Python physical-modeling synthesis**: `74` foley impacts, `38` waveguide *guqin* / *xiao* / bronze-bell score events, `17` J/L-cut cross-cut bridges (`-14.0 LUFS / -2.2 dBTP`) | `audio/build_soundscape.py` · `tools/final_mix_v51.py` |
| **Generative Video AI Used** | **`0%`** (strictly deterministic procedural 3D geometry & Cycles path tracing) | All source & `.jsonl` SHA-256 rollout transcripts |

---

## Repository Architecture

```text
yingxian-1056/
├── src/
│   ├── geometry_kernel/          # Zero-bpy pure-Python millimeter parametric structural engine
│   │   ├── specs.py              # Loads yingxian_measurements.json + 54-profile dougong catalog
│   │   ├── mortise_tenon.py      # Beveled timber solids, juansha curves & mortise/tenon profiles
│   │   ├── dougong_54.py         # Parametric generator for all 54 Liao dougong bracket families
│   │   ├── timber_frame.py       # Octagonal double-tube column rings + 4 hidden diagonal truss tiers
│   │   ├── roof_and_spire.py     # Juzhe curved rafters, upturned corners, tiles, bells & 11.11m spire
│   │   ├── interior_sanctum.py   # 11m Liao Shakyamuni statue, octagonal caisson ceiling & altars
│   │   ├── plaques.py            # HistoricalJin/Ming/Qing calligraphic plaques (释迦塔, 天下奇观, 峻极神工)
│   │   ├── podium_and_courtyard.py # Cruciform stone terrace, Mountain Gate, Shanxi courtyards & cypresses
│   │   ├── glb_exporter.py       # Instanced GLB exporter powering the Three.js WebGL exhibition
│   │   └── verify_geometry.py    # Deterministic structural, clearance & topology verifier
│   └── blender/                  # Blender 5.2.2 LTS Cycles OptiX film builder
│       ├── build_pagoda_cycles.py# 25.9M-triangle instanced scene, AgX compositor, localized volumetrics
│       ├── materials_cc0.py      # 138 shader variants, winter cloud dome, frost glint & lacquer patina
│       ├── cinematography.py     # 15-shot dual-aspect (16:9 & 9:16) camera choreography & rack focus
│       └── render_cli.py         # Headless OptiX render CLI (--mode lookdev | animatic | final)
├── tools/
│   ├── final_print_v51.cpp       # Native C++17 RGB48 -> Float32 per-shot grade, dual halation & 35mm grain
│   ├── final_cut_v51.py          # V5.1 Final Director's Cut conform (73.000s / 1,752 frames) & affine CAD lock
│   ├── final_mix_v51.py          # EDL-locked 17-J/L-cut re-recording mixer & -14 LUFS true-peak master
│   ├── build_submission_finals.py# 4-highlight simplified visual packaging & hardware VideoToolbox muxer
│   ├── check_joints.py           # Verifies 0 piercings & 0 detached solids across all 54 dougong profiles
│   ├── check_assembly_v2.py      # Verifies 1.92 mm mortise cheek clearance across 57 parts × 204 frames
│   ├── check_shaders_v2.py       # Offline Blender 5.2 shader graph & 0-animated-displacement contract gate
│   └── camera_gate.py            # 1,800-frame dual-aspect framing, frustum & obstacle clearance verifier
├── audio/
│   ├── build_soundscape.py       # Pure-code waveguide guqin, xiao, Fogong bronze bell & dry-elm foley synth
│   └── cues.json                 # Frame-accurate physical acoustic cue sheet
├── web/                          # Interactive Three.js 3D Exhibition (Vite source + production static dist/)
├── cloud_render/                 # Reproducible headless Blender 5.2.2 OptiX GPU worker scripts
├── reference_pack/               # Surveyed millimeter specifications & Poly Haven CC0 material manifest
└── docs/
    ├── YINGXIAN_1056_ASTRA63_TRANSCRIPT_PUBLIC.md # Full scrubbed GPT-6.3 Astra CLI rollout archive
    ├── V5_ASTRA63_10X_PLAN.md    # 15-shot V5.0 director blueprint, beat sheet & 3D CAD anchor contract
    ├── FINAL_CUT_EDL.json        # Frame-accurate V5.1 edit decision list, affine matrices & color trims
    └── SOURCES_AND_SCHOLARSHIP.md# Architectural bibliography & reconstruction methodology
```

---

## Quick Verification & Local Reproduction

### 1. Run Pure-Python Structural & Kinematic Verification Gates (No Blender Required)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Verify 67.310 m height, 54 distinct dougong profiles, 480 assemblies & 0 collisions
python3 -m src.geometry_kernel.verify_geometry

# Verify all 54 joinery profiles (1,334 solids, 2,115 contact pairs, 0 piercings)
python3 tools/check_joints.py

# Verify 57-piece kinematic assembly & exact 1.92 mm mortise cheek clearance across 204 frames
python3 tools/check_assembly_v2.py

# Verify all 138 Cycles shader graphs & 0 animated displacement nodes
python3 tools/check_shaders_v2.py

# Verify all 1,800 camera frames across 16:9 & 9:16 (framing, shutter boundaries & obstacle clearance)
python3 tools/camera_gate.py
```

### 2. Run the Interactive 3D Exhibition Locally

```bash
cd web
npm install
npm run dev
```

---

## Credits & Scholarship

- **Creator & Producer**: **Li Da** (`@lida408`)
- **AI Engineering Partner**: **GPT-6.3 Astra** (OpenAI Codex CLI `0.180.0`, `xhigh` reasoning effort — 6 verifiable multi-wave engineering sessions documented in [`docs/YINGXIAN_1056_ASTRA63_TRANSCRIPT_PUBLIC.md`](./docs/YINGXIAN_1056_ASTRA63_TRANSCRIPT_PUBLIC.md))
- **Architectural Survey Foundations**:
  - Liang Sicheng (`梁思成`), *Society for Research in Chinese Architecture* (`中国营造学社`) field survey of the Yingxian Pagoda (1933).
  - Chen Mingda (`陈明达`), *Yingxian Muta* (`《应县木塔》`, Cultural Relics Publishing House, 1966) — 54 *dougong* taxonomy & structural section drawings.
  - Chinese Academy of Cultural Heritage (`中国文化遗产研究院`) & Shanxi Institute of Ancient Architecture (`山西省古建筑与彩塑壁画保护研究院`) published dimensional records.
