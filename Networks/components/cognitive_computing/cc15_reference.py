"""Independent oracle for Arc 15 (does NOT import cc15_model): union-find connected components, a direct O(n^2) DFT for spectral peaks, plain-Python RMS / zero crossings, a direct
median/MAD loop, exhaustive subset search by bitmask and a Pareto filter written differently. SciPy (installed, NOT declared) is used by the tests only through importorskip."""

from __future__ import annotations

import cmath
import math


def union_find_regions(mask):
    h, w = len(mask), len(mask[0])
    parent = list(range(h * w))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for r in range(h):
        for c in range(w):
            if mask[r][c]:
                for dr, dc in ((1, 0), (0, 1)):
                    rr, cc = r + dr, c + dc
                    if rr < h and cc < w and mask[rr][cc]:
                        parent[find(r * w + c)] = find(rr * w + cc)
    groups = {}
    for r in range(h):
        for c in range(w):
            if mask[r][c]:
                groups.setdefault(find(r * w + c), []).append((r, c))
    return sorted(sorted(g) for g in groups.values())


def direct_dft_peak(frame, hann=True):
    n = len(frame)
    win = [0.5 - 0.5 * math.cos(2 * math.pi * i / (n - 1)) for i in range(n)] if hann else [1.0] * n
    x = [f * w for f, w in zip(frame, win)]
    mags = [abs(sum(x[t] * cmath.exp(-2j * math.pi * k * t / n) for t in range(n))) for k in range(n // 2 + 1)]
    return max(range(len(mags)), key=lambda k: (mags[k], -k))


def rms(frame):
    return math.sqrt(sum(v * v for v in frame) / len(frame))


def zero_crossings(frame):
    return sum(1 for a, b in zip(frame, frame[1:]) if (a < 0 or (a == 0 and math.copysign(1, a) < 0)) != (b < 0 or (b == 0 and math.copysign(1, b) < 0)))


def robust_z(values, t, w):
    win = sorted(values[t - w:t])
    n = len(win)
    med = win[n // 2] if n % 2 else (win[n // 2 - 1] + win[n // 2]) / 2
    dev = sorted(abs(v - med) for v in win)
    mad = dev[n // 2] if n % 2 else (dev[n // 2 - 1] + dev[n // 2]) / 2
    return 0.6745 * (values[t] - med) / max(mad, 0.05)


COSTS = {"stream": 5, "text": 2, "image": 30, "audio": 25}
LRS = {"stream": 4.0, "text": 2.5, "image": 3.0, "audio": 2.0}


def subset_gain(mask):
    names = list(COSTS)
    chosen = [n for i, n in enumerate(names) if mask >> i & 1]
    cost = sum(COSTS[n] for n in chosen)
    gain = sum(math.log(LRS[n]) for n in chosen if not (n == "text" and "stream" in chosen))
    return cost, gain, tuple(chosen)


def best_by_mask(budget):
    cands = [subset_gain(m) for m in range(16) if subset_gain(m)[0] <= budget]
    top = max(round(g, 9) for _, g, _ in cands)
    return min((c, s) for c, g, s in cands if round(g, 9) == top)


def pareto_by_mask():
    pts = [subset_gain(m) for m in range(16)]
    out = []
    for p in pts:
        if not any(q is not p and q[0] <= p[0] and q[1] >= p[1] and (q[0] < p[0] or q[1] > p[1]) for q in pts):
            out.append(p)
    return sorted(out)
