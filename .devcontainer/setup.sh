#!/usr/bin/env bash
# Plan B cartoon environment: Blender (Grease Pencil / headless 2D rig) + ffmpeg + Xvfb.
# OpenToonz ships no Linux builds (checked v1.5-v1.8, mac/win only), so Blender GP is the 2D tool.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
sudo apt-get update -y
sudo apt-get install -y --no-install-recommends \
  ffmpeg xvfb xz-utils wget ca-certificates python3 python3-pip fontconfig \
  libgl1 libegl1 libglib2.0-0 libxrender1 libxi6 libxkbcommon0 libsm6 libice6 libdbus-1-3
BLENDER_VER=4.5.17
wget -q "https://download.blender.org/release/Blender4.5/blender-${BLENDER_VER}-linux-x64.tar.xz" -O /tmp/blender.tar.xz
sudo mkdir -p /opt/blender
sudo tar -xJf /tmp/blender.tar.xz -C /opt/blender --strip-components=1
rm -f /tmp/blender.tar.xz
sudo ln -sf /opt/blender/blender /usr/local/bin/blender
blender -b --version | head -2
ffmpeg -version | head -1
echo "PLANB_ENV_READY"
