"""Core algorithms for measured lip-sync music videos (SMF Works, MIT).

Everything here is pure numpy/scipy so it can be unit-tested without video or audio models.

Conventions
-----------
* "song time" = seconds in the song file (absolute).
* "clip time" = seconds inside one generated clip.
* A *map* turns song time into clip time. Maps are piecewise linear: {"knots": [...song s...], "clip_t": [...clip s...]}.
* Envelopes and mouth curves are normalised to 0..1 (5th..97th percentile).
"""
from __future__ import annotations
import json, re
import numpy as np
import scipy.signal as ss

HZ = 100          # analysis rate for envelopes / curves
KNOT_S = 0.25     # retime knot spacing (s)
RATE_MIN, RATE_MAX = 0.8, 1.25   # allowed clip-seconds per song-second in each segment
STATE_Q = 96      # clip-time grid resolution for the DP (states per second)

# ----------------------------------------------------------------- helpers
def norm01(x, ref=None, lo_pct=5, hi_pct=97):
    ref = x if ref is None else ref
    lo, hi = np.percentile(ref, [lo_pct, hi_pct])
    return np.clip((np.asarray(x, float) - lo) / (hi - lo + 1e-9), 0, 1)

def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9']", "", w.lower())

def map_fn(m):
    """Return f(song_t)->clip_t for a map dict (knots/clip_t) or a linear dict (song_in,song_out,clip_in,clip_out)."""
    if "knots" in m:
        k, c = np.asarray(m["knots"], float), np.asarray(m["clip_t"], float)
        return lambda t: float(np.interp(t, k, c))
    if "song_in" in m:
        a, b, c0, c1 = m["song_in"], m["song_out"], m["clip_in"], m["clip_out"]
        return lambda t: c0 + (t - a) * (c1 - c0) / (b - a)
    if "offset" in m:      # clip_t = (t - offset)/scale
        o, s = m["offset"], m.get("scale", 1.0)
        return lambda t: (t - o) / s
    raise ValueError("unknown map format")

def load_json(p):
    with open(p) as f: return json.load(f)

def save_json(obj, p):
    with open(p, "w") as f: json.dump(obj, f, indent=1)

