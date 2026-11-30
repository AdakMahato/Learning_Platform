"""Lab bench, speech analytics (CC15-M7-B1): real spoken digits from the Free Spoken Digit Dataset (FSDD, CC BY-SA 4.0), two feature families, two simple classifiers, validation-only selection.

Pure NumPy + the standard library (`wave`, `hashlib`, `json`); no Streamlit, no SciPy, no audio library. The recordings and their manifest live in `courses/cognitive_computing/data/fsdd/`
(see `ATTRIBUTION.md`); every recording is checked against the SHA-256 in `MANIFEST.json` before it is used.

THE TASK. Recognise which of the ten digits (0-9) a short recording says. 300 recordings: 3 speakers x 10 digits x 10 recordings, split BY RECORDING INDEX as in the upstream convention
(upstream test = indices 0-4, training pool = 5-49): FIT = indices 10-15 (180 clips), VALIDATION = indices 5-6 (60), TEST = indices 0-1 (60). The upstream split is not a held-out-speaker split: every
speaker appears in every role, so a good score does not show that the model works for a new voice. All choices (feature family, number of time bins, bands, standardisation, classifier, k) are made
on the validation clips; the test clips are only scored afterwards.

FEATURES (all documented, nothing hidden). The 8 kHz signal x (int16 / 32768) is cut into frames of 200 samples (25 ms) every 80 samples (10 ms); a clip of n samples has 1 + floor((n - 200) / 80)
frames; the last partial frame is dropped.
* `energy_zcr`: per frame, log energy ln(mean(x^2) + 1e-10) and zero-crossing rate (sign changes between neighbouring samples, divided by 199).
* `logmel`: pre-emphasis y[t] = x[t] - 0.97 x[t-1] (y[0] = x[0]); Hamming window w[t] = 0.54 - 0.46 cos(2 pi t / 199); 256-point FFT (zero padded); power |X_k|^2 / 256 for k = 0..128 (bin k is k * 8000 / 256 Hz);
  B triangular mel filters between 0 and 4000 Hz (mel(f) = 2595 log10(1 + f / 700), edges equally spaced in mel); log energy ln(sum + 1e-10) per filter.
* `mfcc`: the cepstrum of the log mel energies L_m (m = 0..B-1): c_j = sum_m L_m cos(pi j (m + 0.5) / B), j = 1..8 (the DC term j = 0 is dropped).
Each per-frame series is then averaged inside K equal slices of the clip (slice s covers frames floor(s F / K) .. floor((s + 1) F / K) - 1), giving a fixed-length vector (dimension = series x K).

STANDARDISATION (optional): per feature, subtract the mean and divide by the standard deviation of the FIT clips (a deviation below 1e-8 counts as 1). Validation and test clips are transformed with the fit
statistics and never contribute to them.

CLASSIFIERS. `centroid`: the class mean of the fit vectors; the prediction is the nearest centroid (Euclidean), ties to the lower digit; margin = second-nearest minus nearest distance.
`knn`: the k nearest fit vectors (Euclidean, ties by the clips' order in the manifest), majority vote, a vote tie goes to the tied digit that has the nearest member; confidence = votes / k."""

from __future__ import annotations

import functools
import hashlib
import json
import math
import pathlib
import wave
from typing import Any

import numpy as np

DATA_DIR = pathlib.Path(__file__).resolve().parents[2] / "courses" / "cognitive_computing" / "data" / "fsdd"
SR = 8000
FRAME = 200
HOP = 80
NFFT = 256
PRE = 0.97
LOG_FLOOR = 1e-10
N_CEPS = 8
FAMILIES = ("energy_zcr", "logmel", "mfcc")
FAMILY_LABEL = {"energy_zcr": "Frame energy and zero crossings", "logmel": "Log mel band energies", "mfcc": "Cepstral coefficients (MFCC-style)"}
SLICES = (2, 3, 4, 6)
BANDS = (12, 16, 24)
CLASSIFIERS = ("centroid", "knn")
K_VALUES = (1, 3, 5)
ROLES = ("fit", "validation", "test")                      # the development speakers: fitting, validation and the recording-split test
SPEAKER_ROLE = "speaker_test"                              # the unseen speakers (no clip of theirs is ever used to fit, select or tune)
ALL_ROLES = ROLES + (SPEAKER_ROLE,)
DIGITS = tuple(range(10))
MIN_STD = 1e-8
NOTE = ("A small educational digit-recognition exercise on 300 short recordings of three speakers. It is not general speech recognition, and the split is by recording, not by speaker: "
        "the same voices appear in the fitting, validation and test clips.")


