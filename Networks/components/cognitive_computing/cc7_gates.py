"""Structured assessment gates for Cognitive Computing Arc 7 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback, staged hints, worked path) plus a pure checker.
Answer keys are computed here from the production LIF engine (cross-checked against the independent exact-arithmetic oracle in the tests), lazily and once, and stay server-side: the mission
YAML only names a view; the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and never contain the correct value. `STAGES` is the single map
from every instructional stage to its lab view and gate. Everything is a deterministic teaching simulation in normalised units."""

from __future__ import annotations

import math
from functools import lru_cache
from types import SimpleNamespace

from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing.cclab_gates import (OK, WRONG, Field, GateSet, O, any_choice, bounded, hint, many, match, num, one, whole)

G = GateSet("CC7")
GATES = G.gates
gate_fields = G.fields
check_gate = G.check
R2, R3 = 2, 3                                                          # the refractory settings the missions use most
HERE = S.TUNING["steps"]


# --- shared canonical runs (lazy; every one comes from the engine) ---------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=64)
def const_run(i: float, steps: int = 40, alpha: float = 0.9, th: float = 0.6, refractory: int = 0, reset: bool = True) -> dict:
    return M.lif_run([float(i)] * steps, M.LIFConfig(alpha=alpha, v_th=th, refractory=refractory, reset=reset))


@lru_cache(maxsize=1)
def K() -> SimpleNamespace:
    w = const_run(1.0, 40)
    s = w["spikes"]
    return SimpleNamespace(run=w, spikes=s, first=s[0], v_cross=w["steps"][s[0] - 1]["v_pre"], v_next=w["steps"][s[0]]["v_post"],
                           v10_noreset=const_run(1.0, 40, reset=False)["steps"][s[0]]["v_post"])


def fmt(x: float) -> str:
    return f"{x:g}"


# =================================================================================== Mission 1 · Threshold Watch =============================================================
G.add("m1_event_signal", "CC7-M1", "Event or signal?", "Toggle between the raw membrane voltage and the spike events. Decide what kind of quantity each of these is.",
      (match("kinds", "Quantity → kind", (("v", "membrane voltage v_t"), ("s", "spike indicator s_t"), ("i", "input current I_t"), ("n", "spike count in a window")),
             O(("real", "a real-valued signal"), ("event", "a 0/1 event marker"), ("count", "a count derived from the events")), {"v": "real", "s": "event", "i": "real", "n": "count"},
             feedback={("s", "real"): "The marker is either on or off at a step.", ("v", "event"): "The voltage takes many values between events.", ("n", "event"): "A count adds up events over a window."}),),
      pass_message="Voltage and current are continuous signals; spikes are discrete events; counts are derived from the events.")


def _m1_threshold_fields(card):
    return (one("cross_a", "With threshold 0.7: does the voltage ever reach it within 40 steps?", O(("yes", "yes"), ("no", "no")), "yes" if M.first_crossing([0.8] * 40, 0.9, 0.7) else "no", feedback={"no": "Compare the highest value on the curve with the line."}),
            one("cross_b", "With threshold 0.85: does the voltage ever reach it?", O(("yes", "yes"), ("no", "no")), "yes" if M.first_crossing([0.8] * 40, 0.9, 0.85) else "no", feedback={"yes": "Where does this curve level off?"}),
            num("first_a", "The first step at which the voltage reaches 0.7", float(M.first_crossing([0.8] * 40, 0.9, 0.7) or 0), tol=0.5, fb=hint("Read the step number where the curve first touches the line.")))


G.add("m1_threshold", "CC7-M1", "Threshold line", "A constant current I = 0.8 drives the membrane (α = 0.9, no reset needed yet). Move the threshold line and decide, for two thresholds, whether the voltage ever reaches it - and when.",
      fields_for=_m1_threshold_fields, pass_message="An event needs the voltage to reach the line; a curve that levels off below it never produces one.")


def _m1_nocross_fields(card):
    opts = (0.5, 0.6, 0.7, 1.0)
    silent = {fmt(i) for i in opts if const_run(i, 60)["n"] == 0}
    return (many("silent", "Currents that never produce a spike with threshold 0.6 in 60 steps", O(*[(fmt(i), f"I = {fmt(i)}") for i in opts]), silent, feedback={fmt(0.7): "Where does this current's curve level off?", fmt(1.0): "Where does this current's curve level off?"}),
            num("vmax", "The highest voltage reached by I = 0.5 within 60 steps", max(M.membrane(const_run(0.5, 60))), tol=0.003, fb=hint("The no-reset curve approaches the current from below: 0.5 × (1 − 0.9^60).")),
            one("lever", "To stop a spiking cell from spiking you could…", O(("both", "lower the current below the threshold, or raise the threshold above the level the voltage settles at"), ("one", "only lower the current"), ("none", "neither: spikes cannot be prevented")), "both",
                feedback={"one": "The threshold is a setting too.", "none": "Either setting can be changed."}))


G.add("m1_nocross", "CC7-M1", "No crossing, no spike", "The voltage settles at the level of the current. Lower the current or raise the threshold and find which currents stay silent.", fields_for=_m1_nocross_fields,
      pass_message="If the level the voltage settles at stays below the threshold, the cell never fires - the threshold is a rule, not a decoration.")


def _m1_marker_fields(card):
    return (num("first", "The first spike step with I = 1, α = 0.9, threshold 0.6", float(K().first), tol=0.1, fb=hint("Scrub the cursor to the first step where the voltage line meets the threshold.")),
            num("v_cross", "The voltage at that step (just before any reset)", K().v_cross, tol=0.002),
            one("where", "The event marker is placed on the step where…", O(("at", "the voltage first reaches the threshold"), ("after", "the step after the voltage reaches it"), ("start", "the stimulus starts")), "at", feedback={"after": "The rule is v_t ≥ threshold at that same step.", "start": "The stimulus start is a different time."}))


G.add("m1_marker", "CC7-M1", "The event marker", "Scrub the time cursor along the worked example (constant I = 1, α = 0.9, threshold 0.6) and place the marker on the first event.", fields_for=_m1_marker_fields,
      worked="v_t = 0.9·v_(t−1) + 0.1; the first v_t ≥ 0.6 is the event step.", pass_message="The first event is the first step whose voltage reaches the threshold; steps are counted from 1.")


def _m1_reset_fields(card):
    k = K()
    return (num("v_after", "The stored voltage right after the event (reset rule)", 0.0, tol=0.001),
            num("v_next_reset", "The voltage at the next step WITH the reset (same current)", k.v_next, tol=0.002, fb=hint("After the reset v = 0; apply v = 0.9·0 + 0.1·1.")),
            num("v_next_none", "The voltage at the next step if the reset were forgotten (diagnostic)", k.v10_noreset, tol=0.002, fb=hint("Without a reset the voltage carries on: 0.9 × (the crossing value) + 0.1.")),
            one("rule", "The reset is…", O(("rule", "a rule the model declares - biology is not being claimed"), ("law", "a law of every neuron"), ("noise", "random")), "rule", feedback={"law": "This is a teaching model with a declared rule.", "noise": "The reset is deterministic."}))


G.add("m1_reset", "CC7-M1", "Reset is a rule", "After the event the model resets the voltage to zero. Toggle the reset and compare the next step with and without it.", fields_for=_m1_reset_fields,
      pass_message="Reset is a declared model rule: it changes what the next steps look like.")

_SCOPE = (("a", "In this model, a spike is recorded at a step when v_t ≥ the threshold."), ("b", "The numbers are normalised teaching units."), ("c", "Changing one setting at a time shows what that setting does in this model."),
          ("d", "This proves that real neurons reset to exactly zero."), ("e", "A threshold of 0.6 is the real threshold of a biological cell."), ("f", "Fewer spikes always means less energy."))
G.add("m1_scope", "CC7-M1", "What the model is not", "Audit these claims about the teaching LIF model. Select every claim the model itself supports.",
      (many("ok", "Supported claims", _SCOPE, {"a", "b", "c"}, feedback={"d": "A declared rule in a teaching model proves nothing about biology.", "e": "The units here are normalised, not millivolts.", "f": "Nothing here measures energy."}, lo=1),),
      pass_message="The model supports statements about its own rules and numbers; it makes no biological or hardware claim.")


def _m1_plan_fields(card):
    after = const_run(0.5, 40)["n"]
    return (one("variable", "The one variable to change", O(("current", "the input current"), ("many", "the current and the leak together"), ("nothing", "nothing")), "current", feedback={"many": "Change one variable and hold the rest.", "nothing": "A controlled test must change one thing."}),
            many("fixed", "Settings to hold fixed", O(("alpha", "the leak factor α"), ("threshold", "the threshold"), ("steps", "the run length"), ("reset", "the reset rule"), ("mood", "the learner's mood")), {"alpha", "threshold", "steps", "reset"}, feedback={"mood": "Not a setting of the experiment."}),
            one("prediction", "A falsifiable prediction for I = 0.5 (threshold 0.6, 40 steps)", O(("none", "no spike appears"), ("same", "the spike appears at the same step"), ("earlier", "the spike appears earlier")), "none" if after == 0 else "same", feedback={"same": "Test it against the level the voltage settles at.", "earlier": "A smaller current charges more slowly.", "none": "Run the experiment before trusting the prediction."}))


