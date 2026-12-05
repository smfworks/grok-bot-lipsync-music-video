#!/usr/bin/env python3
"""Word-timed lyric layer: one sung line at a time, balanced 1-2 row wrap, sung words full brightness, upcoming words
dim, weathered speckle texture, soft dark halo.  Placed BELOW the mouth so it never covers lip-sync.

Library use: assemble.py imports LyricLayer.  CLI: render preview stills to check wrapping and placement.
  python scripts/lyric_layer.py --cues work/cues.json --at 164.2 170.5 --out-dir work/lyric_previews [--font Anton-Regular.ttf]
"""
import argparse, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def find_font(name_or_path, fallback="DejaVuSans-Bold"):
    if name_or_path and os.path.exists(name_or_path): return name_or_path
    for q in [name_or_path, fallback]:
        if not q: continue
        try:
            p = subprocess.run(["fc-match", "-f", "%{file}", q], capture_output=True, text=True).stdout.strip()
            if p and os.path.exists(p): return p
        except FileNotFoundError: pass
    raise SystemExit(f"font not found: {name_or_path} (install it or pass a .ttf path)")

class LyricLayer:
    def __init__(self, cues, W=1080, H=1920, font=None, sizes=(90, 84, 78, 72), center_y=1470, color=(237, 227, 204),
                 max_one_row=940, max_row=980, lead_in=0.20, tail=0.45, texture=True, seed=7, skip_ids=("TAG",)):
        self.W, self.H, self.cy, self.color = W, H, center_y, color
        ff = find_font(font or "Anton"); self.fonts = {z: ImageFont.truetype(ff, max(8, round(z * W / 1080))) for z in sizes}
        self.max_one, self.max_row = max_one_row * W / 1080, max_row * W / 1080
        rng = np.random.default_rng(seed)
        g = Image.fromarray((rng.random((H, W)) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.2))
        self.erode = g.point(lambda v: 0 if v < 70 else 255) if texture else Image.new("L", (W, H), 255)
        self.lines = [l for l in cues["lines"] if l.get("words") and l.get("id") not in skip_ids]
        for i, l in enumerate(self.lines):
            nxt = self.lines[i + 1]["start"] if i + 1 < len(self.lines) else 1e9
            l["show_in"] = l["start"] - lead_in; l["show_out"] = min(l["end"] + tail, nxt - lead_in)
        for l in self.lines: self.layout(l["words"])   # fail early on a line that cannot fit

    def layout(self, words):
        toks = [w[2].upper() for w in words]
        for z, f in self.fonts.items():
            if f.getlength(" ".join(toks)) <= self.max_one: return toks, [list(range(len(toks)))], f
            best = None
            for k in range(1, len(toks)):
                a = f.getlength(" ".join(toks[:k])); b = f.getlength(" ".join(toks[k:]))
                if max(a, b) <= self.max_row and (best is None or max(a, b) < best[0]): best = (max(a, b), k)
            if best: k = best[1]; return toks, [list(range(k)), list(range(k, len(toks)))], f
        raise ValueError("lyric line too long for two rows: " + " ".join(toks))

    def alpha(self, t):
        l = next((l for l in self.lines if l["show_in"] <= t < l["show_out"]), None)
        if not l: return None
        toks, rows, F = self.layout(l["words"]); lh = int(F.size * 1.18)
        a = Image.new("L", (self.W, self.H), 0); d = ImageDraw.Draw(a)
        y0 = self.cy - len(rows) * lh // 2
        fade = max(0.0, min(1, (t - l["show_in"]) / 0.2, (l["show_out"] - t) / 0.25))
        for r, row in enumerate(rows):
            widths = [F.getlength(toks[j]) for j in row]; sp = F.getlength(" ")
            x = (self.W - sum(widths) - sp * (len(row) - 1)) / 2
            for j, wd in zip(row, widths):
                s = l["words"][j][0]
                v = 1.0 if t >= s else 0.28
                if s <= t < s + 0.12: v = 0.28 + 0.72 * (t - s) / 0.12
                d.text((x, y0 + r * lh), toks[j], font=F, fill=int(255 * v * fade)); x += wd + sp
        return ImageChops.multiply(a, self.erode)

    def composite(self, frame, a):
        if a is None: return frame
        soot = a.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, int(v * 1.6)))
        frame = Image.composite(Image.new("RGB", frame.size, (14, 11, 9)), frame, soot.point(lambda v: int(v * 0.75)))
        return Image.composite(Image.new("RGB", frame.size, self.color), frame, a)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cues", required=True); ap.add_argument("--at", type=float, nargs="+", required=True)
    ap.add_argument("--out-dir", required=True); ap.add_argument("--font"); ap.add_argument("--center-y", type=int, default=1470)
    ap.add_argument("--background", help="optional still to draw over (else mid-grey)")
    a = ap.parse_args(); os.makedirs(a.out_dir, exist_ok=True)
    ly = LyricLayer(L.load_json(a.cues), font=a.font, center_y=a.center_y)
    bg = Image.open(a.background).convert("RGB").resize((1080, 1920)) if a.background else Image.new("RGB", (1080, 1920), (90, 80, 72))
    for t in a.at:
        p = os.path.join(a.out_dir, f"lyric_{t:.2f}.jpg"); ly.composite(bg.copy(), ly.alpha(t)).save(p, quality=88); print(p)

if __name__ == "__main__":
    main()