class SpeechDataError(ValueError):
    """The recordings or their manifest are missing, altered or malformed."""


# ================================================================ data ====================================================================================================
@functools.lru_cache(maxsize=1)
def manifest() -> dict:
    path = DATA_DIR / "MANIFEST.json"
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SpeechDataError(f"the FSDD manifest is missing or unreadable ({path.name}): {e}") from e
    check_manifest(m)
    return m


def check_manifest(m: Any) -> None:
    """Structure, counts, naming, roles and duplicates of a manifest (the file hashes are checked when a clip is read)."""
    if not isinstance(m, dict) or m.get("manifest_version") != 1 or not isinstance(m.get("files"), list):
        raise SpeechDataError("the FSDD manifest has an unknown version or no file list")
    for key in ("source_url", "upstream_tag", "upstream_commit", "license", "license_url", "retrieval_date", "modifications", "counts"):
        if not isinstance(m.get(key), (str, dict)) or not m.get(key):
            raise SpeechDataError(f"the FSDD manifest lacks {key!r}")
    seen, per_role = set(), {r: 0 for r in ALL_ROLES}
    hashes = set()
    for f in m["files"]:
        if not isinstance(f, dict) or set(f) != {"name", "digit", "speaker", "index", "role", "frames", "sha256"}:
            raise SpeechDataError("a manifest entry has missing or unknown fields")
        name, d, sp, i, role = f["name"], f["digit"], f["speaker"], f["index"], f["role"]
        if not (isinstance(name, str) and isinstance(d, int) and not isinstance(d, bool) and d in DIGITS and isinstance(i, int) and not isinstance(i, bool) and isinstance(sp, str)):
            raise SpeechDataError(f"manifest entry {name!r} is malformed")
        if name != f"{d}_{sp}_{i}.wav" or role not in ALL_ROLES:
            raise SpeechDataError(f"manifest entry {name!r} does not match its digit, speaker, index or role")
        if (role in ("test", SPEAKER_ROLE)) != (0 <= i <= 4) or (role == "validation") != (5 <= i <= 9) or (role == "fit" and not 10 <= i <= 49):
            raise SpeechDataError(f"manifest entry {name!r} breaks the split rule (test 0-4, validation 5-9, fit 10-49)")
        if not isinstance(f["sha256"], str) or len(f["sha256"]) != 64 or not isinstance(f["frames"], int) or isinstance(f["frames"], bool) or f["frames"] < FRAME:
            raise SpeechDataError(f"manifest entry {name!r} has a bad hash or length")
        if name in seen or f["sha256"] in hashes:
            raise SpeechDataError(f"manifest entry {name!r} is a duplicate (name or content)")
        seen.add(name)
        hashes.add(f["sha256"])
        per_role[role] += 1
    if per_role != {k: m["counts"].get(k) for k in ALL_ROLES} or m["counts"].get("total") != len(m["files"]):
        raise SpeechDataError(f"manifest counts {m['counts']} do not match the entries {per_role}")
    by_role_speakers = {r: {f["speaker"] for f in m["files"] if f["role"] == r} for r in ALL_ROLES}
    if not (by_role_speakers["validation"] <= by_role_speakers["fit"] and by_role_speakers["test"] <= by_role_speakers["fit"]):
        raise SpeechDataError("the development roles must share their speakers: validation and test speakers must all appear in the fitting clips")
    if by_role_speakers[SPEAKER_ROLE] & (by_role_speakers["fit"] | by_role_speakers["validation"] | by_role_speakers["test"]):
        raise SpeechDataError("the unseen-speaker clips must come from speakers that appear in no fitting, validation or recording-split test clip")
    if not by_role_speakers[SPEAKER_ROLE]:
        raise SpeechDataError("the manifest has no unseen-speaker clips")
    for r in ALL_ROLES:
        by_digit = {d: sum(1 for f in m["files"] if f["role"] == r and f["digit"] == d) for d in DIGITS}
        if min(by_digit.values()) == 0:
            raise SpeechDataError(f"the {r} role has an empty digit class")


