"""Independent oracle for the speech lab (`ccbench_speech`): written from the documented definitions only, with plain-Python loops over lists. It reads the RIFF/WAV bytes itself (`struct`), builds
frames, energies, zero crossings, windows, mel filters, the cepstral transform, slice means, standardisation, the nearest-centroid and k-nearest-neighbour classifiers, the confusion matrix and the
per-digit recall without calling any production feature or model function. NumPy is used for one thing only: the real FFT of a single frame (`numpy.fft.rfft`), whose output the tests cross-check
against a plain-Python discrete Fourier transform of one frame."""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import struct

import numpy as np

DATA = pathlib.Path(__file__).resolve().parents[2] / "courses" / "cognitive_computing" / "data" / "fsdd"


def manifest() -> dict:
    return json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))


def read_samples(name: str) -> list[float]:
    """Sample values of a mono 16-bit PCM WAV, parsed from the RIFF chunks."""
    raw = (DATA / "recordings" / name).read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
    pos, fmt, data = 12, None, None
    while pos + 8 <= len(raw):
        tag, size = raw[pos:pos + 4], struct.unpack("<I", raw[pos + 4:pos + 8])[0]
        body = raw[pos + 8:pos + 8 + size]
        if tag == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif tag == b"data":
            data = body
        pos += 8 + size + (size & 1)
    assert fmt is not None and data is not None
    assert fmt[0] == 1 and fmt[1] == 1 and fmt[2] == 8000 and fmt[5] == 16
    n = len(data) // 2
    return [v / 32768.0 for v in struct.unpack(f"<{n}h", data[:2 * n])]


def frame_count(n: int) -> int:
    return (n - 200) // 80 + 1


def frames(x: list[float]) -> list[list[float]]:
    return [x[s:s + 200] for s in range(0, len(x) - 199, 80)][:frame_count(len(x))]


def log_energy_and_zcr(fr: list[float]) -> tuple[float, float]:
    e = sum(v * v for v in fr) / 200.0
    crossings = sum(1 for t in range(1, 200) if (fr[t] < 0) != (fr[t - 1] < 0))
    return math.log(e + 1e-10), crossings / 199.0


def hamming(t: int) -> float:
    return 0.54 - 0.46 * math.cos(2 * math.pi * t / 199)


def power(fr_pre: list[float]) -> list[float]:
    """|X_k|^2 / 256, k = 0..128, of the Hamming-windowed frame zero-padded to 256 points."""
    w = [fr_pre[t] * hamming(t) for t in range(200)] + [0.0] * 56
    spec = np.fft.rfft(np.array(w), n=256)
    return [(float(c.real) ** 2 + float(c.imag) ** 2) / 256.0 for c in spec]


def dft_power(fr_pre: list[float]) -> list[float]:
    """The same quantity by the DFT definition (plain Python), for the cross-check of the FFT call."""
    w = [fr_pre[t] * hamming(t) for t in range(200)]
    out = []
    for k in range(129):
        re = sum(w[t] * math.cos(2 * math.pi * k * t / 256) for t in range(200))
        im = -sum(w[t] * math.sin(2 * math.pi * k * t / 256) for t in range(200))
        out.append((re * re + im * im) / 256.0)
    return out


def mel_filters(bands: int) -> list[list[float]]:
    def mel(f):
        return 2595.0 * math.log10(1.0 + f / 700.0)
    hi_mel = mel(4000.0)
    edges = [700.0 * (10.0 ** ((hi_mel * i / (bands + 1)) / 2595.0) - 1.0) for i in range(bands + 2)]
    out = []
    for m in range(bands):
        lo, mid, hi = edges[m], edges[m + 1], edges[m + 2]
        row = []
        for k in range(129):
            f = k * 8000.0 / 256.0
            if lo <= f <= mid:
                row.append((f - lo) / (mid - lo))
            elif mid < f <= hi:
                row.append((hi - f) / (hi - mid))
            else:
                row.append(0.0)
        out.append(row)
    return out


_FILTERS: dict[int, list[list[float]]] = {}
_CLIP: dict[tuple, list[list[float]]] = {}


