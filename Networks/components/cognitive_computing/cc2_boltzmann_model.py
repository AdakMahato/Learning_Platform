"""Cognitive Computing Arc 2 - the pure Boltzmann engine for tiny binary energy-based models (no Streamlit, no Plotly).

Conventions:
  * Units are binary {0, 1}; state strings list units in order (for the teaching model: "v1 v2 h" -> "011").
  * E(x) = -sum_{i<j} w_ij x_i x_j - sum_i b_i x_i      (symmetric weights, zero diagonal).
  * T is a strictly positive, DIMENSIONLESS model control (k_B = 1); it is not degrees Celsius.
  * P(x) = exp(-E(x)/T) / Z,  Z = sum_x exp(-E(x)/T).   Normalisation shifts energies by their minimum before exponentiating.
  * Conditional: P(x_i = 1 | others) = sigmoid(h_i / T),  h_i = b_i + sum_{j != i} w_ij x_j.
  * Exact enumeration gives THE probabilities; a finite seeded Gibbs sample gives frequencies that need not equal them.
The hand-set teaching parameters are illustrative; nothing here is trained.
"""

from __future__ import annotations

import itertools
import math
import random
from typing import Sequence

MAX_UNITS = 6                  # exact enumeration is refused above this (2**6 = 64 states)
T_MIN, T_MAX = 0.05, 100.0
PARAM_MAX = 10.0               # |w| and |b| bound
MAX_SAMPLES = 5000
MAX_BURN_IN = 1000
MAX_THIN = 20
MAX_TOTAL_SWEEPS = 25_000

State = tuple


class BoltzmannError(ValueError):
    """Raised for malformed states, parameters, temperatures or sampler settings."""


# --- the canonical teaching model ----------------------------------------------------------------------------------------------------------------

UNITS = ("v1", "v2", "h")
CANON_W = ((0.0, 0.6, 1.0),
           (0.6, 0.0, -0.4),
           (1.0, -0.4, 0.0))
CANON_B = (-0.2, 0.1, 0.3)
CANON_SEED, CANON_SAMPLES = 42, 500


# --- validation -----------------------------------------------------------------------------------------------------------------------------------

def validate_params(W: Sequence[Sequence], b: Sequence) -> tuple[tuple, tuple]:
    try:
        rows = tuple(tuple(float(x) for x in r) for r in W)
        bias = tuple(float(x) for x in b)
    except (TypeError, ValueError) as e:
        raise BoltzmannError("weights and biases must be numbers") from e
    n = len(rows)
    if not 1 <= n <= MAX_UNITS or any(len(r) != n for r in rows) or len(bias) != n:
        raise BoltzmannError(f"expected a square weight matrix and a bias per unit (1 to {MAX_UNITS} units)")
    if not all(math.isfinite(x) and abs(x) <= PARAM_MAX for r in rows for x in r) or not all(math.isfinite(x) and abs(x) <= PARAM_MAX for x in bias):
        raise BoltzmannError(f"every weight and bias must be finite with magnitude at most {PARAM_MAX:g}")
    if any(rows[i][j] != rows[j][i] for i in range(n) for j in range(i)) or any(rows[i][i] != 0.0 for i in range(n)):
        raise BoltzmannError("weights must be symmetric with a zero diagonal")
    return rows, bias


def validate_state(x: Sequence, n: int | None = None) -> State:
    if isinstance(x, (str, bytes)) or not hasattr(x, "__len__") or len(x) == 0:
        raise BoltzmannError("a state must be a non-empty sequence of 0/1 values")
    out = []
    for v in x:
        if isinstance(v, bool) or v not in (0, 1):
            raise BoltzmannError(f"binary states may contain only 0 and 1 (got {v!r})")
        out.append(int(v))
    if n is not None and len(out) != n:
        raise BoltzmannError(f"expected {n} units, got {len(out)}")
    return tuple(out)


def validate_temperature(T: float) -> float:
    if isinstance(T, bool) or not isinstance(T, (int, float)) or not math.isfinite(T) or not T_MIN <= T <= T_MAX:
        raise BoltzmannError(f"temperature must be a finite number in [{T_MIN:g}, {T_MAX:g}] (it is dimensionless and strictly positive)")
    return float(T)


def label(x: Sequence) -> str:
    return "".join(str(v) for v in x)


