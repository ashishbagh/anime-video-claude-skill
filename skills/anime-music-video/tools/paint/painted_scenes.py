"""Writes compositions/<scene>.html for painted-keyframe scenes, from the project's painted.json.

Each scene is a list of shots. A shot is a painted keyframe (assets/paint/<name>.jpg) with a slow camera move;
shots cross-fade (1.2 s) at a song time or at a lyric line. On top, per scene and all optional: rain, mist,
lamp glows, lightning, or any other atmosphere (petals, snow, fireflies, stars, hearts, music notes), then the
title card and the karaoke lyrics. Pick the atmosphere from the song's mood; none is on by default.
If assets/clips/<name>.mp4 exists, it plays over the still (for shots animated with a video model).

Run after build.py has written timing_landscape.json (the scene cuts), then run build.py again.

  python3 painted_scenes.py <project>

painted.json:
{
  "scenes": {
    "s1-intro": {"title": true, "rain": 0.6, "mist": 1, "flash": [15.2],
                 "shots": [{"key": "s1-intro_5", "at": 0, "cam": [[1.12, 0, -2], [1.03, 0, 0]]},
                           {"key": "s1-intro_17", "at": 15.3, "cam": [[1.03, -2, 0], [1.1, 2, 1]]}]},
    "s2-chorus1": {"fx": {"petals": {"n": 30}, "fireflies": {"n": 20}}, "shots": [{"key": "s2-chorus1_17", "at": 0, "cam": [[1.1, 2, 2], [1.02, 0, 0]]},
                             {"key": "s2-chorus1_17", "at": "L2", "cam": [[1.03, -3, 0], [1.12, -4, -2]],
                              "glows": [{"x": 30, "y": 40, "r": 160}]}]}
  }
}
  key    keyframe file name in assets/paint/ without .jpg
  at     song seconds, or a lyric line id ("L2": the shot starts 0.8 s before that line)
  cam    [[scale, x%, y%] at the start, [scale, x%, y%] at the end]; keep scale >= 1.02 so edges never show
  glows  optional lamp glows, x/y in % of the frame, r in px
  rain   0..1, or a JS expression of t, e.g. "(t) => 0.25 + 0.75 * SG.prog(t, sc.S0 + 2, 6)"
  flash  song seconds of lightning flashes
  mist   0..1 drifting low mist
  fx     any other SG.fx layers, each {n, color, alpha, seed}: petals, snow, fireflies, stars, hearts, notes
         (sunny love song: petals + hearts; night: stars + fireflies; winter: snow; party: notes)
"""
import html, json, os, sys

VARS = ('[{"id":"T","type":"number","label":"Scene length (s)","default":20},'
        '{"id":"S0","type":"number","label":"Song time at scene start (s)","default":0}]')

proj = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
cfg = json.load(open(os.path.join(proj, "video.json")))
spec = json.load(open(os.path.join(proj, "painted.json")))
timing = json.load(open(os.path.join(proj, "timing_landscape.json")))
cuts = {s["id"]: s for s in timing["scenes"]}
lines = {l["id"]: l for l in json.load(open(os.path.join(proj, "lyrics.json")))["lines"]}
esc = lambda s: html.escape(s or "", quote=False)

for sid, s in spec["scenes"].items():
    if sid not in cuts:
        print("skip", sid, "(not in timing_landscape.json: run build.py first, or the scene was dropped)")
        continue
    p = sid.split("-")[0]
    S0, T = cuts[sid]["song_from"], cuts[sid]["length"]
    shots = s["shots"]
    starts = []
    for i, sh in enumerate(shots):
        at = sh.get("at", 0)
        song_t = at if not isinstance(at, str) else lines[at]["t0"] - 0.8
        starts.append(0.0 if i == 0 else round(min(max(0.5, song_t - S0), T - 1.5), 3))
    cams = []
    for i, sh in enumerate(shots):
        a = starts[i]
        b = starts[i + 1] + 1.2 if i + 1 < len(starts) else T
        name = sh["key"]
        clip = f"assets/clips/{name}.mp4"
        vid = ""
        if os.path.exists(os.path.join(proj, clip)):
            vid = (f'\n        <video id="{p}-v{i}" class="clip pt-img" src="{clip}" data-start="{a}" '
                   f'data-duration="{round(b - a, 3)}" data-track-index="{2 + i}" muted playsinline></video>')
        cam = sh.get("cam", [[1.08, 0, 0], [1.02, 0, 0]])
        cams.append(f'      <div class="pt-cam" id="{p}-cam{i}" data-from="{a}" data-to="{round(b, 3)}" '
                    f"data-cam='{json.dumps(cam)}' data-glow='{json.dumps(sh.get('glows', []))}'>\n"
                    f'        <img class="pt-img" src="assets/paint/{name}.jpg" alt="">{vid}\n'
                    f'        <div class="pt-glows"></div>\n      </div>')
    title = tjs = ""
    if s.get("title"):
        title = (f'    <div class="sg-title" data-hold>\n      <h1 id="{p}-t-title">{esc(cfg.get("title"))}</h1>\n'
                 f'      <p id="{p}-t-sub">{esc(cfg.get("artist"))}</p>\n'
                 f'      <small id="{p}-t-small">{esc(cfg.get("credits"))}</small>\n    </div>\n')
        tjs = f'      SG.titleCard(tl, "{p}", 1.2, Math.min(13.5, sc.T - 1.6));\n'
    opts = []
    if "rain" in s:
        opts.append(f"rain: {s['rain']}")
    if "mist" in s:
        opts.append(f"mist: {s['mist']}")
    if s.get("fx"):
        opts.append(f"fx: {json.dumps(s['fx'])}")
    if s.get("flash"):
        opts.append(f"flash: {json.dumps(s['flash'])}")
    cam_html = "\n".join(cams)
    out = f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; background: #070a1c; }}
  </style>
  <div id="root" data-composition-id="{sid}" data-width="1920" data-height="1080" data-composition-variables='{VARS}'>
    <div class="pt-paint" id="{p}-paint">
{cam_html}
      <canvas class="sg-fill" id="{p}-rainB"></canvas>
      <div class="pt-mist" id="{p}-mist"></div>
      <canvas class="sg-fill" id="{p}-rainF"></canvas>
    </div>
    <div class="sg-vignette"></div>
{title}    <div class="sg-lyrics" id="{p}-lyrics"></div>
  </div>
  <script>
    (function () {{
      const sc = SG.scene(window.__hyperframes.getVariables());
      const tl = gsap.timeline({{ paused: true }});
      const draw = PT.scene("{p}", sc, tl, {{ {", ".join(opts)} }});
      SG.drive(tl, sc, (t) => draw(t));
{tjs}      SG.karaoke(tl, sc, "#{p}-lyrics");
      window.__timelines["{sid}"] = tl;
    }})();
  </script>
</template>
"""
    os.makedirs(os.path.join(proj, "compositions"), exist_ok=True)
    open(os.path.join(proj, "compositions", f"{sid}.html"), "w").write(out)
    print("wrote", sid, "shots at", starts)
