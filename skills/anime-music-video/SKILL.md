---
name: anime-music-video
description: Turn a song into an anime-style lyric music video, made entirely on your own computer with free open-source models — the user gives the song file and pastes the lyrics; Claude splits and syncs every word offline, writes a shot list, paints anime keyframes locally with Animagine XL, upscales them with Real-ESRGAN, and brings them to life with code (camera moves, rain, mist, lamp glows, karaoke lyrics, title card), rendering a 1080p MP4 plus a 9:16 Instagram Reel. Use when the user asks for an anime music video, an anime lyric video, "anime scenes for this song", or invokes /anime-music-video.
argument-hint: "[no-reel|reel-only] [silent]"
---

# Song → anime music video (local, free)

`/anime-music-video [no-reel|reel-only] [silent]` + the pasted lyrics + the song file.

Output in `<project>/out/`: `<slug>.mp4` (1920×1080, full song), `<slug>_reel.mp4` + `_reel_cover.jpg`
(1080×1920, ~60 s from the first chorus).

`T="${CLAUDE_SKILL_DIR}/tools"` and `PT="${CLAUDE_SKILL_DIR}/tools/paint"`. Write these paths out in full
in every command: the variable is not exported to the shell.

**Reference project:** `${CLAUDE_SKILL_DIR}/examples/bhigi-bhigi-raaton-mein/` has the real `shots.json`
(prompts), `painted.json` (shots, camera moves, rain), and contact sheets from the video this skill was
built on: a rainy song, so it uses rain everywhere. Use it for structure, not for the look. More prompt
patterns for users are in the repo's PROMPTS.md.

## Hard rules

- **No paid generation.** Every image is painted by a local open-source model; every effect is code.
  Never call a paid image, video or voice API unless the user explicitly asks and accepts the cost.
- **Audio comes from the user.** Use only a file the user gives you. Never download a song from YouTube,
  Spotify, JioSaavn or similar. Without the file, do everything else (sections, shot list, keyframes,
  preview stills), then ask for it.
- **Credit the artists** on the title card (singers, composer, lyricist, film/album, year). Confirm the
  credits with one web search and list your sources.
- **Original characters only.** Prompts describe new characters (clothes, hair, setting), never the
  actors or a real person, and never a named character from an existing anime or film.
- Tell the user that a video using the original recording may be muted or claimed on YouTube or
  Instagram. Offer `silent`: render without audio and add the song from Instagram's music library.
- Never commit the audio or the MP4s.

## Setup (once per machine)

- **Node ≥ 22, FFmpeg, Chrome** (for HyperFrames rendering: `npx --yes hyperframes@0.9.67`).
- **Python tools for sync/build** need only `numpy`.
- **Painting** needs a Python venv with PyTorch + diffusers (Apple Silicon MPS, NVIDIA CUDA, or CPU):

```bash
python3 -m venv ~/.venvs/anime-video
~/.venvs/anime-video/bin/pip install -r "${CLAUDE_SKILL_DIR}/requirements.txt"
sh "${CLAUDE_SKILL_DIR}/tools/paint/get_weights.sh"     # Real-ESRGAN anime upscaler weights (~20 MB)
```

The first painting run downloads Animagine XL 4.0 (~7 GB) to `~/.cache/huggingface`. Call the venv's
python as `PY=~/.venvs/anime-video/bin/python`. If a venv already exists with torch + diffusers, reuse it.

**Memory.** SDXL needs ~10 GB free. On a 16 GB Mac, run one painting job at a time and never in parallel
with a render or another model; close heavy apps (browsers, VMs). Run long jobs detached
(`nohup … &`) and watch their logs, so a session restart does not kill them.

## 1. Lyrics → sections

Save the paste verbatim to a file, preview the split, fix with headers if needed:

```bash
python3 "${CLAUDE_SKILL_DIR}/tools/lyrics.py" lyrics.txt
```

