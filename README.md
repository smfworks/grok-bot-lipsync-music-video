![Measured lip-sync music videos with Grok Bot](docs/hero.jpg)

# Grok Bot Lip-Sync Music Video Kit

A kit you point your Grok Bot at to make a music video for **a song you own**. The song plays as one continuous, untouched track. A singer is on camera for the phrases where their mouth genuinely matches the vocal, and the rest of the song is carried by mouth-closed cutaways.

What sets it apart is that **it measures the lip-sync** instead of trusting it. It isolates the vocal, tracks the singer's mouth frame by frame, retimes each take within a safe speed range, and keeps on camera only what lands within about 80 ms.

By SMF Works. MIT licence.

> **Quick start.** Point your Grok Bot at this repo and say:
> **"Set up the lip-sync music video kit and make a music video for my song."**
> The bot follows [`BOOTSTRAP.md`](BOOTSTRAP.md): it installs the tools, installs the skill, checks rights, shows you a plan and budget, and waits for your yes before it generates anything.

## The honest lesson

The method comes from @tetsuoai's music video "Attention Is All You Need" (https://x.com/tetsuoai/status/2119341048367665201): one continuous song, a separate image-to-video clip per line, each prompted with the exact lyric and the BPM, cut between sync shots and cutaways.

We rebuilt it on Grok Imagine and measured the result. Here's what we found:

1. **Grok Imagine invents its own mouth motion from the lyric text.** It doesn't hear your song. Every take sang the right words, but on the wrong clock: **70 to 300 ms off** the real vocal, often with the mouth shut through sustained words.
2. **Retiming can't create missing openings.** A piecewise retime (every segment within 0.8–1.25x speed) fixes drift and lag. It can't open a mouth that stayed shut, and pushing past about 1.25x looks wrong.
3. So: **measure every phrase, keep on camera only what lands within about 80 ms with no visibly missed words, and cover the rest with mouth-closed cutaways.** Cap any continuous singing face at about 8 s.
4. **Measure on the final render.** Source-clip estimates on short windows can be off by 40 ms or more. The render is the gate, and `qa_check.py` enforces it. Windows with fewer than 6 syllable onsets are too noisy to trust on numbers alone; they need an eye-check approval.

Viewers forgive a cutaway, but they spot a mouth that's 150 ms late.

## Before and after (the worked example)

"Hammer and Quiet", final chorus, 39 s, built-in Grok Imagine, 30 generations, $0. v1 was placed by ear; v2 is this kit. Numbers are the median |mouth opening − syllable onset| measured on each render.

| Phrase | v1 (by ear) | v2 (measured) |
|---|---|---|
| When the world gets loud, | 300 ms, mouth shut 52% | cutaway |
| I find hammer and quiet | 300 ms, shut 42% | cutaway |
| Take what's sharp in my head | 70 ms, but visibly shut on "sharp in" | cutaway (new take 110–130 ms) |
| **and I set it down beside it** | 120 ms | **25 ms, on camera** |
| Strike by strike, I come back, | 123 ms | cutaway (best retime 130 ms) |
| I remember I'm a man | 300 ms, shut 57% | cutaway |
| Not a machine in a shirt and a plan | 300 ms | cutaway |
| Yeah the world gets | 110 ms, shut 38% | cutaway (new take 110–160 ms) |
| **loud, but I** (sub-phrase) | 75 ms | **78 ms, on camera** (borderline: 4 onsets; 117 ms in a fresh re-analysis) |
| got my own kind of silence | 140 ms | cutaway (new takes 130–230 ms) |

v2 has 4.75 s of on-camera singing across 2 shots, against about 24 s in v1. "and I set it down beside it" holds at 30–40 ms across independent analysis runs. The short "loud, but I" window was kept after an eye check, and the kit now flags windows that short as borderline (see [`docs/validation.md`](docs/validation.md)). The full write-up is in [`docs/process.md`](docs/process.md); the files are in [`examples/hammer-and-quiet/`](examples/hammer-and-quiet/).

## How it works

```
song (yours) ──► vocal stem (demucs) ──► vowel envelope + syllable onsets + word times (faster-whisper)
                                                     │                    ▲ official lyrics win
character + look ──► keyframes ──► phrase-level i2v singing takes + mouth-closed coverage
                                                     │
          each take ──► its own words (ASR) + mouth-open curve (MediaPipe FaceLandmarker)
                                                     │
                       pinned piecewise retime, 0.8–1.25x per 0.25 s segment
                                                     │
                       keep ≤ 80 ms and no visible miss; else cutaway; face run ≤ 8 s
                                                     │
          assemble on song time: untouched song, lyric layer below the mouth, 30 fps CFR, −14 LUFS ──► QA ──► you
```

