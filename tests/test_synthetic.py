"""Synthetic self-test: no generated video, no copyrighted audio, no models.
Tone-burst 'vocals', synthetic mouth curves, ffmpeg testsrc clips and a synthetic song."""
import json, os, subprocess, sys, shutil
import numpy as np, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SC = os.path.join(ROOT, "scripts")
sys.path.insert(0, SC)
import lipsync_core as L
PY = sys.executable
HAS_FFMPEG = shutil.which("ffmpeg") is not None

def syllables(t0=0.0, n=10, gap=0.30, jitter=0.0, seed=1):
    rng = np.random.default_rng(seed); s = []; t = t0 + 0.2
    for _ in range(n):
        d = 0.12 + rng.random() * 0.18; s.append((t, d)); t += d + gap * (0.6 + rng.random() * 0.8) + jitter
    return s

def env_from(syl, T, hz=100, delay=0.0, amp=1.0, slug=0.0):
    t = np.arange(0, T, 1 / hz); e = np.zeros_like(t)
    for s, d in syl:
        s += delay; on = (t >= s) & (t < s + d + slug)
        e[on] = amp
    k = np.hanning(9); k /= k.sum(); e = np.convolve(e, k, "same")
    return t, e + 0.02

def vt_from(syl, T, t_abs0=0.0):
    t, e = env_from(syl, T)
    return L.VocalTarget({"t": (t + t_abs0).tolist(), "env": e.tolist(), "onsets": [s + t_abs0 for s, _ in syl]})

def mc_from(t, e):
    return L.MouthCurve([[float(a), float(b)] for a, b in zip(t, e)])

# --------------------------------------------------------------- envelope + onsets
def test_vowel_envelope_finds_tone_bursts():
    sr = 16000; syl = syllables(n=8)
    y = np.zeros(int(sr * 4.0)); tt = np.arange(len(y)) / sr
    for s, d in syl:
        m = (tt >= s) & (tt < s + d); y[m] = 0.5 * np.sin(2 * np.pi * 700 * tt[m])
    env = L.vowel_envelope(y, sr); t = np.arange(len(env)) * 0.01
    ev = L.rise_events(t, L.norm01(env))
    for s, _ in syl:
        assert np.min(np.abs(ev - s)) < 0.04, f"burst at {s:.2f} not detected"

# --------------------------------------------------------------- metric + retime
def test_metric_reports_delay_and_retime_fixes_it():
    syl = syllables(n=10); T = 5.0
    vt = vt_from(syl, T, t_abs0=100.0)
    tm, em = env_from(syl, T, delay=0.15)          # mouth opens 150 ms late, inside a clip starting at 0
    mc = mc_from(tm, em)
    raw = L.sync_metrics(vt, mc, L.map_fn({"offset": 100.0}), 100.3, 104.0)
    assert 120 <= raw["med_ms"] <= 180, raw
    fixed = L.sync_metrics(vt, mc, L.map_fn({"offset": 100.0 - 0.15}), 100.3, 104.0)
    assert fixed["med_ms"] <= 30, fixed
    m = L.best_retime(vt, mc, 100.3, 104.0)
    assert m is not None and m["metrics"]["med_ms"] <= 40, m["metrics"]
    lo, hi = L.map_rates(m); assert 0.8 - 1e-6 <= lo and hi <= 1.25 + 1e-6

def test_retime_cannot_create_missing_openings():
    syl = syllables(n=10); T = 5.0; vt = vt_from(syl, T)
    tm, em = env_from(syl[::2], T, delay=0.0)       # the take only opens on every other syllable
    m = L.best_retime(vt, mc_from(tm, em), 0.3, 4.2)
    assert m["metrics"]["miss"] >= 0.3, "a retime should not be able to hide skipped syllables"

