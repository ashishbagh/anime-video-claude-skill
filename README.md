# Anime Music Video: a Claude Code skill

Turn **any song** into an **anime-style lyric music video**, made entirely on your own computer with free,
open-source models. Any mood (rainy romance, sunny love song, sad, festive, party, devotional) and any
language (English, Hindi, Bengali, Tamil, Telugu, Punjabi, Korean, Japanese, Urdu...). You give Claude Code
the song file and paste the lyrics; it does the rest:

1. **Splits and syncs** every lyric line and word to the recording, offline.
2. **Writes a shot list** that acts out what the words mean, with one consistent cast.
3. **Paints anime keyframes** locally with [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0).
4. **Upscales** them with [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (anime models).
5. **Brings them to life in code** with [HyperFrames](https://www.npmjs.com/package/hyperframes) + GSAP:
   slow camera moves, karaoke lyrics, a title card with credits, and an atmosphere picked per scene from
   the song's mood: rain, mist, lightning, petals, hearts, snow, fireflies, stars, music notes, lamp glow.
6. **Renders** a 1080p MP4 of the full song and a 9:16 Instagram Reel with FFmpeg.

No paid image, video or voice APIs. The only cost is your computer's time.

| Keyframes (Animagine XL) | Final video frames |
|---|---|
| ![contact sheet](skills/anime-music-video/examples/bhigi-bhigi-raaton-mein/contact_sheet.jpg) | ![snapshots](skills/anime-music-video/examples/bhigi-bhigi-raaton-mein/snapshots.jpg) |

## Install

In Claude Code:

```
/plugin marketplace add ashishbagh/anime-video-claude-skill
/plugin install anime-video@anime-video-skills
```

Or from a terminal:

```bash
claude plugin marketplace add ashishbagh/anime-video-claude-skill
claude plugin install anime-video@anime-video-skills --scope user
```

Or copy the skill folder by hand:

```bash
git clone https://github.com/ashishbagh/anime-video-claude-skill
cp -r anime-video-claude-skill/skills/anime-music-video ~/.claude/skills/
```

## Requirements

| What | Why |
|---|---|
| **Node.js 22+** and **Google Chrome** | HyperFrames renders the HTML scenes (`npx hyperframes`, no install needed) |
| **FFmpeg** | audio analysis, encoding (`brew install ffmpeg`) |
| **Python 3.10+** with a venv | painting and upscaling (see below) |
| **GPU**: Apple Silicon (M1+, 16 GB RAM) or NVIDIA (8 GB+ VRAM) | Animagine XL is an SDXL model, ~2 min per image on an M-series Mac. CPU works but is very slow. |
| **~10 GB disk** | the model (~7 GB, downloaded on first use) and upscaler weights |

Set up the painting environment once:

```bash
python3 -m venv ~/.venvs/anime-video
~/.venvs/anime-video/bin/pip install -r ~/.claude/skills/anime-music-video/requirements.txt
sh ~/.claude/skills/anime-music-video/tools/paint/get_weights.sh
```

(If you installed as a plugin, the skill lives in the plugin's folder; Claude knows the path, so you can
simply ask it to run the setup.)

## Use

**New here? Start with [PROMPTS.md](PROMPTS.md)**: copy-paste prompts for every stage, mood recipes,
image-prompt tips and fixes.

Open Claude Code in an empty folder and run:

```
/anime-video:anime-music-video
```

then paste the lyrics and give the path to your song file (MP3/M4A/WAV). Or just say
*"make an anime music video for this song"* and paste the lyrics.

Options: `no-reel` (skip the 9:16 cut), `reel-only`, `silent` (no audio in the render; add the song from
Instagram's music library so the post is not muted).

### What happens, step by step

| Step | Tool | Time on an M2 Mac |
|---|---|---|
| Split lyrics into sections | `tools/lyrics.py` | instant |
| Scaffold the project | `tools/new_song.py` | instant |
| Sync every line + word to the vocals (offline DP alignment) | `tools/align.py` | ~10 s |
| Write the shot list (Claude) | `shots.json` | you review it |
| Paint 2 versions per shot | `tools/paint/keyframes.py` (Animagine XL) | ~2 min per image |
| Pick the best of each from a contact sheet | `tools/paint/contact_sheet.py` | you choose |
| Upscale + warm grade | `tools/paint/upscale.py`, `grade.py` | seconds |
| Build the scenes (camera moves, rain, glows, karaoke) | `tools/paint/painted_scenes.py`, `tools/build.py` | instant |
| Check, snapshot, render 1080p + Reel | `npx hyperframes` | ~2–3 min per minute of song |

Optional: `tools/paint/sing.py` makes a character's mouth open on every sung syllable (plus blinks with a
closed-eyes cel from `closed_eyes.py`), without any video model.

### Tips that make a big difference

- **Prompts are Danbooru tags, not sentences.** Start with `1boy`/`1girl`/`solo`, then appearance, action,
  setting, framing. Keep it under 77 tokens.
- **Lock the cast.** Repeat the same hair, eye colour, skin and clothes tags in every shot, and put the
  traits you don't want (`blue eyes`, `kimono`, `short hair`) in the negative prompt.
- **Indian clothing** works when you name it (`saree`, `kurta`, `dhoti`) and negative-out `kimono, robe`.
- **Prefer medium shots** for people. Wide shots shrink faces into mush.
- **16 GB Mac:** run one model at a time, close browsers and VMs while painting.

## Copyright

- Use only audio you have the right to use. The skill never downloads songs.
- A video with a commercial recording may be muted or claimed on YouTube/Instagram. Use `silent` and add
  the song from the platform's licensed music library instead.
- The title card credits the singers, composer and lyricist.
- Characters are original. Don't prompt for real people or existing anime characters.

## Credits and licences

- This skill: MIT (see `LICENSE`).
- [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0) by Cagliostro Research Lab,
  CreativeML Open RAIL++-M licence.
- [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) by Xintao Wang et al., BSD-3-Clause.
- [HyperFrames](https://www.npmjs.com/package/hyperframes) and [GSAP](https://gsap.com) (free standard licence).
- [Three.js](https://threejs.org) (MIT), [diffusers](https://github.com/huggingface/diffusers) (Apache-2.0),
  [FFmpeg](https://ffmpeg.org) (LGPL/GPL).
- Fonts: see `skills/anime-music-video/template/assets/fonts/LICENSES.md`.
- Built with [Claude Code](https://claude.com/claude-code).
