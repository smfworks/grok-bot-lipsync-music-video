# Process: how the "Hammer and Quiet" lip-sync test was made

A chronological account of the run this kit was built from (5 Dec 2026). The video was a 39 s final-chorus test, 9:16, built-in Grok Imagine, 30 generations in total, $0 in API spend. The kit's scripts are cleaned versions of the scripts used here.

## 1. Reverse-engineering the reference

The reference was @tetsuoai's "Attention Is All You Need" music video (https://x.com/tetsuoai/status/2119341048367665201). It plays one continuous song, cuts high-end graphics around a singer, and keeps the singer's lip-sync on and off throughout. Our reading of the method:
- The song is never cut. The video is assembled on song time.
- Each sung line is its own image-to-video clip, prompted with the exact lyric and the BPM, so the model animates a singing mouth.
- Sync shots alternate with cutaways, so imperfect lines never stay on screen.

## 2. Song, section, lyrics

- The owner's own song: MP3, 48 kHz, 202.704 s.
- **BPM 80.75** (librosa beat_track; median inter-beat interval 0.743 s, std 0.033 s). The 161.5 reading was the double-time octave. One bar = 2.972 s.
- **Vocal:** low male baritone, pyin f0 median 92 Hz (25th–75th percentile 73–147 Hz), which ruled out female hosts.
- **Section:** final chorus on bar lines, 150.837–189.846 s (39.009 s, 13 bars). It starts with one bar of instrumental pickup.
- **Lyrics:** ASR (faster-whisper) gave provisional text. When the official lyrics arrived, the words were remapped onto them; ASR had heard "hammering quiet" where the official hook is "hammer and quiet". The official text is the source of truth.

## 3. Singer, look, stills

- **Singer:** Silas Crane (SMF Open Characters, CC0), a weathered farrier in his 60s who runs a coal forge. That fits the lyric and the baritone.
- **Look test:** 4 stills (ember forge, blue-hour door, noon cracks, ash monochrome). The owner picked ember forge, which became the STYLE LOCK.
- **Keyframes:** 7 stills: S1 shed wide, S2–S5 face close-ups (one per sung line; S4 carries two short lines), S6 hands at the anvil, S7 barn door. On the owner's review, S5's angle and S7's ridge were re-done before animation.

## 4. v1: placed by ear

- Each prompt held the exact official line and "80.75 BPM", with one camera move, continuous-motion lines, and the CHARACTER BLOCK plus STYLE LOCK. There were 9 i2v takes, including second takes for S4 and S5 (704x1280, 24 fps).
- Each take was placed with an offset and a small scale (or a hand-picked piecewise map for S5) by listening and watching. The song excerpt was the only audio, with −0.45 dB static gain, a 15 ms fade-in and a 0.6 s fade-out.
- A word-timed lyric layer sat below the mouth: balanced two-row wrap, font sizes 90/84/78/72 so lines never orphan.
- Render: 1080x1920, 30 fps CFR, −13.8 LUFS, −3.0 dBTP. About 24 s of singing face on camera. 24 generations to this point.
- **Owner's review:** "close but a little off" in places.

## 5. Measuring v1

New tools, run on CPU:
- **Vocal stem:** demucs htdemucs, two stems. **Target:** a 300–3000 Hz vowel-band RMS envelope at 100 Hz, librosa onsets, and envelope "rise events" (fast openings rising ≥0.25 within 250 ms), merged at 100 ms.
- **Mouth:** MediaPipe 0.10+ Tasks FaceLandmarker (the old `mp.solutions` API is gone). Mouth-open ratio = inner-lip gap (13–14) / nose length (168–2), with jawOpen as a cross-check.
- **Metric:** median |mouth-opening onset − nearest syllable onset|, capped at 300 ms, plus misses (≥200 ms) and the closed-while-singing fraction (vocal >0.5 while mouth <0.15). A first peak-vs-peak metric was too noisy on held vowels and was replaced by this onset metric.

v1, measured on the render:

