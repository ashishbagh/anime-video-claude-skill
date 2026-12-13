"""Make a painted (anime) character sing with plain code: no AI video model.

The keyframe stays pixel-exact except for the mouth and the eyes:
  - mouth: an open-mouth shape drawn over the painted mouth, opened per syllable of every sung word in
    lyrics.json (word timings), shaped by the vowel (a = wide open, o/u = round, i/e = flat), held on long vowels
  - eyes: a blink every 2.5-5 s, cross-fading to a closed-eyes cel painted once per shot (closed_eyes.py)
  - a slow push-in toward the face, so the shot is not frozen even between lines

usage:
  sing.py image.jpg face.json lyrics.json out.mp4 --from 55.66 --to 77.5 --lines L4,L5 [--closed closed.jpg] [--audio song.mp3]

face.json (pixel coords in the image):
  {"mouth": [cx, cy, width], "eyes": [[x0, y0, x1, y1, lid_y], ...]}
"""
import argparse, json, math, re, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FPS = 24
SS = 4  # supersampling for smooth edges

ap = argparse.ArgumentParser()
ap.add_argument("image"); ap.add_argument("face"); ap.add_argument("lyrics"); ap.add_argument("out")
ap.add_argument("--from", dest="t0", type=float, required=True); ap.add_argument("--to", dest="t1", type=float, required=True)
ap.add_argument("--lines", required=True, help="comma-separated line ids this character sings")
ap.add_argument("--audio"); ap.add_argument("--closed", help="closed-eyes cel from closed_eyes.py (enables blinks)"); ap.add_argument("--zoom", type=float, default=1.06)
ap.add_argument("--w", type=int, default=1920); ap.add_argument("--h", type=int, default=1080)
a = ap.parse_args()

img = Image.open(a.image).convert("RGB")
face = json.load(open(a.face))
closed = Image.open(a.closed).convert("RGB") if a.closed else None
EYEMASK = Image.new("L", img.size, 0)
for x0, y0, x1, y1, _ in face["eyes"]:
    ImageDraw.Draw(EYEMASK).ellipse((x0 - 7, y0 - 7, x1 + 7, y1 + 8), fill=255)
EYEMASK = EYEMASK.filter(ImageFilter.GaussianBlur(3))
lines = [l for l in json.load(open(a.lyrics))["lines"] if l["id"] in a.lines.split(",")]
LINE = (52, 28, 30)          # anime line colour
MOUTH = (96, 34, 40)          # inside of the mouth
TONGUE = (196, 98, 100)

# ---- mouth openness over time: (open 0..1, width factor, height factor) per syllable ----
VOWEL = {"a": (1.0, 1.0), "o": (0.62, 0.95), "u": (0.55, 0.8), "i": (1.0, 0.45), "e": (0.95, 0.6)}
# Devanagari: every consonant or vowel letter starts a syllable; its vowel is the following matra (or the
# inherent "a"; a virama/halant joins it to the next consonant, and the final inherent a is silent in Hindi)
DEV_VOWEL = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ए": "e", "ऐ": "e", "ओ": "o", "औ": "o", "ऋ": "i"}
DEV_MATRA = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "े": "e", "ै": "e", "ो": "o", "ौ": "o", "ृ": "i", "ॉ": "o"}


def vowels(word):
    if re.search(r"[a-zA-Z]", word):
        return re.findall(r"[aeiou]+", word.lower()) or ["a"]
    out, chars = [], [c for c in word if "\u0900" <= c <= "\u097f"]
    for i, c in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if c in DEV_VOWEL:
            out.append(DEV_VOWEL[c])
        elif "\u0915" <= c <= "\u0939" or c in "क़ख़ग़ज़ड़ढ़फ़य़":
            if nxt == "\u094d":                 # halant: conjunct, no vowel of its own
                continue
            if nxt in DEV_MATRA:
                out.append(DEV_MATRA[nxt])
            elif i + 1 < len(chars) - 0 and any("\u0915" <= x <= "\u0939" for x in chars[i + 1:]):
                out.append("a")                  # inherent a inside the word
    return out or ["a"]


keys = []  # (t_start, t_end, peak, wf, hf)
for l in lines:
    for w in l["words"]:
        syl = vowels(w["w"])
        dur = w["t1"] - w["t0"]
        weights = [1.0] * len(syl); weights[-1] = 2.0      # the last vowel is the one that is held
        t = w["t0"]
        for s, wt in zip(syl, weights):
            d = dur * wt / sum(weights)
            wf, hf = VOWEL[s[-1]]
            keys.append((t, t + d, 1.0 if d > 0.25 else 0.75, wf, hf))
            t += d


