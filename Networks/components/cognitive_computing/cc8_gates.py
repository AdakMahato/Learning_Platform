"""Structured assessment gates for Cognitive Computing Arc 8 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback, staged hints, worked path) plus a pure checker.
Answer keys are computed here from the production LMU-style engine (cross-checked against the independent oracle in the tests), lazily and once, and stay server-side: the mission YAML only
names a view; the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and never contain the correct value. `STAGES` is the single map from
every instructional stage to its lab view and gate. Reconstruction is always described as an approximate projection; the instability diagnostic is separate and never committed."""

from __future__ import annotations

import math
from functools import lru_cache
from types import SimpleNamespace

from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_reference as REF
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing.cclab_gates import (OK, WRONG, Field, GateSet, O, any_choice, bounded, hint, many, match, num, one, whole)

G = GateSet("CC8")
GATES = G.gates
gate_fields = G.fields
check_gate = G.check
CAN = {"theta": 1.0, "dt": 0.01}                                       # the canonical tuning configuration the trade-off missions use
HEAT_THIRDS = (("near", "lags near the current time (the first third)"), ("mid", "middle lags"), ("edge", "lags near the window edge (the last third)"))


def fmt(x: float) -> str:
    return f"{x:g}"


def E(sig: str, theta: float, dt: float, d: int, *args, **kw) -> dict:
    return M.experiment(sig, float(theta), float(dt), int(d), *args, **kw)


def state_at(e: dict, t: float) -> list[float]:
    return e["states"][round(t / e["dt"]) - 1]


@lru_cache(maxsize=1)
def K() -> SimpleNamespace:
    m = [s[0] for s in M.lmu_states([1.0] * 3, 1.0, 0.05, 1)]
    return SimpleNamespace(worked=m)