def test_pinned_retime_stays_on_the_right_words():
    """Clip sings the target words weakly at 0-3 s, then OTHER words whose mouth shape matches the target well at 3.5-6.5 s.
    Unpinned DP chases the shape (wrong words); pinned DP stays near the word map."""
    syl = syllables(n=9, seed=3); T = 3.2; vt = vt_from(syl, T, t_abs0=50.0)
    t1, e1 = env_from(syl, 3.2, delay=0.06, amp=0.45, slug=0.25)     # right words, sloppy mouth
    t2, e2 = env_from(syl, 3.3, delay=0.0)                           # wrong words, perfect shape
    tm = np.concatenate([t1, t2 + 3.5]); em = np.concatenate([e1, e2])
    mc = mc_from(tm, em)
    song_words = [[50.0 + s, 50.0 + s + d, f"w{i}"] for i, (s, d) in enumerate(syl)]
    clip_words = [[f"w{i}", s + 0.06, s + d] for i, (s, d) in enumerate(syl)]
    P = L.word_anchors(song_words, clip_words, 50.0, 53.2); assert len(P) >= 6
    g = L.anchor_map(P)
    un = L.dp_retime(vt, mc, 50.2, 53.0, anchor_fn=None)
    pin = L.dp_retime(vt, mc, 50.2, 53.0, anchor_fn=g, band_s=0.6)
    assert np.mean(un["clip_t"]) > 3.4, "expected the unpinned warp to drift onto the wrong-words region"
    assert max(abs(c - g(k)) for k, c in zip(pin["knots"], pin["clip_t"])) <= 0.6 + 1e-6
    assert np.mean(pin["clip_t"]) < 3.2

# --------------------------------------------------------------- keep / cutaway
def test_decide_rule_and_face_run():
    ph = [dict(id="A", t0=0, t1=3, med_ms=25, closed_sing=0.05, n=8), dict(id="B", t0=3, t1=6, med_ms=70, closed_sing=0.1, n=8),
          dict(id="C", t0=6, t1=9, med_ms=60, closed_sing=0.1, n=8), dict(id="D", t0=9, t1=12, med_ms=120, closed_sing=0.1, n=8),
          dict(id="E", t0=12, t1=14, med_ms=50, closed_sing=0.4, n=8), dict(id="F", t0=14, t1=16, med_ms=40, closed_sing=0.0, visible_miss=True, n=8),
          dict(id="G", t0=20, t1=22, med_ms=60, closed_sing=0.0, n=4), dict(id="H", t0=24, t1=26, med_ms=60, closed_sing=0.0, n=4, approved=True)]
    d = {x["id"]: x for x in L.decide(ph)}
    assert not d["G"]["keep"] and "borderline" in d["G"]["reason"] and d["H"]["keep"]
    assert not d["D"]["keep"] and "120" in d["D"]["reason"]
    assert not d["E"]["keep"] and "shut" in d["E"]["reason"]
    assert not d["F"]["keep"] and "eye" in d["F"]["reason"]
    assert d["A"]["keep"] and d["C"]["keep"] and not d["B"]["keep"] and "face run" in d["B"]["reason"]   # A+B+C = 9 s > 8 s

def test_decide_cli_with_subphrase_rescue(tmp_path):
    res = [dict(phrase="P1", text="x y z", clip="S1", t0=0, t1=3, metrics=dict(med_ms=130, miss=0.3, closed_sing=0.2, n=8)),
           dict(phrase="P1:1.00-2.70", parent="P1", sub=True, clip="S1", t0=1.0, t1=2.7, text="y z", map_file="m.json",
                metrics=dict(med_ms=70, miss=0.0, closed_sing=0.05, n=6)),
           dict(phrase="P2", text="a b", clip="S2", t0=3, t1=5, metrics=dict(med_ms=40, miss=0.0, closed_sing=0.0, n=8))]
    (tmp_path / "r.json").write_text(json.dumps(res))
    subprocess.run([PY, f"{SC}/decide_cutaways.py", "--results", str(tmp_path / "r.json"), "--out", str(tmp_path / "d.json")], check=True)
    d = {x["id"]: x for x in json.loads((tmp_path / "d.json").read_text())}
    assert d["P2"]["keep"] and not d["P1"]["keep"] and d["P1"]["rescued_subphrase"]["text"] == "y z"

# --------------------------------------------------------------- lyrics
def test_align_lyrics_official_words_win(tmp_path):
    asr = [[10.0, 10.3, "When"], [10.3, 10.5, "the"], [10.5, 10.9, "word"], [10.9, 11.3, "gets"], [11.3, 11.9, "loud,"],
           [12.1, 12.3, "I"], [12.3, 12.6, "find"], [12.6, 13.0, "hammer"], [13.2, 13.9, "quiet"]]
    (tmp_path / "w.json").write_text(json.dumps({"stem_words": asr}))
    (tmp_path / "l.txt").write_text("[Chorus]\nWhen the world gets loud,\nI find hammer and quiet\n")
    subprocess.run([PY, f"{SC}/align_lyrics.py", "--words", str(tmp_path / "w.json"), "--lyrics", str(tmp_path / "l.txt"),
                    "--out", str(tmp_path / "c.json")], check=True)
    c = json.loads((tmp_path / "c.json").read_text())["lines"]
    assert [w[2] for w in c[0]["words"]] == ["When", "the", "world", "gets", "loud,"]       # official spelling kept
    assert c[0]["words"][2][0] == 10.5 and "asr-misheard" in c[0]["flags"]
    andw = c[1]["words"][3]; assert andw[2] == "and" and 13.0 <= andw[0] <= 13.2 and "interpolated" in c[1]["flags"]

