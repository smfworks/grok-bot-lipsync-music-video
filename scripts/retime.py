#!/usr/bin/env python3
"""Align every candidate take to every phrase: offset-only, word-anchor map, and the PINNED piecewise DP retime
(0.25 s knots, each segment 0.8-1.25x, confined to +/-0.6 s of the take's own word map).  Writes one map JSON per
phrase x take and a results file used by decide_cutaways.py.

phrases.json:
  {"phrases": [{"id": "P2b", "text": "and I set it down beside it", "t0": 163.6, "t1": 166.62,
                "candidates": ["S3_t1", "S3b_t1"]}, ...]}

Example:
  python scripts/retime.py --target work/vocal_target.json --mouth work/mouth_curves.json --clip-words work/clip_words.json \
      --phrases phrases.json --song-words work/cues.json --outdir work/maps --results work/retime_results.json [--scan-subphrases]

--unpinned runs the DP without word anchors (for comparison only: it can match a mouth to the wrong words).
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def song_words_from(p):
    d = L.load_json(p)
    if isinstance(d, dict) and "lines" in d: return [w for l in d["lines"] for w in l.get("words", [])]
    if isinstance(d, dict) and "stem_words" in d: return d["stem_words"]
    return d

def best_offset(vt, mc, t0, t1, scales=(0.9, 0.95, 1.0, 1.05, 1.1)):
    t, v = vt.window(t0, t1); best = None
    for s in scales:
        for b in np.arange(0, mc.length, 1 / 48):
            c = (t - t0) / s + b
            if c[-1] > mc.length: break
            e = ((mc.at(c) - v) ** 2).mean()
            if best is None or e < best[0]: best = (e, s, b)
    _, s, b = best
    return {"song_in": t0, "song_out": t1, "clip_in": b, "clip_out": b + (t1 - t0) / s}

def bounded_anchor_fit(P, t0, t1, L_len, knot=0.25):
    """Least-squares piecewise-linear fit through anchors with every segment rate clamped to [0.8,1.25]."""
    from scipy.optimize import minimize
    ts = np.array([p[0] for p in P]); cs = np.array([p[1] for p in P]); kn = np.arange(t0, t1 + knot, knot)
    def f(x):
        c = np.concatenate([[x[0]], x[0] + np.cumsum(x[1:] * knot)])
        return ((np.interp(ts, kn, c) - cs) ** 2).sum() + 0.01 * (np.diff(x[1:]) ** 2).sum()
    x0 = np.concatenate([[max(0, cs[0] - (ts[0] - t0))], np.ones(len(kn) - 1)])
    x = minimize(f, x0, bounds=[(0, L_len)] + [(L.RATE_MIN, L.RATE_MAX)] * (len(kn) - 1)).x
    c = np.concatenate([[x[0]], x[0] + np.cumsum(x[1:] * knot)])
    return {"knots": kn.tolist(), "clip_t": c.tolist()}

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("target", "mouth", "clip-words", "phrases", "song-words", "outdir", "results"): ap.add_argument("--" + k, required=True)
    ap.add_argument("--band", type=float, default=0.6, help="max distance (s) from the word map")
    ap.add_argument("--unpinned", action="store_true", help="DP without word anchors (diagnostic)")
    ap.add_argument("--scan-subphrases", action="store_true", help="also scan >=1.4 s word-bounded sub-windows per take")
    a = ap.parse_args()
    vt = L.VocalTarget.load(a.target); MC = L.load_json(a.mouth); CW = L.load_json(a.clip_words)
    SW = song_words_from(a.song_words); ph = L.load_json(a.phrases)["phrases"]
    os.makedirs(a.outdir, exist_ok=True); res = []
    fmt = lambda m: "-" if not m or m["med_ms"] is None else f"{m['med_ms']:.0f}ms miss{m['miss']:.0%} shut{m['closed_sing']:.0%}"
    for p in ph:
        for c in p["candidates"]:
            if c not in MC: print(f"{p['id']} {c}: no mouth curve"); continue
            mc = L.MouthCurve([[r[0], r[1]] for r in MC[c]["rows"]])
            r = {"phrase": p["id"], "text": p.get("text", ""), "clip": c, "t0": p["t0"], "t1": p["t1"]}
            off = best_offset(vt, mc, p["t0"], p["t1"]); r["offset_metrics"] = L.sync_metrics(vt, mc, L.map_fn(off), p["t0"], p["t1"])
            P = L.word_anchors(SW, CW.get(c, []), p["t0"], p["t1"]); r["anchors"] = P
            if len(P) >= 2:
                g = L.anchor_map(P); r["anchor_metrics"] = L.sync_metrics(vt, mc, g, p["t0"], p["t1"])
                m = L.best_retime(vt, mc, p["t0"], p["t1"], anchor_fn=None if a.unpinned else g, band_s=a.band)
                if m is None:
                    m = bounded_anchor_fit(P, p["t0"], p["t1"], mc.length); m["metrics"] = L.sync_metrics(vt, mc, L.map_fn(m), p["t0"], p["t1"])
                    m["note"] = "DP infeasible inside band; bounded anchor fit"
            else:
                r["anchor_metrics"] = None; r["note"] = "fewer than 2 word anchors: the take may not sing this phrase"
                m = None
            if m:
                r["map_file"] = os.path.join(a.outdir, f"{p['id']}_{c}.json"); L.save_json(m, r["map_file"])
                r["metrics"] = m["metrics"]; r["rate_min"], r["rate_max"] = L.map_rates(m)
            res.append(r)
            print(f"{p['id']:5s} {c:10s} offset {fmt(r['offset_metrics']):26s} words {fmt(r.get('anchor_metrics')):26s} retimed {fmt(r.get('metrics')):26s}")
        if a.scan_subphrases:
            for c in p["candidates"]:
                if c not in MC: continue
                mc = L.MouthCurve([[r[0], r[1]] for r in MC[c]["rows"]])
                sw = [w for w in SW if p["t0"] - 0.15 <= w[0] < p["t1"]]
                for i in range(len(sw)):
                    for j in range(i, len(sw)):
                        s0, s1 = sw[i][0] - 0.12, sw[j][1] + 0.05
                        if s1 - s0 < 1.4: continue
                        P = L.word_anchors(SW, CW.get(c, []), s0, s1)
                        if len(P) < 3: continue
                        m = bounded_anchor_fit(P, s0, s1, mc.length); met = L.sync_metrics(vt, mc, L.map_fn(m), s0, s1)
                        if met["med_ms"] is not None and met["n"] >= 3:
                            fn = os.path.join(a.outdir, f"{p['id']}_{c}_{s0:.2f}-{s1:.2f}.json"); L.save_json(m, fn)
                            res.append({"phrase": f"{p['id']}:{s0:.2f}-{s1:.2f}", "parent": p["id"], "sub": True, "clip": c, "t0": round(s0, 3), "t1": round(s1, 3),
                                        "text": " ".join(w[2] for w in sw[i:j + 1]), "metrics": met, "map_file": fn})
    L.save_json(res, a.results); print("wrote", a.results)

if __name__ == "__main__":
    main()