def mouth_at(t):
    for s, e, peak, wf, hf in keys:
        if s <= t < e:
            u = (t - s) / max(e - s, 1e-3)
            att = min(1.0, (t - s) / 0.07)                         # 70 ms attack
            rel = 1.0 - max(0.0, (u - 0.8) / 0.2) * 0.75 if e - s < 0.6 else 1.0  # short syllables close a bit
            wob = 1.0 + 0.06 * math.sin(t * 2 * math.pi * 5) if e - s >= 0.6 else 1.0  # held vowels breathe
            return peak * att * rel * wob, wf, hf
    return 0.0, 1.0, 1.0


# ---- blinks: every 2.5-5 s, 5 frames, deterministic ----
rng = np.random.default_rng(7)
blinks, t = [], a.t0 + 1.2
while t < a.t1:
    blinks.append(t); t += rng.uniform(2.5, 5.0)
BLINK = [1, 1, 1]  # hard cut to the closed cel for 3 frames (125 ms), as in cel animation


def blink_at(t):
    for b in blinks:
        i = int((t - b) * FPS)
        if 0 <= i < len(BLINK):
            return BLINK[i]
    return 0.0


def draw_mouth(im, op, wf, hf):
    cx, cy, mw = face["mouth"]
    if op < 0.04:
        return
    W, H = mw * (0.55 + 0.45 * wf) * (0.7 + 0.3 * op), max(1.5, mw * 0.62 * hf * op)
    pad = int(mw)
    box = (int(cx - pad), int(cy - pad), int(cx + pad), int(cy + pad))
    patch = im.crop(box).resize(((box[2] - box[0]) * SS, (box[3] - box[1]) * SS), Image.LANCZOS)
    d = ImageDraw.Draw(patch)
    ox, oy = (cx - box[0]) * SS, (cy - box[1]) * SS
    # the painted mouth stroke sits at cy; the open mouth hangs from it
    top, bot = oy - 0.15 * H * SS, oy + 0.85 * H * SS
    d.ellipse((ox - W / 2 * SS, top, ox + W / 2 * SS, bot), fill=MOUTH, outline=LINE, width=SS)
    if H > 4:  # tongue
        d.chord((ox - W * 0.35 * SS, bot - 0.45 * H * SS, ox + W * 0.35 * SS, bot + 0.2 * H * SS), 180, 360, fill=TONGUE)
        d.ellipse((ox - W / 2 * SS, top, ox + W / 2 * SS, bot), outline=LINE, width=SS)
    im.paste(patch.resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS), box[:2])


def draw_blink(im, c):
    """Cross-fade the eye areas to the closed-eyes cel (made once per shot by closed_eyes.py)."""
    if c <= 0:
        return
    im.paste(Image.composite(closed, im, EYEMASK.point(lambda v: int(v * c))))


# ---- render ----
n = int(round((a.t1 - a.t0) * FPS))
cx, cy = face["mouth"][0], face["mouth"][1] - face["mouth"][2] * 3   # push in toward the middle of the face
cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{a.w}x{a.h}", "-r", str(FPS), "-i", "-"]
if a.audio:
    cmd += ["-ss", str(a.t0), "-t", str(a.t1 - a.t0), "-i", a.audio, "-af", "apad", "-c:a", "aac", "-b:a", "192k", "-shortest"]  # pad: the clip may outlast the audio
cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", a.out]
ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
W0, H0 = img.size
for i in range(n):
    t = a.t0 + i / FPS
    fr = img.copy()
    if closed:
        draw_blink(fr, blink_at(t))
    draw_mouth(fr, *mouth_at(t))
    k = i / max(n - 1, 1); k = k * k * (3 - 2 * k)
    z = 1 + (a.zoom - 1) * k
    cw, ch = a.w / z * W0 / a.w, a.h / z * W0 / a.w
    fx = min(max(W0 / 2 + (cx - W0 / 2) * k * 0.5 - cw / 2, 0), W0 - cw)
    fy = min(max(H0 / 2 + (cy - H0 / 2) * k * 0.5 - ch / 2, 0), H0 - ch)
    ff.stdin.write(fr.resize((a.w, a.h), Image.BICUBIC, box=(fx, fy, fx + cw, fy + ch)).tobytes())
ff.stdin.close(); ff.wait()
print("wrote", a.out, n, "frames,", len(keys), "syllables,", len(blinks), "blinks")
