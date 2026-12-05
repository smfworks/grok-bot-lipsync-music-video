# QA report (excerpt): Hammer and Quiet v1 vs v2

All numbers were measured on the rendered videos, not the source clips, with the method in `docs/process.md`.

## Per-phrase sync (median |mouth opening − syllable onset|, capped at 300 ms)

| Phrase | v1 | v2 | v2 verdict |
|---|---|---|---|
| When the world gets loud, | 300 ms, miss 62%, mouth shut 52% | cutaway | OFF |
| I find hammer and quiet | 300 ms, miss 75%, shut 42% | cutaway | OFF |
| Take what's sharp in my head | 70 ms, but shut 26% (visibly closed on "sharp in") | cutaway | OFF (visible miss; new take S3a 110–130 ms) |
| and I set it down beside it | 120 ms | **25 ms** (S3_t1, retimed 0.92–1.25x) | **ON** |
| Strike by strike, I come back, | 123 ms | cutaway | OFF (best retime 130 ms) |
| I remember I'm a man | 300 ms, shut 57% | cutaway | OFF |
| Not a machine in a shirt and a plan | 300 ms, miss 78% | cutaway | OFF |
| Yeah the world gets | 110 ms, shut 38% | cutaway | OFF (new take S5a 110–160 ms, closed on "world gets") |
| loud, but I (sub-phrase 174.40–176.13) | 75 ms | **78 ms** (S5_t2) | **ON** (borderline: 4 onsets; 117 ms in a later fresh re-analysis, so the kit now requires an eye-check approval for windows this short) |
| got my own kind of silence | 140 ms, shut 33% | cutaway | OFF (S5b 130–230 ms; S5_t1 sings 1.4x slower than the song, past the 1.25x cap) |

## Technical (v2)
1080x1920, 30/1 strict CFR, 1170 frames, 39.000 s, −13.8 LUFS, −3.0 dBTP (static gain only; peak-limited by the source). No black or frozen frames.

## Continuity notes
- Two coverage clips came from the same hands keyframe and read as a repeated motif; second uses are punch-ins.
- Coverage runs at about 0.59–0.9x with frame blending, which is the softest part of the picture. Lip-sync shots use nearest-frame only.

## Fit for purpose
v2 is a more honest lip-sync on/off music video, but there's less singing on camera than v1 (4.75 s vs about 24 s). Getting more on-camera sync needs an audio-driven lip-sync route, not more image-to-video rerolls.
