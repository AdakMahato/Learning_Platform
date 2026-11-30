"""Lab bench, CLO3 spiking classifier (CC7-M7): the temporal-order task, a LIF simulation of the sensor neurons, two hand-set codes, the held-out metrics and the Wilson interval.
Pure engine (no Streamlit, no NengoDL, no TensorFlow). The NengoDL training itself happens in `labs/nengodl/snn_temporal_order.py` in the optional Python 3.10 environment; the app only
simulates what can be computed by hand and recomputes every metric from the predictions in a submitted result.

The task. A pump station has two sensors, V (vibration) and T (temperature). Each delivers one rectangular current pulse of 20 ms. Class 0 ("bearing fault"): V first (about 15 ms), T later
(about 55 ms). Class 1 ("seal leak"): T first, V later. Both classes deliver the same two pulses (same length, same amplitude range, 90-110 % of nominal); only the ORDER differs, so the total number
of input spikes does not depend on the class and a spike count cannot separate them. 96 cases, case i has class i % 2; the 24 test cases are the ids with i % 8 in (1, 2), the other 72 train.

LIF convention (nengo's, one step = 1 ms): per step  v <- v + (J - v) x (1 - exp(-delta / tau_rc))  where delta = dt unless the neuron is refractory; a spike occurs when v > 1; then v = 0
and the neuron is refractory for tau_ref plus the interpolated overshoot time. tau_rc = 20 ms, tau_ref = 2 ms. For a constant current J > 1 starting from v = 0, v after n steps is J (1 - a^n)
with a = exp(-dt / tau_rc), so the first spike is at the smallest n with J (1 - a^n) > 1."""

from __future__ import annotations

import functools
import hashlib
import math
import random

SCHEMA = "ccbench.snn.v1"
LAB_ID = "cc7_snn_temporal_order"
TASK_ID = "temporal_order_v1"
N_CASES, STEPS, PULSE = 96, 100, 20
TEST_MOD, TEST_RESIDUES = 8, (1, 2)
DT, TAU_RC, TAU_REF = 0.001, 0.02, 0.002
CODES = ("rate", "latency")
NO_SPIKE = STEPS                                           # first-spike time of a neuron that never fires (cap)
UNIVERSAL_NOTE = ("Synthetic teaching task (96 cases, 24 held out). Two sensors, two pulses; only their order differs. A tiny single split cannot establish how a spiking network would "
                  "perform on a real station.")


def make_cases(seed: int = 3) -> list[dict]:
    rnd = random.Random(seed)
    cases = []
    for i in range(N_CASES):
        first = 15 + int(rnd.random() * 9) - 4
        second = 55 + int(rnd.random() * 9) - 4
        a1 = 90 + int(rnd.random() * 21)
        a2 = 90 + int(rnd.random() * 21)
        label = i % 2
        v_on, t_on, v_amp, t_amp = (first, second, a1, a2) if label == 0 else (second, first, a2, a1)
        cases.append({"id": i, "label": label, "v_on": v_on, "t_on": t_on, "v_amp": v_amp, "t_amp": t_amp})
    return cases


def split_ids() -> tuple[list[int], list[int]]:
    test = [i for i in range(N_CASES) if i % TEST_MOD in TEST_RESIDUES]
    train = [i for i in range(N_CASES) if i not in set(test)]
    return train, test


def fixture_sha256(cases: list[dict]) -> str:
    text = ";".join(f"{c['id']},{c['label']},{c['v_on']},{c['t_on']},{c['v_amp']},{c['t_amp']}" for c in cases)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


@functools.lru_cache(maxsize=None)
def _cases(seed: int) -> tuple[dict, ...]:
    return tuple(make_cases(seed))


def case(i: int, seed: int = 3) -> dict:
    return _cases(seed)[i]


def test_labels(seed: int = 3) -> dict[int, int]:
    return {i: _cases(seed)[i]["label"] for i in split_ids()[1]}


def pulses(c: dict, gain: float) -> tuple[list[float], list[float]]:
    """The two input currents (V, T), one value per 1 ms step: gain x percent / 100 inside the pulse, else 0."""
    v = [gain * c["v_amp"] / 100 if c["v_on"] <= t < c["v_on"] + PULSE else 0.0 for t in range(STEPS)]
    s = [gain * c["t_amp"] / 100 if c["t_on"] <= t < c["t_on"] + PULSE else 0.0 for t in range(STEPS)]
    return v, s


def lif_run(current: list[float], tau_rc: float = TAU_RC, tau_ref: float = TAU_REF, dt: float = DT) -> dict:
    """Simulate one LIF neuron (nengo's step). Returns the membrane trace after each step (before a reset is shown as the value that crossed 1) and the spike steps."""
    v, refractory = 0.0, 0.0
    trace, spikes = [], []
    for step, J in enumerate(current):
        refractory -= dt
        delta = min(max(dt - refractory, 0.0), dt)
        v -= (J - v) * math.expm1(-delta / tau_rc)
        if v < 0:
            v = 0.0
        trace.append(v)
        if v > 1.0:
            spikes.append(step)
            t_spike = dt + tau_rc * math.log1p(-(v - 1.0) / (J - 1.0)) if J > 1.0 else dt
            refractory = tau_ref + t_spike
            v = 0.0
    return {"v": trace, "spikes": spikes}


