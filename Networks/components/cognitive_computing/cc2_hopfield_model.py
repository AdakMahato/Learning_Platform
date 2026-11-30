"""Cognitive Computing Arc 2 - the pure Hopfield engine (no Streamlit, no Plotly).

Conventions (one canonical source for figures, gates, tests and text):
  * Units are bipolar {-1, +1}. Binary {0, 1} data must be converted explicitly (`to_bipolar`); it is never passed to the rule silently.
  * Units are numbered from 1 in every public call and result ("unit 2" is index 1), to match the lesson text.
  * Hebbian storage:  w_ij = (1/N) * sum_mu xi_i xi_j  for i != j,  w_ii = 0.   (zero biases / thresholds throughout)
  * Local field:      h_i = sum_{j != i} w_ij s_j.
  * Asynchronous rule: s_i <- +1 if h_i > 0, -1 if h_i < 0, and the CURRENT state is RETAINED when h_i == 0 (a tie never flips or randomises).
  * Energy:           E(s) = -1/2 sum_i sum_j w_ij s_i s_j = -sum_{i<j} w_ij s_i s_j   (symmetric weights, zero diagonal, no biases).
Energy never increases under a single-unit asynchronous update; that is NOT true of synchronous updates, and a stable state is NOT
necessarily a stored memory.
"""

from __future__ import annotations

import itertools
import math
from typing import Sequence

MAX_UNITS = 36                 # a 6x6 glyph is the largest pattern the arc uses
MAX_PATTERNS = 6
MAX_ENUM_UNITS = 12            # exhaustive state enumeration is refused above this (2**12 = 4096 states)
MAX_STEPS = 400                # bound on any trace
MAX_SWEEPS = 25
_SYM_TOL = 1e-12

State = tuple
Weights = tuple


class PatternError(ValueError):
    """Raised for malformed patterns, weights, indices or schedules."""


# --- validation / encoding -----------------------------------------------------------------------------------------------------------------

def validate_bipolar(pattern: Sequence, n: int | None = None) -> State:
    if isinstance(pattern, (str, bytes)) or not hasattr(pattern, "__len__"):
        raise PatternError("a pattern must be a sequence of +1/-1 values")
    if len(pattern) == 0:
        raise PatternError("a pattern cannot be empty")
    if len(pattern) > MAX_UNITS:
        raise PatternError(f"a pattern may have at most {MAX_UNITS} units")
    out = []
    for v in pattern:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or isinstance(v, float) and not math.isfinite(v) or v not in (-1, 1):
            raise PatternError(f"bipolar patterns may contain only -1 and +1 (got {v!r})")
        out.append(int(v))
    if n is not None and len(out) != n:
        raise PatternError(f"expected {n} units, got {len(out)}")
    return tuple(out)


def to_bipolar(binary: Sequence) -> State:
    """{0,1} -> {-1,+1}:  s = 2b - 1."""
    out = []
    for b in binary:
        if isinstance(b, bool) or b not in (0, 1):
            raise PatternError(f"binary patterns may contain only 0 and 1 (got {b!r})")
        out.append(2 * int(b) - 1)
    return validate_bipolar(out)


