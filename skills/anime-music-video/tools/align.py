#!/usr/bin/env python3
"""Time every lyric line (and word) against the original song – offline, no paid APIs.

    python3 align.py <project>                         # analyse audio + auto-align
    python3 align.py <project> --anchor L1=0:21.5 --anchor L11=2:05   # pin lines you know (repeatable)
    python3 align.py <project> --lrc fixed.lrc          # import hand-fixed / downloaded-by-user LRC timings
    python3 align.py <project> --report                 # just print the current table

Writes lyrics.json (t0/t1/words per line), assets/analysis.json (bpm, beat grid, 10 Hz energy and
vocal envelopes for the visuals) and <slug>.lrc (open it, fix lines that are off, re-import with --lrc).

How the auto-align works
1. Vocal envelope: STFT of mid (L+R) and side (L-R) in the 250–3500 Hz band; lead vocals sit in the
   centre, so mid-minus-side energy rises while someone sings (mono files fall back to mid energy).
2. Vocal phrases = frames above an adaptive threshold, gaps < 0.3 s merged.
3. Dynamic programming assigns the lines, in order, to runs of phrases: each line's sung time should be
   proportional to its syllable count; skipping a stretch with voice in it costs, a long silence inside
   one line costs. Anchors split the problem. Word times spread over the line's voiced frames by syllables.
It is an estimate: always check the table (flagged rows) and a snapshot/preview, and ask the user for
anchors (e.g. "first line starts at 0:21") when lines drift.
"""
import argparse
import math
import os
import re
import subprocess

import numpy as np

from common import fmt_ts, load, parse_ts, save_json, syllables, tokens

SR, HOP, NFFT = 16000, 160, 1024          # 10 ms frames
FPS = SR / HOP


def decode(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR),
                                   "-f", "f32le", "-"])
    a = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
    return a[:, 0], a[:, 1]