def enumerate_states(n: int) -> list[State]:
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_UNITS:
        raise BoltzmannError(f"exact enumeration is limited to 1..{MAX_UNITS} units")
    return [tuple(s) for s in itertools.product((0, 1), repeat=n)]


# --- energy -------------------------------------------------------------------------------------------------------------------------------------------

def energy_terms(x: Sequence, W: Sequence[Sequence] = CANON_W, b: Sequence = CANON_B) -> list[dict]:
    """Every contribution to E(x): '-w_ij x_i x_j' for each pair and '-b_i x_i' for each unit (zero terms are kept so the table is complete)."""
    W, b = validate_params(W, b)
    x = validate_state(x, len(W))
    rows = [{"kind": "pair", "i": i + 1, "j": j + 1, "weight": W[i][j], "term": -W[i][j] * x[i] * x[j]} for i in range(len(W)) for j in range(i + 1, len(W))]
    rows += [{"kind": "bias", "i": i + 1, "bias": b[i], "term": -b[i] * x[i]} for i in range(len(W))]
    return rows


def energy(x: Sequence, W: Sequence[Sequence] = CANON_W, b: Sequence = CANON_B) -> float:
    return sum(t["term"] for t in energy_terms(x, W, b))


# --- exact distribution --------------------------------------------------------------------------------------------------------------------------

def sigmoid(z: float) -> float:
    """Numerically stable logistic function."""
    if not math.isfinite(z):
        raise BoltzmannError("sigmoid input must be finite")
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def normalize_energies(energies: Sequence[float], T: float) -> dict:
    """Boltzmann weights q = exp(-E/T), partition function Z and probabilities for ANY short list of energies.
    P is computed from minimum-shifted exponents so it stays finite; q and Z are reported only when exp() would not overflow."""
    T = validate_temperature(T)
    E = [float(e) for e in energies]
    if not E or len(E) > 2 ** MAX_UNITS or not all(math.isfinite(e) for e in E):
        raise BoltzmannError("energies must be a short list of finite numbers")
    emin = min(E)
    shifted = [math.exp(-(e - emin) / T) for e in E]
    zs = sum(shifted)
    P = [v / zs for v in shifted]
    fits = all(-e / T < 700 for e in E) and -emin / T + math.log(zs) < 700
    q = [math.exp(-e / T) for e in E] if fits else None
    return {"T": T, "energies": E, "q": q, "Z": math.exp(-emin / T) * zs if fits else None, "log_Z": -emin / T + math.log(zs), "P": P}


def distribution(W: Sequence[Sequence] = CANON_W, b: Sequence = CANON_B, T: float = 1.0) -> dict:
    W, b = validate_params(W, b)
    states = enumerate_states(len(W))
    d = normalize_energies([energy(s, W, b) for s in states], T)
    d.update({"states": states, "labels": [label(s) for s in states]})
    return d


def probability_of(state: Sequence, W=CANON_W, b=CANON_B, T: float = 1.0) -> float:
    d = distribution(W, b, T)
    return d["P"][d["labels"].index(label(validate_state(state, len(d["states"][0]))))]


def marginal(d: dict, units: Sequence[int]) -> dict:
    """Sum the joint probability over the units NOT listed (units are 1-indexed). Hidden values are summed over, never assumed 0."""
    n = len(d["states"][0])
    keep = [u - 1 for u in units]
    if not keep or any(not 0 <= k < n for k in keep) or len(set(keep)) != len(keep):
        raise BoltzmannError("choose distinct unit numbers within the model")
    out: dict[str, float] = {}
    for s, p in zip(d["states"], d["P"]):
        key = "".join(str(s[k]) for k in keep)
        out[key] = out.get(key, 0.0) + p
    return out


# --- conditional probability and Gibbs sampling --------------------------------------------------------------------------------------------------------

def local_field(unit: int, x: Sequence, W=CANON_W, b=CANON_B) -> float:
    W, b = validate_params(W, b)
    x = validate_state(x, len(W))
    if isinstance(unit, bool) or not isinstance(unit, int) or not 1 <= unit <= len(W):
        raise BoltzmannError("unit out of range")
    i = unit - 1
    return b[i] + sum(W[i][j] * x[j] for j in range(len(W)) if j != i)


