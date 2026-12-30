# 应县木塔 · 1056　V2 导演剪辑版

本包供已分配的 Linux x86-64 G4 使用。目标硬件是 96 GB RTX PRO 6000，渲染器为 Blender 5.2.2 Cycles OptiX。交接时仅完成本地离线检查。画质、出帧速度、并发显存和编码器可用性均需云端实测。

## 先做双画幅 LookDev

将压缩包和同名校验文件放到空的本地 SSD 目录，执行以下命令。不要解压进既有工程或 V1 输出目录。

```bash
sha256sum -c Yingxian1056-G4-V2.sha256
unzip -q Yingxian1056-G4-V2.zip
cd Yingxian1056-G4-V2
sha256sum -c CONTENTS.sha256
bash cloud_render/setup_g4.sh
bash cloud_render/lookdev_v2.sh
```

初始化脚本核查 GPU、官方 Blender 包校验和与 OptiX 设备。9 套 Poly Haven 基材的 45 张 4K 贴图和两张 HDRI 在 G4 写入 `cloud_render/cache/pbr/`。12 组共 46 张定制贴图直接读取 `textures_v2/`。每次启动会复核清单、字节数和 SHA-256。保留整棵解压目录，尤其是 `web/public/assets/signs/` 下的 24 张匾额色图与高度图。

横版使用 36 mm 水平片门和 1920 × 1080 像素。竖版使用 36 mm 垂直片门和 1080 × 1920 像素，独立求解运镜。两版都用 64 采样和同一条 24 fps 时间线。查看 `cloud_render/output/v2_lookdev_16x9/` 和 `v2_lookdev_9x16/` 中的 `verified.json`、`performance.json` 和逐帧回执。

只需回传 `cloud_render/output/v2_review_jpeg.tar`。它含两张联系表、16 张 1:1 局部图，每张小于 600,000 字节。原始 PNG 留在 G4。

| 帧 | 双画幅复核内容 |
|---|---|
| F0048 | 柏枝边缘、牌坊与塔的遮挡、山脊和晨雾 |
| F0180 | 145 mm 层檐压缩、风铎、飞鸟轮廓 |
| F0310 | D05 木纹、薄霜、梁枋彩画、前景风铎虚化 |
| F0445 | 檐下材质复原与升温、霜气过渡 |
| F0610 | 南向 120° 剖面、四道暗层斜戗和端面封口 |
| F0780 | D05 交互斗、下昂分次落位、侧光木屑 |
| F1040 | 一层佛像、六间壁画、藻井、香烟和斜射光 |
| F1680 | 台基、院落与街巷、红墙盐霜、双层恒山远景 |

完整镜头包含 8 个主切点和第 8 镜内部 F1260 的 60 → 110 mm 匹配切。可在额外目录检查 F1259、F1260、F1363 和 F1740，保留标准八帧的完整性。

```bash
bash cloud_render/blender_g4.sh --python src/blender/render_cli.py -- \
  --mode lookdev --aspect 9x16 --frames 1259,1260,1363,1740 \
  --out cloud_render/output/v2_extra_9x16 --resume
```

## LookDev 审核后再启动成片

两个画幅在同一块卡上依次运行。每个命令使用 4 个常驻进程，步长为 4，每进程 450 帧。先检查原任务和回执，再恢复同一版本。每个输出目录有独立的批次锁与 4 份逐帧日志。改动代码、素材或参数时保留已有结果，改用新的解压目录。

```bash
bash cloud_render/run_final_v2.sh --aspect 16x9
bash cloud_render/run_final_v2.sh --aspect 9x16
python3 cloud_render/short45.py --pack
```

- 成片和源帧分别保存在 `cloud_render/output/v2_final_16x9/` 和 `cloud_render/output/v2_final_9x16/`。每个画幅共 1,800 帧，75 秒。使用 `audio/yingxian_master.wav`，48 kHz 双声道 24 位。五次榫卯主落位在 F716、F740、F764、F805、F850。
- `short45_edl.json` 按 2 → 1 → 3 → 4 → 6 → 7 → 8 → 9 取现有竖版帧。画面区间双端包含，音频区间左闭右开。每帧 2,000 个立体声采样，合计 1,152 帧、48 秒。非连续切口两侧各淡化 5 毫秒，成片为竖版目录中的 `yingxian_v2_short48.mp4`，无需重渲染。
- `performance.json` 汇总回执均时与每 2 秒采集的整卡显存。分别对照 18 秒/帧和 45 GiB 目标。抽样可能遗漏尖峰，首帧编译会影响均时。样片单进程成绩不能证明四进程负载。
- NVENC 需要 G4 上支持 `h264_nvenc` 的 FFmpeg。编码失败时保留所有 PNG、回执和部分文件。确认编码器可用后可单独调用 `pack_and_verify.py` 复核和封装。

## 复查与范围

系统 Python 建议 3.12，使用 `requirements.txt` 和 FFmpeg。以下命令不启动 Blender。

```bash
python3 -m src.geometry_kernel.verify_geometry --detail both
python3 tools/check_kit.py
python3 tools/check_assembly_v2.py
python3 tools/camera_gate.py
python3 audio/render_audio.py --check
python3 src/blender/render_cli.py --mode lookdev --aspect 16x9 --dry-run
python3 src/blender/render_cli.py --mode lookdev --aspect 9x16 --res 1080x1920 --dry-run
python3 src/blender/render_cli.py --mode final --aspect 9x16 --res 1080x1920 --dry-run
```

检查脚本会刷新 `docs/` 内的本地报告，首次验包请先执行 `sha256sum -c CONTENTS.sha256`。几何统计基于置换前的展开网格。实心构件检验拓扑、支承包络、柱架与相邻铺作干涉，枝卡与山幕另验开放边界和 UV。D05 为依照本项目榫槽、尺度和支承关系编排的复原动画，古镇为环境复原。全场结构认证、历史唯一性与“50×”画质量化均不在离线检查范围内。