G.add("m1_plan", "CC7-M1", "Sketch a prediction", "Plan the next experiment: change I from 1.0 to 0.5. Choose the variable, the settings to hold fixed, and a prediction the result can contradict.", fields_for=_m1_plan_fields,
      pass_message="A controlled test changes one variable, holds the rest and states a prediction that can fail.")


# =================================================================================== Mission 2 · The Leaky-Bucket Lab ========================================================
PIECE = [0.5] * 4 + [1.0] * 4 + [0.2] * 4                                    # a piecewise input current used by Mission 2's first stage


G.add("m2_current", "CC7-M2", "Current comes in", "The input current is piecewise constant. Read it at specific steps - the voltage at a step depends on this input AND on what the bucket already holds.",
      (num("i3", "Input current at step 3", PIECE[2], tol=0.01), num("i6", "Input current at step 6", PIECE[5], tol=0.01), num("i10", "Input current at step 10", PIECE[9], tol=0.01),
       one("dep", "The voltage v_t depends on…", O(("both", "the current input I_t and the retained voltage v_(t−1)"), ("input", "the current input only"), ("past", "the past voltage only")), "both",
           feedback={"input": "Check what the update equation multiplies by α.", "past": "The update also adds the new input."})), pass_message="Each update mixes the retained voltage with the new input.")


def _leak_fields(card):
    return (num("alpha_a", "α = exp(−Δt/τ) for τ = 10 and Δt = 1", M.alpha_from_tau(10.0, 1.0), tol=0.0006, fb=hint("Compute exp(−0.1).")),
            num("alpha_b", "α for τ = 5 and Δt = 1", M.alpha_from_tau(5.0, 1.0), tol=0.0006),
            one("conv", "This course computes the leak factor as…", O(("exp", "α = exp(−Δt/τ), the exact retention over one step"), ("euler", "α = 1 − Δt/τ, a first-order approximation"), ("either", "either, mixed freely")), "exp",
                feedback={"euler": "That is Euler's approximation; this course keeps one convention.", "either": "Mixing conventions silently changes the results."}))


G.add("m2_leak", "CC7-M2", "The leak factor", "The retention factor α is the fraction of the voltage kept per step. A time constant τ and a step Δt give α. Compute it for two settings and state the convention in use.", fields_for=_leak_fields,
      pass_message="α near 1 means a slow leak; the convention is exact-exponential, stated once.")


def _update_fields(card):
    return (num("v1", "v₁ for α = 0.9, I = 1, v₀ = 0", 0.1, tol=0.002), num("keep", "Retained part α·v_prev for α = 0.8, v_prev = 0.3", 0.8 * 0.3, tol=0.002), num("inject", "Injected part (1 − α)·I for α = 0.8, I = 0.5", 0.2 * 0.5, tol=0.002),
            num("v_mid", "The updated voltage for that same mid-run example", 0.8 * 0.3 + 0.2 * 0.5, tol=0.002))


G.add("m2_update", "CC7-M2", "One update by hand", "Apply v_t = α·v_(t−1) + (1 − α)·I_t. First the opening step of the worked example, then a mid-run step with different numbers.", _update_fields(None), worked="v₁ = 0.9·0 + 0.1·1; mid-run: 0.8·0.3 + 0.2·0.5.",
      pass_message="Each update = a retained part plus an injected part.")
G.add("m2_carry", "CC7-M2", "Carry the voltage", "Continue the worked example (α = 0.9, I = 1) one step at a time, carrying each result into the next update.",
      (num("v2", "v₂", 0.19, tol=0.002), num("v3", "v₃", 0.271, tol=0.002), one("source", "v₃ is computed from…", O(("prev", "v₂ and I₃"), ("v0", "v₀ only"), ("clock", "the step number only")), "prev", feedback={"v0": "Each step uses the previous step.", "clock": "The step number is not in the formula."})),
      worked="v₂ = 0.9·0.1 + 0.1; v₃ = 0.9·0.19 + 0.1.", pass_message="Each step carries the previous voltage forward.")


def _steady_fields(card):
    return (num("ss", "The level the no-reset voltage settles at for I = 0.7", 0.7, tol=0.002), num("v10", "The voltage after 10 steps for I = 0.7", M.alpha_step_response(0.9, 0.7, 10), tol=0.003, fb=hint("0.7 × (1 − 0.9^10).")),
            num("first", "The first step at which I = 0.7 reaches the threshold 0.6", float(M.first_crossing([0.7] * 80, 0.9, 0.6)), tol=0.5),
            one("side", "The no-reset voltage approaches its steady level…", O(("below", "from below, never exceeding it"), ("above", "from above"), ("osc", "by oscillating")), "below", feedback={"above": "It starts at 0 and climbs.", "osc": "The recurrence is monotone for a constant input."}))


G.add("m2_steady", "CC7-M2", "Steady-state intuition", "With a constant input and no reset the voltage settles. Extend the trace and read how it approaches the level.", fields_for=_steady_fields, pass_message="v_k = I·(1 − α^k): the voltage approaches I from below, so a threshold under I is crossed eventually.")


def _tau_fields(card):
    a, b = M.first_crossing([1.0] * 80, 0.8, 0.6), M.first_crossing([1.0] * 80, 0.95, 0.6)
    return (num("t_fast", "First crossing step for A (α = 0.8, I = 1, threshold 0.6)", float(a), tol=0.5), num("t_slow", "First crossing step for B (α = 0.95)", float(b), tol=0.5),
            one("earlier", "Which cell reaches the threshold earlier?", O(("A", "A (α = 0.8)"), ("B", "B (α = 0.95)")), "A" if a < b else "B", feedback={"A": "Compare the two crossing steps you read.", "B": "Compare the two crossing steps you read."}))


G.add("m2_tau", "CC7-M2", "Time-constant trade-off", "Two cells see the same current. A leaks faster (α = 0.8); B leaks slower (α = 0.95). Change one factor at a time and compare when each reaches the threshold.", fields_for=_tau_fields,
      pass_message="A faster leak charges quickly but also forgets quickly; a slower leak integrates longer.")


def _sampling_fields(card):
    t1 = M.first_crossing([1.0] * 80, M.alpha_from_tau(10, 1), 0.6)
    t3 = M.first_crossing([1.0] * 80, M.alpha_from_tau(10, 3), 0.6)
    return (num("t1", "Event time (in time units) with Δt = 1 and τ = 10", float(t1 * 1), tol=0.5, fb=hint("Event time = (step index) × Δt.")), num("t3", "Event time with Δt = 3 and τ = 10", float(t3 * 3), tol=0.5),
            one("claim", "Changing the sampling step Δt…", O(("shift", "can change the event time, because the discrete model changes"), ("same", "never changes the event time"), ("nothing", "only changes the plot")), "shift", feedback={"same": "You just computed two different times.", "nothing": "The events themselves move."}))


G.add("m2_sampling", "CC7-M2", "Sampling matters", "The same continuous-time cell (τ = 10) is sampled at Δt = 1 and at Δt = 3, same current I = 1, threshold 0.6, with α = exp(−Δt/τ). Convert each first-event step into time units.", fields_for=_sampling_fields,
      pass_message="Discretisation is a modelling choice; a coarser step can move the event time.")


def audit_table() -> list[dict]:
    exp = const_run(1.0, 12)
    bad = const_run(1.0, 12, reset=False)
    return [{"step": e["t"], "expected v_t": round(e["v_post"], 4), "engine v_t": round(b["v_post"], 4)} for e, b in zip(exp["steps"], bad["steps"])]


def first_mismatch() -> int:
    return next(r["step"] for r in audit_table() if abs(r["expected v_t"] - r["engine v_t"]) > 1e-9)


G.add("m2_audit", "CC7-M2", "Voltage audit", "A reference table gives the expected stored voltage at every step of the worked example; an engine under test reports its own. Compare them step by step.",
      (num("step", "The first step at which they disagree", float(first_mismatch()), tol=0.1),
       one("bug", "What bug explains the disagreement?", O(("reset", "the reset after an event was forgotten"), ("alpha", "α was entered wrongly"), ("thr", "the threshold is off by one step")), "reset", feedback={"alpha": "The early steps agree, so α is right.", "thr": "The event itself is at the same step."})),
      pass_message="Compare every intermediate value: the first mismatch usually points at the cause.")


# =================================================================================== Mission 3 · First Spike =================================================================
def _first_fields(card):
    a, b = M.first_crossing([1.0] * 80, 0.9, 0.5), M.first_crossing([1.0] * 80, 0.9, 0.8)
    return (num("first_a", "First crossing step with threshold 0.5 (I = 1, α = 0.9)", float(a), tol=0.1), num("first_b", "First crossing step with threshold 0.8", float(b), tol=0.1))


