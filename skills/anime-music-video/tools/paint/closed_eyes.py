"""Paint a closed-eyes version of a keyframe (once per shot), for sing.py's blinks.

Like an animator drawing one extra cel: the anime model repaints only the eye areas (inpainting), on a crop
around the face upscaled to the model's resolution; the result is pasted back with a soft mask, so the rest of
the frame stays pixel-exact.

usage: closed_eyes.py image.jpg face.json out.jpg [--prompt "1girl, ..."] [--seed 5]
face.json: see sing.py ("eyes": [[x0, y0, x1, y1, lid_y], ...])
"""
import argparse, json
import numpy as np, torch
from PIL import Image, ImageDraw, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("image"); ap.add_argument("face"); ap.add_argument("out")
ap.add_argument("--prompt", default="1girl, solo, closed eyes, eyelashes, anime screencap, soft lighting")
ap.add_argument("--seed", type=int, default=5); ap.add_argument("--strength", type=float, default=0.85)
a = ap.parse_args()

img = Image.open(a.image).convert("RGB")
eyes = json.load(open(a.face))["eyes"]
ex0 = min(e[0] for e in eyes); ey0 = min(e[1] for e in eyes); ex1 = max(e[2] for e in eyes); ey1 = max(e[3] for e in eyes)
cx, cy = (ex0 + ex1) / 2, (ey0 + ey1) / 2
side = int(max(ex1 - ex0, ey1 - ey0) * 3.2)                     # face-sized square crop
box = (int(cx - side / 2), int(cy - side / 2), int(cx + side / 2), int(cy + side / 2))
crop = img.crop(box)
S = 1024
mask = Image.new("L", img.size, 0)
d = ImageDraw.Draw(mask)
for x0, y0, x1, y1, _ in eyes:
    d.ellipse((x0 - 5, y0 - 5, x1 + 5, y1 + 6), fill=255)
mcrop = mask.crop(box)

from diffusers import StableDiffusionXLInpaintPipeline, AutoencoderKL, EulerAncestralDiscreteScheduler
dt = torch.float16
vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=dt)
pipe = StableDiffusionXLInpaintPipeline.from_pretrained("cagliostrolab/animagine-xl-4.0", vae=vae, torch_dtype=dt)
pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
pipe.to("mps"); pipe.enable_attention_slicing(); pipe.vae.enable_tiling()
res = pipe(a.prompt, negative_prompt="open eyes, looking at viewer, eye whites, iris, pupils, lowres, blurry, bad anatomy",
           image=crop.resize((S, S), Image.LANCZOS), mask_image=mcrop.resize((S, S)).filter(ImageFilter.MaxFilter(9)),
           width=S, height=S, num_inference_steps=28, guidance_scale=6.0, strength=a.strength,
           generator=torch.Generator("cpu").manual_seed(a.seed)).images[0]
res = res.resize(crop.size, Image.LANCZOS)
soft = mcrop.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))
out = img.copy(); out.paste(Image.composite(res, crop, soft), box[:2])
out.save(a.out, quality=95)
print("wrote", a.out, "crop", box)
