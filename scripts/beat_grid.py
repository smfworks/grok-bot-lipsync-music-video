#!/usr/bin/env python3
"""BPM, beat and bar grid for a song (librosa), plus snapping of section/cut times to bar lines.

Example:
  python scripts/beat_grid.py --audio song.mp3 --out work/beats.json --beats-per-bar 4
  python scripts/beat_grid.py --beats work/beats.json --snap 150.9 189.7     # print nearest bar lines
"""
import argparse, os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", help="song file")
    ap.add_argument("--out", help="output beats.json")
    ap.add_argument("--beats-per-bar", type=int, default=4)
    ap.add_argument("--beats", help="existing beats.json (for --snap)")
    ap.add_argument("--snap", type=float, nargs="*", help="times to snap to the nearest bar line")
    a = ap.parse_args()
    if a.audio:
        import librosa
        y, sr = librosa.load(a.audio, sr=22050, mono=True)
        tempo, bf = librosa.beat.beat_track(y=y, sr=sr, units="frames")
        bt = librosa.frames_to_time(bf, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        if len(bt) > 8:  # refine from median inter-beat interval
            bpm = 60.0 / float(np.median(np.diff(bt)))
        oenv = librosa.onset.onset_strength(y=y, sr=sr)
        strength = [float(np.interp(librosa.time_to_frames(b, sr=sr), np.arange(len(oenv)), oenv)) for b in bt]
        n = a.beats_per_bar
        phase = int(np.argmax([np.mean(strength[p::n]) for p in range(n)])) if len(bt) >= n else 0
        bars = bt[phase::n]
        d = {"bpm": round(bpm, 2), "beats": np.round(bt, 3).tolist(), "bars": np.round(bars, 3).tolist(),
             "beats_per_bar": n, "duration": round(len(y) / sr, 3)}
        if a.out: L.save_json(d, a.out)
        print(f"bpm {d['bpm']}, {len(bt)} beats, {len(bars)} bars" + (f" -> {a.out}" if a.out else ""))
    else:
        d = L.load_json(a.beats)
    if a.snap:
        bars = np.array(d["bars"])
        for s in a.snap:
            i = int(np.argmin(np.abs(bars - s))); print(f"{s:.3f} -> bar {bars[i]:.3f} (delta {bars[i]-s:+.3f})")

if __name__ == "__main__":
    main()