`(x2)` repeats a line; `[Chorus]`, `[Verse 2]` headers set sections. Never hand-edit `lyrics.json`.

## 2. Scaffold

```bash
python3 "${CLAUDE_SKILL_DIR}/tools/new_song.py" <project> --title "<Song>" --artist "<Singers>" \
  --credits "<Film (Year)> · Music <Composer> · Lyrics <Lyricist>" --lyrics <file> [--audio <song file>]
```

One scene per section, plus `s1-intro` (title card) and `sN-outro`. The audio is copied to
`assets/song.<ext>`. Add a `.gitignore` with `assets/song.*`, `out/`, `.hyperframes/`, `vertical/`.

## 3. Sync (offline)

```bash
python3 "${CLAUDE_SKILL_DIR}/tools/align.py" <project>
```

Prints each line's start/end with flags (`LONG`, `SHORT`, `GAP`) and writes `<slug>.lrc`. Vocal envelope
(mid/side, 250–3500 Hz) + dynamic programming over syllable counts. Fix drift with
`--anchor L1=0:21.5` (ask the user when the first line starts) or `--lrc <file>`. Never invent timings.

## 4. Shot list (the creative part)

Works for any song: read its mood and language and design for that, not for the example. Pick the
**atmosphere per scene** from the mood (step 7): rain/mist for rainy or sad songs, petals/hearts for sunny
love songs, stars/fireflies for night, snow for winter, notes for party songs, or nothing. Nothing is on by
default. Lyrics in any script work (Latin, Devanagari and other Indic scripts, CJK, Arabic/Urdu).

Read the lyrics for meaning and write a short plan for the user: the world, one shared cast, and what
each section *shows*. Visualise the words ("aao na" → she reaches toward him). Choruses progress
(alone → together → resolved). Then write `<project>/shots.json`:

```json
{
 "style": "masterpiece, high score, great score, absurdres, anime screencap, soft glowing light, detailed background, <world>, ",
 "negative": "lowres, blurry, bad anatomy, bad hands, extra fingers, deformed face, text, watermark, 3d, realistic, nsfw",
 "allow": {"<shot>": ["<a negative tag this one shot needs>"]},
 "shots": {"s2-chorus1": "1boy, solo, <character tags>, <action>, <setting>, medium shot", "...": "..."}
}
```

Prompt rules that matter for Animagine XL (Danbooru-style tags work far better than sentences):

- **77-token limit** (CLIP): style + shot must fit, or the end is silently dropped. Keep shots short.
- **Count tags first:** `1boy`, `1girl`, `2boys`, `solo`. Add `solo` when there is one person; extra
  people appear otherwise. If the model still adds someone, inpaint them out rather than fighting it.
- **Lock the cast in words** and repeat the same tags in every shot: skin tone, eye colour
  (`dark brown eyes`), hair (`long black hair, hair down`, `white hair bun`), clothes. Put unwanted
  traits in `negative` (`blue eyes`, `lipstick`, `short hair`, `kimono` for Indian clothing).
- **Clothing:** name it plainly (`saree`, `kurta`, `dhoti`, `topless male`) and negative-out the
  model's default (`kimono, japanese clothes, robe`).
- **Framing:** `close-up`, `medium shot`, `cowboy shot`, `full body`, `wide shot`; small figures are the
  most common failure, so prefer medium shots for people.
- A tag in the shared negative blocks it everywhere (e.g. `child`); use `allow` to lift it for one shot.

## 5. Paint keyframes (local)

```bash
PYTORCH_ENABLE_MPS_FALLBACK=1 $PY "${CLAUDE_SKILL_DIR}/tools/paint/keyframes.py" <project>/shots.json <project>/keyframes \
  --model animagine-xl --seeds 5,17 --w 1344 --h 768          # 9:16 project: --w 768 --h 1344
$PY "${CLAUDE_SKILL_DIR}/tools/paint/contact_sheet.py" <project>/keyframes <project>/keyframes_contact.jpg
```

