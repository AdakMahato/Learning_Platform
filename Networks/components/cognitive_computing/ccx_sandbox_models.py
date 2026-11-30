"""Pure models behind the Cognitive Computing Sandbox tools (Concepts/Sandbox completion). No Streamlit, no heavy import, no randomness, no I/O, no storage:
every function is a small deterministic calculation on bounded, validated inputs. Teaching fixtures are synthetic and labelled as such by the pages.
Conventions follow the course: LIF uses v_pre = alpha*v_prev + (1-alpha)*I with equality firing and reset to 0 (cc7_model); Hopfield uses +/-1 states, w_ij = (1/N) sum xi_i xi_j with a zero diagonal."""

from __future__ import annotations

import math
from typing import Any, Sequence


def _finite(name: str, x: Any) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {x!r}") from None
    if not math.isfinite(v):
        raise ValueError(f"{name} must be finite, got {x!r}")
    return v


def _bounded(name: str, x: Any, lo: float, hi: float) -> float:
    v = _finite(name, x)
    if not lo <= v <= hi:
        raise ValueError(f"{name} must be between {lo:g} and {hi:g}, got {v:g}")
    return v


def _int_in(name: str, x: Any, lo: int, hi: int) -> int:
    v = _finite(name, x)
    if v != int(v) or not lo <= int(v) <= hi:
        raise ValueError(f"{name} must be a whole number between {lo} and {hi}, got {x!r}")
    return int(v)


# --------------------------------------------------------------------------------------------------------------------------------------------------------------
# 1. Decision threshold (Arc 0): a rule over a fixed synthetic temperature record with a known fault window
# --------------------------------------------------------------------------------------------------------------------------------------------------------------
THRESHOLD_SERIES: tuple[float, ...] = (30.0, 30.4, 29.8, 35.2, 30.1, 30.3, 29.9, 30.5, 32.0, 34.1, 36.5, 38.0, 37.2, 35.6, 31.0, 30.2, 29.9, 30.1, 30.4, 30.0)
THRESHOLD_FAULT_WINDOW: tuple[int, int] = (8, 13)          # inclusive indices of the readings that truly belong to the fault
THRESHOLD_PRESETS = {"Low threshold (30.5 deg C)": (30.5, 1), "Baseline rule (35 deg C)": (35.0, 1), "Baseline + persistence (35 deg C, 2 in a row)": (35.0, 2), "High threshold (38 deg C)": (38.0, 1)}


def decision_threshold(threshold: float, persistence: int = 1) -> dict[str, Any]:
    """Alarm at index i iff the last `persistence` readings are all >= threshold. Counts are per reading against the known fault window; delay is the number of readings from the start of the fault to the first alarm inside it (None if never)."""
    th = _bounded("threshold", threshold, 28.0, 40.0)
    k = _int_in("persistence", persistence, 1, 5)
    s, (a, b) = THRESHOLD_SERIES, THRESHOLD_FAULT_WINDOW
    alarms = [i for i in range(len(s)) if i >= k - 1 and all(s[j] >= th for j in range(i - k + 1, i + 1))]
    inside = [i for i in alarms if a <= i <= b]
    tp, fp = len(inside), len(alarms) - len(inside)
    fn = (b - a + 1) - tp
    tn = len(s) - (b - a + 1) - fp
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn)
    delay = (inside[0] - a) if inside else None
    return {"threshold": th, "persistence": k, "alarms": alarms, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "delay": delay,
            "series": list(s), "fault_window": [a, b]}


# --------------------------------------------------------------------------------------------------------------------------------------------------------------
# 2. Hopfield memory (Arc 2): 8 bipolar units, two stored patterns that are orthogonal
# --------------------------------------------------------------------------------------------------------------------------------------------------------------
HOPFIELD_PATTERNS: dict[str, tuple[int, ...]] = {"A": (1, 1, 1, 1, -1, -1, -1, -1), "B": (1, -1, 1, -1, 1, -1, 1, -1)}


def hopfield_weights(stored: Sequence[str]) -> list[list[float]]:
    pats = [HOPFIELD_PATTERNS[k] for k in stored]
    n = 8
    return [[0.0 if i == j else sum(p[i] * p[j] for p in pats) / n for j in range(n)] for i in range(n)]


def hopfield_energy(w: list[list[float]], s: Sequence[int]) -> float:
    n = len(s)
    return -sum(w[i][j] * s[i] * s[j] for i in range(n) for j in range(i + 1, n))


