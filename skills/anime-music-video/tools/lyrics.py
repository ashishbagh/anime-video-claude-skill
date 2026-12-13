"""Parse pasted lyrics into lines + sections (used by new_song.py; run alone to preview).

    python3 lyrics.py lyrics.txt

Rules
- "[Chorus]", "[Verse 2]", "# Antara" ... header lines start a section explicitly (kind from the word:
  chorus/hook/mukhda -> chorus, verse/antara -> verse, intro, bridge, outro/tag).
- "(x2)", "x2", "(2x)", "×3" at the END of a line repeat the line as separate sung lines; in the MIDDLE
  ("Yadon meree yadon me (x2) aao na") they repeat the part before the marker inside the same line.
- Blank lines separate sections only when they are rare (if almost every line is followed by a blank,
  blanks are just spacing).
- Without headers, a line is a "hook" when a similar line (token overlap >= 0.8) appears elsewhere in the
  song; runs of hook lines become chorus sections, runs of other lines verses, a short final run a tag.
"""
import re
import sys

REP = re.compile(r"\s*[\(\[]?\s*(?:[x×]\s*(\d+)|(\d+)\s*[x×])\s*[\)\]]?\s*", re.I)
HEADER = re.compile(r"^\s*(?:\[(.+?)\]|#+\s*(.+?))\s*$")


def _norm(s):
    return [w for w in re.findall(r"[\w']+", s.lower()) if w]


def _sim(a, b):
    a, b = set(_norm(a)), set(_norm(b))
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b)) if min(len(a), len(b)) >= 3 else len(a & b) / len(a | b)


def _kind(header):
    h = header.lower()
    for k, words in (("chorus", ("chorus", "hook", "mukhda", "refrain")), ("verse", ("verse", "antara")),
                     ("intro", ("intro",)), ("bridge", ("bridge",)), ("outro", ("outro", "tag", "ending"))):
        if any(w in h for w in words):
            return k
    return "verse"


def _expand(text):
    """-> list of sung lines for one written line."""
    m = None
    for m in REP.finditer(text):
        pass
    if not m:
        return [text.strip()]
    n = int(m.group(1) or m.group(2))
    head, tail = text[:m.start()].strip(), text[m.end():].strip()
    if not head:
        return [text.strip()]
    if not tail:                                   # trailing marker: separate repeated lines
        return [head] * n
    head = head.rstrip(",")
    first = head[0].lower() + head[1:]
    return [", ".join([head] + [first] * (n - 1)) + " " + tail]


def parse(raw):
    rows = raw.replace("\r", "").split("\n")
    texts = [r for r in rows if r.strip()]
    blanks = sum(1 for i in range(1, len(rows)) if not rows[i].strip() and rows[i - 1].strip())
    blank_breaks = blanks < 0.6 * max(1, len(texts))

    lines, explicit = [], False
    cur_header, brk = None, False
    for src, r in enumerate(rows):
        if not r.strip():
            brk = brk or blank_breaks
            continue
        h = HEADER.match(r)
        if h:
            cur_header, explicit, brk = (h.group(1) or h.group(2)).strip(), True, True
            continue
        for k, t in enumerate(_expand(r)):
            lines.append({"text": t, "src": src, "header": cur_header, "break": brk and k == 0})
        brk = False

    # sections
    if explicit or any(l["break"] for l in lines[1:]):
        groups, kinds = [], []
        for l in lines:
            if not groups or l["break"]:
                groups.append([])
                kinds.append(_kind(l["header"]) if l["header"] else None)
            groups[-1].append(l)
        for i, g in enumerate(groups):
            if kinds[i] is None:
                hook = sum(_is_hook(lines, l) for l in g) > len(g) / 2
                kinds[i] = "chorus" if hook else "verse"
    else:
        groups, kinds = [], []
        for l in lines:
            k = "chorus" if _is_hook(lines, l) else "verse"
            if not groups or kinds[-1] != k:
                groups.append([])
                kinds.append(k)
            groups[-1].append(l)
        # glue a single odd line into its neighbour run
        i = 1
        while i < len(groups) - 1:
            if len(groups[i]) == 1 and kinds[i - 1] == kinds[i + 1]:
                groups[i - 1] += groups.pop(i) + groups.pop(i)
                kinds.pop(i); kinds.pop(i)
            else:
                i += 1
        if len(groups) > 1 and kinds[-1] == "verse" and len(groups[-1]) <= 2:
            kinds[-1] = "outro"

    out_lines, sections, count = [], [], {}
    for g, k in zip(groups, kinds):
        count[k] = count.get(k, 0) + 1
        sid = f"{k}{count[k]}"
        ids = []
        for l in g:
            lid = f"L{len(out_lines) + 1}"
            out_lines.append({"id": lid, "text": l["text"], "section": sid, "t0": None, "t1": None, "words": None})
            ids.append(lid)
        sections.append({"id": sid, "kind": k, "lines": ids})
    return out_lines, sections


def _is_hook(lines, l):
    return any(o["src"] != l["src"] and _sim(o["text"], l["text"]) >= 0.8 for o in lines)


if __name__ == "__main__":
    ls, ss = parse(open(sys.argv[1]).read())
    by = {l["id"]: l for l in ls}
    for s in ss:
        print(f"== {s['id']} ({s['kind']})")
        for i in s["lines"]:
            print(f"  {i:>4}  {by[i]['text']}")