G.add("m3_first", "CC7-M3", "Scan for the crossing", "Move the threshold and find the exact first step at which v_t ≥ threshold for I = 1, α = 0.9.", fields_for=_first_fields, pass_message="A higher threshold moves the first event later.")

EM = {"alpha": 0.8, "th": 0.7}


def _emit_fields(card):
    run = const_run(1.0, 20, alpha=0.8, th=0.7)
    t = run["spikes"][0]
    return (num("t", "The step of the first event (α = 0.8, threshold 0.7, I = 1)", float(t), tol=0.1), num("v_pre", "The voltage that crossed the threshold at that step", run["steps"][t - 1]["v_pre"], tol=0.002), num("v_post", "The voltage stored at the end of that same step", run["steps"][t - 1]["v_post"], tol=0.001),
            one("recorded", "The spike is recorded from…", O(("pre", "the pre-reset value"), ("post", "the post-reset value of 0")), "pre", feedback={"post": "After the reset the value is far below the threshold."}))


G.add("m3_emit", "CC7-M3", "Emit before reset", "A transition has two numbers: the voltage that crossed the threshold and the voltage left behind after the reset. Return the event step and the two voltages.", fields_for=_emit_fields,
      pass_message="Record the event from the pre-reset value, then reset in the same step.")


def _resume_fields(card):
    run = const_run(1.0, 20, alpha=0.8, th=0.7)
    t = run["spikes"][0]
    return (num("v1", "The voltage one step after the event", run["steps"][t]["v_post"], tol=0.002), num("v2", "The voltage two steps after the event", run["steps"][t + 1]["v_post"], tol=0.002))


G.add("m3_resume", "CC7-M3", "Reset and resume", "The event happens at the step shown, and the cell resets. Continue the update (α = 0.8, I = 1) for the next two steps.", fields_for=_resume_fields, pass_message="After a reset the update restarts from the reset voltage.")

EQ = S.EQUALITY


def _edge_fields(card):
    run = M.lif_run([EQ["I"]] * 3, M.LIFConfig(alpha=EQ["alpha"], v_th=EQ["v_th"]))
    return (num("step", "The step at which this cell fires (α = 0.5, threshold 0.5, I = 1)", float(run["spikes"][0]), tol=0.1),
            one("rule", "The declared rule for a voltage exactly equal to the threshold is…", O(("ge", "equality counts: spike iff v ≥ threshold"), ("gt", "equality does not count: spike iff v > threshold")), "ge", feedback={"gt": "This model's declared event rule includes equality."}))


G.add("m3_edge", "CC7-M3", "Threshold edge case", "At the first step this fixture's voltage equals the threshold exactly (0.5 = 0.5). Apply the declared rule.", fields_for=_edge_fields, pass_message="The model's convention is v ≥ threshold, so the equality case fires - and every test pins that boundary.")


def _nospike_fields(card):
    r = const_run(0.55, 40)
    return (num("n", "Spike count for I = 0.55 (threshold 0.6, 40 steps)", float(r["n"]), tol=0.1), num("vmax", "The highest voltage reached", max(M.membrane(r)), tol=0.003),
            one("latency", "The first-spike latency of a train with no spike is…", O(("undef", "undefined (there is no first spike)"), ("zero", "0"), ("len", "the length of the run")), "undef", feedback={"zero": "Zero would mean a spike at the onset.", "len": "That would invent an event."}))


G.add("m3_nospike", "CC7-M3", "No-spike case", "A subthreshold current produces an empty raster. Run it and handle the edge case honestly.", fields_for=_nospike_fields, pass_message="No spike means count 0 and an undefined latency - not a latency of zero.")


def _multi_fields(card):
    s = K().spikes
    return (num("n", "Spike count in 40 steps (I = 1, α = 0.9, threshold 0.6, reset on)", float(len(s)), tol=0.1), num("final", "The step of the last spike", float(s[-1]), tol=0.1),
            one("period", "The spikes are equally spaced because…", O(("reset", "the reset returns the voltage to the same start every time"), ("noise", "of random noise"), ("clock", "an external clock forces them")), "reset", feedback={"noise": "Nothing random is in this run.", "clock": "The spacing comes from the dynamics."}))


G.add("m3_multi", "CC7-M3", "Multiple spikes", "A sustained input with the reset on fires repeatedly. Move the time cursor across the cycles and count.", fields_for=_multi_fields, pass_message="Charge, fire, reset, repeat: the same cycle gives equally spaced events.")


def _count_fields(card):
    s = K().spikes
    n, T = M.window_count(s, 9, 27), M.window_duration(9, 27)
    return (num("n", "Spike count in the window [9, 27] (both ends included)", float(n), tol=0.1), num("T", "The window duration T", float(T), tol=0.1), num("rate", "The rate N/T over that window", n / T, tol=0.0006),
            one("conv", "An inclusive window [a, b] has duration…", O(("incl", "b − a + 1 steps"), ("excl", "b − a steps")), "incl", feedback={"excl": "Count both ends: step a is one of the steps."}))


G.add("m3_count", "CC7-M3", "Event count", "Use the declared inclusive window convention on the spike train: the window includes both end steps.", fields_for=_count_fields, pass_message="Rate = N/T per step with T = b − a + 1.")


def _audit3_fields(card):
    good = K().spikes[:4]
    bad = const_run(1.0, 40, reset=False)["spikes"]
    opts = ((", ".join(map(str, good)), "A: " + ", ".join(map(str, good))), (", ".join(map(str, bad[:4])), "B: " + ", ".join(map(str, bad[:4]))), ("10, 19, 28, 37", "C: 10, 19, 28, 37"), ("8, 16, 24, 32", "D: 8, 16, 24, 32"))
    return (one("seq", "Which event sequence matches the voltage trace?", opts, opts[0][0], feedback={opts[1][0]: "These events come every step - what must the voltage do for that?", opts[2][0]: "Check the first crossing.", opts[3][0]: "Check the first crossing."}),
            num("n_bug", "The spike count in 40 steps when the reset is forgotten", float(len(bad)), tol=0.1))


G.add("m3_audit", "CC7-M3", "Trace-to-event audit", "Four recorded event sequences are offered for the voltage trace. One matches the oracle; one comes from an implementation that forgot the reset.", fields_for=_audit3_fields, pass_message="Cross-check the voltage and the event train against an independent oracle.")


# =================================================================================== Mission 4 · Pause, Reset, Recover =======================================================
G.add("m4_why", "CC7-M4", "Why the pause?", "After a spike the model can enter a refractory pause. Select what happens during a refractory step in this course's convention.",
      (many("held", "During a refractory step…", (("integrate", "the input is ignored"), ("spike", "no spike can be emitted"), ("held", "the voltage is held at its reset value"), ("counter", "the countdown stops"), ("time", "the clock stops")), {"integrate", "spike", "held"},
            feedback={"counter": "The counter falls by one per step.", "time": "Time keeps stepping.", }),), pass_message="Refractory steps ignore the input, hold the voltage and block spikes while the counter counts down.")


def _counter_fields(card):
    r = const_run(1.0, 30, refractory=R3)
    t = r["spikes"][0]
    st = r["steps"]
    first_int = next(s["t"] for s in st if s["t"] > t and s["integrated"])
    return (num("c10", "The counter at the end of step 10 (spike at 9, R = 3)", float(st[9]["counter"]), tol=0.1), num("c12", "The counter at the end of step 12", float(st[11]["counter"]), tol=0.1), num("first_int", "The first step after the spike that integrates again", float(first_int), tol=0.1))


G.add("m4_counter", "CC7-M4", "Refractory counter", "A spike sets the counter to R = 3 at step 9; it then drops by one per refractory step. Scrub the counter strip.", fields_for=_counter_fields, pass_message="The counter reaches 0 and integration resumes on the next step.")


def _compare_fields(card):
    n = {R: const_run(1.0, 60, refractory=R)["n"] for R in (0, 1, 2, 4)}
    return (num("n_r2", "Spikes in 60 steps with R = 2", float(n[2]), tol=0.1), num("n_r4", "Spikes in 60 steps with R = 4", float(n[4]), tol=0.1),
            one("effect", "A longer refractory pause…", O(("fewer", "can reduce the maximum spike count for the same current"), ("more", "always increases the count"), ("none", "never changes the count")), "fewer", feedback={"more": "A pause blocks updates.", "none": "Compare the counts you read."}))


G.add("m4_compare", "CC7-M4", "Same current, different pause", "The same current I = 1 (threshold 0.6, α = 0.9, 60 steps) with refractory durations 0, 1, 2 and 4. Count the spikes for each.", fields_for=_compare_fields, pass_message="With a pause every cycle is longer, so the same current gives fewer spikes.")