def hopfield_recall(stored: Sequence[str], target: str, flipped: Sequence[int], max_sweeps: int = 10) -> dict[str, Any]:
    """Cue = the `target` pattern with the listed unit indices flipped. Asynchronous updates in the fixed order 0..7: s_i <- sign(h_i) with h_i = sum_j w_ij s_j, keeping s_i when h_i == 0. A sweep that changes nothing ends the run."""
    stored = list(stored)
    if not stored or any(k not in HOPFIELD_PATTERNS for k in stored):
        raise ValueError("store at least one of the patterns A and B")
    if target not in stored:
        raise ValueError(f"the cue is built from pattern {target}, which is not stored")
    fl = sorted({_int_in("flipped unit", i, 0, 7) for i in flipped})
    sweeps_cap = _int_in("max_sweeps", max_sweeps, 1, 20)
    w = hopfield_weights(stored)
    s = [(-v if i in fl else v) for i, v in enumerate(HOPFIELD_PATTERNS[target])]
    trace = [{"sweep": 0, "state": list(s), "energy": hopfield_energy(w, s)}]
    sweeps = 0
    for sweep in range(1, sweeps_cap + 1):
        changed = False
        for i in range(8):
            h = sum(w[i][j] * s[j] for j in range(8))
            new = s[i] if h == 0 else (1 if h > 0 else -1)
            if new != s[i]:
                s[i] = new; changed = True
        trace.append({"sweep": sweep, "state": list(s), "energy": hopfield_energy(w, s)})
        sweeps = sweep
        if not changed:
            break
    final = tuple(s)
    match = {k: sum(a != b for a, b in zip(final, HOPFIELD_PATTERNS[k])) for k in HOPFIELD_PATTERNS}
    inverse = {k: sum(a != -b for a, b in zip(final, HOPFIELD_PATTERNS[k])) for k in HOPFIELD_PATTERNS}
    if any(d == 0 for k, d in match.items() if k in stored):
        verdict = "a stored pattern " + next(k for k, d in match.items() if d == 0 and k in stored)
    elif any(d == 0 for k, d in inverse.items() if k in stored):
        verdict = "the inverse of stored pattern " + next(k for k, d in inverse.items() if d == 0 and k in stored)
    else:
        verdict = "a spurious state: neither a stored pattern nor its inverse"
    return {"weights": w, "cue": trace[0]["state"], "trace": trace, "final": list(final), "sweeps": sweeps, "hamming_to": match, "verdict": verdict, "flipped": fl,
            "target": target, "stored": stored, "e_target": hopfield_energy(w, HOPFIELD_PATTERNS[target])}


# --------------------------------------------------------------------------------------------------------------------------------------------------------------
# 3. Gradient descent on one parameter (Arc 5): L(theta) = 0.5 * a * (theta - c)^2
# --------------------------------------------------------------------------------------------------------------------------------------------------------------
def gradient_descent(eta: float, a: float = 2.0, c: float = 3.0, theta0: float = 0.0, steps: int = 12) -> dict[str, Any]:
    eta = _bounded("learning rate", eta, 0.001, 1.5)
    a = _bounded("curvature a", a, 0.5, 4.0)
    c = _bounded("minimum c", c, -5.0, 5.0)
    theta0 = _bounded("start", theta0, -10.0, 10.0)
    steps = _int_in("steps", steps, 1, 40)
    rows, th = [], theta0
    for t in range(steps + 1):
        g = a * (th - c)
        rows.append({"t": t, "theta": th, "loss": 0.5 * a * (th - c) ** 2, "gradient": g})
        th = th - eta * g
    factor = 1 - eta * a
    kind = "converges monotonically" if 0 <= factor < 1 else ("converges, but overshoots and oscillates around the minimum" if -1 < factor < 0 else ("neither converges nor diverges: it oscillates forever" if factor == -1 else "diverges: every step lands further from the minimum"))
    return {"eta": eta, "a": a, "c": c, "theta0": theta0, "rows": rows, "factor": factor, "kind": kind, "stable_eta_limit": 2.0 / a}


