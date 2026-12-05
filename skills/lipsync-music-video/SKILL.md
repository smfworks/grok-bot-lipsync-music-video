---
name: lipsync-music-video
description: Use when the owner wants a music video for a song they own with the singer lip-synced on camera. One continuous untouched song, phrase-level image-to-video singing takes, measured sync (vocal stem vs MediaPipe mouth curve), pinned retime within 0.8-1.25x, keep only phrases within ~80 ms, mouth-closed cutaways for the rest, word-timed lyrics, 30 fps, -14 LUFS.
---

# Lip-sync music video (measured)

Kit: `{{KIT_DIR}}` (scripts in `{{KIT_DIR}}/scripts`, Python in `{{KIT_DIR}}/.venv/bin/python`, called `$PY` below).
Project folder: one per video, e.g. `~/lipsync-projects/<date>-<song-slug>/` with `source/ plan/ stills/ clips/ work/ render/ final/ qa/`.

**Core rule:** image-to-video singing invents its own mouth timing from the lyric text. It was measured 70–300 ms off the real vocal, often with the mouth shut on sustained words. Retiming within 0.8–1.25x fixes drift but can't create missing openings. So measure every phrase. Keep a singing face on camera only when it lands within about 80 ms with no visibly missed word, and cover everything else with mouth-closed cutaways. Expect 20–40% of sung time on camera. Say so in the plan.

Hard rules (stop if any is broken):
- The owner owns the song (recorded in `rights.md`). The song is the only audio track, untouched apart from static gain and fades.
- Fictional or CC0 characters only. The owner's own face only with recorded consent and on a route that allows real likeness.
- Plan, budget and approval before any generation. Never exceed the approved generation ceiling.
- Nothing is posted or uploaded without the owner's explicit yes for that upload.

## 1. Song intake and rights
- Get the audio file and the **official lyrics** from the owner. Record ownership (and, for AI-music-service songs, the plan tier) in `rights.md`.
- `ffprobe` the file: duration, sample rate. Keep the original untouched in `source/`.

## 2. Stem, BPM and word-timed lyrics
```bash
$PY scripts/beat_grid.py --audio source/song.mp3 --out work/beats.json          # BPM; check for octave errors (x2 / /2) by ear
$PY scripts/vocal_target.py --audio source/song.mp3 --start <S> --duration <D> --lyrics source/lyrics_official.txt \
    --out work/vocal_target.json --stem-dir work/stems                            # demucs htdemucs vocals, envelope, onsets, ASR words
$PY scripts/align_lyrics.py --words work/vocal_target.json --lyrics source/lyrics_section.txt --out work/cues.json
```
- The official lyrics win; ASR only supplies times. Lines flagged `asr-misheard` or `interpolated` must be checked by ear.
- Also note the vocal character (male/female, register) so the singer and the AUDIO block match the voice.

## 3. Section choice on bar lines
- Pick a 30–45 s section with the hook, clear sustained vocal, and ideally an instrumental hole for coverage. Snap the in and out points to bar lines: `beat_grid.py --beats work/beats.json --snap <in> <out>`. Leave a bar of pickup before the first sung word so it isn't clipped.
- Split each sung line into **phrases** at breaths (1.5–3.5 s each). Write `plan/phrases.json`: `{"phrases":[{"id","text","t0","t1","candidates":[take ids]}]}`.

## 4. Character lock and look test
- Choose a singer whose age, voice and world fit the vocal. For a CC0 choice, see https://github.com/smfworks/smf-open-characters. Paste their CHARACTER BLOCK verbatim into every prompt that shows them.
- Generate 4 look-test stills (same subject and framing, mouth closed). The owner picks one, and its wording becomes the STYLE LOCK (`plan/style_lock.txt`), pasted into every prompt.

## 5. Keyframes
- One still per shot. Lip-sync shots: chest-up or closer, front or three-quarter, mouth clearly visible, face filling about a third of the frame width. Coverage shots: hands, tools, environment, back or profile with the mouth closed, wides.
- Show a contact sheet and wait for the owner's yes. Fix any still that drifts from the lock before animating; a bad still is a bad take.

## 6. Takes: phrase-level singing + mouth-closed coverage
- One i2v take per sung line or phrase, prompted with the **exact words** and the **BPM**. Use one camera move per clip (face-locked shots: slow push-in or static). The clip's own audio is discarded later.
- Make 1–2 coverage clips per 10 s of song (at least as many as the singing takes). Most phrases will end up under coverage.
- Prompt template (seven blocks plus continuous-motion lines; fill in the braces, then append the CHARACTER BLOCK and STYLE LOCK):
```
Generate a continuous {N}-second live-action cinematic photoreal sequence, {LOOK ONE-LINER}, smooth continuous motion from 00:00 to 00:0{N}. One continuous take, no cuts, no blackout, no fade-out. 9:16, {BPM} BPM, 4/4.
CAMERA: eye-level, front three-quarter, bust / chest-up, 50mm, one move: {slow push-in | static locked-off}, documentary grain.
ACTION: At 0.0 s the first frame fully matches IMAGE 1. {NAME} is already mid-phrase, mouth working the line, a slight nod on the downbeats, not a posed hold. He/She sings, in time at {BPM} BPM, only this line and no other words: "{EXACT LINE}" The last word lands near 00:0{N-0.4}; after it the mouth closes naturally and keeps a small breath, no freeze.
ENVIRONMENT: {setting}.
PHYSICS: {hair / cloth / smoke / sparks} keep moving in every frame through the last one, so nothing freezes.
AUDIO: {voice: sex, register, texture}, singing at {BPM} BPM, exact line: "{EXACT LINE}" No other speech, no added score.
SFX: {quiet period-correct ambience}.
CONSTRAINTS: same face and outfit as IMAGE 1 and the CHARACTER BLOCK, mouth in time with the quoted line, no wide-open toothy smile, no text, no logos, no extra people, no beauty sheen.
```
- Coverage template: the same blocks, with ACTION describing motion between poses (reaching, turning, striking) and "mouth closed, not singing" when a face is visible; AUDIO "no dialogue, no singing, no added score".
- Shorter phrase-level takes did **not** sync better than full-line takes in testing. Spend redo budget on coverage and on the one or two phrases that measured closest, not on blanket rerolls.

