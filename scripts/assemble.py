#!/usr/bin/env python3
"""Frame-accurate assembly from an EDL: every output frame (CFR, default 1080x1920 @ 30 fps) is placed on SONG time,
its source frame looked up through that shot's song->clip map.  Lip-sync shots use the nearest source frame (no
blending, so mouths stay sharp); coverage may blend.  The song section is the single, untouched audio track, with a
static gain to the loudness target (no compression) and short fades.  Adds the lyric layer and an end card.

Example:  python scripts/assemble.py --edl edl.json --out final/video_9x16.mp4
EDL format: see examples/edl_example.json and the SKILL.  Paths in the EDL are relative to the EDL file.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L
from lyric_layer import LyricLayer, find_font

def probe_fps(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                        "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip()
    n, d = r.split("/"); return float(n) / float(d)

def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]); tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r)
    return I, float(tp[-1]) if tp and tp[-1] != "-inf" else -99.0

def build_audio(edl, base, tmp):
    a = edl.get("audio", {}); song = os.path.join(base, edl["song"])
    raw = os.path.join(tmp, "excerpt_raw.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", song, "-ss", str(edl["start"]), "-t", str(edl["duration"]),
                    "-ar", "48000", "-ac", "2", raw], check=True)
    I, tp = loudness(raw)
    gain = a.get("target_lufs", -14.0) - I
    gain = min(gain, a.get("true_peak", -1.5) - tp)          # static gain only; never push peaks past the ceiling
    fi, fo = a.get("fade_in", 0.015), a.get("fade_out", 0.6)
    out = os.path.join(tmp, "excerpt_final.wav")
    af = f"volume={gain:.2f}dB,afade=t=in:d={fi},afade=t=out:st={edl['duration']-fo:.3f}:d={fo}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", af, "-c:a", "pcm_s16le", out], check=True)
    return out, dict(input_lufs=I, input_tp=tp, gain_db=round(gain, 2))

class Source:
    def __init__(self, path, tmp, W, H):
        self.dir = os.path.join(tmp, re.sub(r"\W", "_", path)); os.makedirs(self.dir, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-q:v", "2", os.path.join(self.dir, "%05d.jpg")], check=True)
        self.n = len(os.listdir(self.dir)); self.fps = probe_fps(path); self.W, self.H = W, H; self.cache = {}
    def load(self, i, crop):
        k = (i, tuple(crop) if crop else None)
        if k not in self.cache:
            if len(self.cache) > 48: self.cache.clear()
            im = Image.open(os.path.join(self.dir, f"{i+1:05d}.jpg")).convert("RGB")
            if crop: w, h, x, y = crop; im = im.crop((x, y, x + w, y + h))
            sc = max(self.W / im.width, self.H / im.height)
            im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
            x0 = (im.width - self.W) // 2; y0 = (im.height - self.H) // 2
            self.cache[k] = im.crop((x0, y0, x0 + self.W, y0 + self.H))
        return self.cache[k]
    def frame(self, c, crop=None, blend=False):
        f = min(max(c * self.fps, 0), self.n - 1)
        if not blend: return self.load(int(round(f)), crop).copy()
        i = int(np.floor(f)); a = f - i; j = min(i + 1, self.n - 1)
        if a < 0.08 or j == i: return self.load(i, crop).copy()
        if a > 0.92: return self.load(j, crop).copy()
        return Image.blend(self.load(i, crop), self.load(j, crop), a)

def shot_map(s, base):
    if "map_file" in s: return L.map_fn(L.load_json(os.path.join(base, s["map_file"])))
    return L.map_fn(s["map"])

def end_card(frame, t, ec, W, H, erode, color):
    k = min(1, (t - ec["start"]) / 0.5)
    frame = Image.blend(frame, Image.new("RGB", (W, H), (10, 8, 7)), 0.55 * k)
    a = Image.new("L", (W, H), 0); d = ImageDraw.Draw(a)
    FT = ImageFont.truetype(find_font(ec.get("title_font", "Anton")), int(ec.get("title_size", 124) * W / 1080))
    FC = ImageFont.truetype(find_font(ec.get("line_font", "Oswald")), int(ec.get("line_size", 50) * W / 1080))
    def ctr(txt, f, y):
        d.text(((W - f.getlength(txt)) / 2, y), txt, font=f, fill=int(255 * k))
    if ec.get("title"): ctr(ec["title"], FT, int(H * 0.396))
    for i, ln in enumerate(ec.get("lines", [])): ctr(ln, FC, int(H * 0.5) + i * int(72 * W / 1080))
    a = ImageChops.multiply(a, erode.point(lambda v: 255 if v else 140))
    return Image.composite(Image.new("RGB", (W, H), color), frame, a)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edl", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--keep-temp", action="store_true"); ap.add_argument("--crf", type=int, default=17)
    a = ap.parse_args()
    edl = L.load_json(a.edl); base = os.path.dirname(os.path.abspath(a.edl))
    W, H, FPS = edl.get("width", 1080), edl.get("height", 1920), int(edl.get("fps", 30))
    T0, DUR = float(edl["start"]), float(edl["duration"]); NF = round(DUR * FPS)
    shots = sorted(edl["shots"], key=lambda s: s["in"])
    for x, y in zip(shots, shots[1:]):
        if abs(x["out"] - y["in"]) > 1e-3: raise SystemExit(f"EDL gap/overlap between {x['in']} and {y['in']}")
    if shots[0]["in"] > T0 + 1e-3 or shots[-1]["out"] < T0 + DUR - 1e-3: raise SystemExit("EDL does not cover the section")
    tmp = tempfile.mkdtemp(prefix="asm_")
    try:
        srcs = {s["clip"]: None for s in shots}
        for c in srcs: srcs[c] = Source(os.path.join(base, c), tmp, W, H)
        maps = [shot_map(s, base) for s in shots]
        ly = LyricLayer(L.load_json(os.path.join(base, edl["lyrics"])), W, H, font=edl.get("lyric_font"),
                        center_y=int(edl.get("lyric_center_y", 1470) * H / 1920)) if edl.get("lyrics") else None
        ec = edl.get("end_card"); color = tuple(edl.get("text_color", (237, 227, 204)))
        erode = ly.erode if ly else Image.new("L", (W, H), 255)
        vid = os.path.join(tmp, "video.mp4")
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-pix_fmt", "yuv420p", "-r", str(FPS),
                              "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", vid], stdin=subprocess.PIPE)
        log = []
        for n in range(NF):
            t = T0 + n / FPS
            k = next(i for i, s in enumerate(shots) if s["in"] <= t + 1e-9 < s["out"] or i == len(shots) - 1)
            s = shots[k]; c = maps[k](t)
            fr = srcs[s["clip"]].frame(c, s.get("crop"), bool(s.get("blend")) and not s.get("lipsync"))
            if ec and t >= ec["start"]: fr = end_card(fr, t, ec, W, H, erode, color)
            elif ly: fr = ly.composite(fr, ly.alpha(t))
            p.stdin.write(fr.tobytes())
            if n % FPS == 0: log.append([n, round(t, 3), s["clip"], round(c, 3)])
        p.stdin.close(); p.wait()
        if p.returncode: raise SystemExit("video encode failed")
        aud, info = build_audio(edl, base, tmp)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", aud, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", a.out], check=True)
        L.save_json({"frames": NF, "fps": FPS, "audio": info, "samples": log}, os.path.splitext(a.out)[0] + "_edl_log.json")
        print(f"wrote {a.out}: {NF} frames @ {FPS} fps, audio gain {info['gain_db']} dB")
    finally:
        if a.keep_temp: print("temp kept:", tmp)
        else: shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
