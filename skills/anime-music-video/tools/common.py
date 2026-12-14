"""Shared helpers for the song-video tools (offline only: no paid APIs)."""
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HF_VERSION = "0.9.67"
LAUNCHER = os.path.expanduser("~/.claude/skills/hyperframes/scripts/plugin-cli.mjs")


def hyperframes_cmd():
    if os.path.exists(LAUNCHER):
        return ["node", LAUNCHER]
    return ["npx", "--yes", f"hyperframes@{HF_VERSION}"]


def load(project):
    project = os.path.abspath(project)
    with open(os.path.join(project, "video.json")) as f:
        cfg = json.load(f)
    with open(os.path.join(project, "lyrics.json")) as f:
        lyr = json.load(f)
    return project, cfg, lyr


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", path])
    return float(out)


def need(binary):
    if not shutil.which(binary):
        sys.exit(f"{binary} not found on PATH")


def tokens(text):
    t = unicodedata.normalize("NFKC", text.lower())
    return re.findall(r"[\w']+", t)


def syllables(text):
    """Rough sung-length weight of a line, for any script.
    Latin: vowel groups. Devanagari and other Indic scripts (Bengali, Gurmukhi, Gujarati, Tamil, Telugu,
    Kannada, Malayalam...): consonants + independent vowels (letters, not matras or viramas).
    CJK / kana / Hangul: one per character. Arabic/Urdu and others: letters / 2."""
    n = 0
    for w in tokens(text):
        letters = [c for c in w if unicodedata.category(c) == "Lo"]
        if not letters:
            n += max(1, len(re.findall(r"[aeiouy]+", w.lower())))
            continue
        first = unicodedata.name(letters[0], "")
        if any(k in first for k in ("CJK", "HIRAGANA", "KATAKANA", "HANGUL")):
            n += len(letters)
        elif any(k in first for k in ("ARABIC", "HEBREW", "SYRIAC")):
            n += max(1, round(len(letters) / 2))
        else:
            n += max(1, len(letters))
    return max(n, 1)


def fmt_ts(t):
    m, s = divmod(max(t, 0), 60)
    return f"{int(m):02d}:{s:05.2f}"


def parse_ts(s):
    s = s.strip()
    if ":" in s:
        m, sec = s.split(":", 1)
        return int(m) * 60 + float(sec)
    return float(s)
