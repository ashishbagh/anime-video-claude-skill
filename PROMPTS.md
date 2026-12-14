# Prompt guide: anime music videos with Claude Code

Copy-paste prompts for every stage, from "here's my song" to the finished Reel. The skill works with
**any song, any mood, any language**. You only bring the audio file and the lyrics.

> Lyrics below are placeholders (`<paste lyrics>`). Use your own song's lyrics; the skill never downloads music.

---

## 1. Start a video

**The simplest version.** Claude asks for anything it is missing:

```
/anime-video:anime-music-video
Song file: ~/Music/my-song.mp3
Lyrics:
<paste lyrics>
```

**With a direction.** The more you say about the world and the characters, the better the shot list:

```
/anime-video:anime-music-video
Song: ~/Music/my-song.mp3 — "<Song title>" by <Singer>, from <Album/Film> (<Year>), music <Composer>, lyrics <Lyricist>.
Look: Makoto Shinkai style sunsets, a small seaside town in Kerala, monsoon ending, golden evening light.
Cast: a girl in a teal cotton saree with jasmine in her braid, a boy in a white shirt with rolled sleeves and a bicycle.
Story: they keep missing each other at the ferry; in the last chorus they finally meet.
Lyrics:
<paste lyrics>
```

**Only the Reel:**

```
/anime-video:anime-music-video reel-only
Make a 60-second 9:16 Reel from the first chorus. Song: ~/Music/my-song.mp3
Lyrics:
<paste lyrics>
```

**Silent render** (add the song later from Instagram's music library, so the post isn't muted):

```
/anime-video:anime-music-video silent
...
```

---

## 2. Pick a mood: atmosphere recipes

Tell Claude the mood; it picks the atmosphere layers per scene. Or ask for one directly:

| Song mood | Ask for | What the skill draws in code |
|---|---|---|
| Rainy romance | "rain with mist, lamps glowing, a lightning flash on the drum hit" | `rain`, `mist`, `glows`, `flash` |
| Sunny love song | "pink petals and a few floating hearts" | `fx: petals, hearts` |
| Night / dreamy | "stars and fireflies, warm window lights" | `fx: stars, fireflies`, `glows` |
| Sad / breakup | "light rain only in the verses, clear sky in the last chorus" | `rain` as a function of time |
| Winter / Christmas | "soft snowfall" | `fx: snow` |
| Party / dance | "music notes floating, lights pulsing to the beat" | `fx: notes`, `glows` |
| Devotional / bhajan | "diyas glowing, fireflies, calm temple at dawn" | `glows`, `fx: fireflies` |

Example:

```
Make the verses rainy with mist, then stop the rain at the second chorus and switch to fireflies and stars
for the rest of the song.
```

---

## 3. Shot-list prompts (what each scene shows)

Claude writes `shots.json` for you. These prompts steer it:

```
Visualise the words literally: when she sings "come back", show her reaching toward the door.
Each chorus should progress: alone → looking for each other → together.
```

```
Keep the same two characters in every shot. Medium shots for people, one wide establishing shot per section.
```

```
No city. Everything happens in a village by a river: paddy fields, a banyan tree, a small temple, a boat.
```

### Writing image prompts yourself

Animagine XL understands **Danbooru-style tags**, not sentences. Order: people count → appearance →
action → place → light → framing. Stay under ~70 words.

**Good:**
```
1girl, solo, dark brown eyes, long black hair, single braid, jasmine in hair, teal saree,
holding umbrella, standing on ferry deck, river, sunset, golden hour, wind, medium shot
```

**Weak** (sentences, too long, no count tag):
```
A beautiful young Indian woman who is waiting sadly on a boat for the man she loves while the sun sets
```

**Lock the cast.** Repeat the same tags in every shot, and put what you don't want in the negative:

| Character | Tags to repeat | Add to negative |
|---|---|---|
| Indian woman, traditional | `dark brown eyes, long black hair, braid, saree, bindi, bangles` | `blue eyes, kimono, japanese clothes` |
| Indian man, traditional | `dark brown eyes, short black hair, white kurta` or `dhoti` | `suit, jacket, kimono` |
| Modern couple | `hoodie, jeans, sneakers, headphones` | `school uniform, armor` |
| Grandparent | `old woman, white hair, hair bun, wrinkles, shawl` | `young, lipstick` |
| Kid | `child, little girl` (and lift `child` from the negative for that shot) | |

**Framing tags:** `close-up`, `portrait`, `upper body`, `cowboy shot`, `medium shot`, `full body`, `wide shot`.
**Light tags:** `golden hour`, `sunset`, `blue hour`, `night`, `moonlight`, `neon lights`, `lantern light`, `backlighting`.

---

## 4. Review and fix: prompts that work

After the first painting pass Claude shows a contact sheet. Pick and fix in plain words:

```
Use seed 17 for shots 1, 3, 5 and seed 5 for the rest.
```

```
Shot 4: there's an extra person in the background. Repaint it with only the two of them.
```

```
The girl's eyes are blue in shot 6. Repaint it with dark brown eyes and keep everything else.
```

```
The man looks different in every shot. Lock him: short black hair, light stubble, white kurta, silver watch.
Repaint the shots where he doesn't match.
```

```
Shot 2 is too wide, you can't see faces. Repaint as a medium shot, faces visible.
```

```
Everything looks too teal. Warm the grade a little on all shots.
```

```
The lyrics in the second chorus come in late. The line "<first words of the line>" starts at 1:42.
```

```
Show me snapshots of every scene before you render.
```

---

## 5. Extras

**Make a character sing** (mouth opens on every syllable, blinks; no video model needed):

```
Make her lip-sync in the window shot on the lines she sings. Close-up shots only.
```

**Credits and title card:**

```
Title card: "<Song>", singers <names>; small line: <Film (Year)> · Music <name> · Lyrics <name>.
```

**A cleaner Reel cover:**

```
Use the chorus close-up as the Reel cover, with the song title on it.
```

---

## 6. Quick troubleshooting

| You see | Say |
|---|---|
| Painting is very slow | "Close other apps first; paint one shot to test speed." (16 GB Macs: close Chrome and VMs) |
| A face is melted / bad hands | "Repaint shot N with another seed, medium shot." |
| Wrong clothes (kimono etc.) | "Add kimono, robe to the negative and repaint." |
| Lyrics drift off the singing | "Anchor line 1 at 0:21.5" (give the real start time) |
| No sound in the render | "Rebuild and render again; the song file was missing when the page was built." |
| Too many people in a shot | "Add solo / 2 people only; if it still happens, inpaint the extra person out." |

---

Made with this skill: *Bhigi Bhigi Raaton Mein*, an anime music video. Its shot list and scene plan are in
`skills/anime-music-video/examples/` as a worked example.