def _indep_fields(card):
    on3, off3 = const_run(1.0, 40, refractory=R3), const_run(1.0, 40, refractory=R3, reset=False)
    return (match("who", "Statement → mechanism", (("a", "the voltage returns to its reset value right after the event"), ("b", "no spike is possible for R steps even if v is high"), ("c", "the input is ignored for R steps"), ("d", "the voltage restarts from the reset value")),
                  O(("reset", "reset"), ("refr", "refractory pause")), {"a": "reset", "b": "refr", "c": "refr", "d": "reset"}, feedback={("b", "reset"): "Reset acts immediately; the pause acts afterwards.", ("a", "refr"): "That is the immediate reset."}),
            num("n_on3", "Spikes in 40 steps with reset on and R = 3", float(on3["n"]), tol=0.1), num("n_off3", "Spikes in 40 steps with reset OFF (diagnostic) and R = 3", float(off3["n"]), tol=0.1),
            one("indep", "The reset and the pause are…", O(("indep", "independent controls: turning one off leaves the other's effect"), ("same", "the same thing"), ("excl", "mutually exclusive")), "indep", feedback={"same": "You got different counts when only one was toggled.", "excl": "Both were on in one run."}))


G.add("m4_indep", "CC7-M4", "Reset versus refractory", "Toggle the reset and the refractory pause independently on the same current and read the spike counts of the four combinations.", fields_for=_indep_fields, pass_message="Reset restores the voltage; the pause blocks updates. They are separate controls.")


def _paired_fields(card):
    def spk(g):
        return M.lif_run(S.pulse_current((S.ONSET, S.ONSET + g)), M.LIFConfig(refractory=R3))["spikes"]
    yn = lambda g: "yes" if len(spk(g)) > 1 else "no"                                                   # noqa: E731
    opt = O(("yes", "yes, a second spike"), ("no", "no second spike"))
    return (one("g3", "Pulse gap 3: does the second pulse cause a spike?", opt, yn(3)), one("g4", "Pulse gap 4", opt, yn(4)), one("g5", "Pulse gap 5", opt, yn(5)),
            num("step_g6", "Pulse gap 6: the step of the second spike", float(spk(6)[1]), tol=0.1))


G.add("m4_paired", "CC7-M4", "Paired pulses", "Two strong pulses (4.0 for two steps) arrive a given number of steps apart; the first fires and the cell pauses for R = 3. Change the gap and predict whether the second pulse can trigger an event.", fields_for=_paired_fields,
      pass_message="A pulse that lands inside the pause is partly or wholly ignored; the gap decides.")


def _recover_fields(card):
    r = const_run(1.0, 40, refractory=R2)
    t = r["spikes"][0]
    first = next(s["t"] for s in r["steps"] if s["t"] > t and s["integrated"])
    return (num("first", "The first integrated step after the spike (R = 2)", float(first), tol=0.1), num("v_first", "The voltage after that step", r["steps"][first - 1]["v_post"], tol=0.002), num("next_spike", "The next spike step", float(r["spikes"][1]), tol=0.1))


G.add("m4_recover", "CC7-M4", "Boundary of recovery", "With R = 2 find the first step that integrates again after the spike, the voltage it produces and the step of the following spike.", fields_for=_recover_fields,
      pass_message="Recovery starts the step after the counter reaches 0.")


def _broken_fields(card):
    bug = M.lif_run_double_counter([1.0] * 60, M.LIFConfig(refractory=4))
    return (num("isi_bug", "The interval between the first two spikes in the buggy trace (R = 4)", float(bug["spikes"][1] - bug["spikes"][0]), tol=0.1),
            one("repair", "The repair that fixes it", O(("once", "decrement the counter once per refractory step"), ("thr", "lower the threshold"), ("noreset", "remove the reset")), "once", feedback={"thr": "The threshold is not the problem; the pause is too short.", "noreset": "Removing the reset changes a different rule."}))


G.add("m4_broken", "CC7-M4", "Broken state machine", "A buggy implementation decrements the refractory counter twice per step. Compare the wrong and right traces for R = 4.", fields_for=_broken_fields, pass_message="Compare the state transitions: a double decrement shortens the pause.")

_RULE = (("good", "After a spike at step t the voltage is reset to 0 at step t; for the next R steps the input is ignored, the voltage stays at 0 and no spike can occur; integration resumes at step t + R + 1."),
         ("vague", "After a spike the neuron rests for a while."), ("mixed", "After a spike the voltage is reset and refractory, in some order."), ("bio", "After a spike the neuron recovers as real neurons do."))
G.add("m4_rule", "CC7-M4", "Write the rule clearly", "Choose the sentence that states the reset and refractory conventions without ambiguity, and what it must say.",
      (one("sentence", "The exact sentence", _RULE, "good", feedback={"vague": "How long? What happens to the input?", "mixed": "State which happens when and for how many steps.", "bio": "A teaching rule makes no biological claim."}),
       many("must", "A clear rule must state…", O(("reset", "the reset value and the step it applies"), ("dur", "the pause duration R"), ("ign", "what happens to the input during the pause"), ("resume", "when integration resumes"), ("bio", "how real neurons behave")), {"reset", "dur", "ign", "resume"}, feedback={"bio": "The rule is about the model.", })),
      pass_message="A precise rule fixes the reset, the duration, the input handling and the resume step.")


# =================================================================================== Mission 5 · Rate Code ====================================================================
@lru_cache(maxsize=1)
def train_r2() -> list[int]:
    return const_run(1.0, 60, refractory=R2)["spikes"]


def _m5count_fields(card):
    s = train_r2()
    return (num("n_a", "Spike count in the window [10, 45]", float(M.window_count(s, 10, 45)), tol=0.1), num("n_b", "Spike count in the window [20, 42]", float(M.window_count(s, 20, 42)), tol=0.1),
            one("edge", "A spike exactly on a window edge is counted when the window is…", O(("incl", "inclusive"), ("excl", "exclusive")), "incl", feedback={"excl": "Under this course's convention both end steps belong to the window."}))


G.add("m5_count", "CC7-M5", "Count the events", "A raster shows a spike train (I = 1, R = 2, 60 steps). Select windows and count the events inside, ends included.", fields_for=_m5count_fields, pass_message="Count the events inside the inclusive window, then divide by its duration to get a rate.")


def _m5window_fields(card):
    s = train_r2()
    r1, r2 = M.rate(s, 1, 30), M.rate(s, 31, 60)
    return (num("r_first", "The rate over steps 1-30", r1["rate"], tol=0.001, fb=hint("count ÷ 30")), num("r_second", "The rate over steps 31-60", r2["rate"], tol=0.001),
            one("unit", "The unit of these rates is…", O(("step", "spikes per step"), ("sec", "spikes per second"), ("none", "unitless")), "step", feedback={"sec": "The clock is in steps; no seconds are defined.", "none": "A count divided by a duration has a unit."}))


G.add("m5_window", "CC7-M5", "Choose the window", "The same train, two windows of equal length. Compute each rate and state the unit.", fields_for=_m5window_fields, pass_message="A rate depends on the window it is measured over.")


def _pattern_fields(card):
    near = M.case_run("near", {"onsets": (5, 11)}, M.LIFConfig(refractory=R2))["run"]["spikes"]
    far = M.case_run("far", {"onsets": (5, 25)}, M.LIFConfig(refractory=R2))["run"]["spikes"]
    return (num("n_near", "Spikes in the 'close pulses' train", float(len(near)), tol=0.1), num("n_far", "Spikes in the 'far-apart pulses' train", float(len(far)), tol=0.1),
            one("feature", "Which feature tells the two trains apart?", O(("isi", "the interval between the spikes"), ("count", "the spike count"), ("rate", "the average rate")), "isi", feedback={"count": "Both trains have the same count.", "rate": "Equal counts over the same window give equal rates."}))


G.add("m5_pattern", "CC7-M5", "Same rate, different pattern", "Two trains have the same number of spikes in the same window but different spacing. Count each and decide what separates them.", fields_for=_pattern_fields, pass_message="Rate alone cannot reveal when the spikes happened.")


def _m5sweep_fields(card):
    r = lambda i: M.rate_for_current(i)                                                                  # noqa: E731
    return (num("rate_a", "The rate for I = 0.8 (100 steps, R = 3)", r(0.8), tol=0.0006), num("rate_b", "The rate for I = 1.5", r(1.5), tol=0.0006),
            one("trend", "As the current grows the rate…", O(("sat", "keeps rising but each extra unit of current adds less"), ("lin", "rises in a perfectly straight line forever"), ("fall", "falls")), "sat", feedback={"lin": "Compare the increases between the sweep points.", "fall": "More current means more events here."}))


G.add("m5_sweep", "CC7-M5", "Intensity sweep", "Sweep the input amplitude and read the current-to-rate curve (100 steps, R = 3). Compute two points of it.", fields_for=_m5sweep_fields, pass_message="Rate grows with current, but the pause caps how fast the cell can fire.")


def sweep_default() -> list[float]:
    return M.sweep_values(S.SWEEP["lo"], S.SWEEP["hi"], S.SWEEP["n_default"])


@lru_cache(maxsize=16)
def tuning_rows(lo: float, hi: float, n: int, gain: float = 1.0, center: float = S.TUNING["center"]) -> tuple:
    return tuple(M.tuning_curve(M.sweep_values(lo, hi, n), gain=gain, center=center))


