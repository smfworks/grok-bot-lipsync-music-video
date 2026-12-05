#!/usr/bin/env python3
"""Apply the keep / cutaway rule to retime results.

Rule (defaults): keep a phrase on camera only if the best take's median <= 80 ms, the mouth is shut for <= 25% of
sung time, and the eye check found no visibly missed words.  Otherwise the line goes under a mouth-closed cutaway.
Any continuous on-camera run longer than 8 s loses its weakest phrase to a cutaway.  Sub-phrase windows (from
retime.py --scan-subphrases) can rescue part of a failed phrase if they pass on their own.

review.json (from your eye check of mouth strips; optional):
  {"P2a:S3_t1": {"visible_miss": true, "note": "shut on 'sharp in'"},
   "P5a:174.40-176.13:S5_t2": {"approved": true, "note": "4 onsets, mouth strip clean"}}
Phrases or sub-phrases with fewer than --min-onsets onsets stay OFF unless approved there.

Example:
  python scripts/decide_cutaways.py --results work/retime_results.json --review work/review.json --out work/decisions.json
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", required=True); ap.add_argument("--review"); ap.add_argument("--out", required=True)
    ap.add_argument("--max-ms", type=float, default=80.0); ap.add_argument("--max-shut", type=float, default=0.25)
    ap.add_argument("--max-face-run", type=float, default=8.0); ap.add_argument("--no-subphrases", action="store_true")
    ap.add_argument("--min-onsets", type=int, default=6, help="fewer onsets than this = borderline, needs approval in review.json")
    a = ap.parse_args()
    R = L.load_json(a.results); rev = L.load_json(a.review) if a.review and os.path.exists(a.review) else {}
    best = {}
    for r in R:
        if r.get("sub") or not r.get("metrics") or r["metrics"]["med_ms"] is None: continue
        m = r["metrics"]; key = m["med_ms"] + 300 * m["miss"] + 300 * m["closed_sing"]
        if r["phrase"] not in best or key < best[r["phrase"]][0]: best[r["phrase"]] = (key, r)
    phrases = []
    allp = []
    for r in R:
        if not r.get("sub") and r["phrase"] not in [x["phrase"] for x in allp]: allp.append(r)
    for r0 in allp:
        pid = r0["phrase"]; r = best.get(pid, (None, r0))[1]; m = r.get("metrics") or {}
        rv = rev.get(f"{pid}:{r['clip']}", {})
        phrases.append(dict(id=pid, text=r.get("text", ""), t0=r["t0"], t1=r["t1"], clip=r["clip"], map_file=r.get("map_file"),
                            med_ms=m.get("med_ms"), closed_sing=m.get("closed_sing"), miss=m.get("miss"), n=m.get("n"),
                            visible_miss=bool(rv.get("visible_miss")), approved=bool(rv.get("approved")), review_note=rv.get("note", "")))
    dec = L.decide(phrases, a.max_ms, a.max_shut, a.max_face_run, a.min_onsets)
    if not a.no_subphrases:
        subs = [r for r in R if r.get("sub")]
        for d in [d for d in dec if not d["keep"]]:
            cands = [s for s in subs if s["parent"] == d["id"] and s["metrics"]["med_ms"] <= a.max_ms and s["metrics"]["closed_sing"] <= 0.15
                     and s["metrics"]["miss"] <= 0.25 and not rev.get(f"{s['phrase']}:{s['clip']}", {}).get("visible_miss")
                     and (s["metrics"]["n"] >= a.min_onsets or rev.get(f"{s['phrase']}:{s['clip']}", {}).get("approved"))]
            if cands:
                s = max(cands, key=lambda s: s["t1"] - s["t0"])
                d["rescued_subphrase"] = dict(t0=s["t0"], t1=s["t1"], clip=s["clip"], text=s["text"], map_file=s["map_file"], med_ms=s["metrics"]["med_ms"])
    L.save_json(dec, a.out)
    on = 0.0
    for d in dec:
        tag = "ON " if d["keep"] else ("SUB" if d.get("rescued_subphrase") else "OFF")
        if d["keep"]: on += d["t1"] - d["t0"]
        if d.get("rescued_subphrase"): on += d["rescued_subphrase"]["t1"] - d["rescued_subphrase"]["t0"]
        extra = f"  -> keep sub-phrase '{d['rescued_subphrase']['text']}' ({d['rescued_subphrase']['med_ms']:.0f} ms)" if d.get("rescued_subphrase") else ""
        print(f"{tag} {d['id']:5s} {d['clip'] or '-':10s} {d['reason']}{extra}")
    print(f"on-camera singing: {on:.2f} s; decisions -> {a.out}")

if __name__ == "__main__":
    main()
