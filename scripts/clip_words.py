#!/usr/bin/env python3
"""ASR on each generated clip's OWN audio (the vocal the video model invented).  These word times say which words
the clip's mouth actually sings and when; they pin the retime so a mouth is never matched to the wrong words.

Example:
  python scripts/clip_words.py --out work/clip_words.json clips/S2_t1.mp4 clips/S3_t1.mp4
"""
import argparse, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="+"); ap.add_argument("--out", required=True)
    ap.add_argument("--whisper-model", default="small.en")
    a = ap.parse_args()
    from faster_whisper import WhisperModel
    m = WhisperModel(a.whisper_model, device="cpu", compute_type="int8")
    out = L.load_json(a.out) if os.path.exists(a.out) else {}
    for f in a.clips:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                             capture_output=True).stdout
        y = np.frombuffer(raw, np.float32)
        if len(y) == 0: print(f"{f}: no audio track"); continue
        segs, _ = m.transcribe(y, word_timestamps=True, vad_filter=False, language="en")
        w = [[x.word.strip(), round(x.start, 2), round(x.end, 2)] for s in segs for x in s.words]
        key = os.path.splitext(os.path.basename(f))[0]; out[key] = w
        print(key, " ".join(f"{t}[{s:.2f}]" for t, s, _ in w))
    L.save_json(out, a.out)   # merges into an existing file instead of overwriting other clips

if __name__ == "__main__":
    main()
