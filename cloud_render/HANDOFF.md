# Phase B · G4 operator sheet

This directory does not create, select, stop or manage a Colab runtime. Use the handoff archive only in a new, user-coordinated Linux x86-64 G4 environment with a 96 GB NVIDIA RTX PRO 6000. Extract to local SSD. Preserve the whole extracted tree. No secrets are needed.

## First run

From the top of the extracted tree, verify the contents and initialize the renderer.

```sh
sha256sum -c CONTENTS.sha256
bash cloud_render/setup_g4.sh
bash cloud_render/lookdev_6shots.sh
```

Setup checks the GPU model and memory, obtains the [official 5.2.2 archive and release checksum](https://download.blender.org/release/Blender5.2/), verifies the Linux x64 download, populates the 4K cache via the supplied Poly Haven catalogue and inspects Cycles' OptiX device list. An absent device is fatal. There is no CPU fallback. The launchers use Blender's bundled Python. The independent packer needs system Python with NumPy and Pillow. Output is under `cloud_render/output/lookdev/` unless an absolute `--out` directory is supplied. Use the same location on a resume. To save the packed scene, add `--save-blend` on initial launch. Allow space for both the external cache and the packed file.

| Frame | Review the actual Cycles still at 2560 × 1440 |
|---:|---|
|148|Courtyard scale, taper, shadow depth, winter light and grey veranda posts|
|414|85 mm f/2.8, 50 mm field at the D05 joint, grain scale and rack focus|
|671|Cut through the second concealed truss ring, seat visibility and transparency depth|
|1098|1F throne, hand and topknot clearance, shafts through open doors and incense|
|1508|Hip silhouette, five pierced bands, eight chain attachments and highlight noise|
|1746|Withdrawal, date typography and contrast against the valley|

Check frame 792 as an optional additional detail with `--frames 792` and a **different output directory**. Review the six stills before any animation. Record render durations, warm/cold GPU memory and a reference image before changing samples or resolution. For source changes start a fresh output tree. Inspect original task receipts before any retry.

## After lookdev acceptance

```sh
bash cloud_render/animatic_540p.sh
python3 cloud_render/pack_and_verify.py cloud_render/output/animatic --mode animatic --pack animatic.mp4
```

The odd frames play at 12 fps. This preserves the full 75 seconds. Check the three editorial boundaries at 528/529, 912/913 and 1224/1225. Review the time wave, cut edge, flying assembly, plaques, chimes, section closure and final fade. Do not advance to final production until the animatic has been reviewed.

## Final pool after approval

Preview with `python3 cloud_render/render_pool.py`. The included runner understands the four columns of `final_pool_manifest.txt`. This is a self-contained dispatcher. It requires no account-management tool. On each of four already prepared workers use its own number 1 through 4 in the command below.

```sh
python3 cloud_render/render_pool.py --worker 1 --run
```

The default final is 2560 × 1440, 192 samples. One persistent Blender process per worker handles 450 frames. Stop on exceptions. See `settings.json`, `frames.jsonl` and any preserved partial files. Copy all four complete directories `w1` through `w4` with their individual receipts, plus an offline copy of each, before relinquishing any temporary storage. Recheck the pool on a single Linux GPU host.

```sh
python3 cloud_render/pack_and_verify.py cloud_render/output/final
python3 cloud_render/pack_and_verify.py cloud_render/output/final --pack yingxian-1440p.mp4
```

The packer validates every frame against SHA-256 receipts, dimensions, decode, duplicates and coverage. It ranks low-motion high-frequency changes for visual crawl review. It cannot certify temporal consistency without watching the film. The optional NVENC path checks for BT.709 metadata, stereo sound, expected frame count and durations. It never deletes the source PNGs. If FFmpeg lacks h264_nvenc, keep the verified sequence and use an NVENC-enabled build on the G4.

For one-shot or 4K work the underlying arguments are available directly.

```sh
bash cloud_render/blender_g4.sh --python src/blender/render_cli.py -- --mode lookdev --res 3840x2160 --samples 160 --frames 148,414 --out /content/independent-test --resume
```

A changed source fingerprint, size or sample count requires an independent output directory. A local dry run validates only files, the queue, CLI parsing and mathematical cameras. The first G4 check remains a real runtime test of Blender, GPU allocation, texture retrieval, the scene, and the six images.