def per_frame_series(name: str, family: str, bands: int = 16) -> list[list[float]]:
    key = (name, family, bands if family != "energy_zcr" else 0)
    if key in _CLIP:
        return _CLIP[key]
    x = read_samples(name)
    fr = frames(x)
    if family == "energy_zcr":
        rows = [list(log_energy_and_zcr(f)) for f in fr]
    else:
        if bands not in _FILTERS:
            _FILTERS[bands] = mel_filters(bands)
        fb = _FILTERS[bands]
        y = [x[0]] + [x[t] - 0.97 * x[t - 1] for t in range(1, len(x))]                    # pre-emphasis of the whole signal
        rows = []
        for s in range(len(fr)):
            p = power(y[s * 80:s * 80 + 200])
            logs = [math.log(sum(a * b for a, b in zip(row, p)) + 1e-10) for row in fb]
            if family == "logmel":
                rows.append(logs)
            else:
                rows.append([sum(logs[m] * math.cos(math.pi * j * (m + 0.5) / bands) for m in range(bands)) for j in range(1, 9)])
    _CLIP[key] = rows
    return rows


def slice_means(rows: list[list[float]], k: int) -> list[float]:
    n = len(rows)
    out = []
    for s in range(k):
        a, b = (s * n) // k, ((s + 1) * n) // k
        for c in range(len(rows[0])):
            out.append(sum(r[c] for r in rows[a:b]) / (b - a))
    return out


def vector(name: str, family: str, k: int, bands: int = 16) -> list[float]:
    return slice_means(per_frame_series(name, family, bands), k)


def role_names(role: str) -> list[dict]:
    return [f for f in manifest()["files"] if f["role"] == role]


def standardiser(vectors: list[list[float]]) -> tuple[list[float], list[float]]:
    n, d = len(vectors), len(vectors[0])
    mean = [sum(v[c] for v in vectors) / n for c in range(d)]
    std = []
    for c in range(d):
        s = math.sqrt(sum((v[c] - mean[c]) ** 2 for v in vectors) / n)
        std.append(1.0 if s < 1e-8 else s)
    return mean, std


def dist(a: list[float], b: list[float]) -> float:
    return math.sqrt(sum((p - q) ** 2 for p, q in zip(a, b)))


def run(cfg: dict, role: str) -> dict:
    """Predictions of a configuration for the clips of `role`, built from the FIT clips only."""
    fam, k, bands = cfg["family"], cfg["slices"], cfg.get("bands", 16)
    fit = role_names("fit")
    fx = [vector(f["name"], fam, k, bands) for f in fit]
    fy = [f["digit"] for f in fit]
    tx = [vector(f["name"], fam, k, bands) for f in role_names(role)]
    ty = [f["digit"] for f in role_names(role)]
    if cfg["standardise"]:
        mean, std = standardiser(fx)
        fx = [[(v[c] - mean[c]) / std[c] for c in range(len(v))] for v in fx]
        tx = [[(v[c] - mean[c]) / std[c] for c in range(len(v))] for v in tx]
    pred = []
    if cfg["classifier"] == "centroid":
        cent = []
        for d in range(10):
            rows = [v for v, y in zip(fx, fy) if y == d]
            cent.append([sum(r[c] for r in rows) / len(rows) for c in range(len(rows[0]))])
        for v in tx:
            ds = [(dist(v, cent[d]), d) for d in range(10)]
            pred.append(min(ds)[1])
    else:
        for v in tx:
            ds = sorted((dist(v, f), j) for j, f in enumerate(fx))[:cfg["k"]]
            votes = {}
            for rank, (_d, j) in enumerate(ds):
                votes.setdefault(fy[j], [0, rank])
                votes[fy[j]][0] += 1
            top = max(c for c, _r in votes.values())
            pred.append(min((r, d) for d, (c, r) in votes.items() if c == top)[1])
    conf = [[0] * 10 for _ in range(10)]
    for t, p in zip(ty, pred):
        conf[t][p] += 1
    recall = [conf[d][d] / sum(conf[d]) for d in range(10)]
    return {"pred": pred, "truth": ty, "correct": sum(1 for t, p in zip(ty, pred) if t == p), "confusion": conf, "recall": recall}


def sha256_of(name: str) -> str:
    return hashlib.sha256((DATA / "recordings" / name).read_bytes()).hexdigest()
