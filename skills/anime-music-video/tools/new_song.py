#!/usr/bin/env python3
"""Scaffold a song → animated lyric video project.

    python3 new_song.py song-videos/bhigi-bhigi-raaton-mein --title "Bhigi Bhigi Raaton Mein" \
        --artist "Kishore Kumar, Lata Mangeshkar" --credits "Ajnabee (1974) · Music R. D. Burman" \
        --lyrics lyrics.txt [--audio ~/song.mp3]

Writes video.json (scenes), lyrics.json (parsed lines + sections, timings empty until align.py),
lyrics.txt (the paste), compositions/<scene>.html stubs, assets/ (fonts, libs, song.css, theme.css).
The audio is copied to assets/song.<ext> and git-ignored (it is the user's copyrighted file).
"""
import argparse
import os
import re
import shutil

from common import SKILL, save_json
from lyrics import parse

STUB = """<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
  </style>
  <div id="root" data-composition-id="{id}" data-width="1920" data-height="1080"
       data-composition-variables='[{{"id":"T","type":"number","label":"Scene length (s)","default":20}},{{"id":"S0","type":"number","label":"Song time at scene start (s)","default":0}}]'>
    <div class="sg-sky"></div>
    <canvas id="{p}-fx" class="sg-fill"></canvas>
    <!-- {note} -->
{extra}    <div class="sg-vignette"></div>
    <div class="sg-lyrics" id="{p}-lyrics"></div>
  </div>
  <script>
    (function () {{
      const sc = SG.scene(window.__hyperframes.getVariables());
      const tl = gsap.timeline({{ paused: true }});
      const fx = SG.fx(document.getElementById("{p}-fx"), {{ stars: {{ n: 120 }}, rain: {{ n: 380 }} }});
      SG.drive(tl, sc, (t) => {{ fx(t); }});
      SG.karaoke(tl, sc, "#{p}-lyrics");
{tlextra}      window.__timelines["{id}"] = tl;
    }})();
  </script>
</template>
"""

TITLE_EXTRA = """    <div class="sg-title" data-hold>
      <h1 id="{p}-t-title">{title}</h1>
      <p id="{p}-t-sub">{artist}</p>
      <small id="{p}-t-small">{credits}</small>
    </div>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--title", required=True)
    ap.add_argument("--artist", default="")
    ap.add_argument("--credits", default="", help="film / album · composer · lyricist (shown on the title card)")
    ap.add_argument("--lyrics", required=True, help="text file with the pasted lyrics")
    ap.add_argument("--audio", help="the user's song file (mp3/m4a/wav/flac)")
    ap.add_argument("--max-lines", type=int, default=8, help="split sections longer than this into two scenes")
    a = ap.parse_args()

    d = os.path.abspath(a.dir)
    os.makedirs(os.path.join(d, "compositions"), exist_ok=True)
    shutil.copytree(os.path.join(SKILL, "template", "assets"), os.path.join(d, "assets"), dirs_exist_ok=True)
    raw = open(a.lyrics, encoding="utf-8").read()
    with open(os.path.join(d, "lyrics.txt"), "w", encoding="utf-8") as f:
        f.write(raw)
    lines, sections = parse(raw)
    slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")

    audio = "assets/song.mp3"
    if a.audio:
        ext = os.path.splitext(a.audio)[1].lower() or ".mp3"
        audio = f"assets/song{ext}"
        shutil.copy(a.audio, os.path.join(d, audio))

    scenes = [{"id": "s1-intro", "lines": []}]
    for s in sections:
        ids = s["lines"]
        parts = [ids] if len(ids) <= a.max_lines else [ids[: (len(ids) + 1) // 2], ids[(len(ids) + 1) // 2:]]
        for k, part in enumerate(parts):
            name = s["id"] + ("" if len(parts) == 1 else "abc"[k])
            scenes.append({"id": f"s{len(scenes) + 1}-{name}", "lines": part, "kind": s["kind"]})
    scenes.append({"id": f"s{len(scenes) + 1}-outro", "lines": []})

    cfg = {
        "title": a.title, "artist": a.artist, "credits": a.credits, "slug": slug,
        "audio": audio,
        "lead_max": 6.0,          # a scene may start up to this long before its first sung line
        "scenes": scenes,
        "reel": {"from": None, "to": None},   # song seconds; null = auto (first chorus, ~60 s)
        "styles": ["assets/theme.css", "assets/painted.css"],
        "scripts": ["assets/painted.js"],   # painted-keyframe scenes (tools/paint/painted_scenes.py)
        "three": False,
    }
    save_json(os.path.join(d, "video.json"), cfg)
    save_json(os.path.join(d, "lyrics.json"), {"lines": lines, "sections": sections})
    if not os.path.exists(os.path.join(d, "assets", "theme.css")):
        with open(os.path.join(d, "assets", "theme.css"), "w") as f:
            f.write("/* project palette + scene-specific portrait rules (every portrait declaration !important) */\n"
                    ":root { }\n@media (orientation: portrait) { }\n")
    by = {l["id"]: l for l in lines}
    for sc in scenes:
        p = os.path.join(d, "compositions", f"{sc['id']}.html")
        if os.path.exists(p):
            continue
        pre = sc["id"].split("-")[0]
        extra, tlextra = "", ""
        if sc["id"] == "s1-intro":
            extra = TITLE_EXTRA.format(p=pre, title=a.title, artist=a.artist, credits=a.credits)
            tlextra = f'      SG.titleCard(tl, "{pre}", 0.6, null);\n'
            note = "instrumental intro: set the world up, title card"
        elif sc["lines"]:
            note = "lyrics: " + " / ".join(by[i]["text"] for i in sc["lines"])
        else:
            note = "outro: last notes, credits"
        with open(p, "w") as f:
            f.write(STUB.format(id=sc["id"], p=pre, note=note.replace("--", "-"), extra=extra, tlextra=tlextra))
    with open(os.path.join(d, ".gitignore"), "w") as f:
        f.write(".hyperframes/\nnode_modules/\nsnapshots/\nvertical/\nout/work-*/\nout/.*hf-transaction*/\n"
                "assets/song.*\n!assets/song.css\nassets/audio/\nout/*.mp4\n")
    print("scaffolded", d)
    for sc in scenes:
        print(f"  {sc['id']:<16} {len(sc['lines'])} lines")
    if not a.audio:
        print(f"no audio yet: put the user's song at {os.path.join(d, audio)}")


if __name__ == "__main__":
    main()
