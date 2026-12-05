#!/usr/bin/env python3
"""Measure lip-sync for one clip (or a final render) against the vocal stem over a song window.

Metric: median |mouth-opening onset - vocal syllable onset| in ms (capped at 300), miss rate (>=200 ms),
fraction of sung time with the mouth shut, and envelope correlation.

Examples:
  # a source clip placed by a map (from retime.py) or a simple offset/scale
  python scripts/measure_sync.py --target work/vocal_target.json --mouth work/mouth_curves.json --clip S3_t1 \
      --map work/maps/P2b_S3_t1.json --t0 163.6 --t1 166.62
  python scripts/measure_sync.py ... --clip S3_t1 --offset 160.27 --scale 1.0 --t0 160.4 --t1 163.6
  # a final render: mouth_curve.py --time-offset <song start> on the render, then --render-shot to normalise per shot
  python scripts/measure_sync.py --target vt.json --mouth render_mouth.json --clip final_v2 --render-shot 163.6 166.62 --t0 163.6 --t1 166.62
"""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def render_curve(rows, s0, s1):
    sel = [r for r in rows if r[1] is not None and s0 <= r[0] < s1]
    if len(sel) < 5: raise SystemExit("no face found in that render shot")
    return L.MouthCurve([[r[0], r[1]] for r in sel])

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", required=True); ap.add_argument("--mouth", required=True); ap.add_argument("--clip", required=True)
    ap.add_argument("--t0", type=float, required=True); ap.add_argument("--t1", type=float, required=True)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--map", help="map JSON (knots/clip_t)"); g.add_argument("--offset", type=float, help="clip_t = (t-offset)/scale")
    g.add_argument("--render-shot", type=float, nargs=2, metavar=("S0", "S1"), help="measure a render: song-time span of the shot (identity map)")
    ap.add_argument("--scale", type=float, default=1.0); ap.add_argument("--json", action="store_true", help="print JSON only")
    a = ap.parse_args()
    vt = L.VocalTarget.load(a.target); md = L.load_json(a.mouth)[a.clip]
    if a.render_shot:
        mc = render_curve(md["rows"], *a.render_shot); f = lambda t: t
    else:
        mc = L.MouthCurve([[r[0], r[1]] for r in md["rows"]])
        f = L.map_fn(L.load_json(a.map)) if a.map else L.map_fn({"offset": a.offset if a.offset is not None else a.t0, "scale": a.scale})
    m = L.sync_metrics(vt, mc, f, a.t0, a.t1)
    if a.json: print(json.dumps(m)); return
    if m["med_ms"] is None: print("no sung syllables in window"); return
    print(f"{a.clip} {a.t0:.2f}-{a.t1:.2f}: median {m['med_ms']:.0f} ms, miss {m['miss']:.0%}, mouth shut while singing {m['closed_sing']:.0%}, corr {m['corr']:.2f}, n={m['n']}")

if __name__ == "__main__":
    main()