# --------------------------------------------------------------- beat grid
def test_beat_grid_click_track(tmp_path):
    pytest.importorskip("librosa"); import soundfile as sf
    sr = 22050; bpm = 80.75; T = 30.0; y = np.zeros(int(sr * T))
    for i, b in enumerate(np.arange(0.5, T - 0.5, 60 / bpm)):
        n = int(b * sr); k = np.arange(int(0.03 * sr)); amp = 1.0 if i % 4 == 0 else 0.5
        y[n:n + len(k)] += amp * np.sin(2 * np.pi * 1000 * k / sr) * np.exp(-k / (0.006 * sr))
    sf.write(tmp_path / "click.wav", y, sr)
    subprocess.run([PY, f"{SC}/beat_grid.py", "--audio", str(tmp_path / "click.wav"), "--out", str(tmp_path / "b.json")], check=True)
    b = json.loads((tmp_path / "b.json").read_text())
    assert abs(b["bpm"] - bpm) < 1.0, b["bpm"]

def test_vocal_target_cli_no_models(tmp_path):
    pytest.importorskip("librosa"); import soundfile as sf
    sr = 44100; syl = syllables(n=8); y = np.zeros(int(sr * 5)); tt = np.arange(len(y)) / sr
    for s, d in syl:
        m = (tt >= s + 1.0) & (tt < s + 1.0 + d); y[m] = 0.4 * np.sin(2 * np.pi * 600 * tt[m])
    sf.write(tmp_path / "v.wav", y, sr)
    subprocess.run([PY, f"{SC}/vocal_target.py", "--audio", str(tmp_path / "v.wav"), "--start", "1.0", "--duration", "3.8",
                    "--no-demucs", "--no-whisper", "--out", str(tmp_path / "vt.json")], check=True)
    vt = L.VocalTarget.load(tmp_path / "vt.json")
    on = vt.syllable_onsets(1.1, 4.7)
    hits = sum(np.min(np.abs(on - (s + 1.0))) < 0.05 for s, _ in syl if s + 1.0 < 4.6)
    assert hits >= 6

# --------------------------------------------------------------- render path
def mk_clip(path, dur=8, color="testsrc2"):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{color}=size=704x1280:rate=24:duration={dur}",
                    "-f", "lavfi", "-i", f"sine=frequency=330:duration={dur}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", path], check=True)

