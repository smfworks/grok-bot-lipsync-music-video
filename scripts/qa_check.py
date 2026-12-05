#!/usr/bin/env python3
"""Automated QA on a final render: CFR at the target fps (r_frame_rate == avg_frame_rate), frame count vs duration,
resolution, audio present, integrated loudness and true peak, the soundtrack really is the untouched song section
(correlation against the source excerpt), and optional lip-sync re-measure from measure files.  Writes JSON + Markdown.

  python scripts/qa_check.py --video final.mp4 --fps 30 --width 1080 --height 1920 --lufs -14 --tp -1.5 \
       --song song.mp3 --start 150.837 --out qa/auto_qa
"""
import argparse, json, os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assemble import loudness

def probe(f):
    r = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames", "-of", "json", f],
                                  capture_output=True, text=True).stdout)
    v = next(s for s in r["streams"] if s["codec_type"] == "video"); a = [s for s in r["streams"] if s["codec_type"] == "audio"]
    return v, a, float(r["format"]["duration"])

def pcm(f, ss=None, t=None, sr=8000):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(ss)] if ss is not None else []) + ["-i", f] + (["-t", str(t)] if t else []) + \
          ["-map", "0:a:0", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True); ap.add_argument("--out", required=True, help="output prefix (writes .json and .md)")
    ap.add_argument("--fps", type=int, default=30); ap.add_argument("--width", type=int, default=1080); ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--lufs", type=float, default=-14.0); ap.add_argument("--lufs-tol", type=float, default=1.0); ap.add_argument("--tp", type=float, default=-1.5)
    ap.add_argument("--song"); ap.add_argument("--start", type=float, default=0.0, help="section start in the song")
    ap.add_argument("--min-corr", type=float, default=0.9, help="min correlation render audio vs song section")
    ap.add_argument("--decisions", help="decisions.json from decide_cutaways.py")
    ap.add_argument("--target", help="vocal_target.json; with --render-mouth, re-measures every ON phrase on the render (the real gate)")
    ap.add_argument("--render-mouth", help="mouth_curve.py output for this render (run with --time-offset <section start>)")
    ap.add_argument("--max-ms", type=float, default=80.0)
    a = ap.parse_args()
    v, au, dur = probe(a.video); C = []
    def chk(name, ok, detail): C.append({"check": name, "pass": bool(ok), "detail": detail})
    chk("resolution", (v["width"], v["height"]) == (a.width, a.height), f"{v['width']}x{v['height']}")
    chk("constant frame rate", v["r_frame_rate"] == f"{a.fps}/1" and v["avg_frame_rate"] == f"{a.fps}/1", f"r={v['r_frame_rate']} avg={v['avg_frame_rate']}")
    nb = int(v.get("nb_read_frames") or v.get("nb_frames") or 0)
    chk("frame count matches duration", abs(nb - round(float(v.get("duration", dur)) * a.fps)) <= 1, f"{nb} frames, {float(v.get('duration', dur)):.3f} s")
    chk("pixel format yuv420p", v.get("pix_fmt") == "yuv420p", v.get("pix_fmt"))
    chk("audio track present", len(au) == 1, f"{len(au)} audio stream(s)")
    if au:
        I, tp = loudness(a.video)
        chk("integrated loudness", abs(I - a.lufs) <= a.lufs_tol, f"{I:.1f} LUFS (target {a.lufs})")
        chk("true peak", tp <= a.tp + 0.1, f"{tp:.1f} dBTP (ceiling {a.tp})")
        if a.song:
            x = pcm(a.video); y = pcm(a.song, a.start, len(x) / 8000)
            n = min(len(x), len(y)); m = slice(int(0.5 * 8000), n - int(1.0 * 8000))   # skip fades
            r = float(np.corrcoef(x[m], y[m])[0, 1]) if n > 3 * 8000 else 0.0
            chk("soundtrack is the untouched song section", r >= a.min_corr, f"correlation {r:.3f}")
    if a.decisions:
        D = json.load(open(a.decisions))
        on = [(d["id"], d["t0"], d["t1"]) for d in D if d["keep"]]
        on += [(d["id"] + " (sub)", d["rescued_subphrase"]["t0"], d["rescued_subphrase"]["t1"]) for d in D if d.get("rescued_subphrase")]
        if a.target and a.render_mouth:
            import lipsync_core as L
            vt = L.VocalTarget.load(a.target); R = json.load(open(a.render_mouth)); key = os.path.splitext(os.path.basename(a.video))[0]
            rows = (R[key] if key in R else next(iter(R.values())))["rows"]
            for pid, t0, t1 in on:
                sel = [[r[0], r[1]] for r in rows if r[1] is not None and t0 <= r[0] < t1]
                if len(sel) < 5: chk(f"render sync {pid}", False, "no face found on the render in this window"); continue
                m = L.sync_metrics(vt, L.MouthCurve(sel), lambda t: t, t0, t1)
                chk(f"render sync {pid} {t0:.2f}-{t1:.2f}", m["med_ms"] is not None and m["med_ms"] <= a.max_ms and m["closed_sing"] <= 0.25,
                    f"{m['med_ms']:.0f} ms, shut {m['closed_sing']:.0%}, n={m['n']} (on the render)")
        else:
            chk("on-camera phrases re-measured on the render", False, f"{len(on)} ON phrase(s); pass --target and --render-mouth to gate them")
    ok = all(c["pass"] for c in C)
    json.dump({"video": os.path.basename(a.video), "pass": ok, "checks": C}, open(a.out + ".json", "w"), indent=1)
    md = [f"# Automated QA: {os.path.basename(a.video)}", "", f"Overall: **{'PASS' if ok else 'FAIL'}**", "", "| Check | Result | Detail |", "|---|---|---|"]
    md += [f"| {c['check']} | {'pass' if c['pass'] else 'FAIL'} | {c['detail']} |" for c in C]
    md += ["", "Still required by eye: mouth strips on every lip-sync shot, no lyric over the mouth, no frozen frames, end card text."]
    open(a.out + ".md", "w").write("\n".join(md) + "\n")
    for c in C: print(("PASS " if c["pass"] else "FAIL ") + c["check"] + ": " + c["detail"])
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