The **pin** is important. Without it, the retime matches mouth *shapes* and can map your vocal onto a part of the take that is singing *different words*. In the example, the unpinned warp matched "Take what's sharp in my head" to the region where the take sings "and I set it down beside it". Each take's own word times confine the retime to ±0.6 s of where those words really are. The self-test reproduces this failure.

## What's in the box

| Path | What |
|---|---|
| `BOOTSTRAP.md` | Instructions for a Grok Bot: install, skill, rights, plan, gates |
| `skills/lipsync-music-video/SKILL.md` | The full pipeline as a skill, with prompt templates |
| `scripts/` | CLI tools (`--help` on each); `lipsync_core.py` holds the algorithms |
| `scripts/run_pipeline.py` | Runs analyze / measure / render for a `project.json` |
| `tests/` | Synthetic self-test: tone bursts, synthetic mouths, ffmpeg test clips. No models, video or copyrighted audio |
| `examples/hammer-and-quiet/` | Plan, prompts, phrase windows, measurements, QA (text only) |
| `examples/edl_example.json` | EDL format for `assemble.py` |
| `docs/process.md` | Chronological account with every number |
| `docs/validation.md` | The kit re-run on the real project: reproduction, render gate, run-to-run noise |

| Script | Step |
|---|---|
| `vocal_target.py` | demucs vocal stem, vowel-band envelope, onsets, word times |
| `beat_grid.py` | BPM, beats, bar lines; snap cut points to bars |
| `align_lyrics.py` | Put your official lyrics on the clock (ASR supplies timing only) |
| `clip_words.py` | ASR on each take's own audio: what it sang, and when |
| `mouth_curve.py` | MediaPipe mouth-open curve per take or render |
| `measure_sync.py` | Sync metric for a take (with a map) or a render |
| `retime.py` | Offset, word-anchor and pinned DP retime for every phrase × take; sub-phrase scan |
| `decide_cutaways.py` | The keep/cutaway rule, face-run cap, sub-phrase rescue |
| `lyric_layer.py` | Word-timed lyric layer; preview stills |
| `assemble.py` | EDL → 30 fps CFR render with the untouched song at −14 LUFS |
| `compare.py` | Side-by-side and slowed mouth-zoom review renders |
| `qa_check.py` | CFR, frames, resolution, loudness, true peak, "is it the untouched song", and a re-measure of every on-camera phrase on the render |

## Requirements

- Linux or macOS, Python 3.10–3.12, ffmpeg, ffprobe, and fontconfig. On Debian/Ubuntu also install `python3-venv` (the `python3` package alone cannot create a virtualenv), `libsndfile1` (the `soundfile` package needs it; ffmpeg does not always pull it in), and `libegl1` (MediaPipe's FaceLandmarker links against `libEGL.so.1`). A CPU is enough: demucs and faster-whisper `small.en` run on CPU in a few minutes for a 40 s section.
- A Grok Bot (or any agent) with an image-to-video tool. Built-in Grok Imagine was used here.
- `make setup`, `make model`, `make fonts`, `make test`. See `BOOTSTRAP.md`.

## Rules the kit enforces

- **You must own the song** (or hold a licence that covers this use). The kit never downloads music.
- **No real people**, except you yourself, and only with your recorded consent on a route that supports your likeness. Use a fictional or CC0 character; the example uses Silas Crane from [SMF Open Characters](https://github.com/smfworks/smf-open-characters) (CC0).
- **Plan and budget first.** Nothing is generated until you approve the plan, and nothing is posted by the bot.
- The song stays one untouched track. Clip audio is never mixed in.

## When you need full-song sync

If you want the singer on camera for most of the song, image-to-video prompted with text won't get you there; that's what the measurements show. Use an **audio-driven lip-sync** route, one that takes your vocal stem as input and animates the mouth to it:

- an audio-conditioned avatar or lip-sync video model (cloud APIs, or open models run on your own GPU);
- a lip-sync pass over a generated performance clip (video in, vocal stem in, re-rendered mouth out).

Feed it `vocal_target.py`'s stem, not the full mix. Then **measure the result with this same kit**, since the gate stays the same (≤80 ms on the render). These routes are **untested here**, and each has its own licence, likeness and cost terms, so check them before use.

## Credits

- Method inspiration: @tetsuoai, "Attention Is All You Need" (https://x.com/tetsuoai/status/2119341048367665201).
- Singer in the example: Silas Crane, SMF Open Characters, CC0.
- Tools: demucs (Meta), faster-whisper, MediaPipe, librosa, ffmpeg.

MIT © SMF Works. Your songs, footage and characters stay yours.
