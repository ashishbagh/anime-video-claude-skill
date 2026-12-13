#!/bin/sh
# Downloads the two Real-ESRGAN anime upscaler weights (BSD-3-Clause, from the official Real-ESRGAN releases)
# into tools/paint/weights/, under the names upscale.py expects. Run once.
set -e
D="$(cd "$(dirname "$0")" && pwd)/weights"
mkdir -p "$D"
[ -f "$D/animev3.pth" ] || curl -L --fail -o "$D/animev3.pth" \
  https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth
[ -f "$D/x4anime.pth" ] || curl -L --fail -o "$D/x4anime.pth" \
  https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth
ls -la "$D"