def v_after(J: float, n: int, tau_rc: float = TAU_RC, dt: float = DT) -> float:
    """Membrane value after n steps of a constant current J from rest, before any spike: J (1 - a^n), a = exp(-dt / tau_rc)."""
    return J * (1.0 - math.exp(-dt / tau_rc) ** n)


def first_spike_step(J: float, tau_rc: float = TAU_RC, dt: float = DT) -> int | None:
    """Smallest n (steps from the start of a constant current J) with J (1 - a^n) > 1; None if J <= 1 (the neuron never fires)."""
    if J <= 1.0:
        return None
    a = math.exp(-dt / tau_rc)
    n = 1
    while J * (1.0 - a ** n) <= 1.0:
        n += 1
    return n


@functools.lru_cache(maxsize=None)
def encode_case(i: int, gain: float, seed: int = 3) -> dict:
    """Spike trains of the two sensor neurons for one case (each neuron is driven directly by its sensor's current)."""
    cv, ct = pulses(_cases(seed)[i], gain)
    rv, rt = lif_run(cv), lif_run(ct)
    return {"current_v": cv, "current_t": ct, "trace_v": rv["v"], "trace_t": rt["v"], "spikes_v": rv["spikes"], "spikes_t": rt["spikes"]}


def features(i: int, gain: float, code: str, seed: int = 3) -> tuple[float, ...]:
    if code not in CODES:
        raise ValueError(f"code must be one of {CODES}, got {code!r}")
    e = encode_case(i, gain, seed)
    if code == "rate":
        return (float(len(e["spikes_v"])), float(len(e["spikes_t"])))
    fv = e["spikes_v"][0] if e["spikes_v"] else NO_SPIKE
    ft = e["spikes_t"][0] if e["spikes_t"] else NO_SPIKE
    return (float(fv - ft),)                                # first-spike time of V minus first-spike time of T (ms): negative when V comes first


def centroids(gain: float, code: str, seed: int = 3) -> dict[int, tuple[float, ...]]:
    train = split_ids()[0]
    out = {}
    for label in (0, 1):
        rows = [features(i, gain, code, seed) for i in train if _cases(seed)[i]["label"] == label]
        out[label] = tuple(sum(r[k] for r in rows) / len(rows) for k in range(len(rows[0])))
    return out


def classify(feat: tuple[float, ...], cents: dict[int, tuple[float, ...]]) -> int:
    d0 = sum((a - b) ** 2 for a, b in zip(feat, cents[0]))
    d1 = sum((a - b) ** 2 for a, b in zip(feat, cents[1]))
    return 1 if d1 < d0 else 0                              # a tie goes to class 0


def train_accuracy(gain: float, code: str, seed: int = 3) -> dict:
    """Nearest-centroid classifier on the 72 TRAINING cases only (centroids and accuracy both on training cases: this is not a held-out result)."""
    cents = centroids(gain, code, seed)
    train = split_ids()[0]
    pred = {i: classify(features(i, gain, code, seed), cents) for i in train}
    correct = sum(pred[i] == _cases(seed)[i]["label"] for i in train)
    return {"correct": correct, "n": len(train), "accuracy": correct / len(train), "centroids": cents, "silent": sum(1 for i in train if not encode_case(i, gain, seed)["spikes_v"] and not encode_case(i, gain, seed)["spikes_t"])}


# --- held-out metrics, recomputed from predictions -------------------------------------------------------------------------------------------------------------
def confusion(preds: dict[int, int], labels: dict[int, int]) -> list[list[int]]:
    c = [[0, 0], [0, 0]]
    for i, p in preds.items():
        c[labels[i]][p] += 1
    return c


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n and n > 0")
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def summarise(preds: dict[int, int], margins: dict[int, float], labels: dict[int, int]) -> dict:
    c = confusion(preds, labels)
    n = sum(map(sum, c))
    correct = c[0][0] + c[1][1]
    rec0 = c[0][0] / max(1, c[0][0] + c[0][1])
    rec1 = c[1][1] / max(1, c[1][0] + c[1][1])
    toward_true = [(margins[i] if labels[i] == 1 else -margins[i]) for i in preds]
    lo, hi = wilson(correct, n)
    return {"n": n, "correct": correct, "accuracy": correct / n, "confusion": c, "recall": (rec0, rec1), "balanced_accuracy": (rec0 + rec1) / 2, "mean_margin": sum(toward_true) / len(toward_true),
            "wilson": (lo, hi)}