def default_rows(gain: float = 1.0, center: float = S.TUNING["center"]) -> tuple:
    return tuning_rows(S.SWEEP["lo"], S.SWEEP["hi"], S.SWEEP["n_default"], gain, center)


def _m5tuning_fields(card):
    rows = default_rows()
    best = max(r["n"] for r in rows)
    peak = next(r["s"] for r in rows if r["n"] == best)
    opts = tuple((fmt(r["s"]), f"s = {fmt(r['s'])}") for r in rows)
    return (one("peak", "The stimulus value with the highest rate", opts, fmt(peak), feedback={fmt(r["s"]): "Compare the measured points; read the tallest." for r in rows if r["s"] != peak}),
            many("silent", "Stimulus values that produced no spike at all", opts, {fmt(r["s"]) for r in rows if r["n"] == 0}, feedback={fmt(r["s"]): "Check the measured point for this value." for r in rows if r["n"] > 0}))


G.add("m5_tuning", "CC7-M5", "Tuning curve", "Sweep a stimulus feature s from 0 to 0.8; each value drives the cell for 100 steps (R = 3). Read the preferred value and the values that stay silent.", fields_for=_m5tuning_fields,
      pass_message="A tuning curve is a set of measured rates: it has a peak and regions with no response.")


@lru_cache(maxsize=32)
def noisy_counts(i: float, steps: int, sigma: float, trials: int, refractory: int = R3) -> tuple:
    return tuple(M.trial_counts([i] * steps, M.LIFConfig(refractory=refractory), sigma, trials))


@lru_cache(maxsize=32)
def tuning_noisy_counts(s: float, sigma: float, trials: int) -> tuple:
    return tuple(M.trial_counts([M.tuning_drive(s)] * HERE, M.LIFConfig(refractory=S.TUNING["refractory"]), sigma, trials))


def _m5trials_fields(card):
    c = noisy_counts(0.8, 60, 0.3, 8)
    return (num("mean", "The mean spike count over the 8 trials (I = 0.8, noise 0.3, 60 steps, R = 3)", sum(c) / len(c), tol=0.02, fb=hint("Sum the 8 counts and divide by 8.")),
            one("claim", "What does that mean tell you?", O(("est", "an estimate from these 8 trials; another set of trials could differ"), ("true", "the exact true rate of the cell"), ("fixed", "that every trial gives the mean")), "est", feedback={"true": "Eight trials give a sample, not certainty.", "fixed": "Look at the spread between trials."}))


G.add("m5_trials", "CC7-M5", "Trial variability", "The same noisy stimulus is repeated on 8 deterministic trials (fixed seed). Compute the mean count and say what it can claim.", fields_for=_m5trials_fields, pass_message="A sample mean estimates the cell's behaviour; its certainty depends on how many trials you have.")

RATE_THR = S.COUNT_SUSTAINED


def _m5decode_fields(card):
    cfg = M.LIFConfig(refractory=R2)

    def cnt(split):
        return [(f, M.case_run(f, sp, cfg)["features"]["count"]) for f, sp in S.CASES[split]]
    cal = cnt("calibration")
    held = cnt("heldout")
    hit = lambda rows: [(f == "sustained") == (c >= RATE_THR) for f, c in rows]                          # noqa: E731
    return (num("cal_acc", "Accuracy of 'count ≥ 4 means sustained' on the calibration cases", sum(hit(cal)) / len(cal), tol=0.01), num("held_tp", "Held-out sustained cases decoded as sustained", float(sum(1 for f, c in held if f == "sustained" and c >= RATE_THR)), tol=0.1),
            num("held_fp", "Held-out NON-sustained cases wrongly decoded as sustained", float(sum(1 for f, c in held if f != "sustained" and c >= RATE_THR)), tol=0.1),
            one("rule", "The decoder threshold may be chosen using…", O(("cal", "the calibration cases only"), ("held", "the held-out cases"), ("both", "whichever gives the best score")), "cal", feedback={"held": "That would leak the test into the decision.", "both": "Choosing by held-out score is tuning on the test."}))


G.add("m5_decode", "CC7-M5", "Decode the label", "A rate decoder reads a spike count and says 'sustained' when count ≥ 4. Its threshold was chosen on the calibration cases. Score it, then check it on the held-out cases without changing it.", fields_for=_m5decode_fields,
      pass_message="Calibrate on calibration data, then evaluate once on held-out data.")

_ENERGY = (("a", "Spike count is one measurable output of this simulation."), ("b", "A count alone is not an energy measurement."), ("c", "Rate coding discards when the spikes occurred."), ("d", "Fewer spikes always means less energy."), ("e", "This simulation proves neuromorphic hardware saves power."))
G.add("m5_energy", "CC7-M5", "Rate is not energy", "Audit the claims against the data the simulation actually produced. Select the claims it supports.",
      (many("ok", "Supported claims", _ENERGY, {"a", "b", "c"}, feedback={"d": "Energy depends on hardware and activity beyond a spike count.", "e": "Nothing here models hardware."}),), pass_message="A spike count is a number from a simulation; energy claims need an energy model.")


# =================================================================================== Mission 6 · Timing Code ==================================================================
def _lat_run(value: float):
    return M.case_run("sustained", {"value": value}, M.LIFConfig(refractory=R2))


def _m6lat_fields(card):
    a, b = _lat_run(0.9)["features"]["latency"], _lat_run(1.0)["features"]["latency"]
    return (num("lat_a", "First-spike latency for I = 0.9 (onset at step 5)", float(a), tol=0.1), num("lat_b", "First-spike latency for I = 1.0", float(b), tol=0.1),
            one("undef", "If a trial has no spike, its latency is…", O(("undef", "undefined"), ("zero", "0"), ("big", "the longest possible value")), "undef", feedback={"zero": "0 would mean an instant response.", "big": "That would invent a number."}))


G.add("m6_latency", "CC7-M6", "First-spike latency", "Latency = (first spike step) − (stimulus onset step). Mark the onset at step 5 and measure two trains on the latency ruler.", fields_for=_m6lat_fields, pass_message="A stronger current reaches the threshold sooner, so its first spike comes earlier.")


def _m6isi_fields(card):
    sp = _lat_run(0.9)["run"]["spikes"]
    iv = M.isis(sp)
    return (num("isi_first", "The first interval (I = 0.9, R = 2)", float(iv[0]), tol=0.1), num("n_isi", "How many intervals do six spikes give?", float(len(iv)), tol=0.1),
            one("reg", "Every interval is the same here because…", O(("cycle", "each cycle restarts from the same state"), ("rand", "of random timing"), ("clock", "a clock forces them")), "cycle", feedback={"rand": "Nothing random is in this run.", "clock": "The dynamics set the spacing."}))


G.add("m6_isi", "CC7-M6", "Interval ledger", "Compute inter-spike intervals ISI_k = t_(k+1) − t_k for the train. Select adjacent spikes and read the strip.", fields_for=_m6isi_fields, pass_message="N spikes give N − 1 intervals.")


def _m6rt_fields(card):
    cfg = M.LIFConfig(refractory=R2)
    cases = [("near", {"onsets": (5, 11)}), ("near", {"onsets": (5, 12)}), ("far", {"onsets": (5, 25)}), ("far", {"onsets": (5, 27)})]
    counts = [M.case_run(f, sp, cfg)["features"]["count"] for f, sp in cases]
    labels = [f for f, _ in cases]
    best = max(sum(1 for c, l in zip(counts, labels) if (c >= t) == (l == "far")) for t in range(0, 5)) / len(cases)
    return (one("feature", "The feature that separates the close pairs from the far pairs", O(("isi", "the first interval"), ("count", "the spike count"), ("none", "no feature does")), "isi", feedback={"count": "Both groups have two spikes.", "none": "A feature of the timing does."}),
            num("rate_acc", "The best accuracy any count threshold can reach on these four cases", best, tol=0.01))


G.add("m6_ratetiming", "CC7-M6", "Rate or timing?", "Four trains: two close pulse pairs and two far pulse pairs. Compare what a rate decoder and a timing decoder can see.", fields_for=_m6rt_fields, pass_message="When counts are equal, only the timing separates the groups.")


def _m6paired_fields(card):
    def sp(g):
        return M.lif_run(S.pulse_current((S.ONSET, S.ONSET + g)), M.LIFConfig(refractory=R2))["spikes"]
    return (num("gap6", "Pulse gap 6: the interval between the two spikes", float(M.isis(sp(6))[0]), tol=0.1), num("gap4", "Pulse gap 4: the interval between the two spikes", float(M.isis(sp(4))[0]), tol=0.1),
            one("gap3", "Pulse gap 3: how many spikes?", O(("one", "one: the second pulse falls inside the pause"), ("two", "two")), "one" if len(sp(3)) == 1 else "two", feedback={"two": "Check where the second pulse lands relative to the pause."}))


