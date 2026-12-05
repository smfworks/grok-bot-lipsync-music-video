# Validation against the real run

The kit's `measure_sync.py` (with the fixed rise detector) was run on the original Hammer and Quiet data: the vocal target and mouth curves of the v1 and v2 renders. The audio and video aren't distributed here.

| Window (song s) | Render | Kit | Delivered QA |
|---|---|---|---|
| 163.60–166.62 "and I set it down beside it" | v2 | 30 ms, n=9 | 25 ms |
| 163.60–166.62 | v1 | 110 ms | 120 ms |
| 174.40–176.13 "loud, but I" | v2 | 78 ms, n=4 | 78 ms |
| 174.40–176.13 | v1 | 75 ms | 75 ms |
| 160.40–163.60 "Take what's sharp in my head" | v1 | 70 ms, shut 26% | 70 ms, shut 26% |

The differences of 5–10 ms come from the onset merge and per-window normalisation, and are under one frame at 30 fps.

Source clip vs render: for "loud, but I" on S5_t2, the same map measured **119 ms on the source clip** and **78 ms on the render** (4 onsets; per-window normalisation of a short curve). This is why the skill gates on the render measurement.

Old vs new rise detector on the source clips: S3_t1 20 ms both, S5_t2 118.5 ms both. On these two kept windows the fix changed nothing.

## Full kit run on the real project (analyze → measure → render → QA)

`run_pipeline.py analyze` and `measure` were run on the original song section and the 10 singing takes, from a fresh demucs stem and fresh ASR: 52 s + 32 s on an 8-core CPU. Then a kit EDL mirroring the delivered v2 was rendered with `assemble.py` (91 s) and checked with `qa_check.py`.

- Technical QA: 1080x1920, 30/1 CFR, 1170 frames, −14.0 LUFS, −3.2 dBTP; soundtrack correlation with the untouched song section 1.000. All pass.
- Source-clip decisions before the eye check: P2a, P2b and P4 passed on numbers. The eye check (review.json) removes P2a, as in the delivered QA ("shut on 'sharp in'").
- Render re-measure (the gate):

| Phrase | Source estimate | Render, fresh target | Render, original target |
|---|---|---|---|
| P2b "and I set it down beside it" (S3_t1) | 30 ms | **30 ms** | 40 ms |
| P4 "Not a machine in a shirt and a plan" (S4_t1, new kit retime) | 70 ms | 80 ms (exactly at the gate) | 100 ms |
| "loud, but I" (S5_t2, delivered v2) | 119 ms | 117 ms (n=5) | 78 ms (n=4) |

Conclusions built into the kit:
1. The render number is the gate. `qa_check.py --target ... --render-mouth ...` re-measures every ON phrase on the render and fails the cut if any is over 80 ms.
2. Windows with very few onsets are noisy: about ±40 ms between two analysis runs of the same audio (demucs shift randomisation, onset merging). `decide_cutaways.py` treats windows with fewer than 6 onsets as borderline, OFF unless an eye check approves them in review.json.
3. P2b is robust across runs. The delivered "loud, but I" shot and the P4 candidate are both borderline.
