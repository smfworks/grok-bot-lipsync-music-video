#!/usr/bin/env python3
"""Before/after review renders: side-by-side of two cuts, and a slowed mouth-zoom strip for chosen windows.

  python scripts/compare.py side --a v1.mp4 --b v2.mp4 --label-a "v1" --label-b "v2 measured" --out compare.mp4
  python scripts/compare.py zoom --a v1.mp4 --b v2.mp4 --window 163.6 166.62 --section-start 150.837 \
       --crop 360 360 360 620 --slow 0.5 --out mouth_zoom.mp4
"""
import argparse, os, subprocess, tempfile, shutil

def label_filter(txt, tmp, name, size=44):
    p = os.path.join(tmp, name); open(p, "w").write(txt)      # textfile= avoids drawtext escaping problems (':' and '%')
    return f"drawtext=textfile='{p}':fontcolor=white:fontsize={size}:box=1:boxcolor=black@0.6:boxborderw=12:x=(w-tw)/2:y=40"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("side"); z = sp.add_parser("zoom")
    for q in (s, z):
        q.add_argument("--a", required=True); q.add_argument("--b", required=True); q.add_argument("--out", required=True)
        q.add_argument("--label-a", default="before"); q.add_argument("--label-b", default="after")
    s.add_argument("--height", type=int, default=960)
    z.add_argument("--window", type=float, nargs=2, action="append", required=True, metavar=("T0", "T1"), help="song-time window (repeatable)")
    z.add_argument("--section-start", type=float, default=0.0, help="song time of the render's first frame")
    z.add_argument("--crop", type=int, nargs=4, required=True, metavar=("W", "H", "X", "Y"), help="mouth crop in render pixels")
    z.add_argument("--slow", type=float, default=0.5, help="playback speed (0.5 = half speed)")
    a = ap.parse_args(); tmp = tempfile.mkdtemp(prefix="cmp_")
    try:
        la, lb = label_filter(a.label_a, tmp, "a.txt"), label_filter(a.label_b, tmp, "b.txt")
        if a.cmd == "side":
            fc = (f"[0:v]scale=-2:{a.height},{la}[l];[1:v]scale=-2:{a.height},{lb}[r];[l][r]hstack=2,fps=30[v]")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.a, "-i", a.b, "-filter_complex", fc, "-map", "[v]", "-map", "1:a?",
                            "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", a.out], check=True)
        else:
            w, h, x, y = a.crop; parts = []
            for i, (t0, t1) in enumerate(a.window):
                o = os.path.join(tmp, f"w{i}.mp4"); ss = t0 - a.section_start; d = t1 - t0
                fc = (f"[0:v]trim={ss}:{ss+d},setpts=(PTS-STARTPTS)/{a.slow},crop={w}:{h}:{x}:{y},scale=540:-2,{la}[l];"
                      f"[1:v]trim={ss}:{ss+d},setpts=(PTS-STARTPTS)/{a.slow},crop={w}:{h}:{x}:{y},scale=540:-2,{lb}[r];[l][r]hstack=2,fps=30[v];"
                      f"[0:a]atrim={ss}:{ss+d},asetpts=PTS-STARTPTS,atempo={max(a.slow,0.5)}[au]")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.a, "-i", a.b, "-filter_complex", fc, "-map", "[v]", "-map", "[au]",
                                "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", o], check=True)
                parts.append(o)
            lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", a.out], check=True)
        print("wrote", a.out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
