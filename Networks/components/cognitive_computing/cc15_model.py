"""Cognitive Computing Arc 15 - sensing and analytics engine (pure; NumPy only): event-stream cleaning and windows, a robust anomaly baseline, forecasting baselines with leakage
checks, a rule-based image-region extractor, audio frame features with event detection, and likelihood-ratio fusion with a resource budget. Everything is SYNTHETIC and bounded
(<= 200 events, images <= 64x64, <= 16 000 audio samples, <= 4 modules). Conventions fixed once:
  * a duplicate is a repeated event id (first kept); order is (timestamp, id); missing values are None; fill policy FP1 interpolates a gap of <= 2 consecutive Nones only when both
    neighbours exist and differ by <= max_jump, otherwise the value stays None and windows ignore it; tumbling windows are non-overlapping;
  * robust anomaly score: trailing window of the previous w values (the current value excluded), z = 0.6745 (x - median)/max(MAD, 0.05), flag when |z| > threshold;
  * forecasts use only the training segment's fit; 'naive' repeats the last observed value, 'ma3' the mean of the last three, 'lin' an OLS line fitted on the first 28 points;
  * images are integer arrays; a region is a 4-connected component of pixels >= threshold; regions below the minimum area are artifacts; lamps match the nearest centre within 1.5 px;
  * audio: frames of 200 samples with hop 80 at 8 kHz, Hann-windowed rFFT, events = >= 3 consecutive frames with RMS above a threshold;
  * evidence is counted once per independent origin: fused odds = prior odds x product of the counted likelihood ratios; costs are ESTIMATES in milliseconds.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np

# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# 1. event stream
BASE = [2.0, 2.1, 1.9, 2.0, 2.2, 2.1, 1.9, 2.0, 2.1, 2.0, 2.2, 2.0, 2.1, 6.1, 6.4, 5.8, 2.1, 2.0, 1.9, 2.1]
ARRIVAL_ORDER = [0, 1, 2, 3, 5, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]
MAX_EVENTS = 200


def stream_raw() -> list[tuple]:
    raw = []
    for k in ARRIVAL_ORDER:
        raw.append((f"e{k:02d}", k, None if k in (7, 16) else BASE[k]))
    raw.insert(10, ("e08", 8, BASE[8]))
    raw.insert(17, ("e13", 13, BASE[13]))
    raw.insert(5, ("e03", 3, BASE[3]))
    return raw


def validate_event(e) -> tuple:
    if not isinstance(e, (tuple, list)) or len(e) != 3:
        raise ValueError("an event is (id, timestamp, value)")
    eid, ts, v = e
    if not isinstance(eid, str) or not eid or isinstance(ts, bool) or not isinstance(ts, int) or ts < 0:
        raise ValueError("event id must be text and timestamp a non-negative integer")
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
        raise ValueError("value must be a finite number or null")
    return (eid, ts, v)


def dedupe(events):
    if len(events) > MAX_EVENTS:
        raise ValueError(f"at most {MAX_EVENTS} events per simulated stream")
    seen, out, dropped = set(), [], []
    for e in map(validate_event, events):
        if e[0] in seen:
            dropped.append(e)
        else:
            seen.add(e[0])
            out.append(e)
    return out, dropped


def inversions(events) -> int:
    return sum(1 for i in range(len(events)) for j in range(i + 1, len(events)) if events[i][1] > events[j][1])


def sort_by_ts(events):
    return sorted(events, key=lambda e: (e[1], e[0])), inversions(events)


def fill_missing(events, max_gap: int = 2, max_jump: float | None = None):
    """Linear interpolation of None runs of length <= max_gap with both neighbours present; with max_jump (policy FP1) a run whose neighbours differ by more is left as None."""
    vals = [e[2] for e in events]
    out, filled, i = list(vals), [], 0
    while i < len(vals):
        if vals[i] is None:
            j = i
            while j < len(vals) and vals[j] is None:
                j += 1
            if j - i <= max_gap and i > 0 and j < len(vals):
                a, b = vals[i - 1], vals[j]
                if max_jump is None or abs(b - a) <= max_jump:
                    for k in range(i, j):
                        out[k] = a + (b - a) * (k - (i - 1)) / (j - (i - 1))
                        filled.append(k)
            i = j
        else:
            i += 1
    return out, filled


def tumbling(values, size: int) -> list[float]:
    out = []
    for i in range(0, len(values), size):
        w = [v for v in values[i:i + size] if v is not None]
        out.append(sum(w) / len(w) if w else float("nan"))
    return out


def median(x):
    s = sorted(x)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def robust_flags(vals, w: int = 6, thr: float = 3.5):
    if w < 2:
        raise ValueError("the window must hold at least 2 values")
    flags, zs = [], []
    for i, x in enumerate(vals):
        win = [v for v in vals[max(0, i - w):i] if v is not None] if i >= w else []
        if x is None or len(win) < w:
            flags.append(False)
            zs.append(None)
            continue
        med = median(win)
        mad = max(median([abs(v - med) for v in win]), 0.05)
        z = 0.6745 * (x - med) / mad
        zs.append(z)
        flags.append(abs(z) > thr)
    return flags, zs


def mean_sigma_flags(vals, w: int = 6, k: float = 3.0):
    flags = []
    for i, x in enumerate(vals):
        win = [v for v in vals[max(0, i - w):i] if v is not None] if i >= w else []
        if x is None or len(win) < w:
            flags.append(False)
            continue
        m = sum(win) / w
        sd = max(math.sqrt(sum((v - m) ** 2 for v in win) / w), 1e-9)
        flags.append(abs(x - m) > k * sd)
    return flags


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# 2. forecasting
SERIES = [round(20 + 0.1 * t + 0.3 * math.sin(t * 0.9), 4) for t in range(40)]


def mae(a, b) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def ols_fit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def forecast_mae(series, model: str, start: int, end: int, horizon: int = 1, train: int = 28) -> float:
    """MAE over targets t in [start, end). The information used for target t is only series[: t - horizon + 1] (and, for 'lin', the fit on the first `train` points)."""
    a, b = ols_fit(list(range(train)), series[:train])
    preds, truth = [], []
    for t in range(start, end):
        hist = series[: t - horizon + 1]
        p = hist[-1] if model == "naive" else (sum(hist[-3:]) / 3 if model == "ma3" else a + b * t)
        preds.append(p)
        truth.append(series[t])
    return mae(preds, truth)


def six_step_mae(series, model: str, origin: int, start: int, end: int, train: int = 28) -> float:
    a, b = ols_fit(list(range(train)), series[:train])
    preds = [series[origin]] * (end - start) if model == "naive" else [a + b * t for t in range(start, end)]
    return mae(preds, series[start:end])


def interpolation_leak(series) -> tuple[float, float]:
    """(MAE of the leaky 'mean of the neighbours either side' predictor, MAE of the honest naive predictor) on t = 29..38."""
    ts = range(29, 39)
    leak = mae([(series[t - 1] + series[t + 1]) / 2 for t in ts], [series[t] for t in ts])
    honest = mae([series[t - 1] for t in ts], [series[t] for t in ts])
    return leak, honest


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# 3. images
LAMPS = {"A": (2, 2), "B": (2, 9), "C": (8, 5)}
MAX_IMAGE = 64


def make_image(lit, artifacts=()) -> np.ndarray:
    img = np.zeros((12, 12), dtype=int)
    for r in range(12):
        for c in range(12):
            img[r, c] = 20 + (r * 7 + c * 13) % 21
    for name, (r0, c0) in LAMPS.items():
        add = 170 if name in lit else 30
        for r in range(r0 - 1, r0 + 2):
            for c in range(c0 - 1, c0 + 2):
                img[r, c] += add
    for kind, pos in artifacts:
        if kind == "glint":
            img[pos] += 200
        elif kind == "occlude":
            for (r, c) in pos:
                img[r, c] = 20 + (r * 7 + c * 13) % 21
    return img


def components(mask: np.ndarray) -> list[list[tuple]]:
    h, w = mask.shape
    if h > MAX_IMAGE or w > MAX_IMAGE:
        raise ValueError(f"images are limited to {MAX_IMAGE}x{MAX_IMAGE}")
    seen = np.zeros_like(mask, dtype=bool)
    comps = []
    for r in range(h):
        for c in range(w):
            if mask[r, c] and not seen[r, c]:
                stack, pix = [(r, c)], []
                seen[r, c] = True
                while stack:
                    y, x = stack.pop()
                    pix.append((y, x))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
                comps.append(sorted(pix))
    return comps


def regions(img: np.ndarray, thr: int = 128, min_area: int = 4) -> list[dict]:
    out = []
    for pix in components(img >= thr):
        area = len(pix)
        rs, cs = [p[0] for p in pix], [p[1] for p in pix]
        out.append(dict(area=area, centroid=(sum(rs) / area, sum(cs) / area), bbox=(min(rs), min(cs), max(rs), max(cs)), kept=area >= min_area))
    return out


def lamp_states(img: np.ndarray, thr: int = 128, min_area: int = 4, radius: float = 1.5) -> dict:
    st = {k: "unlit" for k in LAMPS}
    for rg in regions(img, thr, min_area):
        if rg["kept"]:
            for name, (r0, c0) in LAMPS.items():
                if math.dist(rg["centroid"], (r0, c0)) <= radius:
                    st[name] = "lit"
    return st


TUNE = {"I1": ({"A", "B"}, ()), "I2": ({"C"}, ())}
UNSEEN = {"I3": ({"A", "B", "C"}, ()), "I4": (set(), ()), "I5": ({"B"}, (("glint", (6, 1)),)),
          "I6": ({"A"}, (("occlude", [(2, 3), (3, 3), (3, 2), (3, 1), (1, 3), (1, 1)]),))}


def image_confusion(cases, **kw) -> tuple:
    tp = fp = fn = tn = 0
    errs = []
    for k, (lit, art) in cases.items():
        st = lamp_states(make_image(lit, art), **kw)
        for lamp in "ABC":
            t, p = lamp in lit, st[lamp] == "lit"
            tp += t and p
            fp += (not t) and p
            fn += t and (not p)
            tn += (not t) and (not p)
            if t != p:
                errs.append((k, lamp))
    return tp, fp, fn, tn, errs


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# 4. audio
FS = 8000
MAX_SAMPLES = 16_000


def make_audio() -> np.ndarray:
    n = np.arange(FS)
    t = n / FS
    x = 0.05 * np.sin(2 * math.pi * 50 * t)
    for a, b in ((0.10, 0.20), (0.40, 0.50), (0.70, 0.80)):
        x = x + ((t >= a) & (t < b)) * 0.8 * np.sin(2 * math.pi * 1000 * t)
    return x + ((t >= 0.55) & (t < 0.60)) * 0.3 * np.sin(2 * math.pi * 3000 * t)


def frame_features(x: np.ndarray, size: int = 200, hop: int = 80) -> list[dict]:
    if len(x) > MAX_SAMPLES or size not in (100, 200, 400) or hop < 1:
        raise ValueError("clips are limited to 16 000 samples and frames to 100/200/400 samples")
    if not np.all(np.isfinite(x)):
        raise ValueError("the clip contains non-finite samples")
    win = np.hanning(size)
    out = []
    for i, start in enumerate(range(0, len(x) - size + 1, hop)):
        f = x[start:start + size]
        spec = np.abs(np.fft.rfft(f * win))
        k = int(np.argmax(spec))
        zc = int(np.sum(np.signbit(f[1:]) != np.signbit(f[:-1])))
        out.append(dict(i=i, start=start, rms=float(np.sqrt(np.mean(f ** 2))), zc=zc, zcr=zc / (size - 1), peak_bin=k, peak_hz=k * FS / size))
    return out


def spectrogram(x: np.ndarray, size: int = 200, hop: int = 80) -> np.ndarray:
    win = np.hanning(size)
    return np.array([np.abs(np.fft.rfft(x[s:s + size] * win)) for s in range(0, len(x) - size + 1, hop)])


def detect_events(feats, thr: float = 0.2, min_frames: int = 3) -> list[list[dict]]:
    ev, cur = [], []
    for f in feats:
        if f["rms"] > thr:
            cur.append(f)
        else:
            if len(cur) >= min_frames:
                ev.append(cur)
            cur = []
    if len(cur) >= min_frames:
        ev.append(cur)
    return ev


def classify_event(ev: list[dict]) -> str:
    hz = max(ev, key=lambda f: f["rms"])["peak_hz"]
    return "maintenance beep" if abs(hz - 1000) < 1e-6 else "alarm tone" if abs(hz - 3000) < 1e-6 else "unclassified"


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# 5. fusion and budget
MODULES = {"stream": (5, 4.0), "text": (2, 2.5), "image": (30, 3.0), "audio": (25, 2.0)}


def fuse(prior: float, lrs) -> tuple[float, float]:
    if not 0 < prior < 1:
        raise ValueError("the prior must lie strictly between 0 and 1")
    odds = prior / (1 - prior)
    for lr in lrs:
        odds *= lr
    return odds, odds / (1 + odds)


def subset_points() -> list[tuple]:
    names = list(MODULES)
    pts = []
    for r in range(len(names) + 1):
        for sub in combinations(names, r):
            cost = sum(MODULES[m][0] for m in sub)
            gain = sum(math.log(MODULES[m][1]) for m in sub if not (m == "text" and "stream" in sub))
            pts.append((cost, gain, sub))
    return pts


def best_subset(budget: int):
    """Highest gain within the budget; ties go to the cheaper subset, then to the subset with earlier modules."""
    names = list(MODULES)
    best = None
    for cost, gain, sub in subset_points():
        if cost > budget:
            continue
        key = (round(gain, 9), -cost, tuple(-names.index(m) for m in sub))
        if best is None or key > best[0]:
            best = (key, sub, cost, gain)
    return best


def pareto_front() -> list[tuple]:
    pts = subset_points()
    return sorted(p for p in pts if not any((q[0] <= p[0] and q[1] >= p[1]) and (q[0] < p[0] or q[1] > p[1]) for q in pts))