def band_db(x, lo=250, hi=3500):
    n = 1 + max(0, (len(x) - NFFT) // HOP)
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    win = np.hanning(NFFT).astype(np.float32)
    out_band, out_full = np.empty(n, np.float32), np.empty(n, np.float32)
    flux = np.zeros(n, np.float32)
    prev = None
    for s in range(0, n, 2048):                  # chunked to keep memory small
        fr = x[idx[s:s + 2048]] * win
        mag = np.abs(np.fft.rfft(fr, axis=1))
        f = np.fft.rfftfreq(NFFT, 1 / SR)
        b = (f >= lo) & (f <= hi)
        out_band[s:s + 2048] = 10 * np.log10((mag[:, b] ** 2).sum(1) + 1e-9)
        out_full[s:s + 2048] = 10 * np.log10((mag ** 2).sum(1) + 1e-9)
        lm = np.log1p(mag)
        d = np.diff(np.vstack([lm[:1] if prev is None else prev, lm]), axis=0)
        flux[s:s + 2048] = np.maximum(d, 0).sum(1)
        prev = lm[-1:]
    return out_band, out_full, flux


def smooth(x, k):
    k = max(1, int(k))
    return np.convolve(x, np.ones(k) / k, mode="same")


def analyse(path):
    L, R = decode(path)
    mid, side = (L + R) / 2, (L - R) / 2
    mb, mfull, flux = band_db(mid)
    stereo = float(np.std(side)) > 0.05 * float(np.std(mid) + 1e-9)
    if stereo:
        sb, _, _ = band_db(side)
        score = (mb - sb) * 0.6 + (mb - np.percentile(mb, 50)) * 0.4
    else:
        score = mb - np.percentile(mb, 50)
    score = smooth(score, 0.15 * FPS)
    loud = mfull > np.percentile(mfull, 8) + 6          # not silence
    # adaptive threshold: 2-means on the score of non-silent frames
    v = score[loud] if loud.any() else score
    lo, hi = np.percentile(v, 25), np.percentile(v, 75)
    for _ in range(20):
        th = (lo + hi) / 2
        lo, hi = v[v < th].mean() if (v < th).any() else lo, v[v >= th].mean() if (v >= th).any() else hi
    active = (score > th) & loud
    # close gaps < 0.3 s, drop blips < 0.25 s
    active = _runs_fill(active, int(0.3 * FPS), True)
    active = _runs_fill(active, int(0.25 * FPS), False)
    bpm, beat0 = tempo(flux)
    env = smooth(mfull, 0.1 * FPS)
    e10 = env[:: int(FPS / 10)]
    e10 = np.clip((e10 - np.percentile(e10, 5)) / (np.percentile(e10, 98) - np.percentile(e10, 5) + 1e-9), 0, 1)
    v10 = active[:: int(FPS / 10)].astype(float)
    return {"active": active, "score": score, "bpm": bpm, "beat0": beat0, "stereo": stereo,
            "energy10": [round(float(x), 2) for x in e10], "vocal10": [int(x) for x in v10],
            "duration": len(L) / SR}


def _runs_fill(mask, maxlen, value_to_flip_from_false):
    """value True: fill False-runs shorter than maxlen (closing gaps); False: remove True-runs < maxlen."""
    m = mask.copy()
    target = not value_to_flip_from_false
    i, n = 0, len(m)
    while i < n:
        if m[i] == target:
            j = i
            while j < n and m[j] == target:
                j += 1
            if j - i < maxlen and i > 0 and j < n:
                m[i:j] = not target
            i = j
        else:
            i += 1
    return m


def tempo(flux):
    o = flux - smooth(flux, FPS)
    o = np.maximum(o, 0)
    o = o[: int(FPS * 120)] if len(o) > FPS * 120 else o
    ac = np.correlate(o, o, mode="full")[len(o) - 1:]
    lags = np.arange(len(ac))
    bpms = 60 * FPS / np.maximum(lags, 1)
    ok = (bpms >= 60) & (bpms <= 180)
    w = np.exp(-0.5 * (np.log2(bpms / 110) / 0.9) ** 2)           # mild prior around 110 BPM
    lag = int(lags[ok][np.argmax((ac * w)[ok])])
    phases = [o[p::lag].sum() for p in range(lag)]
    return round(60 * FPS / lag, 2), round(int(np.argmax(phases)) / FPS, 3)


# ---------------------------------------------------------------- alignment

def units_from(active, t_lo, t_hi):
    """Split [t_lo, t_hi) into units at silence gaps (and ~1.2 s slices inside long phrases)."""
    a, b = int(t_lo * FPS), int(t_hi * FPS)
    seg = active[a:b]
    cuts, i = [0], 0
    while i < len(seg):
        if not seg[i]:
            j = i
            while j < len(seg) and not seg[j]:
                j += 1
            if j - i >= int(0.2 * FPS):
                cuts += [i, j] if i > cuts[-1] else [j]
            i = j
        else:
            i += 1
    cuts.append(len(seg))
    cuts = sorted(set(cuts))
    units = []
    for s, e in zip(cuts, cuts[1:]):
        if e <= s:
            continue
        voiced = seg[s:e].sum() / FPS
        if voiced > 4.0 and seg[s:e].all():              # one long phrase: allow cuts inside (penalised)
            k = int(round((e - s) / FPS / 1.2))
            for q in range(k):
                ss, ee = s + (e - s) * q // k, s + (e - s) * (q + 1) // k
                units.append([a + ss, a + ee, (ee - ss) / FPS, True])
        else:
            units.append([a + s, a + e, voiced, False])
    return units                                           # [start_frame, end_frame, voiced_sec, inside_cut]


def dp_align(units, weights, rate):
    """Assign len(weights) lines to contiguous unit spans, in order, skipping unvoiced units cheaply."""
    M, N = len(units), len(weights)
    vt = np.array([u[2] for u in units])
    cv = np.concatenate([[0], np.cumsum(vt)])
    st = np.array([u[0] for u in units]) / FPS
    en = np.array([u[1] for u in units]) / FPS
    INF = 1e18
    best = np.full((N + 1, M + 1), INF)
    back = {}
    best[0, :] = [cv[u] * 3.0 for u in range(M + 1)]            # leading units skipped
    for i in range(N):
        want = weights[i] * rate
        for u in range(M + 1):                                  # line i starts at unit a >= u
            base = best[i, u]
            if base >= INF:
                continue
            for a in range(u, min(M, u + 60)):
                skip = (cv[a] - cv[u]) * 3.0                    # skipped singing is expensive
                if skip > 60:
                    break
                for b in range(a, min(M, a + 25)):
                    if en[b] - st[a] > max(14.0, want * 3):
                        break
                    V = cv[b + 1] - cv[a]
                    if V <= 0:
                        continue
                    span = en[b] - st[a]
                    gaps = span - V
                    c = 4.0 * math.log((V + 0.15) / (want + 0.15)) ** 2 + 0.6 * max(0.0, gaps - 1.2)
                    if units[b][3] and b + 1 < M and units[b + 1][3]:
                        c += 0.4                                   # cut inside a sustained phrase
                    tot = base + skip + c
                    if tot < best[i + 1, b + 1]:
                        best[i + 1, b + 1] = tot
                        back[(i + 1, b + 1)] = (u, a)
    tail = [best[N, u] + (cv[M] - cv[u]) * 3.0 for u in range(M + 1)]
    u = int(np.argmin(tail))
    cost = tail[u]
    spans = []
    for i in range(N, 0, -1):
        pu, a = back[(i, u)]
        spans.append((a, u - 1))
        u = pu
    return spans[::-1], cost


def place_words(text, t0, t1, active):
    words = text.split()
    w = [syllables(x) for x in words]
    a, b = int(t0 * FPS), max(int(t0 * FPS) + 1, int(t1 * FPS))
    vo = active[a:b].astype(float) + 0.15                     # time runs faster through voiced frames
    cum = np.concatenate([[0], np.cumsum(vo)])
    cum /= cum[-1]
    pos = np.concatenate([[0], np.cumsum(w)]) / sum(w)
    out = []
    for k, x in enumerate(words):
        s = a + np.searchsorted(cum, pos[k]) - 0
        e = a + np.searchsorted(cum, pos[k + 1])
        out.append({"w": x, "t0": round(min(s, b) / FPS, 2), "t1": round(min(e, b) / FPS, 2)})
    return out


def auto(project, cfg, lyr, an, anchors):
    lines = lyr["lines"]
    active = an["active"]
    dur = an["duration"]
    weights = [syllables(l["text"]) for l in lines]
    rate = (active.sum() / FPS) / max(1, sum(weights))
    # segments between anchors
    pins = sorted((next(i for i, l in enumerate(lines) if l["id"] == k), v) for k, v in anchors.items())
    bounds = [(-1, 0.0)] + pins + [(len(lines), dur)]
    for (i0, ta), (i1, tb) in zip(bounds, bounds[1:]):
        lo, hi = (i0 if i0 >= 0 else 0), i1                    # lines lo..hi-1, anchored line i0 starts at ta
        if hi <= lo:
            continue
        units = units_from(active, max(0, ta - 0.3 if i0 >= 0 else 0.0), tb - 0.1 if i1 < len(lines) else tb)
        if len(units) < hi - lo:
            units = units_from(np.ones_like(active), ta, tb)
        w = weights[lo:hi]
        best = None
        for k in (0.7, 0.85, 1.0, 1.2, 1.45):                  # pick the singing rate that fits best
            spans, c = dp_align(units, w, rate * k)
            if best is None or c < best[1]:
                best = (spans, c)
        for j, (a, b) in enumerate(best[0]):
            ln = lines[lo + j]
            fa, fb = units[a][0], units[b][1]
            on = np.flatnonzero(active[fa:fb])               # snap to the first / last voiced frame
            if len(on):
                fa, fb = fa + on[0], fa + on[-1] + 1
            ln["t0"] = round(fa / FPS, 2)
            ln["t1"] = round(fb / FPS, 2)
        if i0 >= 0:
            lines[i0]["t0"] = round(ta, 2)
    for l in lines:
        l["words"] = place_words(l["text"], l["t0"], l["t1"], active)
        l["auto"] = True


def import_lrc(lyr, path, dur):
    stamp = re.compile(r"\[(\d+:\d+(?:\.\d+)?)\]")
    rows = []
    for r in open(path, encoding="utf-8"):
        ts = stamp.findall(r)
        text = stamp.sub("", r).strip()
        if ts and text and not re.match(r"^\[?(ar|ti|al|by|offset):", text):
            for t in ts:
                rows.append((parse_ts(t), re.sub(r"<\d+:\d+(?:\.\d+)?>", "", text).strip(), r))
    rows.sort()
    lines = lyr["lines"]
    if len(rows) != len(lines):
        print(f"warning: LRC has {len(rows)} timed lines, lyrics.json has {len(lines)}; matching in order")
    for i, l in enumerate(lines[: len(rows)]):
        t0 = rows[i][0]
        nxt = rows[i + 1][0] if i + 1 < len(rows) else dur
        l["t0"], l["t1"] = round(t0, 2), round(min(nxt - 0.15, t0 + max(1.5, syllables(l["text"]) * 0.42)), 2)
        wt = re.findall(r"<(\d+:\d+(?:\.\d+)?)>\s*([^<]+)", rows[i][2])
        l["words"] = None
        if wt:
            ws = [(parse_ts(a), b.strip()) for a, b in wt]
            l["words"] = [{"w": w, "t0": round(a, 2), "t1": round(ws[k + 1][0] if k + 1 < len(ws) else l["t1"], 2)}
                          for k, (a, w) in enumerate(ws)]
        l["auto"] = False


def write_lrc(project, cfg, lyr):
    p = os.path.join(project, f"{cfg['slug']}.lrc")
    with open(p, "w", encoding="utf-8") as f:
        f.write(f"[ti:{cfg['title']}]\n[ar:{cfg.get('artist', '')}]\n")
        for l in lyr["lines"]:
            if l["t0"] is not None:
                f.write(f"[{fmt_ts(l['t0'])}]{l['text']}\n")
    return p


def report(lyr):
    rows = [l for l in lyr["lines"] if l["t0"] is not None]
    rates = [(l["t1"] - l["t0"]) / syllables(l["text"]) for l in rows]
    med = float(np.median(rates)) if rates else 0
    print(f"{'line':>5} {'start':>8} {'end':>8} {'len':>5} {'syl':>4}  flag  text")
    prev_end = 0
    for l, r in zip(rows, rates):
        flag = ""
        if r > med * 2.2:
            flag = "LONG"
        elif r < med / 2.2:
            flag = "SHORT"
        if l["t0"] - prev_end > 12:
            flag += " GAP"
        prev_end = l["t1"]
        print(f"{l['id']:>5} {fmt_ts(l['t0']):>8} {fmt_ts(l['t1']):>8} {l['t1'] - l['t0']:5.1f} {syllables(l['text']):4d}  {flag:5} {l['text'][:60]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--anchor", action="append", default=[], help="LINE_ID=mm:ss.xx (repeatable)")
    ap.add_argument("--lrc", help="import timings from an .lrc file instead of auto-aligning")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    project, cfg, lyr = load(a.project)
    if a.report:
        return report(lyr)
    audio = os.path.join(project, cfg["audio"])
    if not os.path.exists(audio):
        raise SystemExit(f"no audio at {audio} – put the user's song file there (see SKILL.md)")
    an = analyse(audio)
    save_json(os.path.join(project, "assets", "analysis.json"),
              {"duration": round(an["duration"], 3), "bpm": an["bpm"], "beat0": an["beat0"], "stereo": an["stereo"],
               "energy10": an["energy10"], "vocal10": an["vocal10"]})
    print(f"audio {an['duration']:.1f}s  bpm≈{an['bpm']}  stereo={an['stereo']}  voiced {an['active'].sum() / FPS:.0f}s")
    if a.lrc:
        import_lrc(lyr, a.lrc, an["duration"])
        for l in lyr["lines"]:
            if l["words"] is None and l["t0"] is not None:
                l["words"] = place_words(l["text"], l["t0"], l["t1"], an["active"])
    else:
        anchors = {}
        for s in a.anchor:
            k, v = s.split("=", 1)
            anchors[k.strip()] = parse_ts(v)
        auto(project, cfg, lyr, an, anchors)
    save_json(os.path.join(project, "lyrics.json"), lyr)
    print("wrote", write_lrc(project, cfg, lyr))
    report(lyr)


if __name__ == "__main__":
    main()
