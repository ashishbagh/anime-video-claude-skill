"""Contact sheet of painted keyframes, labelled, so the user can pick one version per shot.

  python3 contact_sheet.py <keyframes_dir> <out.jpg> [--cols 4] [--w 480]
"""
import argparse, glob, os
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("dir"); ap.add_argument("out")
ap.add_argument("--cols", type=int, default=4); ap.add_argument("--w", type=int, default=480)
a = ap.parse_args()
files = sorted(f for f in glob.glob(os.path.join(a.dir, "*.png")) + glob.glob(os.path.join(a.dir, "*.jpg")))
if not files:
    raise SystemExit("no images in " + a.dir)
first = Image.open(files[0]); w = a.w; h = round(first.height * w / first.width); bar = 34
rows = (len(files) + a.cols - 1) // a.cols
sheet = Image.new("RGB", (a.cols * w, rows * (h + bar)), (18, 20, 26)); d = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
except OSError:
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
    except OSError:
        font = ImageFont.load_default()
for i, f in enumerate(files):
    x, y = (i % a.cols) * w, (i // a.cols) * (h + bar)
    d.text((x + 8, y + 6), os.path.splitext(os.path.basename(f))[0], fill=(235, 235, 235), font=font)
    sheet.paste(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), (x, y + bar))
sheet.save(a.out, quality=88)
print("wrote", a.out, len(files), "images")