def to_binary(bipolar: Sequence) -> tuple:
    """{-1,+1} -> {0,1}:  b = (s + 1) / 2."""
    return tuple((v + 1) // 2 for v in validate_bipolar(bipolar))


def hamming(a: Sequence, b: Sequence) -> int:
    a, b = validate_bipolar(a), validate_bipolar(b, len(a))
    return sum(1 for x, y in zip(a, b) if x != y)


def _unit_index(n: int, unit: int) -> int:
    if isinstance(unit, bool) or not isinstance(unit, int) or not 1 <= unit <= n:
        raise PatternError(f"unit must be an integer from 1 to {n} (got {unit!r})")
    return unit - 1


# --- weights ------------------------------------------------------------------------------------------------------------------------------------

def outer_product(pattern: Sequence) -> tuple:
    """The raw outer product xi xi^T (diagonal entries are 1 before the zero-diagonal rule is applied)."""
    p = validate_bipolar(pattern)
    return tuple(tuple(a * b for b in p) for a in p)


def hebbian_weights(patterns: Sequence[Sequence], normalize: bool = True) -> Weights:
    """w_ij = (1/N) sum_mu xi_i^mu xi_j^mu for i != j, w_ii = 0. `normalize=False` omits the 1/N factor."""
    if not patterns or len(patterns) > MAX_PATTERNS:
        raise PatternError(f"store between 1 and {MAX_PATTERNS} patterns")
    pats = [validate_bipolar(p) for p in patterns]
    n = len(pats[0])
    if any(len(p) != n for p in pats):
        raise PatternError("all stored patterns must have the same number of units")
    scale = 1.0 / n if normalize else 1.0
    return tuple(tuple(0.0 if i == j else scale * sum(p[i] * p[j] for p in pats) for j in range(n)) for i in range(n))


def validate_weights(W: Sequence[Sequence]) -> Weights:
    """Square, finite, symmetric, zero diagonal. Returns a tuple-of-tuples copy."""
    try:
        rows = tuple(tuple(float(x) for x in r) for r in W)
    except (TypeError, ValueError) as e:
        raise PatternError("weights must be a square matrix of numbers") from e
    n = len(rows)
    if n == 0 or n > MAX_UNITS or any(len(r) != n for r in rows):
        raise PatternError("weights must be a non-empty square matrix of at most %d units" % MAX_UNITS)
    if not all(math.isfinite(x) for r in rows for x in r):
        raise PatternError("weights must be finite")
    if any(abs(rows[i][j] - rows[j][i]) > _SYM_TOL for i in range(n) for j in range(i)):
        raise PatternError("weights must be symmetric")
    if any(rows[i][i] != 0.0 for i in range(n)):
        raise PatternError("the weight matrix must have a zero diagonal")
    return rows


# --- local field and update ---------------------------------------------------------------------------------------------------------------------

def local_field_terms(W: Sequence[Sequence], s: Sequence, unit: int) -> list[dict]:
    W = validate_weights(W)
    s = validate_bipolar(s, len(W))
    i = _unit_index(len(W), unit)
    return [{"from_unit": j + 1, "weight": W[i][j], "state": s[j], "product": W[i][j] * s[j]} for j in range(len(W)) if j != i]


def local_field(W: Sequence[Sequence], s: Sequence, unit: int) -> float:
    return sum(t["product"] for t in local_field_terms(W, s, unit))


def decide(field: float, current: int) -> int:
    """The declared rule: sign of the field; an exact tie retains the current state."""
    if field > 0:
        return 1
    if field < 0:
        return -1
    return current


def update_unit(W: Sequence[Sequence], s: Sequence, unit: int) -> dict:
    """One asynchronous update of `unit` using the CURRENT state `s`. Pure: returns the full record, never mutates."""
    W = validate_weights(W)
    s = validate_bipolar(s, len(W))
    terms = local_field_terms(W, s, unit)
    h = sum(t["product"] for t in terms)
    i = unit - 1
    new = decide(h, s[i])
    after = s[:i] + (new,) + s[i + 1:]
    return {"unit": unit, "terms": terms, "field": h, "old": s[i], "new": new, "changed": new != s[i], "tie": h == 0,
            "state_before": s, "state_after": after, "energy_before": energy(W, s), "energy_after": energy(W, after)}


def run_trace(W: Sequence[Sequence], s0: Sequence, schedule: Sequence[int]) -> dict:
    """Apply the schedule one unit at a time; each step sees the state left by the previous step (never a stale copy)."""
    W = validate_weights(W)
    s = validate_bipolar(s0, len(W))
    if len(schedule) > MAX_STEPS:
        raise PatternError(f"a schedule may have at most {MAX_STEPS} updates")
    steps = []
    for k, u in enumerate(schedule, start=1):
        rec = update_unit(W, s, u)
        rec["step"] = k
        steps.append(rec)
        s = rec["state_after"]
    return {"initial": validate_bipolar(s0), "final": s, "steps": steps, "schedule": tuple(schedule),
            "energies": [energy(W, validate_bipolar(s0))] + [r["energy_after"] for r in steps], "flips": sum(r["changed"] for r in steps)}


def settle(W: Sequence[Sequence], s0: Sequence, order: Sequence[int] | None = None, max_sweeps: int | None = None) -> dict:
    """Repeat full sweeps over `order` (default 1..N) until a whole sweep changes nothing (a stable state) or the bound is hit."""
    W = validate_weights(W)
    n = len(W)
    order = tuple(order) if order is not None else tuple(range(1, n + 1))
    if sorted(order) != list(range(1, n + 1)):
        raise PatternError("an update order must list every unit exactly once")
    max_sweeps = min(MAX_SWEEPS, MAX_STEPS // n) if max_sweeps is None else max_sweeps
    if not 1 <= max_sweeps <= MAX_SWEEPS or max_sweeps * n > MAX_STEPS:
        raise PatternError("the sweep bound is too large")
    sched: list[int] = []
    s = validate_bipolar(s0, n)
    converged, sweeps = False, 0
    for sweeps in range(1, max_sweeps + 1):
        changed = False
        for u in order:
            rec = update_unit(W, s, u)
            sched.append(u)
            if rec["changed"]:
                changed = True
                s = rec["state_after"]
        if not changed:
            converged = True
            break
    tr = run_trace(W, validate_bipolar(s0, n), sched)
    return {**tr, "converged": converged, "sweeps": sweeps, "order": order}


# --- synchronous update (for contrast only) ----------------------------------------------------------------------------------------------------------

def sync_step(W: Sequence[Sequence], s: Sequence) -> State:
    """All units are updated from the SAME old state."""
    W = validate_weights(W)
    s = validate_bipolar(s, len(W))
    return tuple(decide(sum(W[i][j] * s[j] for j in range(len(W)) if j != i), s[i]) for i in range(len(W)))


def run_sync(W: Sequence[Sequence], s0: Sequence, steps: int) -> dict:
    if not 1 <= steps <= 32:
        raise PatternError("1 to 32 synchronous steps")
    states = [validate_bipolar(s0, len(validate_weights(W)))]
    for _ in range(steps):
        states.append(sync_step(W, states[-1]))
    return {"states": states, "energies": [energy(W, x) for x in states]}


# --- energy -------------------------------------------------------------------------------------------------------------------------------------------

def energy_terms(W: Sequence[Sequence], s: Sequence) -> list[dict]:
    """The pairwise terms w_ij s_i s_j for i < j (each undirected connection counted once)."""
    W = validate_weights(W)
    s = validate_bipolar(s, len(W))
    return [{"i": i + 1, "j": j + 1, "weight": W[i][j], "si": s[i], "sj": s[j], "term": W[i][j] * s[i] * s[j]}
            for i in range(len(W)) for j in range(i + 1, len(W))]


def energy(W: Sequence[Sequence], s: Sequence) -> float:
    return -sum(t["term"] for t in energy_terms(W, s)) + 0.0          # + 0.0 turns -0.0 into 0.0


def energy_full_sum(W: Sequence[Sequence], s: Sequence) -> float:
    """The equivalent -1/2 sum_i sum_j form (used to demonstrate the two conventions agree)."""
    W = validate_weights(W)
    s = validate_bipolar(s, len(W))
    return -0.5 * sum(W[i][j] * s[i] * s[j] for i in range(len(W)) for j in range(len(W)))


# --- small-state-space tools ----------------------------------------------------------------------------------------------------------------------

def enumerate_states(n: int) -> list[State]:
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_ENUM_UNITS:
        raise PatternError(f"exhaustive enumeration is limited to 1..{MAX_ENUM_UNITS} units")
    return [tuple(s) for s in itertools.product((1, -1), repeat=n)]


def is_stable(W: Sequence[Sequence], s: Sequence) -> bool:
    """No unit would change under the asynchronous rule (a tie retains the state, so it counts as stable)."""
    W = validate_weights(W)
    s = validate_bipolar(s, len(W))
    return all(decide(sum(W[i][j] * s[j] for j in range(len(W)) if j != i), s[i]) == s[i] for i in range(len(W)))


def find_fixed_points(W: Sequence[Sequence]) -> list[State]:
    W = validate_weights(W)
    return [s for s in enumerate_states(len(W)) if is_stable(W, s)]


def neighbours(s: Sequence) -> list[State]:
    s = validate_bipolar(s)
    return [s[:i] + (-s[i],) + s[i + 1:] for i in range(len(s))]


def state_table(W: Sequence[Sequence], patterns: Sequence[Sequence] = ()) -> list[dict]:
    """Every state with energy, stability, the endpoint of a default-order settle, and its relation to the stored patterns."""
    W = validate_weights(W)
    pats = [validate_bipolar(p, len(W)) for p in patterns]
    inv = [tuple(-v for v in p) for p in pats]
    rows = []
    for s in enumerate_states(len(W)):
        kind = "stored pattern" if s in pats else "inverse of a stored pattern" if s in inv else ""
        rows.append({"state": s, "energy": energy(W, s), "stable": is_stable(W, s), "kind": kind,
                     "endpoint": settle(W, s)["final"], "hamming_to": [hamming(s, p) for p in pats]})
    return rows


def classify_state(s: Sequence, patterns: Sequence[Sequence]) -> str:
    """'stored' | 'inverse' | 'other' - relation of a state to the stored set (stability is a separate question)."""
    s = validate_bipolar(s)
    pats = [validate_bipolar(p, len(s)) for p in patterns]
    if s in pats:
        return "stored"
    if s in [tuple(-v for v in p) for p in pats]:
        return "inverse"
    return "other"