G.add("m6_paired", "CC7-M6", "Paired-pulse signature", "Two pulses are applied a gap apart (R = 2). The input gap and the spike gap are different things - compute the spike gap for two settings.", fields_for=_m6paired_fields, pass_message="The spike interval can follow the pulse gap, but a pulse inside the pause produces nothing.")


def _m6jit_fields(card):
    firsts, isi = [], []
    base = S.pulse_current((5, 11))
    for k in range(-2, 3):
        sp = M.lif_run(M.jittered(base, k), M.LIFConfig(refractory=R2))["spikes"]
        firsts.append(sp[0])
        isi.append(sp[1] - sp[0])
    return (num("spread", "The spread (max − min) of the first-spike step over shifts −2…+2", float(max(firsts) - min(firsts)), tol=0.1), num("isi_spread", "The spread of the interval over the same shifts", float(max(isi) - min(isi)), tol=0.1),
            one("robust", "Which feature is robust to a common shift in time?", O(("isi", "the interval between spikes"), ("first", "the absolute first-spike step"), ("both", "both")), "isi", feedback={"first": "That moves with the shift.", "both": "One of them moves."}))


G.add("m6_jitter", "CC7-M6", "Jitter experiment", "Shift the same pulse pair by −2…+2 steps (a bounded timing jitter) and compare how an absolute time and an interval respond.", fields_for=_m6jit_fields, pass_message="Intervals are insensitive to a common shift; absolute times are not.")

LAT_THR_PREVIEW = 5


def _lat_decode(thr: int, split: str):
    cfg = M.LIFConfig(refractory=R2)
    rows = [(f, M.case_run(f, sp, cfg)["features"]["latency"]) for f, sp in S.CASES[split]]
    return sum(1 for f, l in rows if (l is not None and l >= thr) == (f == "sustained")) / len(rows)


def _m6dec_fields(card):
    return (num("cal_acc", "Accuracy of 'latency ≥ 5 means sustained' on the calibration cases", _lat_decode(LAT_THR_PREVIEW, "calibration"), tol=0.01), num("held_acc", "Its accuracy on the held-out cases (do not change the threshold)", _lat_decode(LAT_THR_PREVIEW, "heldout"), tol=0.01),
            one("lesson", "A threshold that is perfect on calibration cases…", O(("fail", "can still fail on held-out cases"), ("never", "can never fail"), ("always", "always generalises")), "fail", feedback={"never": "You just scored it on held-out cases.", "always": "Compare the two accuracies."}))


G.add("m6_decoder", "CC7-M6", "Latency decoder", "Classify 'sustained' from 'pulse' trains by first-spike latency with the rule 'latency ≥ 5 means sustained'. Score it on the calibration cases, then on the held-out cases.", fields_for=_m6dec_fields,
      pass_message="Calibration accuracy does not guarantee held-out accuracy.")


def _m6lost_fields(card):
    opts = (("bs", "brief vs sustained"), ("bn", "brief vs close pair"), ("nf", "close pair vs far pair"), ("ns", "close pair vs sustained"))
    cfg = M.LIFConfig(refractory=R2)
    cnt = {f: M.case_run(f, sp, cfg)["features"]["count"] for f, sp in S.CASES["calibration"][::2]}
    sep = {"bs": cnt["brief"] != cnt["sustained"], "bn": cnt["brief"] != cnt["near"], "nf": cnt["near"] != cnt["far"], "ns": cnt["near"] != cnt["sustained"]}
    return (many("sep", "Pairs a spike COUNT still separates", opts, {k for k, v in sep.items() if v}, feedback={"nf": "Compare their counts."}),
            one("lost", "Collapsing a train to its count loses…", O(("spacing", "the spacing between the spikes"), ("total", "the total number of spikes"), ("trial", "which trial it was")), "spacing", feedback={"total": "The count keeps the total.", "trial": "Trials are separate runs."}))


G.add("m6_lost", "CC7-M6", "What was lost?", "Collapse a spike train to a single count and see which pairs of trains remain distinguishable.", fields_for=_m6lost_fields, pass_message="A count keeps how many, not when.")

_CLAIMS = (("a", "On these synthetic trains, the count separated sustained from pulse trains and the first interval separated close from far pairs."), ("b", "Neurons use interval coding."),
           ("c", "Rate coding is always worse than timing coding."), ("d", "The brain decodes spikes with a fixed threshold."))
G.add("m6_claim", "CC7-M6", "Code claim audit", "Write the codebook: choose the conclusion the evidence supports and what a report must contain.",
      (one("claim", "The supported conclusion", _CLAIMS, "a", feedback={"b": "This simulation says nothing about real neurons.", "c": "One task does not rank the codes.", "d": "No biological claim is made."}),
       many("report", "A report must include", O(("code", "the code used (rate or timing)"), ("feature", "the feature measured"), ("window", "the time window"), ("caveat", "a caveat"), ("bio", "a biological conclusion"), ("name", "the learner's name")), {"code", "feature", "window", "caveat"}, feedback={"bio": "Not supported by a teaching simulation.", "name": "Not part of the evidence."})),
      pass_message="Code, feature, window and caveat: the minimum for a defensible coding claim.")


# =================================================================================== Mission 7 · Tuning and Decoding ==========================================================
def sweep_cfg(card) -> dict:
    ev = (card or {}).get("gate_evidence") or {}
    ans = ((ev.get("m7_sweep") or {}).get("answers")) or {}
    try:
        lo, hi, n = round(float(ans.get("lo", S.SWEEP["lo"])), 4), round(float(ans.get("hi", S.SWEEP["hi"])), 4), int(round(float(ans.get("n", S.SWEEP["n_default"]))))
        M.sweep_values(lo, hi, n)
        if hi - lo < 0.2:
            raise ValueError("sweep too narrow")
    except (TypeError, ValueError):
        lo, hi, n = S.SWEEP["lo"], S.SWEEP["hi"], S.SWEEP["n_default"]
    return {"lo": lo, "hi": hi, "n": n}


def cap_rows(card) -> tuple:
    c = sweep_cfg(card)
    return tuning_rows(c["lo"], c["hi"], c["n"])


def _sweep_custom(answers: dict, card):
    out = {}
    try:
        lo, hi = float(answers.get("lo")), float(answers.get("hi"))
        if hi - lo < 0.2 - 1e-9:
            out["hi"] = {"state": WRONG, "message": "Leave at least 0.2 between the start and the end of the sweep."}
    except (TypeError, ValueError):
        pass
    w = whole("n")(answers, card)
    out.update(w["fields"])
    return {"ok": not out, "fields": out}


G.add("m7_sweep", "CC7-M7", "Sweep the stimulus", "Choose the stimulus range and how many values to test (the range stays inside 0-0.8, at least 0.2 wide, with 3-12 values). Your sweep sets the evidence for the rest of this mission.",
      (bounded("lo", "Sweep start", 0.0, 0.5), bounded("hi", "Sweep end", 0.3, 0.8), bounded("n", "Number of values", 3, 12), one("only", "A sweep can tell you about…", O(("tested", "the stimulus values you tested"), ("all", "every possible stimulus")), "tested", feedback={"all": "Untested values are untested."})),
      custom=_sweep_custom, pass_message="Sweep recorded: the later gates use exactly these values.")


def cell_row(rows: tuple) -> dict:
    """The sweep value nearest 0.3 (ties go to the lower value): the one cell the measurement gate asks for."""
    return min(rows, key=lambda r: (abs(r["s"] - 0.3), r["s"]))


def _measure_fields(card):
    r = cell_row(cap_rows(card))
    return (num("n_cell", f"Spike count for s = {fmt(r['s'])} (100 steps, R = 3)", float(r["n"]), tol=0.1), num("rate_cell", "Its rate (count ÷ 100)", r["n"] / HERE, tol=0.0006))


G.add("m7_measure", "CC7-M7", "Measure each trial", "Run the deterministic trials for your sweep and read the raster grid. Compute one cell: the value of your sweep nearest 0.3.", fields_for=_measure_fields, pass_message="Each tuning-curve point is a measured count over a fixed window.")


def _peak_fields(card):
    rows = cap_rows(card)
    best = max(r["n"] for r in rows)
    peak = next(r for r in rows if r["n"] == best)
    opts = tuple((fmt(r["s"]), f"s = {fmt(r['s'])}") for r in rows)
    at_edge = peak is rows[0] or peak is rows[-1]
    return (one("peak", "The stimulus value with the highest measured rate", opts, fmt(peak["s"]), feedback={fmt(r["s"]): "Compare the measured counts for the tallest." for r in rows if r["s"] != peak["s"]}), num("peak_rate", "That peak rate", best / HERE, tol=0.0006),
            one("edge", "Is the peak at the edge of your sweep?", O(("yes", "yes - a larger range might hold a higher peak"), ("no", "no - the peak is inside the sweep")), "yes" if at_edge else "no", feedback={"yes": "Compare the peak with the first and last values.", "no": "Compare the peak with the first and last values."}))


