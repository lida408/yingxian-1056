# Academic & Archival Provenance Dossier — *Yingxian · 1056* (`应县木塔 · 佛宫寺释迦塔`)

Every structural dimension, `材分` (*cai-fen*) timber module, 54-type `斗拱` (*dougong*) bracket profile, 9-level (`外五内九`) section elevation, historical seismic record, and imperial calligraphy plaque in this 25,946,062-triangle procedural 3D reconstruction (`100% Python + Blender Cycles`, zero AI video) is grounded in verified primary architectural surveys and archival photography.

---

## 1. Primary Architectural Surveys & Monographs

1. **Liang Sicheng (`梁思成`), Mo Zongjiang (`莫宗江`), and Liu Dunzhen (`刘敦桢`) — 1933 Field Survey**
   - Conducted in September 1933 for the **Society for Research in Chinese Architecture (`中国营造学社`)**, published in *Bulletin of the Society for Research in Chinese Architecture* (`《中国营造学社汇刊》`).
   - Established the foundational measured elevation, octagonal plan radii, double-eave 1F veranda (`重檐副阶`), and "outer-five, inner-nine" (`外五内九`) hidden mezzanine section drawings of the Sakyamuni Pagoda of Fogong Temple (`佛宫寺释迦塔`, built **1056 CE**, 2nd year of Qingning, Liao Dynasty `辽清宁二年`).

2. **Chen Mingda (`陈明达`) — *Yingxian Muta* (`《应县木塔》`, 文物出版社 / Cultural Relics Press, 1966)**
   - Definitive monograph establishing the **54 distinct `斗拱` (*dougong*) bracket types** (`~480` total sets across 5 visible stories and 4 concealed `平座/暗层` mezzanines) and the Liao/Song `材分` (*cai-fen*) modular system (`1 材 = 15 分°`, `1 栔 = 6 分°`, `1 足材 = 21 分°`; lower-story `分 = 16.0 mm` [`240 × 160 mm`], upper-story `分 = 14.0 mm` [`210 × 140 mm`]).
   - Encoded directly into [`reference_pack/yingxian_measurements.json`](../reference_pack/yingxian_measurements.json) and [`docs/dougong_54_catalog.json`](dougong_54_catalog.json) (`D01–D54`).

3. **Chinese Academy of Cultural Heritage (`中国文化遗产研究院`, CACH) & Shanxi Ancient Architecture Heritage Surveys (`山西省古建筑保护研究测绘档案`)**
   - Modern 3D LiDAR & precision elevation benchmarks reconciling total podium-to-finial height (**`67.31 m`**), 1F veranda octagonal plan diameter (**`30.27 m`**), two-tier stone podium (`4.40 m`), `11.11 m` wrought-iron lotus spire (`铁刹` + 8 wrought-iron wind chains), and ~`7,400`-ton North China larch (`华北落叶松`) & elm (`榆木`) timber mass.

4. **Historical Seismic & Shell-Impact Chronicles (`《应州志》` / `《山西通志》` & 1926 Field Survey)**
   - *Yingzhou Annals* (`《应州志》`) documents the catastrophic Yuan Dynasty reign of Toghon Temür (`元顺帝`) seven-day earthquake: *"元顺帝时地大震七日，塔傍舍宇皆倾圮，唯塔屹然不动"* (surrounding buildings collapsed over seven days of tremors while the wooden pagoda stood unshaken), alongside 40+ recorded earthquakes across 970 years and 200+ artillery shell impacts during the 1926 Fengtian–Shanxi war (`直奉/晋奉大战应州战役`).

---

## 2. Spotlight Card-by-Card Citation Mapping (`tools/add_titles_v3.py`)

| Card | Time Window | On-Screen Engineering Datum | Ground-Truth Repo File & Primary Citation |
| :---: | :---: | :--- | :--- |
| **01** | `0.55–4.80s` | `1056 CE` · `67.31 m` · `0 Iron Nails` · `107 yrs before Notre-Dame` | `reference_pack/yingxian_measurements.json` (`monument.*`) — Liang Sicheng 1933 Survey; Chen Mingda *Yingxian Muta* (1966). |
| **02** | `10.85–17.65s` | `54 Dougong Types` · `480 Bracket Sets` · `1.92 mm Clearance` | `docs/dougong_54_catalog.json` (`D01–D54`), `tools/check_assembly_v2.py` (`0.12 分 = 1.92 mm` mortise-tenon saddle clearance) — Chen Mingda 54-Type Taxonomy & Song *Yingzao Fashi* `材分` module. |
| **03** | `21.00–27.85s` | `Outer 5 / Inner 9` · `4 Concealed Diagonal Truss Rings` · `7,400 t` | `reference_pack/yingxian_measurements.json` (`stories`: `1F_hidden..4F_hidden`, `diagonal_braces_per_face: 6`) — Liang & Mo 1933 Architectural Section; CACH 3D LiDAR Survey. |
| **04** | `29.15–36.20s` | `57-Piece D05 Corner Bracket Disassembly` · `40+ Quakes & 200+ Shells` | `src/geometry_kernel/dougong_54.py` (`D05`), `tools/check_assembly_v2.py` (`0` piercings across 57 parts) — *Yingzhou Annals* (`《应州志》`) & 1926 shell-impact documentation. |
| **05** | `38.20–45.80s` | `11 m Liao Gilded Sakyamuni` · `Octagonal Caisson Ceiling (斗八藻井)` | `reference_pack/photos/06_interior_buddha_statue.jpg`, `src/geometry_kernel/interior_sanctum.py` — Fogong Temple 1F Liao polychrome sculpture & caisson archive. |
| **06** | `48.05–52.30s` | `Jin 《释迦塔》(1194)` · `Ming 《天下奇观》(1508)` · `Ming 《峻极神工》(1406)` | `reference_pack/photos/12..14_detail_2013_a..c.jpg`, `tools/build_plaques_v3.py` — 1:1 perspective-rectified historical epigraphy from Wikimedia Commons field photography (`reference_pack/photos/manifest.json`). |