# --------------------------------------------------------------------------------------------------------------------------------------------------------------
# 4. Recurrent gradient (Arcs 3 and 6): h_t = tanh(w h_{t-1} + u x_t), x_1 = 1 and 0 afterwards (an impulse), h_0 = 0
# --------------------------------------------------------------------------------------------------------------------------------------------------------------
def recurrent_gradient(w: float, u: float = 1.0, steps: int = 10) -> dict[str, Any]:
    w = _bounded("recurrent weight w", w, -1.5, 1.5)
    u = _bounded("input weight u", u, 0.2, 2.0)
    T = _int_in("steps T", steps, 2, 30)
    h = [0.0]
    for t in range(1, T + 1):
        h.append(math.tanh(w * h[-1] + (u if t == 1 else 0.0)))
    # dh_t/dh_{t-1} = w * (1 - h_t^2); the sensitivity of the last state to the first one is their product over t = 2..T
    factors = [w * (1 - h[t] ** 2) for t in range(2, T + 1)]
    product = 1.0
    for f in factors:
        product *= f
    mag = abs(product)
    kind = "vanishes (the first input is forgotten)" if mag < 0.01 else ("explodes (training would be unstable)" if mag > 100 else "stays usable")
    return {"w": w, "u": u, "T": T, "h": h, "factors": factors, "product": product, "magnitude": mag, "kind": kind}


# --------------------------------------------------------------------------------------------------------------------------------------------------------------
# 5. Leaky integrate-and-fire neuron (Arc 7): v_pre = alpha*v + (1-alpha)*I, spike when v_pre >= v_th, then reset to 0 and sit out `refractory` steps
# --------------------------------------------------------------------------------------------------------------------------------------------------------------
def lif_neuron(alpha: float, v_th: float, current: float, steps: int = 40, refractory: int = 0) -> dict[str, Any]:
    alpha = _bounded("leak factor alpha", alpha, 0.0, 0.99)
    v_th = _bounded("threshold", v_th, 0.1, 2.0)
    current = _bounded("input current", current, 0.0, 3.0)
    T = _int_in("steps", steps, 5, 100)
    ref = _int_in("refractory steps", refractory, 0, 10)
    v, wait, volt, spikes = 0.0, 0, [], []
    for t in range(1, T + 1):
        if wait > 0:
            wait -= 1
            volt.append(0.0)
            continue
        v_pre = alpha * v + (1 - alpha) * current
        if v_pre >= v_th:
            spikes.append(t); volt.append(v_pre); v, wait = 0.0, ref
        else:
            v = v_pre; volt.append(v_pre)
    isi = [b - a for a, b in zip(spikes, spikes[1:])]
    return {"alpha": alpha, "v_th": v_th, "current": current, "steps": T, "refractory": ref, "voltage": volt, "spikes": spikes, "rate": len(spikes) / T,
            "first_spike": spikes[0] if spikes else None, "intervals": isi, "asymptote": current, "can_fire": current >= v_th}


# --------------------------------------------------------------------------------------------------------------------------------------------------------------
# 6. Evidence fusion (Arcs 9, 15, 16): odds form of Bayes' rule with likelihood ratios, optional double counting, cost-based decision
# --------------------------------------------------------------------------------------------------------------------------------------------------------------
EVIDENCE_ITEMS: dict[str, tuple[str, float]] = {"vibration": ("vibration alarm raised", 4.0), "heat": ("heat reading high", 3.0), "report": ("operator report of a smell", 2.5)}


def evidence_fusion(prior: float, present: Sequence[str], double_count: Sequence[str] = (), cost_false_alarm: float = 1.0, cost_miss: float = 9.0) -> dict[str, Any]:
    p0 = _bounded("prior", prior, 0.001, 0.5)
    cfa = _bounded("cost of a false alarm", cost_false_alarm, 0.1, 100.0)
    cmiss = _bounded("cost of a miss", cost_miss, 0.1, 100.0)
    present = [k for k in EVIDENCE_ITEMS if k in set(present)]
    dbl = [k for k in EVIDENCE_ITEMS if k in set(double_count) and k in present]
    odds0 = p0 / (1 - p0)
    steps, odds = [], odds0
    for k in present:
        lr = EVIDENCE_ITEMS[k][1]
        times = 2 if k in dbl else 1
        for _ in range(times):
            before = odds
            odds *= lr
            steps.append({"item": k, "lr": lr, "odds_before": before, "odds_after": odds, "double": times == 2})
    post = odds / (1 + odds)
    threshold = cfa / (cfa + cmiss)
    return {"prior": p0, "prior_odds": odds0, "present": present, "double_counted": dbl, "steps": steps, "posterior_odds": odds, "posterior": post, "decision_threshold": threshold,
            "act": post >= threshold, "expected_cost_act": (1 - post) * cfa, "expected_cost_ignore": post * cmiss}
