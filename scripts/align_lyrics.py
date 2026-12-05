#!/usr/bin/env python3
"""Put the OWNER'S OFFICIAL LYRICS on the clock: align ASR word times (from vocal_target.json stem_words or any
[[start,end,word],...] JSON) to the official text, line by line.  Official words are the source of truth;
ASR only supplies timing.  Unmatched official words get interpolated times and are flagged for an ear check.

Example:
  python scripts/align_lyrics.py --words work/vocal_target.json --lyrics lyrics_section.txt --out work/cues.json
The lyrics file: one sung line per line; blank lines and [Section] tags are ignored.
"""
import argparse, difflib, os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--words", required=True, help="JSON with stem_words, or a bare list [[start,end,word],...]")
    ap.add_argument("--lyrics", required=True, help="official lyrics for the section, one line per sung line")
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=float, default=None, help="ignore ASR words before this song time")
    ap.add_argument("--end", type=float, default=None, help="ignore ASR words after this song time")
    a = ap.parse_args()
    d = L.load_json(a.words); asr = d["stem_words"] if isinstance(d, dict) else d
    asr = [w for w in asr if (a.start is None or w[0] >= a.start) and (a.end is None or w[0] <= a.end)]
    lines = [l.strip() for l in open(a.lyrics) if l.strip() and not re.match(r"^\[.*\]$", l.strip())]
    off = [(li, w) for li, l in enumerate(lines) for w in l.split()]
    A = [L.norm_word(w[2]) for w in asr]; B = [L.norm_word(w) for _, w in off]
    sm = difflib.SequenceMatcher(a=A, b=B, autojunk=False)
    times = [None] * len(off)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1): times[j1 + k] = (asr[i1 + k][0], asr[i1 + k][1], "asr")
        elif tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1): times[j1 + k] = (asr[i1 + k][0], asr[i1 + k][1], "asr-misheard")
    known = [i for i, x in enumerate(times) if x]
    if not known: sys.exit("no official words matched the ASR; check the section times")
    i = 0
    while i < len(times):        # fill each run of unmatched words into the gap between its timed neighbours
        if times[i] is not None: i += 1; continue
        j = i
        while j < len(times) and times[j] is None: j += 1
        g0 = times[i - 1][1] if i > 0 else times[j][0] - 0.3 * (j - i)
        g1 = times[j][0] if j < len(times) else times[i - 1][1] + 0.3 * (j - i)
        if g1 - g0 < 0.06 * (j - i):          # no gap: squeeze into the end of the previous word
            g0 = max(g1 - 0.12 * (j - i), times[i - 1][0] if i > 0 else g1 - 0.12 * (j - i))
        step = (g1 - g0) / (j - i)
        for k in range(i, j): times[k] = (g0 + step * (k - i), g0 + step * (k - i + 1), "interpolated")
        i = j
    out = []
    for li, l in enumerate(lines):
        ws = [(times[k][0], times[k][1], off[k][1], times[k][2]) for k in range(len(off)) if off[k][0] == li]
        for k in range(len(ws) - 1):   # make word ends meet the next start when ASR left gaps inside a line
            if ws[k][1] > ws[k + 1][0]: ws[k] = (ws[k][0], ws[k + 1][0], ws[k][2], ws[k][3])
        out.append({"id": f"L{li+1}", "text": l, "start": round(ws[0][0], 3), "end": round(ws[-1][1], 3), "role": "lyric",
                    "words": [[round(s, 3), round(e, 3), w] for s, e, w, _ in ws],
                    "flags": sorted({f for *_, f in ws if f != "asr"})})
    L.save_json({"source": "official lyrics; times from ASR on the vocal stem", "lines": out}, a.out)
    flagged = sum(1 for l in out if l["flags"])
    print(f"wrote {a.out}: {len(out)} lines, {flagged} with misheard/interpolated words (check by ear)")

if __name__ == "__main__":
    main()