@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_assemble_qa_compare_end_to_end(tmp_path):
    for c in ("A", "B"): mk_clip(str(tmp_path / f"{c}.mp4"), color="testsrc2" if c == "A" else "smptehdbars")
    # synthetic 'song': chord + noise with amplitude movement (not a pure tone, so the correlation check is meaningful)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "aevalsrc='0.2*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*1.3*t))+0.15*sin(2*PI*277*t)+0.05*(random(0)-0.5)':s=48000:d=20",
                    "-ac", "2", str(tmp_path / "song.wav")], check=True)
    syl = syllables(n=12, seed=5)
    words = [[10.0 + s, 10.0 + s + d, w] for (s, d), w in zip(syl, "when the world gets loud I find hammer and quiet yeah loud".split())]
    cues = {"lines": [{"id": "L1", "text": "x", "start": words[0][0], "end": words[5][1], "words": words[:6]},
                      {"id": "L2", "text": "y", "start": words[6][0], "end": words[-1][1], "words": words[6:]}]}
    (tmp_path / "cues.json").write_text(json.dumps(cues))
    (tmp_path / "map.json").write_text(json.dumps({"knots": [13.0, 14.0, 16.0], "clip_t": [1.0, 2.1, 4.0]}))
    edl = {"width": 540, "height": 960, "fps": 30, "song": "song.wav", "start": 10.0, "duration": 8.0, "lyrics": "cues.json",
           "lyric_font": "DejaVuSans-Bold", "lyric_center_y": 1470,
           "audio": {"target_lufs": -14.0, "true_peak": -1.5, "fade_in": 0.015, "fade_out": 0.6},
           "end_card": {"start": 17.0, "title": "SELF TEST", "lines": ["credit line one", "credit line two"], "title_font": "DejaVuSans-Bold", "line_font": "DejaVuSans"},
           "shots": [{"in": 10.0, "out": 13.0, "clip": "A.mp4", "map": {"song_in": 10.0, "song_out": 13.0, "clip_in": 0.0, "clip_out": 1.9}, "blend": True},
                     {"in": 13.0, "out": 16.0, "clip": "B.mp4", "map_file": "map.json", "lipsync": True},
                     {"in": 16.0, "out": 18.0, "clip": "A.mp4", "map": {"song_in": 16.0, "song_out": 18.0, "clip_in": 4.0, "clip_out": 6.0}, "crop": [470, 836, 100, 60]}]}
    (tmp_path / "edl.json").write_text(json.dumps(edl))
    out = tmp_path / "final.mp4"
    subprocess.run([PY, f"{SC}/assemble.py", "--edl", str(tmp_path / "edl.json"), "--out", str(out)], check=True)
    r = subprocess.run([PY, f"{SC}/qa_check.py", "--video", str(out), "--fps", "30", "--width", "540", "--height", "960",
                        "--song", str(tmp_path / "song.wav"), "--start", "10.0", "--out", str(tmp_path / "qa")], capture_output=True, text=True)
    print(r.stdout); assert r.returncode == 0, r.stdout + r.stderr
    q = json.loads((tmp_path / "qa.json").read_text()); assert q["pass"]
    # the render-sync gate: synthetic render mouth that matches the target on the ON window passes; a 200 ms late one fails
    syl2 = syllables(n=10, seed=9); vt_t, vt_e = env_from(syl2, 4.0)
    (tmp_path / "vt.json").write_text(json.dumps({"t": (vt_t + 13.0).tolist(), "env": vt_e.tolist(), "onsets": [s + 13.0 for s, _ in syl2]}))
    (tmp_path / "dec.json").write_text(json.dumps([{"id": "P", "t0": 13.2, "t1": 16.0, "keep": True, "med_ms": 30}]))
    for delay, want in ((0.0, 0), (0.2, 1)):
        mt, me = env_from(syl2, 4.0, delay=delay)
        (tmp_path / "rm.json").write_text(json.dumps({"final": {"fps": 30, "rows": [[float(a + 13.0), float(b)] for a, b in zip(mt, me)]}}))
        r = subprocess.run([PY, f"{SC}/qa_check.py", "--video", str(out), "--fps", "30", "--width", "540", "--height", "960", "--decisions", str(tmp_path / "dec.json"),
                            "--target", str(tmp_path / "vt.json"), "--render-mouth", str(tmp_path / "rm.json"), "--out", str(tmp_path / "qa2")], capture_output=True, text=True)
        assert r.returncode == want, r.stdout
    log = json.loads((tmp_path / "final_edl_log.json").read_text()); assert log["frames"] == 240
    subprocess.run([PY, f"{SC}/compare.py", "side", "--a", str(out), "--b", str(out), "--height", "480", "--out", str(tmp_path / "side.mp4")], check=True)
    subprocess.run([PY, f"{SC}/compare.py", "zoom", "--a", str(out), "--b", str(out), "--window", "13.0", "14.5", "--section-start", "10.0",
                    "--crop", "200", "200", "170", "300", "--out", str(tmp_path / "zoom.mp4")], check=True)
    assert (tmp_path / "side.mp4").stat().st_size > 0 and (tmp_path / "zoom.mp4").stat().st_size > 0

@pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")
def test_qa_catches_variable_frame_rate_and_wrong_loudness(tmp_path):
    mk_clip(str(tmp_path / "bad.mp4"), dur=4)      # 24 fps, 704x1280, quiet sine
    r = subprocess.run([PY, f"{SC}/qa_check.py", "--video", str(tmp_path / "bad.mp4"), "--fps", "30", "--out", str(tmp_path / "q")], capture_output=True, text=True)
    assert r.returncode == 1 and "FAIL constant frame rate" in r.stdout and "FAIL resolution" in r.stdout

def test_every_script_has_help():
    for f in sorted(os.listdir(SC)):
        if f.endswith(".py") and f != "lipsync_core.py":
            r = subprocess.run([PY, os.path.join(SC, f), "--help"], capture_output=True, text=True)
            assert r.returncode == 0 and "usage" in r.stdout.lower(), f

def test_no_hardcoded_workspace_paths():
    for f in os.listdir(SC):
        if f.endswith(".py"): assert "/workspace" not in open(os.path.join(SC, f)).read(), f
