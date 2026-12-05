#!/usr/bin/env python3
"""Build the lip-sync TARGET from a song section: isolate the vocal stem (demucs htdemucs), then compute a
vowel-band envelope, onsets and (optionally) faster-whisper word times on the stem.  Output JSON on absolute song time.

Example:
  python scripts/vocal_target.py --audio song.mp3 --start 150.837 --duration 39.009 --out work/vocal_target.json \
      --lyrics lyrics_official.txt
"""
import argparse, json, os, subprocess, sys, tempfile, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lipsync_core as L

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", required=True, help="song file (owner's own audio)")
    ap.add_argument("--start", type=float, default=0.0, help="section start in the song (s)")
    ap.add_argument("--duration", type=float, required=True, help="section length (s)")
    ap.add_argument("--out", required=True, help="output vocal_target.json")
    ap.add_argument("--stem-dir", default=None, help="keep the demucs output here (default: temp dir, deleted)")
    ap.add_argument("--no-demucs", action="store_true", help="input is already a vocal stem (or a test signal)")
    ap.add_argument("--no-whisper", action="store_true", help="skip faster-whisper word times")
    ap.add_argument("--whisper-model", default="small.en")
    ap.add_argument("--lyrics", default=None, help="official lyrics .txt, used only as a decoding hint")
    ap.add_argument("--onset-delta", type=float, default=0.07, help="librosa onset sensitivity")
    a = ap.parse_args()
    import librosa
    tmp = tempfile.mkdtemp(prefix="vt_")
    try:
        sec = os.path.join(tmp, "section.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.audio, "-ss", f"{a.start}", "-t", f"{a.duration}",
                        "-ac", "2", "-ar", "44100", sec], check=True)
        voc = sec
        if not a.no_demucs:
            od = a.stem_dir or os.path.join(tmp, "demucs")
            subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems", "vocals", "-d", "cpu", "-o", od, sec], check=True)
            voc = os.path.join(od, "htdemucs", "section", "vocals.wav")
        y, sr = librosa.load(voc, sr=16000, mono=True)
        env = L.vowel_envelope(y, sr)
        t = np.arange(len(env)) * 0.01 + a.start
        on = librosa.onset.onset_detect(y=y, sr=sr, hop_length=160, units="time", delta=a.onset_delta) + a.start
        words = []
        if not a.no_whisper:
            from faster_whisper import WhisperModel
            m = WhisperModel(a.whisper_model, device="cpu", compute_type="int8")
            hint = open(a.lyrics).read()[:800] if a.lyrics else None
            segs, _ = m.transcribe(y, word_timestamps=True, vad_filter=False, language="en", initial_prompt=hint)
            words = [[round(w.start + a.start, 3), round(w.end + a.start, 3), w.word.strip()] for s in segs for w in s.words]
        L.save_json({"source": os.path.basename(a.audio), "start": a.start, "duration": a.duration,
                     "t": t.round(3).tolist(), "env": env.round(5).tolist(), "onsets": np.round(on, 3).tolist(),
                     "stem_words": words}, a.out)
        print(f"wrote {a.out}: {len(env)} env frames, {len(on)} onsets, {len(words)} stem words")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