# ----------------------------------------------------------------- vocal target
def vowel_envelope(y, sr, hop_s=0.01, band=(300, 3000)):
    """Vowel-band RMS envelope (sqrt-compressed, lightly smoothed) at 1/hop_s Hz."""
    b, a = ss.butter(4, [band[0], band[1]], btype="band", fs=sr)
    yb = ss.filtfilt(b, a, y)
    hop = int(round(sr * hop_s)); win = hop * 4
    n = 1 + max(0, (len(yb) - win) // hop)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(yb, (0, win)), win)[::hop][:n]
    env = np.sqrt(np.sqrt((frames ** 2).mean(1)))
    if len(env) >= 7: env = ss.savgol_filter(env, 7, 2)
    return np.clip(env, 0, None)

def rise_events(t, x, min_vel=1.2, min_rise=0.25, min_gap_s=0.12, hz=HZ):
    """Times of fast openings: peaks of positive velocity whose curve rises >= min_rise within ~250 ms.
    Used identically on the vocal envelope (syllable onsets) and on the mouth-open curve (mouth openings)."""
    x = np.asarray(x, float)
    xs = ss.savgol_filter(x, 9, 2) if len(x) >= 9 else x
    d = np.gradient(xs) * hz
    p, _ = ss.find_peaks(d, height=min_vel, distance=max(1, int(min_gap_s * hz)))
    out = []
    w = int(0.25 * hz)
    for i in p:
        a = max(0, i - w); b = min(len(x) - 1, i + w)
        if x[i:b + 1].max() - x[a:i + 1].min() >= min_rise: out.append(t[i])
    return np.array(out)

class VocalTarget:
    """Holds the vocal-stem envelope + onsets on an absolute song-time axis."""
    def __init__(self, d):
        self.t = np.asarray(d["t"], float); self.env = np.asarray(d["env"], float)
        self.onsets = np.asarray(d.get("onsets", []), float); self.words = d.get("stem_words", [])
    @classmethod
    def load(cls, p): return cls(load_json(p))
    def window(self, t0, t1):
        t = np.arange(t0, t1, 1 / HZ)
        ref = self.env[(self.t >= t0 - 1) & (self.t <= t1 + 1)]
        if len(ref) < 5: ref = self.env
        return t, norm01(np.interp(t, self.t, self.env), ref)
    def syllable_onsets(self, t0, t1, sung_thresh=0.45, merge_s=0.10):
        t, v = self.window(t0 - 0.3, t1 + 0.3)
        o = [x for x in self.onsets if t0 <= x < t1 - 0.05 and np.interp(x + 0.08, t, v) > sung_thresh]
        ev = [x for x in rise_events(t, v) if t0 <= x < t1 - 0.05]
        out = []
        for x in sorted(o + ev):
            if not out or x - out[-1] > merge_s: out.append(x)
        return np.array(out)

# ----------------------------------------------------------------- mouth curves
def mouth_ratio(landmarks_xy):
    """Inner-lip gap (MediaPipe 13-14) over nose length (168-2). landmarks_xy: (478,2) array in pixels."""
    p = np.asarray(landmarks_xy, float)
    return float(np.linalg.norm(p[13] - p[14]) / (np.linalg.norm(p[168] - p[2]) + 1e-9))

class MouthCurve:
    def __init__(self, rows):
        ct = np.array([r[0] for r in rows], float)
        mv = np.array([np.nan if r[1] is None else r[1] for r in rows], float)
        ok = ~np.isnan(mv)
        if ok.sum() < 2: raise ValueError("face not found in enough frames")
        mv = np.interp(ct, ct[ok], mv[ok])
        self.t = ct; self.raw = mv; self.v = norm01(mv); self.length = float(ct[-1])
    @classmethod
    def load(cls, p, clip=None):
        d = load_json(p)
        if clip is not None: d = d[clip]
        return cls(d["rows"] if isinstance(d, dict) else d)
    def at(self, c): return np.interp(c, self.t, self.v)

# ----------------------------------------------------------------- metrics
def sync_metrics(vt: VocalTarget, mc: MouthCurve, fmap, t0, t1, cap_ms=300.0, miss_ms=200.0):
    """Median |mouth-opening onset - vocal syllable onset| (ms) over a song window, plus miss rate,
    closed-while-singing fraction and envelope correlation."""
    t, v = vt.window(t0, t1)
    c = np.array([fmap(x) for x in t])
    m = mc.at(c)
    ev = rise_events(t, m); on = vt.syllable_onsets(t0, t1)
    if len(on) == 0: return dict(med_ms=None, miss=None, n=0, closed_sing=None, corr=None)
    d = np.array([np.min(np.abs(ev - o)) if len(ev) else cap_ms / 1000 for o in on]) * 1000
    d = np.minimum(d, cap_ms)
    sing = v > 0.5
    return dict(med_ms=float(np.median(d)), miss=float(np.mean(d >= miss_ms)), n=int(len(on)),
                closed_sing=float(np.mean(m[sing] < 0.15)) if sing.any() else 0.0,
                corr=float(np.corrcoef(v, m)[0, 1]) if np.std(m) > 1e-6 else 0.0)

# ----------------------------------------------------------------- word anchors
def word_anchors(song_words, clip_words, t0, t1, min_clip_t=0.02):
    """Pair each word the clip actually sings with the same word in the song (in order).
    song_words: [[start,end,word],...] (absolute); clip_words: [[word,start,end],...] (clip time).
    The clip's first word often reports 0.00 from ASR; such anchors are dropped (min_clip_t)."""
    sw = [(a, norm_word(w)) for a, b, w in song_words if t0 - 0.15 <= a < t1]
    cw = [(a, norm_word(w)) for w, a, b in clip_words]
    P = []; j = 0
    for ca, w in cw:
        for k in range(j, len(sw)):
            if sw[k][1] == w or (len(w) > 4 and sw[k][1][:5] == w[:5]):
                if ca > min_clip_t: P.append((sw[k][0], ca))
                j = k + 1; break
    return sorted(P)

def anchor_map(P):
    """Monotone piecewise-linear song->clip map through anchors, extrapolated with the fitted slope."""
    ts = np.array([p[0] for p in P]); cs = np.array([p[1] for p in P])
    if len(P) == 1: return lambda t: cs[0] + (t - ts[0])
    s, _ = np.polyfit(ts, cs, 1)
    def f(t):
        if t < ts[0]: return float(cs[0] + (t - ts[0]) * s)
        if t > ts[-1]: return float(cs[-1] + (t - ts[-1]) * s)
        return float(np.interp(t, ts, cs))
    return f

# ----------------------------------------------------------------- retime (DP)
def dp_retime(vt: VocalTarget, mc: MouthCurve, t0, t1, anchor_fn=None, band_s=0.6, w_vel=3.0, lam_rate=2.0,
              mu_anchor=1.0, rate_min=RATE_MIN, rate_max=RATE_MAX, knot_s=KNOT_S, q=STATE_Q):
    """Piecewise-linear song->clip retime.  Knots every knot_s of song time; every segment's clip rate in
    [rate_min, rate_max]; cost = (mouth - vocal)^2 + w_vel*(opening velocity - onset strength)^2
    + lam_rate*(rate change)^2 + mu_anchor*(distance from word-anchor map)^2.
    If anchor_fn is given the clip time at every knot is confined to +/- band_s of it ("pinned").
    Without anchors the warp only matches curve shape and CAN map a mouth onto the wrong words.
    Returns {"knots": [...], "clip_t": [...]} or None if no feasible path."""
    knots = np.arange(t0, t1 + knot_s - 1e-9, knot_s)
    t, v = vt.window(knots[0], knots[-1] + 1e-6)
    dv = np.clip(np.gradient(v) * HZ, 0, None); dv /= np.percentile(dv, 98) + 1e-9
    dmv = np.clip(np.gradient(mc.v) / np.gradient(mc.t), 0, None); dmv /= np.percentile(dmv, 98) + 1e-9
    C = np.arange(0, mc.length + 1e-9, 1 / q); nC = len(C)
    S = np.arange(int(np.ceil(rate_min * knot_s * q)), int(np.floor(rate_max * knot_s * q)) + 1)
    rp = S / q / knot_s; nK = len(knots); INF = 1e18
    if anchor_fn is not None:
        allowed = np.array([np.abs(C - min(max(anchor_fn(k), 0), mc.length)) <= band_s for k in knots])
    else:
        allowed = np.ones((nK, nC), bool)
    cost = np.full((nK, nC, len(S)), INF); back = np.zeros((nK, nC, len(S), 2), int)
    cost[0][allowed[0]] = 0
    for j in range(nK - 1):
        ii = np.where((t >= knots[j] - 1e-9) & (t < knots[j + 1] - 1e-9))[0]
        if len(ii) == 0: continue
        fr = (t[ii] - knots[j]) / knot_s
        for si, s in enumerate(S):
            r = s / q / knot_s; src = np.arange(nC - s); dst = src + s
            ok = allowed[j][src] & allowed[j + 1][dst]; src = src[ok]; dst = dst[ok]
            if len(src) == 0: continue
            cc = C[src][:, None] + fr[None, :] * (s / q)
            seg = ((np.interp(cc, mc.t, mc.v) - v[ii]) ** 2).sum(1)
            seg += w_vel * ((np.interp(cc, mc.t, dmv) - dv[ii]) ** 2).sum(1)
            if anchor_fn is not None: seg += mu_anchor * len(ii) * (C[src] - anchor_fn(knots[j])) ** 2
            trans = cost[j][src] + (lam_rate * len(ii) * (r - rp[None, :]) ** 2 if j > 0 else 0)
            k = np.argmin(trans, 1); val = trans[np.arange(len(src)), k] + seg
            b = val < cost[j + 1, dst, si]
            cost[j + 1, dst[b], si] = val[b]; back[j + 1, dst[b], si, 0] = src[b]; back[j + 1, dst[b], si, 1] = k[b]
    ci, si = np.unravel_index(np.argmin(cost[-1]), cost[-1].shape)
    if cost[-1, ci, si] >= INF: return None
    path = [ci]
    for j in range(nK - 1, 0, -1):
        ci, si = back[j, ci, si]; path.append(ci)
    return {"knots": knots.tolist(), "clip_t": C[path[::-1]].tolist()}

def best_retime(vt, mc, t0, t1, anchor_fn=None, grid=((1.5, 1.0), (1.5, 4.0), (3.0, 1.0), (3.0, 4.0)), **kw):
    """Try a few (w_vel, lam_rate) settings, keep the map with the best sync score."""
    best = None
    for wv, lam in grid:
        m = dp_retime(vt, mc, t0, t1, anchor_fn=anchor_fn, w_vel=wv, lam_rate=lam, **kw)
        if m is None: continue
        s = sync_metrics(vt, mc, map_fn(m), t0, t1)
        if s["med_ms"] is None: continue
        key = s["med_ms"] + 300 * s["miss"] + 300 * s["closed_sing"]
        if best is None or key < best[0]: best = (key, m, s, wv, lam)
    if best is None: return None
    _, m, s, wv, lam = best
    m.update(metrics=s, w_vel=wv, lam_rate=lam)
    return m

def map_rates(m):
    k = np.asarray(m["knots"]); c = np.asarray(m["clip_t"])
    r = np.diff(c) / np.diff(k); return float(r.min()), float(r.max())

# ----------------------------------------------------------------- keep / cutaway rule
def decide(phrases, max_med_ms=80.0, max_closed=0.25, max_face_run_s=8.0, min_onsets=6):
    """phrases: list of dicts {id,t0,t1,med_ms,closed_sing,n,visible_miss(bool),approved(bool)}.  Returns list with keep:bool
    + reason, then forces a cutaway on the weakest kept phrase inside any continuous on-camera run longer than max_face_run_s.
    Windows with fewer than min_onsets syllable onsets are too noisy to trust on numbers alone (+/-40 ms seen between runs):
    they stay OFF unless an eye check approves them (approved=True)."""
    out = []
    for p in phrases:
        r = dict(p); reasons = []
        if p.get("med_ms") is None: reasons.append("not measured")
        elif p["med_ms"] > max_med_ms: reasons.append(f"median {p['med_ms']:.0f} ms > {max_med_ms:.0f}")
        if p.get("closed_sing") is not None and p["closed_sing"] > max_closed: reasons.append(f"mouth shut {p['closed_sing']:.0%} of sung time")
        if p.get("visible_miss"): reasons.append("visible missed words (eye check)")
        if not reasons and p.get("n") is not None and p["n"] < min_onsets and not p.get("approved"):
            reasons.append(f"borderline: only {p['n']} onsets, needs an eye-check approval")
        r["keep"] = not reasons; r["reason"] = "; ".join(reasons) or ("passes (eye-approved)" if p.get("approved") else "passes")
        out.append(r)
    out.sort(key=lambda r: r["t0"])
    changed = True
    while changed:
        changed = False; run = []
        for r in out + [None]:
            if r is not None and r["keep"] and (not run or abs(r["t0"] - run[-1]["t1"]) < 0.05): run.append(r); continue
            if run and run[-1]["t1"] - run[0]["t0"] > max_face_run_s:
                worst = max(run, key=lambda x: x["med_ms"]); worst["keep"] = False
                worst["reason"] = f"face run {run[-1]['t1']-run[0]['t0']:.1f} s > {max_face_run_s:.0f} s (weakest in run)"; changed = True; break
            run = [r] if (r is not None and r["keep"]) else []
    return out