## 7. Measure
```bash
$PY scripts/mouth_curve.py --download-model models/face_landmarker.task    # once
$PY scripts/clip_words.py  --out work/clip_words.json  clips/*.mp4          # what each take actually sang, and when
$PY scripts/mouth_curve.py --model models/face_landmarker.task --out work/mouth_curves.json clips/<singing takes>.mp4
```
- The target is the vocal stem's 300–3000 Hz envelope, onsets and rise events. The mouth signal is the inner-lip gap (13–14) over nose length (168–2).
- The metric is the median |mouth-opening onset − syllable onset| in ms (capped at 300), plus misses ≥200 ms and the fraction of sung time with the mouth shut.

## 8. Retime (pinned)
```bash
$PY scripts/retime.py --target work/vocal_target.json --mouth work/mouth_curves.json --clip-words work/clip_words.json \
    --phrases plan/phrases.json --song-words work/cues.json --outdir work/maps --results work/retime_results.json --scan-subphrases
```
- A piecewise-linear song→clip map: knots every 0.25 s, each segment's rate within 0.8–1.25x, with a slope-change penalty. It's **pinned** to within ±0.6 s of the take's own ASR word map.
- **Failure mode:** unpinned (`--unpinned`), the warp matches mouth shapes and can map the vocal onto a region of the take that sings *different words*. Never ship an unpinned map.
- A take that sings more than about 1.25x faster or slower than the song can't be used for that phrase.

## 9. Keep / cutaway
```bash
# eye check first: look at mouth strips for each candidate; record visible misses in work/review.json
#   {"P2a:S3_t1": {"visible_miss": true, "note": "shut on 'sharp in'"}}
$PY scripts/decide_cutaways.py --results work/retime_results.json --review work/review.json --out work/decisions.json
```
- Keep a phrase on camera only if it's ≤80 ms, the mouth is shut for ≤25% of sung time, and there's no visible miss. Otherwise use a cutaway. Sub-phrases ≥1.4 s can be rescued on their own. Windows with fewer than 6 onsets are borderline (±40 ms between analysis runs): they stay OFF unless your eye check approves them in review.json (`"P5a:174.40-176.13:S5_t2": {"approved": true}`).
- No continuous singing-face run longer than about 8 s. Mouth-closed face shots are fine over instrumental bars only.

## 10. Assemble
- Write `render/edl.json` (see `{{KIT_DIR}}/examples/edl_example.json`): shots on song time that cover the section with no gaps. Kept phrases use `map_file` and `"lipsync": true` (nearest frame only, no blending). Coverage uses linear `map`, slowed no further than about 0.6x with `"blend": true`, and `crop` punch-ins when a clip is reused.
- Lyric layer: word-timed, below the mouth (default center y 1470 of 1920), sung words full brightness, upcoming words dim. Preview with `lyric_layer.py --at ...`.
- End card text: `{{CREDIT_LINE}}`, plus the song title. Keep AI labels on the end card and in the post text only, not as an always-on badge.
```bash
$PY scripts/assemble.py --edl render/edl.json --out final/<slug>_9x16.mp4    # 1080x1920, 30 fps CFR, song at -14 LUFS / -1.5 dBTP, static gain
```

## 11. QA, then deliver
```bash
$PY scripts/mouth_curve.py --model models/face_landmarker.task --time-offset <S> --out qa/render_mouth.json final/<slug>_9x16.mp4
$PY scripts/qa_check.py --video final/<slug>_9x16.mp4 --song source/song.mp3 --start <S> --decisions work/decisions.json --target work/vocal_target.json --render-mouth qa/render_mouth.json --out qa/auto_qa
$PY scripts/measure_sync.py --target work/vocal_target.json --mouth qa/render_mouth.json --clip <slug>_9x16 --render-shot <t0> <t1> --t0 <t0> --t1 <t1>
$PY scripts/compare.py zoom --a <previous cut> --b final/<slug>_9x16.mp4 --window <t0> <t1> --section-start <S> --crop 360 360 360 620 --out qa/mouth_zoom.mp4
```
- **Re-measure every on-camera phrase on the render.** Source-clip estimates on short windows can differ by 40 ms or more, and the render number is the one that counts. Anything over 80 ms on the render becomes a cutaway.
- Check by eye: mouth strips, no lyric over a mouth, no frozen or black frames, no extra people, end card text exact.
- Deliver the render, the QA report with the per-phrase table (honest about what's off camera and why), and a post draft. Don't post.

## When the owner wants more singing on camera
Text-prompted i2v has a ceiling. Offer an **audio-driven lip-sync** route (one that takes the vocal stem as input), measure it with the same tools, and keep the same gate. Check that route's licence, likeness and cost terms first, and get the owner's OK.