G.add("m7_peak", "CC7-M7", "Find the peak", "Find the most responsive stimulus value in your sweep.", fields_for=_peak_fields, pass_message="The argmax over the tested values is the peak - and a peak at the sweep's edge may hide a higher one beyond it.")


def _gain_fields(card):
    base = default_rows()
    opts = tuple((fmt(r["s"]), f"s = {fmt(r['s'])}") for r in base)

    def top(rows):
        b = max(r["n"] for r in rows)
        return fmt(next(r["s"] for r in rows if r["n"] == b))
    shift = default_rows(center=0.5)
    scaled = default_rows(gain=0.6)
    at04 = next(r for r in scaled if abs(r["s"] - 0.4) < 1e-9)
    return (one("arg_center", "After moving the curve's centre to 0.5, the peak is at", opts, top(shift)), one("arg_gain", "After scaling the curve's gain to 0.6, the peak is at", opts, top(scaled)), num("rate_gain", "The rate at s = 0.4 after the gain change", at04["n"] / HERE, tol=0.0006))


G.add("m7_gain", "CC7-M7", "Gain and offset", "Change one parameter at a time on the default sweep: move the centre of the curve (a horizontal shift) or scale its gain (a vertical scale). Read where the peak lands.", fields_for=_gain_fields,
      pass_message="A horizontal shift moves the peak; a vertical scale changes how tall it is.")

NOISY_S, NOISY_SIGMA, NOISY_TRIALS = 0.25, 0.3, 10


def _noisy_fields(card):
    c = tuning_noisy_counts(NOISY_S, NOISY_SIGMA, NOISY_TRIALS)
    mean = sum(c) / len(c)
    sd = math.sqrt(sum((x - mean) ** 2 for x in c) / (len(c) - 1))
    return (num("mean", f"The mean count over {NOISY_TRIALS} trials at s = {NOISY_S:g} (noise {NOISY_SIGMA:g})", mean, tol=0.02), num("n_trials", "The number of trials in the denominator", float(len(c)), tol=0.1), num("sd", "The sample standard deviation (divide by n − 1)", sd, tol=0.03),
            one("claim", "The mean of these trials is…", O(("est", "an estimate; another set of trials would give a slightly different mean"), ("exact", "the exact rate")), "est", feedback={"exact": "A finite sample cannot show the exact rate."}))


G.add("m7_noisy", "CC7-M7", "Noisy trials", "Repeat one stimulus value with noise on the input current (fixed seed) and summarise the per-trial counts.", fields_for=_noisy_fields, pass_message="A mean over repeated trials is an estimate with a spread.")


@lru_cache(maxsize=1)
def codebook() -> dict:
    cfg = M.LIFConfig(refractory=R2)
    acc: dict[str, list] = {f: [] for f in S.FAMILIES}
    for f, sp in S.CASES["calibration"]:
        ft = M.case_run(f, sp, cfg)["features"]
        acc[f].append((float(ft["count"]), float(ft["isi"] or 0)))
    return {f: (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v)) for f, v in acc.items()}


QUERY_A, QUERY_B = (2.0, 9.0), (3.0, 14.0)


def _nearest_fields(card):
    book = codebook()
    ca, da = M.nearest_code(QUERY_A, book)
    cb, _db = M.nearest_code(QUERY_B, book)
    opts = tuple((f, f) for f in S.FAMILIES)
    return (one("cls_a", f"The class nearest to the query (count, interval) = {QUERY_A}", opts, ca), one("cls_b", f"The class nearest to the query {QUERY_B}", opts, cb), num("dist_a", "The distance from query A to its nearest class", da[ca], tol=0.02, fb=hint("Euclidean distance √(Δcount² + Δinterval²).")))


G.add("m7_nearest", "CC7-M7", "Nearest-code decoder", "Each class has a reference signature (mean count, mean first interval) computed from the calibration cases only. Classify two queries by the smallest Euclidean distance and report one distance.", fields_for=_nearest_fields,
      pass_message="The nearest reference signature wins; the decision uses calibration data only.")


def _extra_fields(card):
    c = sweep_cfg(card)
    rows = (("q1", 0.15), ("q2", 0.4), ("q3", 0.95))
    inside = lambda s: c["lo"] - 1e-9 <= s <= c["hi"] + 1e-9                                            # noqa: E731
    return (match("range", "Query → status", tuple((k, f"s = {s:g}") for k, s in rows), O(("in", "inside your tested sweep"), ("out", "outside it: an extrapolation")), {k: ("in" if inside(s) else "out") for k, s in rows},
                  feedback={(k, "in"): "Compare the query with the ends of your sweep." for k, _s in rows} | {(k, "out"): "Compare the query with the ends of your sweep." for k, _s in rows}),
            one("claim", "A measurement outside the swept range…", O(("unsup", "is not supported by the sweep's evidence"), ("sup", "follows from the curve's shape"), ("same", "must equal the nearest tested value")), "unsup", feedback={"sup": "The curve was measured only where you swept.", "same": "Nothing says it must."}))


G.add("m7_extrapolate", "CC7-M7", "Generalise carefully", "Three untested stimulus values are proposed for a claim. Mark which fall inside the sweep you actually measured.", fields_for=_extra_fields, pass_message="Evidence covers what was tested; beyond that is an extrapolation.")


def report_claim(card) -> dict[str, str]:
    c = sweep_cfg(card)
    rows = cap_rows(card)
    best = max(r["n"] for r in rows)
    peak = next(r["s"] for r in rows if r["n"] == best)
    good = f"Within the swept range {c['lo']:g}-{c['hi']:g} ({c['n']} values) the strongest measured response was at s = {fmt(peak)} with rate {best / HERE:.3f} per step; nothing is claimed outside the range."
    return {"good": good, "gen": f"The cell prefers s = {fmt(peak)} for every stimulus and every neuron.", "bio": "The tuning curve shows how real neurons encode this feature.", "exact": f"The peak rate is exactly {best / HERE:.3f} for any trial count."}


def _report_fields(card):
    c = report_claim(card)
    return (one("claim", "The supported summary", tuple(c.items()), "good", feedback={"gen": "One sweep of one model supports no statement about every neuron.", "bio": "A teaching simulation is not a biological result.", "exact": "A finite measurement is not exact."}),
            many("caveats", "Caveats that must accompany it", O(("finite", "finite sweep and finite trials"), ("model", "a deterministic teaching model in normalised units"), ("range", "only the tested range is covered"), ("bio", "it explains real neurons")), {"finite", "model", "range"}, feedback={"bio": "Nothing here tests real neurons."}))


G.add("m7_report", "CC7-M7", "Tuning report", "Choose the plot's supported claim and its limitations.", fields_for=_report_fields, pass_message="Peak, range and limitation: the three parts of an honest tuning report.")


# =================================================================================== Mission 8 · Pulse Forensics (capstone) ==================================================
def forensics_cfg(card) -> dict:
    ev = (card or {}).get("gate_evidence") or {}

    def val(gid, fid, default):
        return (((ev.get(gid) or {}).get("answers")) or {}).get(fid, default)
    try:
        case = int(str(val("m8_raster", "case", "3")))
        thr = int(round(float(val("m8_calibrate", "isi_thr", 13))))
        assert 1 <= case <= len(S.CASES["heldout"]) and S.ISI_RANGE[0] <= thr <= S.ISI_RANGE[1]
    except (TypeError, ValueError, AssertionError):
        case, thr = 3, 13
    return {"case": case, "isi_thr": thr}


DEC_CFG = M.LIFConfig(refractory=R2)


def case_of(card) -> dict:
    c = forensics_cfg(card)
    fam, spec = S.CASES["heldout"][c["case"] - 1]
    return {"index": c["case"], "family": fam, "spec": spec, "run": M.case_run(fam, spec, DEC_CFG)}


G.add("m8_hypothesis", "CC7-M8", "Open the unknown pulse", "A recording arrives with no label. Before looking at its spikes, which code do you expect to be needed to identify its family? It is recorded alongside the evidence.",
      (any_choice("code", "My hypothesis", O(("rate", "the spike count (a rate code) will be enough"), ("timing", "the spacing of the spikes will be needed"), ("both", "both, in sequence"))),), pass_message="Hypothesis recorded - the evidence will decide.")


def _raster_custom(answers: dict, card):
    try:
        i = int(str(answers.get("case")))
        if not 1 <= i <= len(S.CASES["heldout"]):
            raise ValueError
    except (TypeError, ValueError):
        return {"ok": False, "fields": {}}
    fam, spec = S.CASES["heldout"][i - 1]
    n = M.case_run(fam, spec, DEC_CFG)["run"]["n"]
    got = answers.get("count")
    try:
        ok = got is not None and abs(float(got) - n) < 0.1
    except (TypeError, ValueError):
        ok = False
    if got is None:
        return {"ok": False, "fields": {}}
    return {"ok": ok, "fields": {"count": {"state": OK} if ok else {"state": WRONG, "message": "Count the event markers in the raster again."}}}