def clips(role: str) -> list[dict]:
    if role not in ALL_ROLES:
        raise ValueError(f"role must be one of {ALL_ROLES}, got {role!r}")
    return [f for f in manifest()["files"] if f["role"] == role]


def entry(name: str) -> dict:
    for f in manifest()["files"]:
        if f["name"] == name:
            return f
    raise SpeechDataError(f"{name!r} is not in the manifest")


def decode_wav(raw: bytes, expect_frames: int | None = None) -> np.ndarray:
    """PCM bytes of a WAV file -> float samples in [-1, 1). Refuses anything but mono, 8 kHz, 16-bit PCM, and non-finite or empty data."""
    import io
    try:
        with wave.open(io.BytesIO(raw)) as w:
            rate, ch, width, n, comp = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes(), w.getcomptype()
            data = w.readframes(n)
    except (wave.Error, EOFError) as e:
        raise SpeechDataError(f"not a readable WAV file: {e}") from e
    if comp != "NONE" or rate != SR or ch != 1 or width != 2:
        raise SpeechDataError(f"unsupported audio format (need mono 8000 Hz 16-bit PCM, got {ch} channel(s), {rate} Hz, {width * 8}-bit, {comp})")
    if n < FRAME or len(data) != 2 * n:
        raise SpeechDataError(f"the recording is too short or truncated ({n} samples; at least {FRAME} are needed)")
    if expect_frames is not None and n != expect_frames:
        raise SpeechDataError(f"the recording has {n} samples but the manifest says {expect_frames}")
    x = np.frombuffer(data, dtype="<i2").astype(np.float64) / 32768.0
    if not np.all(np.isfinite(x)):
        raise SpeechDataError("the recording contains non-finite samples")
    return x


def raw_bytes(name: str) -> bytes:
    """The bytes of one recording, after the SHA-256 check against the manifest."""
    e = entry(name)
    path = DATA_DIR / "recordings" / name
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise SpeechDataError(f"recording {name} is missing: {err}") from err
    if hashlib.sha256(raw).hexdigest() != e["sha256"]:
        raise SpeechDataError(f"recording {name} does not match its SHA-256 in the manifest (the file was altered or replaced)")
    return raw


@functools.lru_cache(maxsize=400)
def load_clip(name: str) -> np.ndarray:
    x = decode_wav(raw_bytes(name), entry(name)["frames"])
    x.setflags(write=False)
    return x


# ================================================================ features ================================================================================================
def n_frames(n_samples: int) -> int:
    return 1 + (n_samples - FRAME) // HOP if n_samples >= FRAME else 0


def frames_of(x: np.ndarray) -> np.ndarray:
    f = n_frames(len(x))
    if f < 1:
        raise SpeechDataError("the signal is shorter than one frame")
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(f)[:, None]
    return x[idx]


def frame_series(x: np.ndarray) -> dict[str, np.ndarray]:
    """Per-frame log energy and zero-crossing rate."""
    fr = frames_of(x)
    energy = np.log(np.mean(fr ** 2, axis=1) + LOG_FLOOR)
    zcr = np.sum(np.signbit(fr[:, 1:]) != np.signbit(fr[:, :-1]), axis=1) / (FRAME - 1)
    return {"log_energy": energy, "zcr": zcr.astype(np.float64)}