~2 min per image on an M-series Mac. Existing files are skipped, so re-runs only paint what is missing
(`--only a,b` for specific shots; move rejected versions aside first). **Show the contact sheet to the
user and agree on one pick per shot before going on.** Look at every image yourself: count people,
check faces, eyes, hands, clothes and that the action matches the line.

## 6. Upscale + grade

```bash
$PY "${CLAUDE_SKILL_DIR}/tools/paint/upscale.py" v3 2688 1536 <project>/keyframes/<pick>.png <project>/assets/paint/<pick>.png
$PY "${CLAUDE_SKILL_DIR}/tools/paint/grade.py" <project>/assets/paint/<pick>.png <project>/assets/paint/<pick>.jpg --warm 0.06
```

`v3` is fast and clean for anime; `6b` is slower and sharper. Upscale to 2× the frame so camera moves
stay crisp. Grade gently: anime models lean teal.

## 7. Scenes

Write `<project>/painted.json` (format in `tools/paint/painted_scenes.py`; example in `examples/`):
per scene, a list of shots `{key, at, cam, glows}` plus the atmosphere (`rain`, `mist`, `flash`,
`fx: {petals, hearts, snow, fireflies, stars, notes}`, all optional) and `title`. A shot can start at
a lyric line (`"at": "L6"`), so cuts land on the words. Camera moves are slow (scale 1.02–1.15, a few %
of pan). Then:

```bash
python3 "${CLAUDE_SKILL_DIR}/tools/build.py" <project>                      # writes timing_landscape.json
python3 "${CLAUDE_SKILL_DIR}/tools/paint/painted_scenes.py" <project>       # writes compositions/*.html
python3 "${CLAUDE_SKILL_DIR}/tools/build.py" <project>                      # final index.html
```

Scenes dropped by build.py (e.g. an outro beyond the song's end) are skipped with a note.

**Optional, character singing without an AI video model:** `sing.py` opens a painted mouth per syllable
from the word timings and blinks with a closed-eyes cel (`closed_eyes.py`). Front-facing close-ups only.
Write its output to `assets/clips/<key>.mp4`; painted_scenes.py plays a clip over its still when present.

## 8. Check, render, deliver

```bash
cd <project> && npx --yes hyperframes@0.9.67 check --json
npx --yes hyperframes@0.9.67 snapshot --at <t…>        # 1–2 per scene, at key lines
npx --yes hyperframes@0.9.67 render -o out/<slug>.mp4  # detached; ~2–3 min per minute of song
python3 "${CLAUDE_SKILL_DIR}/tools/build.py" <project> --vertical --reel
npx --yes hyperframes@0.9.67 render -o out/<slug>_reel.mp4
python3 "${CLAUDE_SKILL_DIR}/tools/build.py" <project>  # leave index.html on the landscape build
```

Look at every snapshot: the lyric on screen is the line being sung, nothing covers the lyrics, the
portrait crop keeps faces. If a render was built before the song file existed it has no audio: re-run
build.py. Verify with `ffprobe` (h264 + aac, duration = song). Send the MP4s and report: length, reel
window, how sync was done and the least certain lines, credits with sources, the copyright note.

## What did not work (so you don't repeat it)

- **AnimateDiff on the keyframes:** every frame repainted → shimmering faces and soft detail.
- **Depth-map parallax:** no tearing, but felt like a slideshow; users rejected it.
- **Image-to-video models (LTX-Video) locally:** real motion, but faces drift (eye colour changes,
  characters swap actions). Use only for wide shots, re-check every clip, keep prompts to one simple
  motion per person, and say "static camera" and "faces stay the same".
- **Rendering with many decoders open:** one ffmpeg decoder per frame froze a 16 GB Mac. Open one per
  clip, close it when the clip ends, and watch the process count during long renders.
