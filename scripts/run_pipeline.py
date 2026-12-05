#!/usr/bin/env python3
"""Run the kit's stages for one project from a project.json (paths relative to that file).

  python scripts/run_pipeline.py --project myproj/project.json analyze    # vocal stem, beats, official-lyric timing
  python scripts/run_pipeline.py --project myproj/project.json measure    # clip ASR, mouth curves, retime, keep/cutaway
  python scripts/run_pipeline.py --project myproj/project.json render     # assemble EDL, re-measure on-camera phrases, QA
  python scripts/run_pipeline.py --project myproj/project.json all

project.json:
  {"song": "source/song.mp3", "start": 150.837, "duration": 39.009, "lyrics_section": "source/lyrics_section.txt",
   "lyrics_full": "source/lyrics_official.txt", "clips": ["clips/S2_t1.mp4", ...], "phrases": "plan/phrases.json",
   "edl": "render/edl.json", "out": "final/video_9x16.mp4", "work": "work", "fps": 30}
Generation (stills, i2v clips) is NOT done here: your bot makes those with its video tool, per the SKILL.
"""
import argparse, glob, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))

def run(*args):
    print("+", " ".join(args), flush=True); subprocess.run([sys.executable, *args], check=True)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True); ap.add_argument("stage", choices=["analyze", "measure", "render", "all"])
    ap.add_argument("--model", default=os.path.join(HERE, "..", "models", "face_landmarker.task"))
    a = ap.parse_args()
    P = json.load(open(a.project)); B = os.path.dirname(os.path.abspath(a.project)); j = lambda p: os.path.join(B, p)
    W = j(P.get("work", "work")); os.makedirs(W, exist_ok=True); S = lambda n: os.path.join(HERE, n)
    clips = [c for pat in P.get("clips", []) for c in sorted(glob.glob(j(pat)))]
    if a.stage in ("analyze", "all"):
        run(S("vocal_target.py"), "--audio", j(P["song"]), "--start", str(P["start"]), "--duration", str(P["duration"]),
            "--out", f"{W}/vocal_target.json", "--stem-dir", f"{W}/stems", *(["--lyrics", j(P["lyrics_full"])] if P.get("lyrics_full") else []))
        run(S("beat_grid.py"), "--audio", j(P["song"]), "--out", f"{W}/beats.json")
        run(S("align_lyrics.py"), "--words", f"{W}/vocal_target.json", "--lyrics", j(P["lyrics_section"]), "--out", f"{W}/cues.json")
    if a.stage in ("measure", "all"):
        if not os.path.exists(a.model): run(S("mouth_curve.py"), "--download-model", a.model)
        run(S("clip_words.py"), "--out", f"{W}/clip_words.json", *clips)
        run(S("mouth_curve.py"), "--model", a.model, "--out", f"{W}/mouth_curves.json", *clips)
        run(S("retime.py"), "--target", f"{W}/vocal_target.json", "--mouth", f"{W}/mouth_curves.json", "--clip-words", f"{W}/clip_words.json",
            "--phrases", j(P["phrases"]), "--song-words", f"{W}/cues.json", "--outdir", f"{W}/maps", "--results", f"{W}/retime_results.json", "--scan-subphrases")
        run(S("decide_cutaways.py"), "--results", f"{W}/retime_results.json", "--review", f"{W}/review.json", "--out", f"{W}/decisions.json")
    if a.stage in ("render", "all"):
        run(S("assemble.py"), "--edl", j(P["edl"]), "--out", j(P["out"]))
        os.makedirs(f"{W}/qa", exist_ok=True)
        edl = json.load(open(j(P["edl"])))
        audio = edl.get("audio", {})
        qa = [S("qa_check.py"), "--video", j(P["out"]),
              "--fps", str(edl.get("fps", P.get("fps", 30))),
              "--width", str(edl.get("width", 1080)), "--height", str(edl.get("height", 1920)),
              "--song", j(P["song"]), "--start", str(P["start"]), "--out", f"{W}/qa/auto_qa"]
        if "target_lufs" in audio: qa += ["--lufs", str(audio["target_lufs"])]
        if "true_peak" in audio: qa += ["--tp", str(audio["true_peak"])]
        # Passing --decisions without a render re-measure makes qa_check fail on purpose.
        # Measure the assembled picture so the on-camera gate can run.
        dec, vt = f"{W}/decisions.json", f"{W}/vocal_target.json"
        if os.path.exists(dec) and os.path.exists(vt):
            if not os.path.exists(a.model): run(S("mouth_curve.py"), "--download-model", a.model)
            mouth = f"{W}/qa/render_mouth.json"
            run(S("mouth_curve.py"), "--model", a.model, "--time-offset", str(P["start"]), "--out", mouth, j(P["out"]))
            qa += ["--decisions", dec, "--target", vt, "--render-mouth", mouth]
        run(*qa)

if __name__ == "__main__":
    main()