@functools.lru_cache(maxsize=8)
def mel_filterbank(bands: int) -> np.ndarray:
    if bands not in BANDS:
        raise ValueError(f"bands must be one of {BANDS}, got {bands!r}")

    def mel(f):
        return 2595.0 * np.log10(1.0 + f / 700.0)

    def inv(m):
        return 700.0 * (10.0 ** (m / 2595.0) - 1.0)
    edges = inv(np.linspace(mel(0.0), mel(SR / 2), bands + 2))
    freqs = np.arange(NFFT // 2 + 1) * SR / NFFT
    fb = np.zeros((bands, NFFT // 2 + 1))
    for m in range(bands):
        lo, mid, hi = edges[m], edges[m + 1], edges[m + 2]
        up = (freqs - lo) / (mid - lo)
        down = (hi - freqs) / (hi - mid)
        fb[m] = np.clip(np.minimum(up, down), 0.0, None)
    return fb


def pre_emphasis(x: np.ndarray) -> np.ndarray:
    y = x.copy()
    y[1:] = x[1:] - PRE * x[:-1]
    return y


def power_spectrogram(x: np.ndarray) -> np.ndarray:
    """(frames, 129) power |X_k|^2 / 256 of the pre-emphasised, Hamming-windowed frames."""
    fr = frames_of(pre_emphasis(x)) * np.hamming(FRAME)[None, :]
    spec = np.fft.rfft(fr, n=NFFT, axis=1)
    return (spec.real ** 2 + spec.imag ** 2) / NFFT


def log_mel(x: np.ndarray, bands: int) -> np.ndarray:
    return np.log(power_spectrogram(x) @ mel_filterbank(bands).T + LOG_FLOOR)


@functools.lru_cache(maxsize=8)
def dct_matrix(bands: int) -> np.ndarray:
    j = np.arange(1, N_CEPS + 1)[:, None]
    m = np.arange(bands)[None, :]
    return np.cos(np.pi * j * (m + 0.5) / bands)


def per_frame(x: np.ndarray, family: str, bands: int = 16) -> np.ndarray:
    """(frames, series) matrix of the family's per-frame values."""
    if family == "energy_zcr":
        s = frame_series(x)
        return np.stack([s["log_energy"], s["zcr"]], axis=1)
    if family == "logmel":
        return log_mel(x, bands)
    if family == "mfcc":
        return log_mel(x, bands) @ dct_matrix(bands).T
    raise ValueError(f"family must be one of {FAMILIES}, got {family!r}")


def slice_bounds(n_fr: int, k: int) -> list[tuple[int, int]]:
    if k not in SLICES:
        raise ValueError(f"time slices must be one of {SLICES}, got {k!r}")
    if n_fr < k:
        raise SpeechDataError("fewer frames than time slices")
    return [(s * n_fr // k, (s + 1) * n_fr // k) for s in range(k)]


def pool(mat: np.ndarray, k: int) -> np.ndarray:
    """Average each series inside k equal slices of the frames; returns the slice-major vector of length series x k (series fastest)."""
    return np.concatenate([mat[a:b].mean(axis=0) for a, b in slice_bounds(mat.shape[0], k)])


def clip_features(name: str, family: str, k: int, bands: int = 16) -> np.ndarray:
    return _clip_features(name, family, k, bands if family != "energy_zcr" else 16)


@functools.lru_cache(maxsize=20000)
def _clip_features(name: str, family: str, k: int, bands: int) -> np.ndarray:
    v = pool(per_frame(load_clip(name), family, bands), k)
    if not np.all(np.isfinite(v)):
        raise SpeechDataError(f"non-finite features for {name}")
    v.setflags(write=False)
    return v


def feature_dim(family: str, k: int, bands: int) -> int:
    return k * {"energy_zcr": 2, "logmel": bands, "mfcc": N_CEPS}[family]


def feature_names(family: str, k: int, bands: int) -> list[str]:
    series = {"energy_zcr": ["log energy", "zero-crossing rate"], "logmel": [f"mel band {m + 1}" for m in range(bands)], "mfcc": [f"cepstral coefficient {j}" for j in range(1, N_CEPS + 1)]}[family]
    return [f"{s}, slice {t + 1}/{k}" for t in range(k) for s in series]


# ================================================================ model ===================================================================================================
def validate_config(cfg: dict) -> dict:
    """A copy of `cfg` with defaults filled in, refusing values outside the documented lists."""
    if not isinstance(cfg, dict):
        raise ValueError("the configuration must be a dict")
    allowed = {"family", "slices", "bands", "standardise", "classifier", "k"}
    extra = set(cfg) - allowed
    if extra:
        raise ValueError(f"unknown configuration keys: {sorted(extra)}")
    out = {"family": cfg.get("family", "mfcc"), "slices": cfg.get("slices", 4), "bands": cfg.get("bands", 16), "standardise": cfg.get("standardise", True), "classifier": cfg.get("classifier", "centroid"),
           "k": cfg.get("k", 3)}
    if out["family"] not in FAMILIES:
        raise ValueError(f"family must be one of {FAMILIES}, got {out['family']!r}")
    if out["slices"] not in SLICES or isinstance(out["slices"], bool):
        raise ValueError(f"slices must be one of {SLICES}, got {out['slices']!r}")
    if out["bands"] not in BANDS or isinstance(out["bands"], bool):
        raise ValueError(f"bands must be one of {BANDS}, got {out['bands']!r}")
    if not isinstance(out["standardise"], bool):
        raise ValueError("standardise must be True or False")
    if out["classifier"] not in CLASSIFIERS:
        raise ValueError(f"classifier must be one of {CLASSIFIERS}, got {out['classifier']!r}")
    if out["k"] not in K_VALUES or isinstance(out["k"], bool):
        raise ValueError(f"k must be one of {K_VALUES}, got {out['k']!r}")
    return out


def _key(cfg: dict) -> tuple:
    c = validate_config(cfg)
    return (c["family"], c["slices"], c["bands"] if c["family"] != "energy_zcr" else 16, c["standardise"], c["classifier"], c["k"] if c["classifier"] == "knn" else 0)


@functools.lru_cache(maxsize=64)
def matrix(role: str, family: str, k: int, bands: int) -> np.ndarray:
    m = np.stack([clip_features(f["name"], family, k, bands) for f in clips(role)])
    m.setflags(write=False)
    return m


def labels(role: str) -> np.ndarray:
    return np.array([f["digit"] for f in clips(role)])


@functools.lru_cache(maxsize=64)
def fit_statistics(family: str, k: int, bands: int) -> tuple[np.ndarray, np.ndarray]:
    """Mean and standard deviation of the FIT clips only."""
    m = matrix("fit", family, k, bands)
    mean = m.mean(axis=0)
    std = m.std(axis=0)
    std = np.where(std < MIN_STD, 1.0, std)
    return mean, std


def design(role: str, cfg_key: tuple) -> np.ndarray:
    family, k, bands, standardise = cfg_key[0], cfg_key[1], cfg_key[2], cfg_key[3]
    m = matrix(role, family, k, bands)
    if standardise:
        mean, std = fit_statistics(family, k, bands)
        return (m - mean) / std
    return np.array(m)


def feature_matrix(cfg: dict, role: str) -> np.ndarray:
    """The model's input rows (after the optional standardisation, which uses the FIT clips only) for the clips of `role`."""
    return design(role, _key(cfg))


def centroids(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.stack([x[y == d].mean(axis=0) for d in DIGITS])


def predict_matrix(cfg: dict, role: str) -> dict:
    """Predictions for every clip of `role` under `cfg`, using only the FIT clips to build the model: {'pred', 'margin', 'scores' (distance to each centroid, or votes per digit)}."""
    key = _key(cfg)
    return _predict(key, role)


@functools.lru_cache(maxsize=128)
def _predict(key: tuple, role: str) -> dict:
    fit_x, fit_y = design("fit", key), labels("fit")
    x = design(role, key)
    classifier, k = key[4], key[5]
    n = len(x)
    pred = np.zeros(n, dtype=int)
    margin = np.zeros(n)
    scores = np.zeros((n, 10))
    if classifier == "centroid":
        cent = centroids(fit_x, fit_y)
        d = np.sqrt(((x[:, None, :] - cent[None, :, :]) ** 2).sum(axis=2))
        for i in range(n):
            order = sorted(DIGITS, key=lambda c: (d[i, c], c))
            pred[i] = order[0]
            margin[i] = d[i, order[1]] - d[i, order[0]]
        scores = d
    else:
        d = np.sqrt(((x[:, None, :] - fit_x[None, :, :]) ** 2).sum(axis=2))
        for i in range(n):
            nearest = sorted(range(len(fit_x)), key=lambda j: (d[i, j], j))[:k]
            votes = np.zeros(10)
            first = {}
            for rank, j in enumerate(nearest):
                votes[fit_y[j]] += 1
                first.setdefault(int(fit_y[j]), rank)
            top = max(votes)
            tied = [c for c in DIGITS if votes[c] == top]
            pred[i] = min(tied, key=lambda c: first[c])
            margin[i] = top / k
            scores[i] = votes
    for a in (pred, margin, scores):
        a.setflags(write=False)
    return {"pred": pred, "margin": margin, "scores": scores}


def evaluate(cfg: dict, role: str) -> dict:
    p = predict_matrix(cfg, role)
    y = labels(role)
    conf = np.zeros((10, 10), dtype=int)
    for t, q in zip(y, p["pred"]):
        conf[t, q] += 1
    support = conf.sum(axis=1)
    recall = [float(conf[d, d] / support[d]) if support[d] else float("nan") for d in DIGITS]
    return {"correct": int((p["pred"] == y).sum()), "n": len(y), "confusion": conf.tolist(), "recall": recall, "pred": p["pred"].tolist(), "margin": p["margin"].tolist()}


# ================================================================ the fixed comparison and the answer keys ======================================================================
CONFIGS = {
    "A": {"family": "energy_zcr", "slices": 4, "standardise": True, "classifier": "centroid"},
    "B": {"family": "logmel", "slices": 4, "bands": 16, "standardise": True, "classifier": "centroid"},
    "C": {"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "centroid"},
    "D": {"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "knn", "k": 3},
    "E": {"family": "mfcc", "slices": 4, "bands": 16, "standardise": False, "classifier": "centroid"},
    "F": {"family": "mfcc", "slices": 6, "bands": 24, "standardise": True, "classifier": "knn", "k": 3},
}
CONFIG_TEXT = {
    "A": "A: frame energy and zero crossings, 4 time slices, nearest centroid, standardised",
    "B": "B: log mel energies (16 bands), 4 slices, nearest centroid, standardised",
    "C": "C: cepstral coefficients (16 bands), 4 slices, nearest centroid, standardised",
    "D": "D: cepstral coefficients (16 bands), 4 slices, 3 nearest neighbours, standardised",
    "E": "E: cepstral coefficients (16 bands), 4 slices, nearest centroid, NOT standardised",
    "F": "F: cepstral coefficients (24 bands), 6 slices, 3 nearest neighbours, standardised",
}
FIXED_CLIP = "5_theo_10.wav"
SELECT_RULE = "highest validation accuracy; ties go to the configuration with fewer features, then to the one listed first"


def config_dim(name: str) -> int:
    c = validate_config(CONFIGS[name])
    return feature_dim(c["family"], c["slices"], c["bands"] if c["family"] != "energy_zcr" else 16)


def validation_table() -> list[dict]:
    rows = []
    for name, cfg in CONFIGS.items():
        ev = evaluate(cfg, "validation")
        rows.append({"name": name, "text": CONFIG_TEXT[name], "dim": config_dim(name), "correct": ev["correct"], "n": ev["n"]})
    return rows


def select_config() -> str:
    best = None
    for r in validation_table():
        if best is None or r["correct"] > best["correct"] or (r["correct"] == best["correct"] and r["dim"] < best["dim"]):
            best = r
    return best["name"]


def worst_digit(name: str) -> int:
    ev = evaluate(CONFIGS[name], "validation")
    rec = ev["recall"]
    low = min(rec)
    return next(d for d in DIGITS if rec[d] == low)


def answer_keys() -> dict[str, Any]:
    """Every result-dependent key of the speech gate, recomputed from the recordings (validation clips only; the test clips never enter a key)."""
    table = {r["name"]: r for r in validation_table()}
    best = select_config()
    return {"val_A": table["A"]["correct"], "val_C": table["C"]["correct"], "std_gain": table["C"]["correct"] - table["E"]["correct"], "best": best, "best_val": table[best]["correct"],
            "worst_digit": worst_digit(best), "fixed_frames": n_frames(entry(FIXED_CLIP)["frames"]), "table": table}


# ================================================================ the speaker-disjoint comparison (CC15-M7-B2) =================================================================
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def speaker_table() -> list[dict]:
    """Per speaker and role: clip counts (the split is part of the evidence the learner is asked to read)."""
    rows = []
    for sp in sorted({f["speaker"] for f in manifest()["files"]}):
        row = {"speaker": sp, "metadata": manifest()["speaker_metadata"].get(sp, "")}
        for r in ALL_ROLES:
            row[r] = sum(1 for f in manifest()["files"] if f["speaker"] == sp and f["role"] == r)
        rows.append(row)
    return rows


def speaker_sets() -> dict[str, set]:
    return {r: {f["speaker"] for f in manifest()["files"] if f["role"] == r} for r in ALL_ROLES}


def per_speaker(cfg: dict, role: str) -> list[dict]:
    """Correct clips of each speaker of `role` under `cfg` (the model is built from the fitting clips only)."""
    ev = evaluate(cfg, role)
    rows = []
    for sp in sorted({f["speaker"] for f in clips(role)}):
        idx = [i for i, f in enumerate(clips(role)) if f["speaker"] == sp]
        rows.append({"speaker": sp, "correct": sum(1 for i in idx if ev["pred"][i] == clips(role)[i]["digit"]), "n": len(idx)})
    return rows


def speaker_answer_keys() -> dict[str, float]:
    """The numeric keys of the speaker-comparison gate: facts of the split read from the manifest. No key reads a recognition result of any clip."""
    sets = speaker_sets()
    n_new = len(clips(SPEAKER_ROLE))
    per_digit = {sum(1 for f in clips(SPEAKER_ROLE) if f["digit"] == d) for d in DIGITS}
    assert len(per_digit) == 1
    return {"overlap_record": float(len(sets["fit"] & sets["test"])), "overlap_new": float(len(sets["fit"] & sets[SPEAKER_ROLE])), "new_clips": float(n_new), "new_per_digit": float(per_digit.pop()),
            "new_speakers": float(len(sets[SPEAKER_ROLE]))}


def compare_modes(name: str | None = None, cfg: dict | None = None) -> dict:
    """Both evaluations of one configuration (the one the frozen selection rule picks unless `cfg` is given): the recording-split test and the unseen-speaker test, with intervals."""
    name = name or select_config()
    cfg = cfg or CONFIGS[name]
    out = {"name": name}
    for label, role in (("record", "test"), ("speaker", SPEAKER_ROLE)):
        ev = evaluate(cfg, role)
        ev["wilson"] = wilson(ev["correct"], ev["n"])
        ev["per_speaker"] = per_speaker(cfg, role)
        out[label] = ev
    out["validation"] = evaluate(cfg, "validation")
    return out
