#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || { echo 'Linux x86_64 G4 only' >&2; exit 2; }
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits |
  awk -F, '/RTX PRO 6000/ && $2+0>=90000 {ok=1} END{exit !ok}' || { echo 'Expected G4 96 GB. No fallback.' >&2; exit 3; }
if ! command -v ffmpeg >/dev/null || ! command -v xz >/dev/null || ! ldconfig -p | grep 'libXrender.so' >/dev/null; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates xz-utils ffmpeg libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxfixes3
fi
mkdir -p cloud_render/cache
asset=blender-5.2.2-linux-x64.tar.xz
url="https://download.blender.org/release/Blender5.2"
(
  cd cloud_render/cache
  curl --retry 3 --fail --location "$url/blender-5.2.2.sha256" -o release.sha256
  grep -E "[ *]blender-5\.2\.2-linux-x64\.tar\.xz$" release.sha256 > linux.sha256
  if ! sha256sum -c linux.sha256; then
    curl --fail --location --retry 3 --continue-at - "$url/$asset" -o "$asset.part"
    sed 's/tar.xz$/tar.xz.part/' linux.sha256 | sha256sum -c -
    mv "$asset.part" "$asset"
  fi
  sha256sum -c linux.sha256
  if [[ ! -x "${asset%.tar.xz}/blender" ]]; then tar -xf "$asset"; fi
)
python3 -m pip install -q 'numpy>=1.26,<3' 'pillow>=10.4,<13' 'scipy>=1.12,<2'
python3 -c 'from src.blender.texture_library import checked_files; print("V2 verified maps",len(checked_files()))'
python3 cloud_render/assets.py
exec bash cloud_render/blender_g4.sh --python-expr 'import sys,os;sys.path.insert(0,os.getcwd());from src.blender.build_pagoda_cycles import optix;optix()'
