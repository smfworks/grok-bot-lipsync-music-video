# BOOTSTRAP: instructions for a Grok Bot

You are setting up the SMF Works lip-sync music video kit for your owner, then making a music video for **their own song**. Work through these steps in order. Don't skip the gates. Don't generate, upload or post anything before the step that allows it.

## 0. Read first

- Read `README.md` (what the kit does and why measurement matters) and `skills/lipsync-music-video/SKILL.md` (the pipeline).
- The lesson that shapes every decision: image-to-video singing invents its own mouth timing. You will **measure** every phrase and cut away from anything that doesn't land within about 80 ms.

## 1. Install the tools (on your own machine, not the owner's computer)

```bash
git clone <this repo URL> ~/lipsync-kit && cd ~/lipsync-kit       # or work from the folder you were given
# Debian/Ubuntu. macOS: brew install ffmpeg fontconfig libsndfile
# `command -v` only checks its first argument, so test each tool on its own.
# ffmpeg does not always install libsndfile, which the soundfile package needs.
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null || ! command -v fc-match >/dev/null; then
  sudo apt-get update && sudo apt-get install -y ffmpeg fontconfig libsndfile1 libegl1
fi
# ffmpeg does not pull these in. libsndfile is for the soundfile package; libEGL is for MediaPipe 1.x.
if command -v ldconfig >/dev/null && ! ldconfig -p 2>/dev/null | grep -q libsndfile; then
  sudo apt-get install -y libsndfile1
fi
if command -v ldconfig >/dev/null && ! ldconfig -p 2>/dev/null | grep -q 'libEGL\.so'; then
  sudo apt-get install -y libegl1
fi
# Debian/Ubuntu's python3 package does not include the venv module (ensurepip).
python3 -c 'import venv, ensurepip' >/dev/null 2>&1 || sudo apt-get install -y python3-venv
python3 --version                                                     # need 3.10-3.12
make setup        # .venv with CPU torch, demucs, faster-whisper, mediapipe, librosa, soundfile, opencv, numpy, scipy, Pillow
make model        # MediaPipe FaceLandmarker (~3.6 MB) -> models/face_landmarker.task
make fonts        # Anton + Oswald (SIL Open Font License) for the lyric layer and end card
make test         # synthetic self-test; every test must pass before you continue
```

`models/` is gitignored. `make model` downloads

https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task

and does not commit it. A failed `python3 -m venv` leaves a broken `.venv`; `make setup` removes that directory before retrying. If the venv module is missing and `uv` is already on PATH, `make setup` falls back to `uv venv --python 3.12 .venv`. Never use `--break-system-packages`.

The first demucs and faster-whisper runs download their model weights (a few hundred MB). That's expected.

## 2. Install the skill

Install `skills/lipsync-music-video/SKILL.md` as a skill named `lipsync-music-video`. On Grok Bot, use your skill tool (UpdateSkill) with the file's full content. Replace `{{KIT_DIR}}` everywhere in it with the absolute path where you installed this kit. Then load the skill and follow it for the project.

If your owner has a standing credit line or end-card wording, put it in place of `{{CREDIT_LINE}}` in the skill. Otherwise ask them once.

## 3. Rights and people checks (hard stop if any fails)

Ask the owner, and record the answers in the project folder as `rights.md`:

1. **Do you own this song, or hold a licence that covers making and posting a video of it?** If it was made with an AI music service, which plan was it made on? Some free tiers are non-commercial. If the answer is no or unsure, stop.
2. **Who appears on camera?** Fictional or CC0 characters only, such as [SMF Open Characters](https://github.com/smfworks/smf-open-characters). No real people, celebrities or look-alikes. The single exception is the owner themselves, with their written consent recorded in `rights.md`, and only on a generation route that permits a real person's likeness.
3. **Official lyrics:** ask for the official lyric text. It is the source of truth; ASR only supplies timing.

## 4. Plan and budget (gate: owner's yes)

Before any generation, show a plan card:

- the section (on bar lines), its length, BPM, aspect (9:16 default), and 30 fps;
- the singer and look;
- the shot list (lip-sync candidates per phrase + mouth-closed coverage);
- **the generation count and cost**, e.g. "4 look-test stills + 7 keyframes + 9 takes = 20 generations, ceiling 26, $0 on built-in Grok Imagine". Warn at 15 or more.
- the expectation: "Only the phrases that measure within 80 ms stay on camera; expect 20–40% of sung time on camera with text-prompted lip-sync."

Wait for an explicit yes. Never go past the approved ceiling; ask first.

## 5. Run the pipeline

Follow the skill: look test, then keyframes (show them and wait for a yes), then takes, measure, retime, decide, assemble, QA. Use `scripts/run_pipeline.py` with a `project.json` for the analysis and render stages.

## 6. Deliver (gate: nothing goes public from you)

Give the owner the render, a comparison or mouth-zoom clip if useful, the QA report with the per-phrase numbers, and a post draft. **Don't post or upload anywhere** unless the owner tells you to, in their own words, for that specific upload.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `module 'mediapipe' has no attribute 'solutions'` | The kit uses the Tasks API; run `make model` and pass `--model` |
| `libEGL.so.1: cannot open shared object file` | Debian/Ubuntu: `sudo apt-get install -y libegl1`, then rerun the mouth step |
| `libsndfile` / `OSError: sndfile library not found` | Debian/Ubuntu: `sudo apt-get install -y libsndfile1` |
| No face found on many frames | Takes are too wide or turned away; lip-sync shots should be chest-up or closer, three-quarter or front |
| Every phrase fails | Expected with text-prompted i2v on some songs. Show the cutaway cut honestly and offer the audio-driven route (README) |
| Retime "infeasible" | The take sings much faster or slower than the song (past 1.25x); reject it for that phrase |
| drawtext errors in compare renders | The kit writes labels to text files to avoid ':' and '%' escaping; keep labels plain |
