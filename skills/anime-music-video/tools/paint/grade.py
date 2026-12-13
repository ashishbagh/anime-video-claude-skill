"""Gentle warm grade for painted keyframes (anime models often lean teal-green).

  python3 grade.py in.jpg out.jpg [--warm 0.06] [--contrast 1.04] [--saturation 1.03]

--warm 0 leaves the colour balance alone; 0.04-0.08 suits night/monsoon scenes. Values above ~0.12 look orange.
"""
import argparse
import numpy as np
from PIL import Image, ImageEnhance

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--warm", type=float, default=0.06)
ap.add_argument("--contrast", type=float, default=1.04)
ap.add_argument("--saturation", type=float, default=1.03)
a = ap.parse_args()

im = Image.open(a.src).convert("RGB")
x = np.asarray(im, np.float32)
x[..., 0] *= 1 + a.warm            # lift red
x[..., 1] *= 1 + a.warm * 0.25     # a touch of green keeps skin natural
x[..., 2] *= 1 - a.warm            # pull blue
im = Image.fromarray(x.clip(0, 255).astype(np.uint8))
im = ImageEnhance.Contrast(im).enhance(a.contrast)
im = ImageEnhance.Color(im).enhance(a.saturation)
im.save(a.out, quality=95)
print("wrote", a.out)