G.add("m8_raster", "CC7-M8", "Inspect its raster", "Pick one of the eight unlabeled recordings and count the spikes in its raster. The label stays hidden.",
      (any_choice("case", "Recording", tuple((str(k), f"recording {k}") for k in range(1, 9))), Field(id="count", label="Number of spikes in the raster", kind="number", answer=0.0, tol=1000.0)), custom=_raster_custom, pass_message="Count recorded for your chosen recording.")

G.add("m8_feature", "CC7-M8", "Select rate or timing", "Compare the evidence: which features does the decoder need to tell the four families apart, and which pair would a rate-only decoder confuse?",
      (many("needs", "Features the decoder needs", O(("count", "the spike count"), ("isi", "the first interval"), ("mood", "the learner's confidence")), {"count", "isi"}, feedback={"mood": "Not a feature of the recording."}),
       one("fails", "A rate-only decoder confuses…", O(("nf", "close pairs with far pairs"), ("bs", "brief pulses with sustained trains"), ("none", "nothing")), "nf", feedback={"bs": "Their counts differ a lot.", "none": "Two families have equal counts."})), pass_message="Count separates the families by how many spikes; the interval separates close from far pairs.")


def _cal_field() -> Field:
    lo, hi = M.calibration_interval(DEC_CFG)
    a, b = float(lo), float(hi - 1)
    return Field(id="isi_thr", label="Interval threshold (steps): close if first interval ≤ threshold", kind="number", answer=(a + b) / 2.0, tol=(b - a) / 2.0 + 1e-9, wrong="That threshold misclassifies at least one calibration case - read the calibration strip again.", unit="steps")


G.add("m8_calibrate", "CC7-M8", "Calibrate the decoder", "Set the interval threshold using the calibration cases only: a close pair has a first interval at or below it, a far pair above it. Held-out cases are not shown here.",
      (_cal_field(), one("data", "The threshold is calibrated on…", O(("cal", "the calibration cases only"), ("held", "the held-out cases")), "cal", feedback={"held": "That would use the test to set the rule."})), custom=whole("isi_thr"), pass_message="Threshold recorded from calibration evidence.")


def held_eval(card, scale: float = 1.0) -> dict:
    return M.evaluate("heldout", DEC_CFG, forensics_cfg(card)["isi_thr"], scale)


def _held_fields(card):
    e = held_eval(card)
    return (num("correct", "Held-out cases classified correctly (of 8)", float(e["correct"]), tol=0.1), num("near_as_far", "Close pairs classified as far", float(e["confusion"]["near"]["far"]), tol=0.1),
            one("fixed", "After seeing the held-out score you may…", O(("report", "report it and keep the calibrated threshold"), ("retune", "retune the threshold until it looks best")), "report", feedback={"retune": "Retuning on the test makes the score meaningless."}))


G.add("m8_heldout", "CC7-M8", "Decode held-out cases", "Apply the calibrated decoder to the eight held-out cases. Do not change the threshold.", fields_for=_held_fields, pass_message="The held-out score is a single honest evaluation.")


def stress_scales() -> tuple:
    return (1.0, 0.9, 0.8, 0.7, 0.6)


def stress_rows(card) -> list[dict]:
    return [{"scale": sc, "correct": held_eval(card, sc)["correct"], "silent": sum(1 for r in held_eval(card, sc)["rows"] if r["pred"] == "silent")} for sc in stress_scales()]


def fail_scale(card) -> float:
    rows = stress_rows(card)
    nominal = rows[0]["correct"]
    return max(r["scale"] for r in rows if r["correct"] < nominal)


def _stress_fields(card):
    rows = {r["scale"]: r for r in stress_rows(card)}
    fs = fail_scale(card)
    return (one("boundary", "The largest drive scale at which accuracy falls below the nominal score", tuple((fmt(s), f"scale {fmt(s)}") for s in stress_scales()), fmt(fs), feedback={fmt(s): "Compare the accuracy at each scale with the nominal score." for s in stress_scales() if s != fs}),
            num("silent", "Cases with no spike at all at scale 0.7", float(rows[0.7]["silent"]), tol=0.1),
            one("cause", "The failure happens because…", O(("drive", "the weaker drive no longer pushes the voltage over the threshold, so there is no event to decode"), ("thr", "the interval threshold is wrong"), ("noise", "of random noise")), "drive", feedback={"thr": "The interval rule never gets spikes to measure.", "noise": "Nothing random is in this stress test."}))


G.add("m8_stress", "CC7-M8", "Stress the code", "Scale the drive down (1.0 → 0.6) and watch the decoder on the held-out cases. Find where the code breaks and why.", fields_for=_stress_fields, pass_message="A decoder is only as good as the spikes that exist: below some drive there are none.")


def claim_options(card) -> dict[str, str]:
    e = held_eval(card)
    fs = fail_scale(card)
    return {"good": f"On these 8 synthetic held-out recordings the count-and-interval decoder (threshold {forensics_cfg(card)['isi_thr']}) got {e['correct']} of 8 right at nominal drive and lost accuracy once the drive scale fell to {fmt(fs)}.",
            "bio": "The decoder shows that real neurons read intervals.", "all": "The decoder works for any spike train.", "perfect": "The decoder is perfect because it scored well once."}


def _evidence_fields(card):
    c = claim_options(card)
    return (one("claim", "The claim the evidence supports", tuple(c.items()), "good", feedback={"bio": "A teaching simulation is not a biological result.", "all": "Eight recordings of four designed families do not cover any train.", "perfect": "One evaluation on eight cases is limited evidence."}),
            many("caveats", "Caveats that must accompany it", O(("synth", "synthetic recordings of four designed families"), ("small", "only eight held-out cases and one threshold"), ("model", "a normalised teaching LIF model"), ("bio", "it explains the brain")), {"synth", "small", "model"}, feedback={"bio": "Nothing here tests the brain."}))


G.add("m8_evidence", "CC7-M8", "Write the evidence", "Separate evidence from inference: choose the claim your results support and the caveats that must come with it.", fields_for=_evidence_fields, pass_message="Claim and caveats recorded.")


def _commit_custom(answers: dict, card: dict | None) -> dict:
    from components.cognitive_computing import cc7_journal as J                                   # local import: the journal module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    return {"ok": not fails, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)] if fails else []}


G.add("m8_commit", "CC7-M8", "Commit pulse forensics", "Everything in the dossier is recomputed from your inputs. Confirm what you reviewed, then commit.",
      (many("review", "I reviewed…", O(("case", "the recording and its raster"), ("rule", "the decoder rule and its calibration"), ("held", "the held-out score and the stress test"), ("claim", "the claim and its caveats")), {"case", "rule", "held", "claim"}, wrong="Review every part before committing."),
       one("stored", "When this dossier is loaded again…", O(("recompute", "the counts, scores and checks are recomputed from my settings; a stored 'validated' flag is ignored"), ("trust", "the saved numbers are trusted")), "recompute", feedback={"trust": "The dossier never trusts a stored value."})),
      custom=_commit_custom, pass_message="Pulse forensics dossier committed.")


# =================================================================================== stage map =================================================================================================
_LABS = {1: ("cc7_membrane_lab", "watch"), 2: ("cc7_membrane_lab", "bucket"), 3: ("cc7_event_lab", "events"), 4: ("cc7_event_lab", "pause"), 5: ("cc7_code_lab", "rate"), 6: ("cc7_code_lab", "timing"), 7: ("cc7_decode_lab", "tuning"), 8: ("cc7_decode_lab", "forensics")}
_VIEWS_BY_MISSION = {1: ("opener", "event_signal", "threshold", "nocross", "marker", "reset", "scope", "plan"), 2: ("current", "leak", "update", "carry", "steady", "tau", "sampling", "audit"),
                     3: ("first", "emit", "resume", "edge", "nospike", "multi", "count", "audit"), 4: ("why", "counter", "compare", "indep", "paired", "recover", "broken", "rule"),
                     5: ("count", "window", "pattern", "sweep", "tuning", "trials", "decode", "energy"), 6: ("latency", "isi", "ratetiming", "paired", "jitter", "decoder", "lost", "claim"),
                     7: ("sweep", "measure", "peak", "gain", "noisy", "nearest", "extrapolate", "report"), 8: ("hypothesis", "raster", "feature", "calibrate", "heldout", "stress", "evidence", "commit")}
STAGES: list[tuple[str, str, str, str, str | None]] = []                       # (stage id, component, mode, view, gate id; None for the one ungated opener)
for _m in range(1, 9):
    for _s, _view in enumerate(_VIEWS_BY_MISSION[_m], start=1):
        STAGES.append((f"CC7-M{_m}-S{_s}", _LABS[_m][0], _LABS[_m][1], _view, None if (_m, _s) == (1, 1) else f"m{_m}_{_view}"))
GATE_VIEWS = {(mode, view): gid for _sid, _c, mode, view, gid in STAGES if gid}
assert len(STAGES) == 64 and len(GATES) == 63 and {g for *_x, g in STAGES if g} == set(GATES), (len(STAGES), len(GATES), set(GATES) ^ {g for *_x, g in STAGES if g})