def thirds(e: dict) -> dict[str, float]:
    n = len(e["lags"])
    acc = {"near": [], "mid": [], "edge": []}
    for r in e["errors"]:
        for li, x in enumerate(r):
            if x is not None:
                acc[("near", "mid", "edge")[min(2, li * 3 // n)]].append(x)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def _opts(pairs) -> tuple:
    return tuple((str(a), b) for a, b in pairs)


# =================================================================================== Mission 1 · How Much Past Fits? ============================================================
def _inside(event_t: float, theta: float, now: float = S.NOW) -> bool:
    return now - theta - 1e-9 <= event_t <= now + 1e-9


def _m1_theta_fields(card):
    yn = O(("yes", "yes - it is inside the window"), ("no", "no - it has expired"))
    ev = S.PULSE_WINDOW[0]
    return (one("a", "θ = 0.5 s: is the pulse (which started at 2.0 s) inside the window at now = 3.0 s?", yn, "yes" if _inside(ev, 0.5) else "no", feedback={"yes": "Work out the window's start: now − θ.", "no": "Work out the window's start: now − θ."}),
            one("b", "θ = 1.0 s: is it inside? (the window includes both ends)", yn, "yes" if _inside(ev, 1.0) else "no", feedback={"yes": "Is the window start included?", "no": "The window includes its oldest edge."}),
            one("c", "θ = 1.5 s: is it inside?", yn, "yes" if _inside(ev, 1.5) else "no", feedback={"yes": "Compare the pulse time with the window start.", "no": "Compare the pulse time with the window start."}),
            num("oldest", "The oldest time the θ = 1.5 s window covers at now = 3.0 s (seconds)", S.NOW - 1.5, tol=0.01))


G.add("m1_theta", "CC8-M1", "Choose θ", "The window at time 'now' covers the last θ seconds, both ends included: [now − θ, now]. A sharp pulse started at 2.0 s. Decide which windows still hold it.", fields_for=_m1_theta_fields,
      pass_message="A longer θ keeps older events; the window's oldest edge is included.")


def _m1_rate_fields(card):
    return (num("hz", "Samples per second at Δt = 0.04 s", 1 / 0.04, tol=0.01), num("n", "Samples in a 2.4 s recording at Δt = 0.04 s (t = Δt, 2Δt, …)", float(round(2.4 / 0.04)), tol=0.1),
            one("unit", "The unit of the sample rate is…", O(("hz", "samples per second"), ("s", "seconds"), ("none", "dimensionless")), "hz", feedback={"s": "That is the unit of Δt.", "none": "A count divided by seconds has a unit."}))


G.add("m1_rate", "CC8-M1", "Sample rate", "A sample every Δt seconds gives 1/Δt samples per second. Convert and count for a fixed duration.", fields_for=_m1_rate_fields, pass_message="Δt in seconds ↔ samples per second: the two are reciprocals.")


def _m1_buffer_fields(card):
    return (num("n_buf", "Values an exact ring buffer stores for θ = 1.0 s at Δt = 0.05 s (both ends of the window included)", float(round(1.0 / 0.05) + 1), tol=0.1, fb=hint("θ/Δt intervals need θ/Δt + 1 stored samples.")),
            one("exact", "Which store keeps every in-window sample EXACTLY?", O(("buffer", "the ring buffer"), ("state", "the compact state"), ("both", "both")), "buffer", feedback={"state": "A state is a summary of the history, not a copy.", "both": "Only one of them stores the samples themselves."}),
            one("state", "The compact state is…", O(("approx", "an approximate summary from which the window is estimated"), ("copy", "a copy of the last samples"), ("lossless", "a lossless code of any history")), "approx", feedback={"copy": "It is d numbers, far fewer than the samples.", "lossless": "It cannot be lossless: it is far smaller than the window."}))


G.add("m1_buffer", "CC8-M1", "Buffer baseline", "Compare an exact ring buffer of the last θ seconds with a compact state of a few numbers.", fields_for=_m1_buffer_fields, pass_message="The buffer is exact and costly; the state is cheap and approximate.")
G.add("m1_state", "CC8-M1", "What is a state?", "Label the three quantities in the input → state → estimate pipeline.",
      (match("roles", "Quantity → role", (("u", "u_t"), ("m", "m_t"), ("uh", "û(t − τ)")), O(("obs", "an observed input sample"), ("hid", "an internal coordinate (not a sample)"), ("est", "an estimate of a past sample")), {"u": "obs", "m": "hid", "uh": "est"},
             feedback={("m", "obs"): "m_t is computed from the samples; it is not one.", ("uh", "hid"): "û is read OUT of the state as an estimate."}),), pass_message="Inputs go in, the state compresses them, and estimates are read back out.")


def _m1_compare_fields(card):
    rows = (("as", "cue A (t = 1.0 s), θ = 0.5 s"), ("al", "cue A (t = 1.0 s), θ = 2.0 s"), ("bs", "cue B (t = 2.2 s), θ = 0.5 s"), ("bl", "cue B (t = 2.2 s), θ = 2.0 s"))
    t = {"as": (1.0, 0.5), "al": (1.0, 2.0), "bs": (2.2, 0.5), "bl": (2.2, 2.0)}
    return (match("windows", "Window at now = 3.0 s → is the cue inside?", rows, O(("in", "inside"), ("out", "outside")), {k: ("in" if _inside(*t[k]) else "out") for k in t},
                  feedback={("al", "out"): "The window includes its oldest edge.", ("as", "in"): "Compute the window start for θ = 0.5 s."}),)


G.add("m1_compare", "CC8-M1", "Short versus long window", "Two cues occurred at 1.0 s and 2.2 s. Compare a short and a long window at now = 3.0 s.", fields_for=_m1_compare_fields, pass_message="The same history looks different through a short and a long window.")


def _m1_budget_fields(card):
    n = round(2.0 / 0.05) + 1
    return (num("n", "Values an exact buffer stores for θ = 2.0 s at Δt = 0.05 s", float(n), tol=0.1), num("ratio", "Buffer values ÷ state values for d = 6", n / 6, tol=0.01), one("read", "The ratio says the state is…", O(("small", "smaller than the buffer - but only approximate"), ("same", "exactly as informative"), ("bigger", "larger than the buffer")), "small", feedback={"same": "Fewer numbers cannot carry the same detail.", "bigger": "The ratio is above 1: the buffer is larger."}))


G.add("m1_budget", "CC8-M1", "Memory budget", "Compare the numbers stored: an exact buffer for θ = 2.0 s at Δt = 0.05 s versus a state of d = 6 numbers.", fields_for=_m1_budget_fields, pass_message="A small state saves memory by giving up exactness.")
_PLAN = (("a", "Reconstruct the value 0.5 s back with a θ = 1.0 s window and score it against the actual sample with MAE on evaluation signals."), ("b", "Reconstruct the value 1.5 s back with a θ = 1.0 s window."), ("c", "Check whether the reconstruction feels right."))
G.add("m1_plan", "CC8-M1", "Design the question", "Choose a measurement that can be tested, and the controls it needs.",
      (one("plan", "A testable reconstruction measurement", _PLAN, "a", feedback={"b": "That look-back lies outside the window.", "c": "A feeling is not a measurement."}),
       many("controls", "Controls to hold fixed", O(("theta", "the window θ"), ("dt", "the sample interval Δt"), ("d", "the dimension d"), ("signal", "the signal and the lags scored"), ("mood", "the learner's mood")), {"theta", "dt", "d", "signal"}, feedback={"mood": "Not a factor of the experiment."})),
      pass_message="A testable question names a lag inside the window, an error measure and the controls.")


# =================================================================================== Mission 2 · Turn Time into State ===========================================================
G.add("m2_story", "CC8-M2", "State-space story", "One step of the recurrence takes the previous state and the current input and produces a new state. Label the three.",
      (match("roles", "Quantity → role", (("prev", "m_(t−1)"), ("cur", "u_t"), ("new", "m_t")), O(("in_state", "the previous state (an input to the update)"), ("in_sample", "the current input sample"), ("out_state", "the new state (the output of the update)")),
             {"prev": "in_state", "cur": "in_sample", "new": "out_state"}, feedback={("new", "in_state"): "m_t is what the update produces.", ("cur", "out_state"): "u_t is data arriving, not computed."}),), pass_message="Update = previous state + current input → new state.")


def _m2_units_fields(card):
    return (match("units", "Symbol → unit", (("t", "t"), ("dt", "Δt"), ("theta", "θ"), ("rho", "ρ = Δt/θ"), ("u", "u"), ("m", "m")), O(("s", "seconds"), ("none", "dimensionless"), ("sig", "signal units")), {"t": "s", "dt": "s", "theta": "s", "rho": "none", "u": "sig", "m": "sig"},
                  feedback={("rho", "s"): "A ratio of two times has no unit.", ("u", "none"): "u is the signal itself."}),
            num("rho_ms", "ρ for Δt = 50 ms and θ = 1 s (convert to the same unit first)", 0.05, tol=0.0005, fb=hint("50 ms is 0.05 s.")),
            one("mismatch", "Dividing 50 by 1 gives 50. That is…", O(("bad", "a units mismatch: milliseconds were divided by seconds"), ("ok", "correct")), "bad", feedback={"ok": "Convert both to seconds before dividing."}))


G.add("m2_units", "CC8-M2", "Name the units", "Match each symbol to its unit or role, and catch a units mismatch.", fields_for=_m2_units_fields, pass_message="Times in seconds, ρ dimensionless, signal and state in signal units.")


def _m2_ratio_fields(card):
    return (num("a", "ρ for θ = 2.0 s and Δt = 0.05 s", 0.05 / 2.0, tol=0.0002), num("b", "ρ for θ = 0.5 s and Δt = 0.05 s", 0.05 / 0.5, tol=0.0005), one("ok_b", "Is the second ρ within the main-path cap of 0.05?", O(("yes", "yes"), ("no", "no - it is rejected")), "no", feedback={"yes": "Compare the ratio with the cap."}))


G.add("m2_ratio", "CC8-M2", "Compute the ratio", "ρ = Δt/θ is the fraction of the window advanced per sample. Compute it for two settings and compare with the cap.", fields_for=_m2_ratio_fields, pass_message="A larger ρ means a coarser step; the main path accepts ρ up to 0.05.")


def _m2_update_fields(card):
    w = S.WORKED
    return (num("rho", "ρ for θ = 1, Δt = 0.05", w["rho"], tol=0.0005), num("drive", "−m_(t−1) + u_t for m₀ = 0 and u = 1", 1.0, tol=0.01), num("m1", "m₁ = m₀ + ρ·(−m₀ + u₁)", w["m"][0], tol=0.0005))


G.add("m2_update", "CC8-M2", "One-dimensional update", "For d = 1 the matrices reduce to A = [−1] and B = [1]. Reproduce the first update of the worked case: θ = 1, Δt = 0.05, constant input u = 1, m₀ = 0.", fields_for=_m2_update_fields,
      worked="m₁ = 0 + 0.05·(−0 + 1) = 0.05.", pass_message="m₁ = 0.05: the state moves a fraction ρ of the way toward the input.")
G.add("m2_carry", "CC8-M2", "Carry the state", "Continue the same recurrence: m₂ from m₁ = 0.05, then m₃.",
      (num("m2", "m₂", S.WORKED["m"][1], tol=0.0003), num("m3", "m₃", S.WORKED["m"][2], tol=0.0003), one("trend", "For a constant input of 1 the state…", O(("toward", "rises toward 1 without jumping there"), ("jump", "jumps to 1 at once"), ("zero", "stays at 0")), "toward", feedback={"jump": "The recurrence is leaky.", "zero": "m₁ and m₂ are above 0."})),
      worked="m₂ = 0.05 + 0.05·(−0.05 + 1); m₃ = 0.0975 + 0.05·(−0.0975 + 1).", pass_message="A leaky state climbs toward the input.")


def _m2_matched_fields(card):
    a, b = M.lmu_states([1.0] * 4, 1.0, 0.05, 1)[-1][0], M.lmu_states([1.0] * 8, 1.0, 0.025, 1)[-1][0]
    return (num("a", "m at 0.2 s with Δt = 0.05 s (that is 4 samples)", a, tol=0.0008), num("b", "m at 0.2 s with Δt = 0.025 s (that is 8 samples)", b, tol=0.0008),
            one("compare", "To compare the two step sizes you should compare…", O(("time", "the same physical time (0.2 s), which is a different sample index"), ("index", "the same sample index"), ("last", "the last sample of each run")), "time", feedback={"index": "Index 4 is 0.2 s for one and 0.1 s for the other.", "last": "The runs may have different lengths."}))


G.add("m2_matched", "CC8-M2", "Step size at the same time", "The same constant input is integrated with two step sizes (θ = 1). Compare the two Euler paths at matched physical times.", fields_for=_m2_matched_fields,
      pass_message="Compare at matched physical times: the same index under a different Δt is a different time.")


def _m2_notstate_fields(card):
    m = S.FIX["d2_m"]
    return (one("internal", "Which is an internal coordinate?", O(("m", "the state m_t"), ("uh", "the reconstruction û(t − τ)")), "m", feedback={"uh": "û is read out of the state."}),
            one("estimate", "Which is an estimate of a past sample?", O(("m", "the state m_t"), ("uh", "the reconstruction û(t − τ)")), "uh", feedback={"m": "m_t are coordinates, not samples."}),
            num("u0", "û at lag 0 (r = 0) for m = (0.5, 0.2), d = 2", REF.ref_reconstruct(list(m), 0.0), tol=0.002, fb=hint("P₀(0) = 1 and P₁(0) = −1.")))


G.add("m2_notstate", "CC8-M2", "State is not output", "Separate the state from the estimate read out of it.", fields_for=_m2_notstate_fields, pass_message="The state m is internal; the reconstruction û is a read-out and is not equal to m₀.")
_ORDER = (("prev", "take the previous state m_(t−1)"), ("drive", "compute A·m_(t−1) + B·u_t"), ("scale", "multiply by ρ"), ("add", "add the result to m_(t−1) to get m_t"))
G.add("m2_contract", "CC8-M2", "State contract", "Put the update operations in order and state the initial condition.",
      (match("order", "Order of the update (1 = first)", _ORDER, tuple((str(i), str(i)) for i in range(1, 5)), {"prev": "1", "drive": "2", "scale": "3", "add": "4"}, feedback={("add", "1"): "You need the old state before you can add to it.", ("prev", "4"): "The previous state is the starting point."}),
       one("init", "The initial state before the first sample is…", O(("zero", "m₀ = 0"), ("first", "m₀ = u₁"), ("any", "anything")), "zero", feedback={"first": "This course starts every run from zero.", "any": "A contract fixes the start."})),
      pass_message="Previous state first, drive, scale by ρ, add - starting from m₀ = 0.")


# =================================================================================== Mission 3 · The Legendre Lens ============================================================
def _m3_zoo_fields(card):
    return (num("p1", "P₁(0.25)", REF.ref_legendre(1, 0.25), tol=0.002), num("p2", "P₂(0.25)", REF.ref_legendre(2, 0.25), tol=0.002), one("const", "Which basis function is the constant one?", O(("p0", "P₀"), ("p1", "P₁"), ("p2", "P₂")), "p0", feedback={"p1": "P₁ = 2r − 1 changes with r.", "p2": "P₂ is a parabola."}))


G.add("m3_zoo", "CC8-M3", "Legendre shape zoo", "On the normalized look-back r = τ/θ ∈ [0, 1] the shifted basis is P₀ = 1, P₁ = 2r − 1, P₂ = 6r² − 6r + 1. Evaluate at r = 0.25.", fields_for=_m3_zoo_fields, pass_message="Three shapes: flat, tilted, curved.")


def _m3_norm_fields(card):
    return (num("r_a", "r for τ = 0.3 s and θ = 1.2 s", 0.25, tol=0.001), num("r_b", "r for τ = 1.5 s and θ = 1.0 s", 1.5, tol=0.001), one("valid", "Is the second look-back inside the window (0 ≤ r ≤ 1)?", O(("yes", "yes"), ("no", "no - it lies outside")), "no", feedback={"yes": "Check r against the upper bound 1."}))


G.add("m3_normalize", "CC8-M3", "Normalize the window", "Map a physical look-back τ to r = τ/θ and check the bounds.", fields_for=_m3_norm_fields, pass_message="r = τ/θ lives in [0, 1]; outside it nothing is reconstructed.")


def _m3_const_fields(card):
    m = M.lmu_states([1.0] * 500, 1.0, 0.01, 2)[-1]
    return (num("m0", "m₀ after 5 s of constant input u = 1 (d = 2, θ = 1, Δt = 0.01)", m[0], tol=0.02), num("m1", "m₁ after the same run", m[1], tol=0.02),
            one("effect", "A constant offset in the signal shows up in…", O(("m0", "the constant mode m₀ (the others stay near 0)"), ("all", "all modes equally"), ("m1", "only the linear mode")), "m0", feedback={"all": "Compare m₀ with m₁.", "m1": "P₀ = 1 is the constant function."}))


G.add("m3_constant", "CC8-M3", "Constant mode", "Hold the input constant at u = 1 long enough for the state to settle, then read the modes.", fields_for=_m3_const_fields, pass_message="A constant signal lives in the constant mode: m ≈ (1, 0, 0, …).")


def _m3_lin_fields(card):
    return (num("p1", "P₁(0.75)", REF.ref_legendre(1, 0.75), tol=0.002), num("zero", "The r at which P₁ crosses zero", 0.5, tol=0.002), one("sign", "P₁(0.2) is…", O(("neg", "negative"), ("pos", "positive"), ("zero", "zero")), "neg", feedback={"pos": "2r − 1 is negative for r < 0.5.", "zero": "It is zero only at the midpoint."}))


G.add("m3_linear", "CC8-M3", "Linear mode", "P₁(r) = 2r − 1 tilts across the window. Evaluate it at a few positions.", fields_for=_m3_lin_fields, pass_message="P₁ is negative in the near half of the window and positive in the far half.")


def _m3_quad_fields(card):
    return (num("half", "P₂(0.5)", REF.ref_legendre(2, 0.5), tol=0.002), num("ends", "P₂(0) (it equals P₂(1))", REF.ref_legendre(2, 0), tol=0.002), one("shape", "P₂ is…", O(("cup", "positive at both ends and negative in the middle"), ("dome", "negative at both ends and positive in the middle"), ("line", "a straight line")), "cup", feedback={"dome": "Evaluate P₂ at the middle and at an end.", "line": "P₂ is quadratic."}))


G.add("m3_quadratic", "CC8-M3", "Quadratic curvature", "P₂(r) = 6r² − 6r + 1 under the stated shifted convention. Evaluate at the middle and at the ends.", fields_for=_m3_quad_fields, pass_message="P₂ adds curvature: high at the ends, low in the middle.")
G.add("m3_shapes", "CC8-M3", "Orthogonal-shape intuition", "Count how many times each basis function changes sign inside the window (0 < r < 1).",
      (match("signs", "Basis function → sign changes", (("p0", "P₀"), ("p1", "P₁"), ("p2", "P₂")), O(("0", "0"), ("1", "1"), ("2", "2")), {"p0": "0", "p1": "1", "p2": "2"}, feedback={("p0", "1"): "A constant never changes sign.", ("p2", "1"): "A parabola with ends above the axis and a negative middle crosses twice."}),
       one("claim", "These shapes differ in how they change across the window. This alone proves…", O(("shape", "only that they have different shapes - no orthogonality integral was computed"), ("orth", "that they are orthogonal"), ("exact", "that any history can be rebuilt")), "shape", feedback={"orth": "No integral was computed here.", "exact": "A few smooth shapes cannot rebuild arbitrary history."})),
      pass_message="Higher order, more sign changes: finer detail across the window.")


def _m3_dim_fields(card):
    return (num("ops6", "Multiply-adds per state update for d = 6 (d² + d)", REF.ref_ops(6, 1), tol=0.1), num("ops3", "Multiply-adds per state update for d = 3", REF.ref_ops(3, 1), tol=0.1),
            one("claim", "Raising d lets the state represent…", O(("detail", "finer shape detail, at a higher cost per update - not exact history"), ("exact", "exact history"), ("free", "more detail at no cost")), "detail", feedback={"exact": "Nothing here is exact.", "free": "Compare the two operation counts."}))


G.add("m3_dimension", "CC8-M3", "Dimension adds detail", "More modes can represent finer detail. Count the cost of the update for two dimensions.", fields_for=_m3_dim_fields, pass_message="Detail and cost both grow with d.")


def _audit3() -> dict:
    exp = [REF.ref_legendre(i, 0.3) for i in range(4)]
    obs = [float(x) for x in exp]
    obs[3] = -obs[3]
    return {"expected": [float(x) for x in exp], "observed": obs}


def audit_table() -> list[dict]:
    a = _audit3()
    return [{"order i": i, "expected P_i(0.3)": round(a["expected"][i], 4), "observed": round(a["observed"][i], 4)} for i in range(4)]


G.add("m3_audit", "CC8-M3", "Basis audit", "Compare an observed table of P_i(0.3) with an independent reference and find the entry that disagrees.",
      (num("bad", "The order i whose observed value is wrong", 3.0, tol=0.1), num("exp", "That order's correct value P_i(0.3)", _audit3()["expected"][3], tol=0.002, fb=hint("P₃(r) = −1 + 12r − 30r² + 20r³.")),
       one("cause", "The wrong value is most likely…", O(("sign", "a sign error"), ("scale", "a scale error"), ("order", "the right value in the wrong row")), "sign", feedback={"scale": "Compare the magnitudes.", "order": "Compare the magnitudes."})),
      pass_message="Audit against an independent reference: the first disagreement points at the error.")


# =================================================================================== Mission 4 · Build the Recurrence ==========================================================
def _m4_build_fields(card):
    return (num("a20", "A₂₀ for d = 3", float(M.a_matrix(3)[2][0]), tol=0.1), num("a02", "A₀₂ for d = 3", float(M.a_matrix(3)[0][2]), tol=0.1), num("b2", "B₂", float(M.b_vector(3)[2]), tol=0.1),
            one("index", "Indices i, j in these formulas start at…", O(("zero", "0 (zero-based)"), ("one", "1")), "zero", feedback={"one": "The first row is i = 0, with the factor 2i + 1 = 1."}))


G.add("m4_build", "CC8-M4", "Build A and B", "A_ij = (2i+1)·(−1) if i < j, otherwise (2i+1)·(−1)^(i−j+1); B_i = (2i+1)·(−1)^i. Read entries of the d = 3 matrices.", fields_for=_m4_build_fields, pass_message="The coefficient rule fills A and B for any d up to six.")


def _m4_sign_fields(card):
    A = M.a_matrix(3)
    return (num("a12", "A₁₂", float(A[1][2]), tol=0.1), num("a21", "A₂₁", float(A[2][1]), tol=0.1), num("a11", "A₁₁", float(A[1][1]), tol=0.1),
            one("rule", "For i < j the entry is…", O(("neg", "−(2i+1)"), ("alt", "(2i+1)·(−1)^(i−j+1)"), ("pos", "+(2i+1)")), "neg", feedback={"alt": "That is the i ≥ j case.", "pos": "Check the sign for i < j."}))


G.add("m4_sign", "CC8-M4", "Read the sign convention", "Distinguish the i < j and i ≥ j cases. Compute three entries of the d = 3 matrix.", fields_for=_m4_sign_fields, pass_message="Above the diagonal always negative; on and below it the sign alternates.")


def _am(m, d=2):
    A = M.a_matrix(d)
    return [sum(A[i][j] * m[j] for j in range(d)) for i in range(d)]


def _m4_amul_fields(card):
    c = _am(list(S.FIX["d2_m"]))
    return (num("c0", "(A m)₀ for A = [[−1, −1], [3, −3]], m = (0.5, 0.2)", c[0], tol=0.002), num("c1", "(A m)₁", c[1], tol=0.002))


G.add("m4_amul", "CC8-M4", "Compute A m", "Multiply the d = 2 matrix by the state m = (0.5, 0.2), row by row.", fields_for=_m4_amul_fields, pass_message="Each component mixes every state coordinate.")


def _m4_bu_fields(card):
    u = S.FIX["d2_u"]
    am = _am(list(S.FIX["d2_m"]))
    bu = [b * u for b in M.b_vector(2)]
    return (num("bu0", "(B u)₀ for B = (1, −3), u = 0.8", bu[0], tol=0.002), num("bu1", "(B u)₁", bu[1], tol=0.002), num("s0", "(A m + B u)₀", am[0] + bu[0], tol=0.002), num("s1", "(A m + B u)₁", am[1] + bu[1], tol=0.002))


G.add("m4_bu", "CC8-M4", "Add B u", "The input contribution is B scaled by the current sample u = 0.8. Add it to A m from the previous stage.", fields_for=_m4_bu_fields, pass_message="Recurrent part plus input part: the total drive of the state.")


def _m4_euler_fields(card):
    m = list(S.FIX["d2_m"])
    new = M.step(m, 0.05, S.FIX["d2_u"], 2)
    return (num("m0", "m₀ after the step (ρ = 0.05)", new[0], tol=0.001), num("m1", "m₁ after the step", new[1], tol=0.001))


G.add("m4_euler", "CC8-M4", "Euler step", "m_t = m_(t−1) + ρ·(A m_(t−1) + B u_t) with ρ = 0.05, m = (0.5, 0.2), u = 0.8.", fields_for=_m4_euler_fields, worked="m = m_prev + 0.05·(drive).", pass_message="One Euler step: advance the state a fraction ρ along its drive.")


def _accepts(theta: float, dt: float) -> str:
    try:
        M.check_main(theta, dt, 4)
        return "accept"
    except ValueError:
        return "reject"


def _m4_guard_fields(card):
    rows = (("s1", "θ = 1.0 s, Δt = 0.04 s"), ("s2", "θ = 1.0 s, Δt = 0.1 s"), ("s3", "θ = 0.5 s, Δt = 0.025 s"), ("s4", "θ = 1.0 s, Δt = 0 s"))
    args = {"s1": (1.0, 0.04), "s2": (1.0, 0.1), "s3": (0.5, 0.025), "s4": (1.0, 0.0)}
    return (match("verdict", "Setting → verdict (main path, d = 4)", rows, O(("accept", "accepted"), ("reject", "rejected")), {k: _accepts(*v) for k, v in args.items()}, feedback={("s2", "accept"): "Compute Δt/θ and compare with 0.05.", ("s3", "reject"): "Is a ratio equal to the cap allowed?", ("s4", "accept"): "A step must be positive."}),
            num("ind", "The stability indicator max|1 + ρλ| for d = 2 at ρ = 0.05", M.stability_indicator(2, 0.05), tol=0.002, fb=hint("The eigenvalues of A (d = 2) are −2 ± i√2.")))


G.add("m4_guard", "CC8-M4", "Stability guard", "The main path accepts only positive, finite settings with Δt/θ ≤ 0.05 and a stable Euler indicator. Decide which settings are accepted.", fields_for=_m4_guard_fields, pass_message="Unsupported settings are rejected before anything runs.")


def _m4_replay_fields(card):
    s = M.lmu_states(list(S.FIX["seq"]), 1.0, 0.05, 2)[3]
    return (num("m0", "m₀ at the 4th sample", s[0], tol=0.001), num("m1", "m₁ at the 4th sample", s[1], tol=0.001))


G.add("m4_replay", "CC8-M4", "Replay a sequence", "Run the five samples (1.0, 0.5, −0.5, 0.2, 0.8) through the d = 2 memory (θ = 1, Δt = 0.05) and read the state after the 4th sample.", fields_for=_m4_replay_fields, pass_message="The state is a running summary of everything fed in so far.")


def _oracle_diff() -> float:
    seq = list(S.FIX["seq"])
    eng = M.lmu_states(seq, 1.0, 0.05, 2)
    ref = REF.ref_states(seq, 1.0, 0.05, 2)
    return max(abs(a - b) for x, y in zip(eng, ref) for a, b in zip(x, y))


G.add("m4_oracle", "CC8-M4", "Engine versus oracle", "Compare the engine with an independent scalar implementation on the five-sample case, component by component.",
      (num("max_diff", "The maximum absolute difference between the two", 0.0, tol=1e-9, wrong="At floating-point precision two correct implementations agree - check again."), num("n_cmp", "How many state components were compared (2 per sample)", 10.0, tol=0.1),
       one("why", "An independent implementation is useful because…", O(("indep", "agreement between two separately written codes catches mistakes in either"), ("same", "it always gives the same wrong answer as the first"), ("slow", "it is faster")), "indep", feedback={"same": "That is why it must be written independently.", "slow": "Speed is not the point."})),
      pass_message="Two independent codes agree to rounding error; a mismatch would signal a bug in one of them.")


# =================================================================================== Mission 5 · Replay the Recent Past =======================================================
FIX5 = {"sig": "two_tone", "theta": 1.0, "dt": 0.01, "t": 3.0}


def fix5_state(d: int) -> list[float]:
    return state_at(E(FIX5["sig"], FIX5["theta"], FIX5["dt"], d), FIX5["t"])


def _m5_rule_fields(card):
    m = fix5_state(3)
    p = M.legendre_bank(3, 0.25)
    return (num("c0", "Term 0: P₀(0.25)·m₀", p[0] * m[0], tol=0.002), num("c1", "Term 1: P₁(0.25)·m₁", p[1] * m[1], tol=0.002), num("c2", "Term 2: P₂(0.25)·m₂", p[2] * m[2], tol=0.002), num("total", "The estimate û(t − 0.25 s) = the sum", sum(pi * mi for pi, mi in zip(p, m)), tol=0.003))


G.add("m5_rule", "CC8-M5", "Reconstruction rule", "û(t − τ) ≈ Σ P_i(τ/θ)·m_i(t). For the d = 3 state at t = 3.0 s (the signal 'two oscillations', θ = 1 s) compute the estimate 0.25 s back.", fields_for=_m5_rule_fields,
      pass_message="Each mode contributes its basis value times its coefficient; the estimate is the sum.")


def _m5_one_fields(card):
    m1 = fix5_state(1)
    truth = S.signal(FIX5["sig"], FIX5["t"] - 0.5)
    return (one("est_is", "With d = 1 the estimate û(t − τ) = P₀·m₀ equals…", O(("m0", "m₀ itself, at every look-back (P₀ = 1)"), ("shape", "a curve that changes with τ"), ("zero", "zero")), "m0", feedback={"shape": "With one mode there is no shape to vary.", "zero": "m₀ is not zero."}),
            num("err", "The absolute error |û(t − 0.5 s) − u(t − 0.5 s)| (m₀ and the actual sample are given above)", abs(m1[0] - truth), tol=0.003))


G.add("m5_onemode", "CC8-M5", "One look-back value", "With d = 1 the estimate is the same number for every lag. Compute it for the lag 0.5 s and its error against the actual sample.", fields_for=_m5_one_fields, pass_message="One mode gives a flat estimate - useful, but approximate.")


def _m5_two_fields(card):
    m = fix5_state(2)
    c1 = M.legendre(1, 0.25) * m[1]
    return (num("c1", "The signed contribution of mode 1: P₁(0.25)·m₁", c1, tol=0.002), num("est2", "The two-mode estimate û(t − 0.25 s)", m[0] + c1, tol=0.003),
            one("sign", "At r = 0.25 the linear mode's basis value is…", O(("neg", "negative (it subtracts when m₁ > 0)"), ("pos", "positive"), ("zero", "zero")), "neg", feedback={"pos": "P₁(0.25) = 2·0.25 − 1.", "zero": "P₁ is zero only at r = 0.5."}))


G.add("m5_twomode", "CC8-M5", "Add a second mode", "Toggle the linear mode in: compute its signed contribution and the two-mode estimate at r = 0.25 for the d = 2 state.", fields_for=_m5_two_fields, pass_message="Each added mode corrects the estimate with a signed term.")


def _m5_scan_fields(card):
    e = E(FIX5["sig"], FIX5["theta"], FIX5["dt"], 3)
    m = state_at(e, FIX5["t"])
    return (num("rec", "The d = 3 reconstruction at lag 0.5 s (r = 0.5)", M.reconstruct(m, 0.5), tol=0.01), one("shape", "Across the whole window the reconstruction is…", O(("approx", "a smooth curve close to, but not equal to, the actual signal"), ("exact", "identical to the actual signal"), ("flat", "flat")), "approx", feedback={"exact": "Compare the two curves.", "flat": "Three modes give a curved estimate."}))


G.add("m5_scan", "CC8-M5", "Scan all lags", "Reconstruct every lag in the window at t = 3.0 s. Read the reconstruction at the middle of the window.", fields_for=_m5_scan_fields, pass_message="The reconstructed window follows the actual one approximately.")


def _lagpick(e: dict) -> dict:
    by = e["by_lag"]
    mid = len(by) // 2
    return {"0": by[0], "0.5": by[mid], "1": by[-1]}


def _m5_errlag_fields(card):
    e = E(FIX5["sig"], FIX5["theta"], FIX5["dt"], 4)
    lp = _lagpick(e)
    worst = max(lp, key=lambda k: lp[k])
    return (num("e0", "The MAE at lag 0 (d = 4, averaged over evaluation times)", lp["0"], tol=0.004), num("e1", "The MAE at the window edge, lag θ", lp["1"], tol=0.004),
            one("worst", "Which of lag 0, mid-window, and the edge has the largest error here?", O(("0", "lag 0"), ("0.5", "mid-window"), ("1", "the window edge")), worst, feedback={k: "Compare the three error values you computed." for k in ("0", "0.5", "1") if k != worst}))


G.add("m5_errlag", "CC8-M5", "Error by lag", "Score the d = 4 reconstruction of the two-oscillation signal (θ = 1 s, Δt = 0.01 s) at evaluation times 1.0, 1.05, …, 5.0 s. Read the error at chosen lags.", fields_for=_m5_errlag_fields,
      pass_message="Error depends on lag; it is not uniform and not zero.")


def _m5_heat_fields(card):
    e = E(FIX5["sig"], FIX5["theta"], FIX5["dt"], 4)
    th = thirds(e)
    best = max(th, key=lambda k: th[k])
    mx = max(x for r in e["errors"] for x in r if x is not None)
    return (one("region", "Averaged over time, which third of the lags has the largest error?", HEAT_THIRDS, best, feedback={k: "Compare the three shaded bands." for k, _l in HEAT_THIRDS if k != best}), num("peak", "The largest single error in the whole time × lag map", mx, tol=0.01))


G.add("m5_heatmap", "CC8-M5", "Heatmap the window", "The time × lag map shows |û − u| for every evaluation cell. Read where it is high.", fields_for=_m5_heat_fields, pass_message="Errors cluster in particular lags and moments, not everywhere equally.")


def _m5_buffer_fields(card):
    e = E(FIX5["sig"], FIX5["theta"], FIX5["dt"], 4)
    return (one("exact", "Which representation is exact BY CONSTRUCTION inside the window?", O(("buffer", "the ring buffer"), ("state", "the compact state")), "buffer", feedback={"state": "The state reconstructs approximately."}),
            num("buf_err", "The ring buffer's error on the same cells", M.buffer_baseline(FIX5["sig"], FIX5["theta"], FIX5["dt"])["mae"], tol=1e-9), num("state_err", "The d = 4 state's MAE on those cells", e["mae"], tol=0.004))


G.add("m5_buffer", "CC8-M5", "Exact buffer benchmark", "Toggle between the exact ring buffer and the compact state on the same cells.", fields_for=_m5_buffer_fields, pass_message="Exactness costs memory; the state trades it for compactness.")
_APPROX = (("a", "A compact state gives an approximate reconstruction whose error depends on d, θ, Δt and the signal."), ("b", "A state of d numbers can reproduce any history exactly."), ("c", "The reconstruction error is zero inside the window."), ("d", "Increasing d always removes the error."))
G.add("m5_approx", "CC8-M5", "State the approximation", "Choose the claim the evidence supports.",
      (one("claim", "The supported claim", _APPROX, "a", feedback={"b": "d numbers cannot encode an arbitrary window.", "c": "Look at the error you measured.", "d": "A fixed step adds its own error."}),
       many("because", "Evidence behind it", O(("err", "nonzero error by lag"), ("buf", "the exact buffer reproduces samples but the state does not"), ("cap", "a few smooth modes cannot encode arbitrary detail"), ("mood", "it feels approximate")), {"err", "buf", "cap"}, feedback={"mood": "A feeling is not evidence."})),
      pass_message="Compact means approximate: say so, and quantify it.")


# =================================================================================== Mission 6 · Fast Versus Fine ==============================================================
def _m6_dim_fields(card):
    maes = {d: E("two_tone", CAN["theta"], CAN["dt"], d)["mae"] for d in range(1, 7)}
    best = min(maes, key=lambda k: maes[k])
    return (num("e2", "MAE for d = 2 (two oscillations, θ = 1 s, Δt = 0.01 s)", maes[2], tol=0.004), num("e6", "MAE for d = 6", maes[6], tol=0.004), one("best", "The d with the lowest MAE among 1…6 in this run", tuple((str(d), f"d = {d}") for d in range(1, 7)), str(best), feedback={str(d): "Compare the six measured errors." for d in range(1, 7) if d != best}))


G.add("m6_dimension", "CC8-M6", "Raise the dimension", "Compare d = 1…6 on the same signal and settings. Read the error and the state count.", fields_for=_m6_dim_fields, pass_message="Error generally falls with d, but a fixed Euler step adds error of its own - more is not always better.")


def _m6_window_fields(card):
    a, b = E("two_tone", 1.0, CAN["dt"], 4)["mae"], E("two_tone", 2.0, CAN["dt"], 4)["mae"]
    return (num("e1", "MAE for θ = 1.0 s (d = 4)", a, tol=0.004), num("e2", "MAE for θ = 2.0 s (d = 4)", b, tol=0.004), one("effect", "In this run, lengthening the window with d fixed…", O(("worse", "raised the error"), ("better", "lowered the error"), ("same", "left it unchanged")), "worse" if b > a else "better", feedback={"better": "Compare the two numbers.", "same": "They differ.", "worse": "Compare the two numbers."}))


G.add("m6_window", "CC8-M6", "Lengthen the window", "Compare window lengths θ with the same d and Δt. State only what THIS run measured.", fields_for=_m6_window_fields, pass_message="A longer window asks the same few modes to cover more history.")


def _m6_step_fields(card):
    a, b = E("two_tone", 1.0, 0.05, 4)["mae"], E("two_tone", 1.0, 0.01, 4)["mae"]
    return (num("coarse", "MAE for Δt = 0.05 s (d = 4, θ = 1 s)", a, tol=0.004), num("fine", "MAE for Δt = 0.01 s", b, tol=0.004),
            one("align", "These two errors are comparable because they are scored…", O(("time", "at the same physical evaluation times and lags"), ("index", "at the same sample index"), ("last", "at the last sample")), "time", feedback={"index": "The same index is a different time for different Δt.", "last": "Score cells on the common physical grid."}))


G.add("m6_step", "CC8-M6", "Coarse versus fine steps", "Compare two supported step sizes at matched physical times.", fields_for=_m6_step_fields, pass_message="The finer step integrates the same equations more accurately.")


def _pulse_cell(d: int) -> tuple[float, float, float]:
    e = E("pulse", CAN["theta"], CAN["dt"], d)
    ti, li = e["times"].index(2.5), e["lags"].index(0.3)
    return e["estimates"][ti][li], e["truths"][ti][li], e["errors"][ti][li]


def _m6_detail_fields(card):
    return (num("est2", "The d = 2 estimate of the sample 0.3 s before t = 2.5 s (inside the pulse)", _pulse_cell(2)[0], tol=0.01), num("est6", "The d = 6 estimate of the same sample", _pulse_cell(6)[0], tol=0.01),
            one("missed", "The low-dimension estimate…", O(("smooth", "smooths away much of the sharp pulse"), ("exact", "reproduces the pulse"), ("none", "is unrelated to the pulse")), "smooth", feedback={"exact": "Compare it with the actual value.", "none": "It is related but damped."}))


G.add("m6_detail", "CC8-M6", "Memory versus detail", "Reconstruct a sharp pulse with few and with many modes (θ = 1 s). Compare the estimate with the actual sample.", fields_for=_m6_detail_fields, pass_message="Few modes keep the broad shape and lose the sharp detail.")


def _m6_cost_fields(card):
    n = M.n_samples(CAN["dt"])
    return (num("updates", "State updates for a 5 s run at Δt = 0.01 s", float(n), tol=0.1), num("ops", "Multiply-adds for d = 4 over that run (steps × (d² + d))", float(M.ops(4, n)), tol=0.5),
            one("claim", "An operation count says…", O(("proxy", "how much arithmetic the update needs - it is not a wall-clock measurement"), ("time", "exactly how long it takes"), ("quality", "how accurate the memory is")), "proxy", feedback={"time": "Wall-clock time depends on hardware.", "quality": "Cost and accuracy are different things."}))


G.add("m6_cost", "CC8-M6", "Latency and compute", "Count updates and multiply-adds for a bounded run.", fields_for=_m6_cost_fields, pass_message="Cost is a proxy count; accuracy is measured separately.")
TASK_TARGET = 0.06


def cheapest_d(sig: str) -> int:
    return next(d for d in range(1, 7) if E(sig, CAN["theta"], CAN["dt"], d)["mae"] <= TASK_TARGET)


def _m6_task_fields(card):
    return (num("d_trend", "Smallest d with MAE ≤ 0.06 on the slow trend", float(cheapest_d("trend_wave")), tol=0.1), num("d_pulse", "Smallest d with MAE ≤ 0.06 on the pulse signal", float(cheapest_d("pulse")), tol=0.1),
            one("lesson", "Different signals need…", O(("diff", "different dimensions for the same objective"), ("same", "the same dimension"), ("max", "always d = 6")), "diff", feedback={"same": "Compare your two answers.", "max": "The slow trend needs far fewer."}))


G.add("m6_task", "CC8-M6", "Best configuration is task-dependent", "Objective: the smallest d whose MAE on a TUNING signal is at most 0.06 (θ = 1 s, Δt = 0.01 s). Find it for a slow trend and for a sharp pulse.", fields_for=_m6_task_fields, pass_message="The right d depends on the signal and on the objective.")
_SPLIT = (("t", "trend_wave (tuning)"), ("p", "pulse (tuning)"), ("w", "two_tone (tuning)"), ("m", "mixed (evaluation)"), ("f", "fast_wave (evaluation)"), ("r", "pulse_train (evaluation)"))
G.add("m6_split", "CC8-M6", "Tune without peeking", "Choose which signals may be used to choose a configuration, and spot the leak.",
      (many("allowed", "Signals allowed for choosing d, θ, Δt", _SPLIT, {"t", "p", "w"}, feedback={"m": "Evaluation signals must stay unseen.", "f": "Evaluation signals must stay unseen.", "r": "Evaluation signals must stay unseen."}),
       one("leak", "Which workflow leaks the evaluation set?", O(("pick_eval", "choosing d by the lowest error on the evaluation signals"), ("pick_tune", "choosing d by the lowest error on the tuning signals"), ("report", "reporting the chosen setting's error on the evaluation signals")), "pick_eval", feedback={"pick_tune": "That is the correct use of the tuning set.", "report": "Reporting on unseen evaluation data is the point."})),
      pass_message="Tune on the tuning signals; report once on the evaluation signals.")


def write_claims() -> dict[str, str]:
    a, b = E("two_tone", 1.0, 0.01, 2)["mae"], E("two_tone", 1.0, 0.01, 4)["mae"]
    c2, c4 = M.ops(2, 500), M.ops(4, 500)
    return {"good": f"At θ = 1 s and Δt = 0.01 s, raising d from 2 to 4 cut the MAE on the two-oscillation tuning signal from {a:.3f} to {b:.3f} while the update cost rose from {c2} to {c4} multiply-adds; this is one signal and one step size.",
            "all": "A higher d is always better.", "exact": "With d = 4 the history is recovered exactly.", "time": f"Doubling d doubles the wall-clock speed cost."}


def _m6_write_fields(card):
    c = write_claims()
    return (one("claim", "The supported trade-off statement", tuple(c.items()), "good", feedback={"all": "One run does not show 'always'.", "exact": "The error is nonzero.", "time": "Operation counts are not wall-clock measurements."}),
            many("parts", "A trade-off statement needs…", O(("res", "resolution (error)"), ("hor", "horizon (θ)"), ("cost", "cost"), ("caveat", "one limitation"), ("mood", "enthusiasm")), {"res", "hor", "cost", "caveat"}, feedback={"mood": "Not part of the evidence."}))


G.add("m6_writeup", "CC8-M6", "Write the trade-off", "Summarise resolution, horizon and cost with one measured result and one limitation.", fields_for=_m6_write_fields, pass_message="Resolution, horizon, cost - plus what the measurement cannot say.")


# =================================================================================== Mission 7 · Memory Under Stress ===========================================================
G.add("m7_case", "CC8-M7", "The stress case", "Before running anything, predict which stress will hurt a d = 4 window memory the most. It is recorded alongside the evidence.",
      (any_choice("stress", "My prediction", O(("gap", "a missing interval"), ("noise", "measurement noise"), ("pulse", "a sharp event"), ("step", "an oversized step"))),), pass_message="Prediction recorded - the evidence will decide.")


def gap_runs() -> dict:
    base = ("two_tone", 1.0, 0.05, 4)
    g = S.GAP
    return {"hold": E(*base, 0.0, g, "hold", "truth"), "zero": E(*base, 0.0, g, "zero", "record"), "mask": E(*base, 0.0, g, "mask", "truth")}


def _m7_missing_fields(card):
    r = gap_runs()
    rows = (("a", "sample at 2.55 s: no reading was taken"), ("b", "sample at 1.00 s: the sensor read 0.0"), ("c", "sample at 1.05 s: the sensor read 0.4"))
    return (match("kinds", "Entry → kind", rows, O(("missing", "missing (unknown)"), ("zero", "an observed zero"), ("value", "an observed nonzero value")), {"a": "missing", "b": "zero", "c": "value"}, feedback={("a", "zero"): "No reading is not the same as a reading of 0.", ("b", "missing"): "The sensor did read a value: 0.0."}),
            num("n_missing", "Samples inside the declared gap [2.5 s, 3.0 s) at Δt = 0.05 s", float(r["mask"]["missing_samples"]), tol=0.1), num("hold", "MAE under 'hold' (repeat the last observation), scored against the clean signal", r["hold"]["mae"], tol=0.004),
            num("mask", "MAE under 'mask' (inject nothing, score only observed samples)", r["mask"]["mae"], tol=0.004))


G.add("m7_missing", "CC8-M7", "Missing samples", "A gap in the record is not a zero reading. Classify three entries, then compare two policies on the gap-stress case (d = 4, θ = 1 s, Δt = 0.05 s).", fields_for=_m7_missing_fields,
      pass_message="Missing means unknown: 'zero' invents data, 'hold' guesses, 'mask' scores only what was observed.")


def _m7_noise_fields(card):
    t, rc = E("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "truth")["mae"], E("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "record")["mae"]
    return (num("vs_truth", "MAE of the noisy-input reconstruction against the CLEAN signal (σ = 0.2)", t, tol=0.004), num("vs_record", "MAE against the NOISY record", rc, tol=0.004),
            one("target", "Reconstruction quality should be judged against…", O(("clean", "the clean underlying signal"), ("noisy", "the noisy record")), "clean", feedback={"noisy": "That rewards reproducing the noise."}))


G.add("m7_noise", "CC8-M7", "Noise and state drift", "Add fixed seeded noise (σ = 0.2) to the observed samples and compare the error against two different targets.", fields_for=_m7_noise_fields, pass_message="Compare with the clean signal: the record contains noise the memory should not be blamed for.")


def diag_fixture() -> dict:
    o = S.OVERSIZED
    return M.diagnostic_run(o["theta"], o["dt"], o["d"], 80)


def _m7_over_fields(card):
    r = diag_fixture()
    return (one("verdict", "With this oversized step the state…", O(("diverge", "diverges (its size explodes)"), ("settle", "settles to a steady value")), "diverge" if r["diverged"] else "settle", feedback={"settle": "Look at the state-norm trace on the log axis."}),
            num("first", "The first step at which the state exceeds the diagnostic bound", float(r["first_exceed"] or 0), tol=0.5), num("ind", "The Euler stability indicator max|1 + ρλ|", r["indicator"], tol=0.01),
            one("commit", "Can this setting be accepted into the dossier?", O(("no", "no - diagnostic runs are never committable"), ("yes", "yes")), "no", feedback={"yes": "The main path rejects ρ above 0.05, and diagnostic runs are never stored."}))


G.add("m7_oversized", "CC8-M7", "Oversized step", "A diagnostic-only sandbox runs a deliberately unsafe ratio (d = 6, θ = 1 s, Δt = 0.2 s). Read the state-norm trace.", fields_for=_m7_over_fields, pass_message="An indicator above 1 means the Euler recurrence amplifies its state: never an accepted setting.")


def _m7_few_fields(card):
    return (num("e2", "The error of the d = 2 estimate at the pulse (t = 2.5 s, lag 0.3 s)", _pulse_cell(2)[2], tol=0.01), num("e6", "The error of the d = 6 estimate at the same cell", _pulse_cell(6)[2], tol=0.01),
            one("cause", "The d = 2 failure is a limit of…", O(("cap", "the approximation capacity of two smooth modes"), ("bug", "a software bug"), ("noise", "random noise")), "cap", feedback={"bug": "The engine agrees with the independent oracle.", "noise": "No noise was added."}))


G.add("m7_fewmodes", "CC8-M7", "Too few modes", "Diagnose the loss of a sharp event at low d: compare the error at one cell for d = 2 and d = 6.", fields_for=_m7_few_fields, pass_message="Too few modes cannot represent a sharp event, however correct the code.")
G.add("m7_wrongwindow", "CC8-M7", "Wrong window length", "An event happened 1.4 s before 'now' but θ = 1.0 s. Normalize the look-back and decide what is supported.",
      (num("r", "r = τ/θ for τ = 1.4 s, θ = 1.0 s", 1.4, tol=0.001), num("lag_max", "The longest look-back (seconds) the θ = 1.0 s window can reconstruct", 1.0, tol=0.01),
       one("ok", "A reconstruction at r = 1.4 is…", O(("unsup", "not supported - it lies outside the declared window"), ("fine", "fine, the polynomial extends")), "unsup", feedback={"fine": "The basis is defined only on [0, 1]."})), pass_message="Beyond θ nothing is reconstructed: widen the window or accept the limit.")


def _m7_rec_fields(card):
    a, b = E("pulse", 1.0, 0.01, 2)["mae"], E("pulse", 1.0, 0.01, 4)["mae"]
    return (num("before", "MAE on the pulse signal with d = 2 (θ = 1 s, Δt = 0.01 s)", a, tol=0.004), num("after", "MAE after changing ONLY d to 4", b, tol=0.004),
            one("changed", "The variable that changed is…", O(("d", "the dimension d only"), ("many", "several settings at once")), "d", feedback={"many": "Only d differs between the two runs."}),
            one("causal", "Because only one setting changed, the improvement can be attributed to…", O(("d", "the change in d"), ("luck", "chance"), ("nothing", "nothing in particular")), "d", feedback={"luck": "The runs are deterministic.", "nothing": "A one-variable comparison supports attribution."}))


G.add("m7_recovery", "CC8-M7", "Recovery plan", "Apply a bounded repair to the sharp-pulse stress: change one setting and rerun.", fields_for=_m7_rec_fields, pass_message="One change, same case, before and after.")
_RISK = (("a", "The model reconstructs the recent window approximately, with measurable error."), ("b", "It is a bounded teaching variant, not a reproduction of full LMU training."), ("c", "It reconstructs the complete history exactly."), ("d", "It performs as published for LMU networks."), ("e", "It proves timing is perfectly preserved."))
G.add("m7_risk", "CC8-M7", "Risk label", "Select what the model supports and what it omits.", (many("ok", "Supported statements", _RISK, {"a", "b"}, feedback={"c": "Nothing here is exact.", "d": "No published result is reproduced.", "e": "Error is nonzero."}),), pass_message="State the scope: approximate recent window, teaching variant.")


# =================================================================================== Mission 8 · The Window-Defence Dossier (capstone) =========================================
def cap_cfg(card) -> dict:
    ev = (card or {}).get("gate_evidence") or {}

    def val(gid, fid, default):
        return (((ev.get(gid) or {}).get("answers")) or {}).get(fid, default)
    try:
        bench = str(val("m8_hypothesis", "bench", "mixed"))
        theta, dt = round(float(val("m8_params", "theta", 1.0)), 6), round(float(val("m8_params", "dt", 0.01)), 6)
        d = int(round(float(val("m8_dimension", "d", 4))))
        assert bench in S.EVAL_IDS and M.validate_setting(theta, dt, d) is None
    except (TypeError, ValueError, AssertionError):
        bench, theta, dt, d = "mixed", 1.0, 0.01, 4
    return {"bench": bench, "theta": theta, "dt": dt, "d": d}


def cap_exp(card) -> dict:
    c = cap_cfg(card)
    return E(c["bench"], c["theta"], c["dt"], c["d"])


G.add("m8_hypothesis", "CC8-M8", "Open the window dossier", "Choose the held-out benchmark signal for the dossier and record a hypothesis. The benchmark is scored only after the configuration is fixed.",
      (any_choice("bench", "Benchmark signal", tuple((s, f"{s}: {S.SIGNAL_TEXT[s]}") for s in S.EVAL_IDS)), any_choice("claim", "My hypothesis", O(("small", "a small d will be enough"), ("large", "a large d is needed"), ("window", "the window length θ will matter most")))),
      pass_message="Benchmark and hypothesis recorded.")


def _params_custom(answers: dict, card):
    try:
        th, dt = float(answers.get("theta")), float(answers.get("dt"))
    except (TypeError, ValueError):
        return {"ok": False, "fields": {}}
    out = {}
    if not any(abs(th - x) < 1e-9 for x in S.THETA_CHOICES):
        out["theta"] = {"state": WRONG, "message": f"Choose θ from {', '.join(fmt(x) for x in S.THETA_CHOICES)} seconds."}
    if not any(abs(dt - x) < 1e-9 for x in S.DT_CHOICES):
        out["dt"] = {"state": WRONG, "message": f"Choose Δt from {', '.join(fmt(x) for x in S.DT_CHOICES)} seconds."}
    if not out:
        msg = M.validate_setting(th, dt, 1)
        if msg:
            out["dt"] = {"state": WRONG, "message": msg}
    return {"ok": not out, "fields": out or {"theta": {"state": OK}, "dt": {"state": OK}}}


G.add("m8_params", "CC8-M8", "Set θ and Δt", "Choose the window θ (seconds) and the sample interval Δt (seconds). The main path accepts only Δt/θ ≤ 0.05 and the supported choices; unsafe settings can never be committed.",
      (Field(id="theta", label="Window θ (seconds)", kind="number", answer=0.0, tol=1000.0, unit="s"), Field(id="dt", label="Sample interval Δt (seconds)", kind="number", answer=0.0, tol=1000.0, unit="s"),
       one("unit", "Both θ and Δt are measured in…", O(("s", "seconds"), ("samples", "samples"), ("mixed", "θ in seconds, Δt in samples")), "s", feedback={"samples": "ρ = Δt/θ needs the same unit for both.", "mixed": "Keep one unit."})), custom=_params_custom, pass_message="Settings validated: units, supported values and the step-ratio cap.")
G.add("m8_dimension", "CC8-M8", "Choose the dimension", "Pick d (1-6) and justify it by capacity and cost.",
      (bounded("d", "Dimension d", 1, 6), one("why", "A larger d buys…", O(("cap", "more representational capacity for detail, at a higher per-update cost"), ("free", "more detail at no cost"), ("exact", "exact history")), "cap", feedback={"free": "The cost is d² + d per update.", "exact": "Nothing here is exact.", })),
      custom=whole("d"), pass_message="Dimension recorded.")


def _m8_run_fields(card):
    c = cap_cfg(card)
    e = cap_exp(card)
    m = state_at(e, S.NOW)
    f = [num("m0", f"m₀ at t = {S.NOW:g} s for your configuration on the {c['bench']} signal", m[0], tol=0.003)]
    if c["d"] >= 2:
        f.append(num("m1", "m₁ at the same time", m[1], tol=0.003))
    return tuple(f)


G.add("m8_run", "CC8-M8", "Run the memory", "Run your configuration on the benchmark and read the state at one time point.", fields_for=_m8_run_fields, pass_message="The state is recomputed from your own settings.")


def _m8_rec_fields(card):
    c = cap_cfg(card)
    e = cap_exp(card)
    ti = e["times"].index(S.NOW)
    li = round(c["theta"] / 2 / S.GRID)
    return (num("est", f"The estimate of the sample {c['theta'] / 2:g} s before t = {S.NOW:g} s", e["estimates"][ti][li], tol=0.005), num("cell", "Its absolute error against the actual sample", e["errors"][ti][li], tol=0.005), num("mae", "The MAE over every evaluation cell", e["mae"], tol=0.004))


G.add("m8_reconstruct", "CC8-M8", "Reconstruct the past", "Read one reconstruction in the middle of your window, its error and the overall MAE for your configuration.", fields_for=_m8_rec_fields, pass_message="Estimate, cell error and overall error - all recomputed.")


def _m8_base_fields(card):
    c = cap_cfg(card)
    e = cap_exp(card)
    lk = M.leaky_baseline(c["bench"], c["theta"], c["dt"])
    return (num("state", "Your configuration's MAE", e["mae"], tol=0.004), num("leaky", "The leaky-trace baseline (d = 1) MAE with the same θ and Δt", lk["mae"], tol=0.004), num("buf", "Values an exact ring buffer needs for your window", float(e["window_samples"]), tol=0.1),
            one("fair", "A fair baseline comparison scores each method on…", O(("same", "the same signal, times and lags"), ("best", "whatever cells flatter it"), ("train", "the tuning signals only")), "same", feedback={"best": "That is cherry-picking.", "train": "The benchmark is the held-out signal."}))


G.add("m8_baseline", "CC8-M8", "Benchmark the buffer", "Compare your state with the exact ring buffer (exact but large) and the simplest compact baseline.", fields_for=_m8_base_fields, pass_message="A baseline sets the scale: exact-and-large versus compact-and-rough.")


def claim_options(card) -> dict[str, str]:
    c, e = cap_cfg(card), cap_exp(card)
    lk = M.leaky_baseline(c["bench"], c["theta"], c["dt"])
    return {"good": f"On the held-out '{c['bench']}' signal, d = {c['d']} (θ = {fmt(c['theta'])} s, Δt = {fmt(c['dt'])} s) reached an MAE of {e['mae']:.3f} against {lk['mae']:.3f} for the d = 1 leaky trace, storing {c['d']} numbers instead of the {e['window_samples']} an exact buffer needs; "
                    f"the reconstruction is approximate and was scored on this one signal.", "exact": f"With d = {c['d']} the history is recovered exactly.", "always": "This configuration is best for every signal.", "wall": "The state runs faster in wall-clock time than a buffer."}


def _m8_defend_fields(card):
    c = claim_options(card)
    return (one("claim", "The claim your evidence supports", tuple(c.items()), "good", feedback={"exact": "Reconstruction error is nonzero.", "always": "One benchmark does not show that.", "wall": "No timing was measured."}),
            many("caveats", "Caveats that must accompany it", O(("approx", "reconstruction is approximate"), ("one", "one benchmark signal and one seed-free deterministic run"), ("model", "a bounded teaching variant, not full LMU training"), ("exact", "it recovers history exactly")), {"approx", "one", "model"}, feedback={"exact": "Nothing here is exact."}),
            num("ratio", "Buffer values ÷ your state values", cap_exp(card)["window_samples"] / cap_cfg(card)["d"], tol=0.01))


G.add("m8_defend", "CC8-M8", "Defend the limitation", "State the task, the measured advantage, and the failure boundary with numerical support and a caveat.", fields_for=_m8_defend_fields, pass_message="Task, measurement, ratio and caveat recorded.")


def _commit_custom(answers: dict, card: dict | None) -> dict:
    from components.cognitive_computing import cc8_journal as J                                   # local import: the journal module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    return {"ok": not fails, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)] if fails else []}


G.add("m8_commit", "CC8-M8", "Commit the time-window report", "Everything in the report is recomputed from your inputs. Confirm what you reviewed, then commit.",
      (many("review", "I reviewed…", O(("cfg", "the benchmark and settings θ, Δt, d"), ("run", "the state and the reconstruction"), ("base", "the baselines"), ("claim", "the claim and its caveats")), {"cfg", "run", "base", "claim"}, wrong="Review every part before committing."),
       one("stored", "When this report is loaded again…", O(("recompute", "the states, errors and checks are recomputed from my settings; a stored 'validated' flag is ignored"), ("trust", "the saved numbers are trusted")), "recompute", feedback={"trust": "The report never trusts a stored value."})),
      custom=_commit_custom, pass_message="Time-window report committed.")


# =================================================================================== stage map =================================================================================================
_LABS = {1: ("cc8_window_lab", "window"), 2: ("cc8_window_lab", "state"), 3: ("cc8_basis_lab", "basis"), 4: ("cc8_basis_lab", "recurrence"), 5: ("cc8_replay_lab", "replay"), 6: ("cc8_replay_lab", "tradeoff"),
         7: ("cc8_stress_lab", "stress"), 8: ("cc8_stress_lab", "dossier")}
_VIEWS_BY_MISSION = {1: ("opener", "theta", "rate", "buffer", "state", "compare", "budget", "plan"), 2: ("story", "units", "ratio", "update", "carry", "matched", "notstate", "contract"),
                     3: ("zoo", "normalize", "constant", "linear", "quadratic", "shapes", "dimension", "audit"), 4: ("build", "sign", "amul", "bu", "euler", "guard", "replay", "oracle"),
                     5: ("rule", "onemode", "twomode", "scan", "errlag", "heatmap", "buffer", "approx"), 6: ("dimension", "window", "step", "detail", "cost", "task", "split", "writeup"),
                     7: ("case", "missing", "noise", "oversized", "fewmodes", "wrongwindow", "recovery", "risk"), 8: ("hypothesis", "params", "dimension", "run", "reconstruct", "baseline", "defend", "commit")}
STAGES: list[tuple[str, str, str, str, str | None]] = []                       # (stage id, component, mode, view, gate id; None for the one ungated opener)
for _m in range(1, 9):
    for _s, _view in enumerate(_VIEWS_BY_MISSION[_m], start=1):
        STAGES.append((f"CC8-M{_m}-S{_s}", _LABS[_m][0], _LABS[_m][1], _view, None if (_m, _s) == (1, 1) else f"m{_m}_{_view}"))
GATE_VIEWS = {(mode, view): gid for _sid, _c, mode, view, gid in STAGES if gid}
assert len(STAGES) == 64 and len(GATES) == 63 and {g for *_x, g in STAGES if g} == set(GATES), (len(STAGES), len(GATES), set(GATES) ^ {g for *_x, g in STAGES if g})