def conditional_one(unit: int, x: Sequence, W=CANON_W, b=CANON_B, T: float = 1.0) -> dict:
    """P(x_unit = 1 | the other units as in `x`) = sigmoid(h/T); x[unit-1] itself is ignored."""
    T = validate_temperature(T)
    h = local_field(unit, x, W, b)
    return {"unit": unit, "field": h, "T": T, "p_one": sigmoid(h / T)}


def gibbs_sample(W=CANON_W, b=CANON_B, T: float = 1.0, seed: int = CANON_SEED, n_samples: int = CANON_SAMPLES, init: Sequence | None = None,
                 order: Sequence[int] | None = None, burn_in: int = 0, thin: int = 1) -> dict:
    """A local seeded chain. Each sweep updates every unit once, in `order`, sampling x_i = 1 with probability sigmoid(h_i / T).
    One SAMPLE is the state after a sweep (kept after `burn_in` sweeps, every `thin`-th sweep). Same arguments -> identical samples."""
    W, b = validate_params(W, b)
    T = validate_temperature(T)
    n = len(W)
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2**31 - 1:
        raise BoltzmannError("seed must be an integer in [0, 2**31 - 1]")
    for name, v, hi, lo in (("n_samples", n_samples, MAX_SAMPLES, 1), ("burn_in", burn_in, MAX_BURN_IN, 0), ("thin", thin, MAX_THIN, 1)):
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise BoltzmannError(f"{name} must be an integer in [{lo}, {hi}]")
    if burn_in + n_samples * thin > MAX_TOTAL_SWEEPS:
        raise BoltzmannError("the requested chain is too long")
    order = tuple(order) if order is not None else tuple(range(1, n + 1))
    if sorted(order) != list(range(1, n + 1)):
        raise BoltzmannError("an update order must list every unit exactly once")
    x = validate_state(init, n) if init is not None else (0,) * n
    rng = random.Random(seed)                                   # local RNG: no global seeding, no import-time state
    samples, energies = [], []
    for sweep in range(1, burn_in + n_samples * thin + 1):
        for u in order:
            p = sigmoid(local_field(u, x, W, b) / T)
            v = 1 if rng.random() < p else 0
            x = x[:u - 1] + (v,) + x[u:]
        if sweep > burn_in and (sweep - burn_in) % thin == 0:
            samples.append(x)
            energies.append(energy(x, W, b))
    return {"samples": samples, "energies": energies, "seed": seed, "T": T, "n_samples": n_samples, "burn_in": burn_in, "thin": thin,
            "order": order, "init": validate_state(init, n) if init is not None else (0,) * n}


def sampling_summary(samples: Sequence[Sequence], exact: dict) -> dict:
    """Empirical frequencies computed from the actual samples, next to the exact probabilities (never substituted for them)."""
    labels = exact["labels"]
    counts = {lab: 0 for lab in labels}
    for s in samples:
        lab = label(validate_state(s, len(exact["states"][0])))
        counts[lab] += 1
    total = len(samples)
    if total == 0:
        raise BoltzmannError("no samples to summarise")
    freq = {lab: counts[lab] / total for lab in labels}
    exactp = dict(zip(labels, exact["P"]))
    diff = {lab: freq[lab] - exactp[lab] for lab in labels}
    return {"labels": list(labels), "counts": counts, "total": total, "freq": freq, "exact": exactp, "diff": diff,
            "max_abs_diff": max(abs(v) for v in diff.values())}


def cooling_run(W=CANON_W, b=CANON_B, temps: Sequence[float] = (3.0, 2.0, 1.0, 0.5), sweeps_per_temp: int = 200, seed: int = CANON_SEED) -> dict:
    """A simple temperature schedule: the chain continues from stage to stage while T is lowered. Illustrative sampling intuition only -
    no guarantee of reaching a global minimum."""
    if not 1 <= len(temps) <= 8 or not 1 <= sweeps_per_temp <= 1000:
        raise BoltzmannError("1 to 8 temperatures and 1 to 1000 sweeps per temperature")
    W, b = validate_params(W, b)
    x = (0,) * len(W)
    stages = []
    for k, T in enumerate(temps):
        run = gibbs_sample(W, b, T, seed + k, sweeps_per_temp, init=x)
        x = run["samples"][-1]
        mean_e = sum(run["energies"]) / len(run["energies"])
        stages.append({"T": float(T), "final_state": x, "mean_energy": mean_e, "final_energy": energy(x, W, b)})
    return {"stages": stages}