| Phrase | v1 |
|---|---|
| When the world gets loud, | 300 ms, miss 62%, shut 52% |
| I find hammer and quiet | 300 ms, miss 75%, shut 42% |
| Take what's sharp in my head | 70 ms, shut 26%, visibly closed on "sharp in" |
| and I set it down beside it | 120 ms |
| Strike by strike, I come back, | 123 ms |
| I remember I'm a man | 300 ms, shut 57% |
| Not a machine in a shirt and a plan | 300 ms, miss 78% |
| Yeah the world gets loud | 110 ms, shut 38% |
| got my own kind of silence | 140 ms |

The takes sang the right words (ASR on each take's own audio confirmed it) but on their own clock.

## 6. Retiming, and the wrong-words failure

- **DP retime:** a piecewise-linear song→clip map with knots every 0.25 s, each segment's rate within 0.8–1.25x and a slope-change penalty. The cost is the squared curve difference plus weighted opening-velocity vs onset-strength, plus distance from a word-anchor map. A small grid of weights was tried and the best-scoring map kept.
- **First pass, unpinned:** for "Take what's sharp in my head", the best-scoring warp mapped the vocal onto clip 3.8–7.1 s, where the take sings "and I set it down beside it". It scored well on shape and was completely wrong. It was thrown out.
- **Fix:** ASR on every take gives the take's own word times. Matching them to the song's words gives anchors, and the DP is confined to ±0.6 s of the anchor map. Near clip edges the band was clamped to the clip length. ASR was re-run on all takes together after partial runs overwrote each other (the kit's `clip_words.py` merges instead).
- **Sub-phrases:** every word-bounded window ≥1.4 s was also scanned on every take.

## 7. v2: regenerate, decide, cut

- **6 new generations** (ceiling 32): phrase-level takes S3a, S3b, S5a and S5b (3–4 s each, from the existing keyframes or tighter crops), plus two coverage clips (forge fire; steel and sparks). Total: 30 generations.
- The phrase-level takes measured **no better**: S3a 110–130 ms; S5a 110–160 ms and shut on "world gets"; S5b 130–230 ms.
- **Rule:** median >80 ms, or a visibly missed word on landmark-centred mouth strips, means cutaway. The continuous face run is capped at 8 s.
- **Kept:** "and I set it down beside it" on S3_t1 with the pinned DP map (rates 0.92–1.25x): **25 ms**. "loud, but I" on S5_t2 with the v1 piecewise map: **78 ms** (borderline, 4 onsets). Everything else went to cutaways.
- **S5_t1** sang "got my own kind of silence" about 1.4x slower than the song, past the speed cap, so it was rejected.
- **Edit:** coverage was slowed 0.59–0.9x with frame blending, with punch-in crops on second uses. Lip-sync shots used nearest-frame lookup only, so no blending touches a mouth.
- **v2 render:** 1080x1920, 30/1 CFR, 1170 frames, 39.000 s, −13.8 LUFS, −3.0 dBTP. Lip-sync on: 4.75 s across 2 shots; longest singing face 3.0 s.
- **Review renders:** a labelled side-by-side of v1 and v2, and a 9 s slowed mouth zoom (the worst v1 line, then the kept line).

## 8. What we concluded

- Text-prompted i2v singing is a performance, not a lip-sync. Treat every take as unsynced until measured.
- Measure, pin, keep ≤80 ms, cut away from the rest. The video is honest, though with less singing on camera.
- Measure on the render; that's the gate. Treat windows with fewer than 6 onsets as borderline. A full kit re-run of this project (`validation.md`) measured the kept "loud, but I" shot at 117 ms against a fresh analysis, while "and I set it down beside it" held at 30–40 ms.
- For more on-camera singing, use an audio-driven lip-sync route fed by the vocal stem, then measure it the same way. That was not tested in this run.

## Building the kit (and what the self-test caught)

- Cleaning the scripts and writing a synthetic test suite caught two bugs in our own tools. Both are fixed in the kit:
  1. The rise-event check compared the curve at exactly +250 ms instead of its maximum within 250 ms, so very short syllables could be missed. Re-measuring the real data with the fix gave the same results.
  2. Lyric font sizes didn't scale with output width, which only matters for non-1080-wide renders.
- The kit's metric reproduces the delivered render numbers. See `validation.md`.
