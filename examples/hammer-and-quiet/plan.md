# Example: "Hammer and Quiet" final-chorus lip-sync test

A worked run of this kit. Built-in Grok Imagine (image-to-video), 30 generations, $0 in API spend. The song belongs to its songwriter and is not in this repository; only timings and a short lyric excerpt are here.

## Plan card (as approved)

| Item | Value |
|---|---|
| Type | music video, one continuous song section, lip-sync on and off |
| Aspect / fps | 9:16, 1080x1920, 30 fps strict CFR |
| Section | final chorus, 2:30.837–3:09.846 (150.837–189.846 s), 39.009 s, 13 bars |
| Tempo | 80.75 BPM, 4/4 (one bar = 2.972 s); the 161.5 reading was the double-time octave |
| Vocal | low male baritone (pyin f0 median 92 Hz) |
| Singer | Silas Crane, CC0, SMF Open Characters: https://github.com/smfworks/smf-open-characters |
| Look | "ember forge": late-afternoon coal-forge documentary (picked from 4 look-test stills) |
| Shots (v1) | 4 lip-sync close-ups (S2–S5) + 3 mouth-closed coverage (S1, S6, S7) |
| Budget | 18 generations planned, ceiling 24 for v1; 6 more approved for v2 (ceiling 32); 30 used |
| Text | code-drawn word-timed lyric layer below the mouth; end card with the credit line |
| Audio | the untouched song section as the only track; static gain only; −14 LUFS target, −1.5 dBTP ceiling |

## Lines in the section (official lyrics, times from ASR on the vocal stem)

| # | Start | End | Line | Role |
|---|---|---|---|---|
| — | 2:30.837 | 2:33.832 | (instrumental pickup, one bar) | coverage |
| L1 | 2:34.22 | 2:40.40 | When the world gets loud, I find hammer and quiet | lip-sync candidate |
| L2 | 2:40.40 | 2:46.66 | Take what's sharp in my head and I set it down beside it | lip-sync candidate |
| L3 | 2:46.66 | 2:50.06 | Strike by strike, I come back, I remember I'm a man | lip-sync candidate |
| L4 | 2:50.06 | 2:52.88 | Not a machine in a shirt and a plan | lip-sync candidate |
| L5 | 2:52.88 | 2:58.50 | Yeah the world gets loud, but I got my own kind of silence | lip-sync candidate |
| L6 | 2:58.50 | 3:07.36 | In a spark and a swing… I find hammer and quiet | coverage + typography |
| — | 3:07.36 | 3:09.846 | (hold to the downbeat) | end card |

## Phrase windows used for measurement (v2)

See `phrases.json`. Each line was split into two phrases at a natural breath, and each phrase was measured against every take that sings it.

## Final edit (v2), song time

| Song time | Source | Use |
|---|---|---|
| 150.837–152.170 | S2_t1 (clip 6.67–8.0) | face, mouth closed, instrumental |
| 152.170–154.200 | S1 | workshop swing |
| 154.200–157.400 | COV_steel (slowed, blended) | cutaway under "When the world gets loud" |
| 157.400–160.400 | COV_fire (slowed, blended) | cutaway under "I find hammer and quiet" |
| 160.400–163.600 | S7 ridge crop | cutaway under "Take what's sharp in my head" |
| 163.600–166.620 | **S3_t1, pinned DP retime** | **LIP-SYNC: "and I set it down beside it" (25 ms)** |
| 166.620–172.880 | S6 + S6 punch-in | cutaways under L3/L4 |
| 172.880–174.400 | COV_fire punch-in | cutaway |
| 174.400–176.130 | **S5_t2, piecewise retime** | **LIP-SYNC: "loud, but I" (78 ms)** |
| 176.130–180.400 | COV_steel punch-in, S1 punch-in | cutaways |
| 180.400–182.800 | S5_t2 (clip 5.62–8.0) | face, mouth closed, instrumental |
| 182.800–189.846 | S7 door | title lands, end card from 187.60 |

Lip-sync on camera: 4.75 s across 2 shots; longest singing face 3.0 s.
