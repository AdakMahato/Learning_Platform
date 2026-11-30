"""Structured assessment gates for Cognitive Computing Arc 6 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback, staged hints, worked path) plus a pure checker.
Answer keys are computed here from the production engine (cross-checked against the independent oracle in the tests), lazily and once, and stay server-side: the mission YAML only names a
view; the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and never contain the correct value. `STAGES` is the single map from every
instructional stage to its lab view and gate. Hand-set LSTM/GRU traces are always labelled as controlled diagnostics; only the Elman cell is trained."""

from __future__ import annotations

import math
from functools import lru_cache
from types import SimpleNamespace

from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing.cclab_gates import (WRONG, Field, GateSet, O, any_choice, hint, many, match, num, one)

G = GateSet("CC6")
GATES = G.gates
gate_fields = G.fields
check_gate = G.check
TOL = 0.002
HAND = {"Wx": [0.9], "Wh": [[0.6]], "bh": [0.0], "Wy": [1.2], "by": 0.0}          # the "fixed weights" of Mission 1: a hand-set one-unit Elman cell
FIXP = {"Wx": [S.FIX["Wx"]], "Wh": [[S.FIX["Wh"]]], "bh": [S.FIX["bh"]], "Wy": [S.FIX["Wy"]], "by": S.FIX["by"]}   # Mission 2/3's arithmetic fixture


# --- shared canonical quantities (lazy; every one comes from the engine) --------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def K() -> SimpleNamespace:
    fx = S.FIX
    xs = list(fx["x"])
    f = M.forward(FIXP, xs)
    b = M.bptt(FIXP, xs, fx["target"])
    return SimpleNamespace(fx=fx, xs=xs, f=f, b=b, h=[float(v[0]) for v in f["h"]], a=[float(v[0]) for v in f["a"]], y=f["y"], delta=[d[0] for d in b["delta"]],
                           loss=b["loss"])


DELAY_M1 = 6


@lru_cache(maxsize=1)
def _ladder() -> tuple:
    return tuple(M.ladder())


@lru_cache(maxsize=16)
def _run(delay: int, hidden: int = S.HIDDEN_DEFAULT, lr: float = S.LR_DEFAULT, epochs: int = S.EPOCHS_DEFAULT, window: int | None = None) -> dict:
    return M.train(S.build_sequences(delay), {"hidden": hidden, "lr": lr, "epochs": epochs, "seed": S.SEED_DEFAULT, "window": window})


def ladder_row(d: int) -> dict:
    return _ladder()[d - 1]


def first_fail() -> int:
    """The first delay at which the ladder model's validation recall drops below 1."""
    return next(r["delay"] for r in _ladder() if r["val_recall"] < 1.0)


def supported_max() -> int:
    """The longest delay such that every delay up to it is recalled perfectly (the supported range is 1..this)."""
    return first_fail() - 1


def cap_cfg(card: dict | None) -> dict:
    """The capstone settings the learner validated (delay, hidden, lr, epochs); defaults until they have, so later keys are always defined."""
    ev = (card or {}).get("gate_evidence") or {}

    def val(gid: str, fid: str, default):
        return ((ev.get(gid) or {}).get("answers") or {}).get(fid, default)
    try:
        c = {"delay": int(round(float(val("m8_delay", "delay", S.DELAY_DEFAULT)))), "hidden": int(round(float(val("m8_train", "hidden", S.HIDDEN_DEFAULT)))), "lr": round(float(val("m8_train", "lr", S.LR_DEFAULT)), 6),
             "epochs": int(round(float(val("m8_train", "epochs", S.EPOCHS_DEFAULT))))}
        M.TrainConfig(hidden=c["hidden"], lr=c["lr"], epochs=c["epochs"]).validate()
        S.build_sequences(c["delay"])
    except (TypeError, ValueError):
        c = {"delay": S.DELAY_DEFAULT, "hidden": S.HIDDEN_DEFAULT, "lr": S.LR_DEFAULT, "epochs": S.EPOCHS_DEFAULT}
    return c


def cap_run(card: dict | None) -> dict:
    c = cap_cfg(card)
    return _run(c["delay"], c["hidden"], c["lr"], c["epochs"])


def bounded(fid: str, label: str, lo: float, hi: float, unit: str = "") -> Field:
    """A free choice inside a declared range: any value in [lo, hi] is accepted; there is no answer key, only the bounds."""
    return Field(id=fid, label=label, kind="number", answer=(lo + hi) / 2.0, tol=(hi - lo) / 2.0, wrong=f"Choose a value between {lo:g} and {hi:g}.", unit=unit)


def _whole(*fids: str):
    def custom(answers: dict, card: dict | None) -> dict:
        bad = {}
        for fid in fids:
            v = answers.get(fid)
            try:
                if v is not None and abs(float(v) - round(float(v))) > 1e-9:
                    bad[fid] = {"state": WRONG, "message": "Use a whole number for this setting."}
            except (TypeError, ValueError):
                bad[fid] = {"state": WRONG, "message": "Enter a number."}
        return {"ok": not bad, "fields": bad}
    return custom


def _pair(delay: int) -> tuple[list[float], list[float]]:
    """The same distractors with the cue +1 and with the cue -1."""
    xs = S.build_sequences(delay)["train"][0]["x"]
    return xs, [-1.0] + xs[1:]


def hand_contrast(delay: int) -> float:
    plus, minus = _pair(delay)
    return M.predict(HAND, plus) - M.predict(HAND, minus)


def hand_h_pair(delay: int) -> tuple[float, float]:
    plus, minus = _pair(delay)
    return float(M.forward(HAND, plus)["h"][-1][0]), float(M.forward(HAND, minus)["h"][-1][0])


# =================================================================================== Mission 1 · The Message That Fades ========================================================
def _m1_delay_fields(card):
    return (num("c1", "Contrast y(+cue) − y(−cue) at delay 1", hand_contrast(1), tol=0.005, fb=hint("y = 1.2·h_T for the hand-set cell; subtract the two readouts.")),
            num("c6", "The same contrast at delay 6", hand_contrast(6), tol=0.005), one("loses", "Which run loses more of the cue under these fixed weights?", O(("d1", "delay 1"), ("d6", "delay 6"), ("same", "neither")), "d6",
                                                                                         feedback={"d1": "Compare the two contrasts: a smaller contrast means less of the cue survives.", "same": "The two contrasts you computed differ."}))


G.add("m1_delay", "CC6-M1", "Immediate versus delayed", "A hand-set Elman cell (Wx = 0.9, Wh = 0.6, bias 0, readout 1.2) reads the same distractors after a +1 cue and after a −1 cue. Subtract the two readouts at delay 1 and at delay 6.",
      fields_for=_m1_delay_fields, hints=("The hidden-state pair at the readout step is shown above; the readout is 1.2 times h.",), worked="contrast = 1.2·(h⁺_T − h⁻_T); it shrinks as more distractors are processed.",
      pass_message="The same cue leaves a smaller footprint at the readout after a longer delay under these weights - a falsifiable observation, not a law.")


def _m1_state_fields(card):
    h = [float(v[0]) for v in M.forward(HAND, S.build_sequences(6)["train"][0]["x"])["h"]]
    return (num("y3", "The readout 1.2·h₃ if we asked at step 3", 1.2 * h[3], tol=0.003, fb=hint("Multiply the state at t = 3 by the readout weight 1.2.")),
            one("holds", "The state h_t holds…", O(("sum", "a compressed summary of the inputs so far"), ("copy", "an exact copy of the cue"), ("clock", "only the time step")), "sum", feedback={"copy": "It is a small vector, not a tape of past inputs.", "clock": "It is computed from the inputs, not from the clock."}))


G.add("m1_state", "CC6-M1", "What the hidden state holds", "Scrub the hand-set cell through the delay-6 sequence of the first training sequence and read the state trace.", fields_for=_m1_state_fields,
      pass_message="The state is a running summary: each new input is folded into it by the same rule.")


def _m1_dist_fields(card):
    x = S.build_sequences(6)["train"][0]["x"]
    h = [float(v[0]) for v in M.forward(HAND, x)["h"]]
    return (num("h2", "h₂ = tanh(0.9·x₂ + 0.6·h₁) for the displayed x₂ and h₁", h[2], tol=0.003, fb=hint("Use the values shown in the givens; the cell's bias is 0.")),
            one("moved", "A later distractor changes the state because…", O(("fold", "every new input is folded into the same state"), ("erase", "it erases the cue entirely"), ("none", "it does not change the state")), "fold", feedback={"erase": "It shifts the state; whether the cue survives is a separate question.", "none": "Check h₁ against h₂."}))


G.add("m1_distractor", "CC6-M1", "A distractor arrives", "Calculate one update of the hand-set cell: the state before the distractor is shown; compute the state after it.", fields_for=_m1_dist_fields,
      worked="h₂ = tanh(0.9·x₂ + 0.6·h₁ + 0).", pass_message="Each step re-computes the state from the new input and the previous state with the same weights.")

G.add("m1_readout", "CC6-M1", "Readout timing", "The cue is the first input (t = 0). The model must report it after the LAST input of a delay-6 sequence. Separate the state at input time from the state at answer time.",
      (num("gap", "How many steps separate the cue from the readout?", 6.0, tol=0.1), one("when", "The score that is compared with the target is computed from…", O(("last", "the state after the last input"), ("first", "the state right after the cue"), ("mean", "the average state")), "last",
                                                                                      feedback={"first": "The target is compared with the readout at the end of the sequence.", "mean": "The readout uses a single state."})),
      worked="Delay = readout step T = 6, so six distractors follow the cue.", pass_message="Readout happens at T; everything between the cue and T is what the memory must survive.")


def _m1_reset_fields(card):
    p = M.final_params(_run(4))
    val = S.build_sequences(4)["val"]
    return (num("acc_reset", "Recall of the trained cell with the state reset before every sequence", M.stream_recall(p, val, True), tol=0.01), num("acc_carry", "Recall when the previous sequence's final state is carried into the next", M.stream_recall(p, val, False), tol=0.01),
            one("diag", "Carrying state between independent sequences is…", O(("bug", "a software bug that contaminates the evaluation"), ("memory", "a form of long-term memory"), ("harmless", "harmless")), "bug", feedback={"memory": "The sequences are independent; the model was never asked to use another example's state.", "harmless": "Compare the two recall numbers you computed."}))


G.add("m1_reset", "CC6-M1", "Reset or carry?", "The delay-4 cell trained in this mission is evaluated twice on the validation sequences: once with a reset before every sequence and once with the state carried over.", fields_for=_m1_reset_fields,
      pass_message="State leakage across examples is a software boundary error, not a property of the network.")

G.add("m1_baseline", "CC6-M1", "Baseline challenge", "The 8 validation sequences have 4 cues of +1 and 4 of −1. Two reference rules: always answer +1, and repeat the first input.",
      (num("guess", "Recall of 'always +1' on the balanced sequences", 0.5, tol=0.01), num("persist", "Recall of 'repeat the cue' (a persistent-cue rule)", 1.0, tol=0.01),
       one("honest", "A learned model shows it remembers only if its recall is…", O(("above", "clearly above the always-guess rate"), ("any", "any value above zero"), ("one", "exactly 1.0")), "above", feedback={"any": "Chance on balanced labels is already 0.5.", "one": "Useful memory can be imperfect; the comparison is with chance."})),
      pass_message="Compare a learned score with the chance baseline first; the persistent-cue rule shows what a perfect memory would score.")

_HYP = (("a", "The gradient from the readout to the cue passes through many multiplications that can shrink it"), ("b", "The model dislikes long sequences"), ("c", "Neural networks always forget"))
G.add("m1_hypothesis", "CC6-M1", "Write the failure hypothesis", "Recall drops once the delay passes a few steps. Choose a testable explanation and the evidence that would test it.",
      (one("cause", "A testable hypothesis", _HYP, "a", feedback={"b": "A hypothesis must name a mechanism that an experiment can check.", "c": "A universal statement like this is what the arc will test and qualify, not assume."}),
       many("evidence", "Evidence that would support or refute it", O(("horizon", "the gradient horizon of a trained cell"), ("recall", "recall as the delay is varied"), ("state", "the state trace after the cue"), ("mood", "the learner's confidence")), {"horizon", "recall", "state"},
            feedback={"mood": "Confidence is not evidence about the model."})), pass_message="A good hypothesis names a mechanism and the observation that would count against it.")


# =================================================================================== Mission 2 · Roll Out the Tape ============================================================
G.add("m2_shared", "CC6-M2", "One cell, many copies", "Unroll the recurrence over time. Which quantities are the SAME at every step (shared weights) and which change with the step?",
      (match("rows", "Shared or per-step?", (("Wx", "input weight Wx"), ("Wh", "recurrent weight Wh"), ("b", "hidden bias b"), ("x", "input x_t"), ("h", "state h_t"), ("a", "pre-activation a_t")),
             O(("shared", "shared across steps"), ("step", "different at each step")), {"Wx": "shared", "Wh": "shared", "b": "shared", "x": "step", "h": "step", "a": "step"},
             feedback={("Wh", "step"): "The same recurrent weight is reused at every transition.", ("h", "shared"): "The state is recomputed at every step."}),), pass_message="One cell, unrolled: the weights are reused, the values flowing through them change.")


def _fwd1_fields(card):
    k = K()
    return (num("a1", "Pre-activation a₁ = Wx·x₁ + Wh·h₀ + b", k.a[1], tol=0.003, fb=hint("x₁ = 0.3, h₀ = tanh(1.0) = 0.7616.")), num("h1", "State h₁ = tanh(a₁)", k.h[1], tol=0.003))


G.add("m2_forward", "CC6-M2", "Forward at t = 1", f"One-unit cell: Wx = 0.9, Wh = 0.6, b = 0.1, readout 1.2·h − 0.1. Inputs x = (1.0, 0.3, −0.2); the state after the cue is h₀ = tanh(0.9·1.0 + 0.1) = {K().h[0]:.4f}. Compute the next step.",
      fields_for=_fwd1_fields, worked=f"a₁ = 0.9·0.3 + 0.6·{K().h[0]:.4f} + 0.1 = {K().a[1]:.4f}; h₁ = tanh({K().a[1]:.4f}) = {K().h[1]:.4f}.", pass_message="h₁ combines the new input with the carried state through the SAME weights.")


def _carry_fields(card):
    k = K()
    return (num("a2", "a₂ = Wx·x₂ + Wh·h₁ + b", k.a[2], tol=0.003), num("h2", "h₂ = tanh(a₂)", k.h[2], tol=0.003))


G.add("m2_carry", "CC6-M2", "Carry the state", f"Continue the same recurrence: x₂ = −0.2 and h₁ = {K().h[1]:.4f} from the previous step.", fields_for=_carry_fields,
      pass_message="Replaying with a different x₂ changes h₂ - the state carries the past into the present.")


def _out_fields(card):
    k = K()
    return (num("y", "Readout y = 1.2·h₂ − 0.1", k.y, tol=0.003), one("when", "This readout is computed at…", O(("T", "the last step T = 2"), ("0", "the first step")), "T", feedback={"0": "The model answers at the end of the sequence."}))


G.add("m2_output", "CC6-M2", "Read the output", f"With h₂ = {K().h[2]:.4f} (the state after the last input) compute the model's output.", fields_for=_out_fields, pass_message="The output is a function of the final state only.")


def _loss_fields(card):
    k = K()
    return (num("e", "Error y − target (target = 1.0)", k.y - 1.0, tol=0.003), num("loss", "Loss ½(y − target)²", k.loss, tol=0.003), one("when", "Which time step does this loss belong to?", O(("T", "the readout step T only"), ("all", "every step equally")), "T",
                                                                                                                                         feedback={"all": "This task scores only the final readout."}))


G.add("m2_loss", "CC6-M2", "Loss at the end", f"Target = +1 (the cue). Use the output from the previous stage (y = {K().y:.4f}).", fields_for=_loss_fields, worked=f"e = {K().y:.4f} − 1 = {K().y - 1:.4f}; L = ½·{abs(K().y - 1):.4f}² = {K().loss:.4f}.",
      pass_message="A final-step loss ties every earlier step to the answer only through the chain of states.")

_BACK = (("dy", "output delta δʸ = y − target"), ("d2", "hidden delta at t = 2"), ("d1", "hidden delta at t = 1"), ("d0", "hidden delta at t = 0"))
G.add("m2_back", "CC6-M2", "Back through time", "Backpropagation through time runs the unrolled graph in reverse. Put the deltas in the order they are computed (1 = first).",
      (match("order", "Order of the backward pass", _BACK, tuple((str(i), str(i)) for i in range(1, 5)), {"dy": "1", "d2": "2", "d1": "3", "d0": "4"},
             feedback={("d0", "1"): "The earliest delta needs all the later ones first.", ("dy", "4"): "The loss gradient is where the backward pass starts."}),), pass_message="Backward in time: output delta first, then the latest hidden delta, then earlier ones.")


def _accum_fields(card):
    k = K()
    return (num("c1", "Contribution to ∂L/∂Wh from t = 1: δ₁·h₀", k.delta[1] * k.h[0], tol=0.003, fb=hint("δ₁ is the hidden delta at t = 1 shown in the table; h₀ = 0.7616.")),
            num("c2", "Contribution from t = 2: δ₂·h₁", k.delta[2] * k.h[1], tol=0.003), num("total", "Total ∂L/∂Wh (t = 0 contributes δ₀·h₋₁ = 0)", k.b["grads"]["Wh"][0][0], tol=0.003),
            one("rule", "A weight used at several steps receives…", O(("sum", "the SUM of its contributions"), ("last", "only the last contribution"), ("mean", "their average")), "sum", feedback={"last": "Every use of the weight carries part of the gradient.", "mean": "Contributions add; nothing divides them."}))


G.add("m2_accumulate", "CC6-M2", "Shared weight, many contributions", "The recurrent weight Wh is used at every transition. The hidden deltas are in the table: δ₂, δ₁ (δ₀ is not needed because h₋₁ = 0).", fields_for=_accum_fields,
      pass_message="∂L/∂Wh = Σ_t δ_t·h_{t−1}: shared weights accumulate gradient from every time step.")

_TAPE = (("f0", "forward: h₀"), ("f1", "forward: h₁"), ("f2", "forward: h₂"), ("out", "readout y and loss"), ("b2", "backward: δ₂"), ("b1", "backward: δ₁"))
G.add("m2_tape", "CC6-M2", "Tape reconstruction", "Rebuild the unrolled tape in execution order: every forward step precedes the readout, and every backward step follows it.",
      (match("order", "Execution order", _TAPE, tuple((str(i), str(i)) for i in range(1, 7)), {"f0": "1", "f1": "2", "f2": "3", "out": "4", "b2": "5", "b1": "6"},
             feedback={("b2", "1"): "A delta needs the forward values it differentiates.", ("out", "6"): "The loss is computed before the backward pass starts."}),), pass_message="Forward before backward: the dependencies run left to right, then right to left.")


# =================================================================================== Mission 3 · The Gradient Hiking Trail =====================================================
def _m3_local_fields(card):
    h = 0.6
    return (num("factor", "Local factor a·(1 − h²) for a = 0.8, h = 0.6", 0.8 * (1 - h * h), tol=0.003, fb=hint("1 − 0.6² first, then multiply by the recurrent weight.")),
            one("meaning", "That factor is the multiplier on the gradient for…", O(("one", "one step back in time along the recurrent path"), ("all", "all steps back at once"), ("out", "the output weight")), "one", feedback={"all": "It applies per transition; products across transitions come next."}))


G.add("m3_local", "CC6-M3", "One link of the trail", "A scalar recurrence h_t = tanh(a·h_{t−1} + …). The gradient flowing back one step is multiplied by a·(1 − h²). Compute it for a = 0.8 and h = 0.6.", fields_for=_m3_local_fields,
      pass_message="One transition scales the gradient by a·(1 − h²).")


def _prod_fields(card):
    f = S.WORKED["a"] * S.WORKED["local"]
    return (num("p2", "Retained after two transitions: 0.4²", f ** 2, tol=0.001), num("p4", "Retained after four transitions: 0.4⁴", f ** 4, tol=0.0005, fb=hint("Multiply the one-step factor four times.")),
            one("what", "This product is…", O(("illus", "an illustration of how a repeated factor below 1 shrinks a path"), ("law", "an exact law for every trained RNN"), ("noise", "random noise")), "illus", feedback={"law": "The design labels it an illustrative diagnostic, not a theorem."}))


G.add("m3_product", "CC6-M3", "Multiply across time", "Worked example: a = 0.8 and every local tanh derivative is 0.5, so each transition keeps 0.8 × 0.5 = 0.4 of the gradient magnitude.", fields_for=_prod_fields,
      worked="0.4¹ = 0.4; 0.4² = 0.16; 0.4⁴ = 0.0256.", pass_message="After four transitions only 2.56% of the gradient magnitude survives on this path - an illustration, not a law.")


def _vanish_fields(card):
    lo = 0.8 * (1 - 0.3 ** 2)
    hi = 0.8 * (1 - 0.9 ** 2)
    return (num("log_lo", "log₁₀ of the 4-step product for |h| = 0.3 (a = 0.8)", math.log10(lo ** 4), tol=0.03, fb=hint("factor = 0.8·(1 − 0.09); then take log₁₀ of factor⁴.")),
            num("log_hi", "log₁₀ of the 4-step product for |h| = 0.9", math.log10(hi ** 4), tol=0.03), one("why", "The second trace shrinks the gradient much more because…", O(("sat", "|h| near 1 makes 1 − h² small at every step"), ("a", "its recurrent weight is smaller"), ("x", "its input is larger")), "sat",
                                                                                                                 feedback={"a": "Both traces use a = 0.8.", "x": "Only the state size differs."}))


G.add("m3_vanish", "CC6-M3", "When gradients vanish", "Compare two activation traces with the same recurrent weight a = 0.8: one stays near |h| = 0.3, the other saturates near |h| = 0.9. Work in log₁₀ so tiny numbers stay readable.", fields_for=_vanish_fields,
      pass_message="Repeated factors below 1 shrink the path geometrically, and saturation makes each factor smaller.")


def _explode_fields(card):
    f = 1.6 * (1 - 0.2 ** 2)
    return (num("factor", "Local factor for a = 1.6, |h| = 0.2", f, tol=0.003), num("after6", "The path magnitude after 6 transitions", f ** 6, tol=0.1, fb=hint("Raise the factor to the sixth power.")),
            one("risk", "A factor above 1 repeated many times risks…", O(("grow", "exploding gradients (and numerical overflow without bounds)"), ("vanish", "vanishing gradients"), ("none", "nothing")), "grow", feedback={"vanish": "Above 1 the product grows.", "none": "Check the 6-step value."}))


G.add("m3_explode", "CC6-M3", "When gradients explode", "Raise the recurrent gain to a = 1.6 (still |h| = 0.2) in a bounded toy diagnostic that clamps its display.", fields_for=_explode_fields,
      pass_message="Factors above 1 compound too: clipping and bounded settings exist for this reason.")


def _clip_fields(card):
    v, thr = S.CLIP_VECTOR, S.CLIP_THRESHOLD
    norm = math.hypot(*v)
    s = thr / norm
    return (num("norm", "Gradient norm ‖g‖ for g = (6, 8)", norm), num("cx", "Clipped first component for threshold 5", v[0] * s), num("cy", "Clipped second component", v[1] * s),
            one("kind", "Clipping differs from truncation because it…", O(("rescale", "rescales the whole gradient and keeps every contribution"), ("omit", "omits distant contributions"), ("same", "is the same thing")), "rescale", feedback={"omit": "That describes truncation.", "same": "One rescales, the other drops terms."}))


G.add("m3_clip", "CC6-M3", "Clip the norm", "Global-norm clipping rescales a gradient whose length exceeds a threshold. Clip g = (6, 8) to norm 5.", fields_for=_clip_fields, worked="‖g‖ = 10; scale = 5/10 = 0.5; clipped = (3, 4).",
      pass_message="Clipping keeps the direction and every contribution, and bounds the step.")


def _trunc_fields(card):
    k = K()
    full = M.bptt(FIXP, k.xs, S.FIX["target"])["grads"]["Wx"][0]
    t2 = M.bptt(FIXP, k.xs, S.FIX["target"], window=2)["grads"]["Wx"][0]
    return (num("full", "∂L/∂Wx with the full backward pass", full, tol=0.003), num("trunc", "∂L/∂Wx keeping only the last 2 time steps", t2, tol=0.003, fb=hint("Drop the contribution δ₀·x₀ of the earliest step.")),
            one("omitted", "Truncation omits…", O(("early", "the contributions of the earliest time steps"), ("late", "the contributions of the latest time steps"), ("none", "nothing")), "early", feedback={"late": "The backward pass starts at the end; it is the early steps that get cut.", "none": "Compare the two gradients."}))


G.add("m3_truncate", "CC6-M3", "Truncate the tape", "Compare the full backward pass with a truncated one on the 3-step fixture (x = 1.0, 0.3, −0.2; target 1.0). The deltas are in the table.", fields_for=_trunc_fields,
      pass_message="Truncated BPTT is an approximation: it deliberately ignores how early inputs influenced the final loss.")


def _sat_fields(card):
    return (num("prime", "1 − tanh²(z) at z = 2", 1 - math.tanh(2.0) ** 2, tol=0.0005, fb=hint("tanh(2) = 0.9640.")), one("small", "The local derivative is smallest at…", tuple((str(z), f"z = {z:g}") for z in S.SATURATION_Z), str(S.SATURATION_Z[-1]),
                                                                                                                             feedback={str(z): "Compare the derivative curve at the five points." for z in S.SATURATION_Z[:-1]}))


G.add("m3_saturation", "CC6-M3", "Saturation detective", "Move the pre-activation across the saturation region and watch the tanh derivative collapse.", fields_for=_sat_fields, pass_message="Saturation (|z| large) kills the local derivative - and with it the gradient path.")


def _audit_fields(card):
    k = K()
    ana = k.b["grads"]["Wh"][0][0]
    chk = {r["param"]: r for r in M.gradient_check(FIXP, k.xs, S.FIX["target"])}["Wh00"]
    return (num("analytic", "Analytic ∂L/∂Wh from BPTT", ana, tol=0.003), num("fd", "Central difference of L with respect to Wh (h = 1e-5)", chk["central_difference"], tol=0.003),
            one("bad", "Which observed gradient disagrees beyond tolerance?", O(("a", "observed A"), ("b", "observed B (sign flipped)"), ("none", "neither")), "b", feedback={"a": "Compare each observed value with the analytic one.", "none": "One observed value has the wrong sign."}))


G.add("m3_audit", "CC6-M3", "Gradient audit", "Audit the BPTT gradient for Wh on the 3-step fixture with a central difference. Two observed values are shown: A is a rerun of the same code, B was produced by a perturbed implementation.", fields_for=_audit_fields,
      pass_message="An audit compares analytic and numerical gradients within a tolerance - and catches a flipped sign.")


# =================================================================================== Mission 4 · The Memory Gatehouse =========================================================
L = S.LSTM_STEP


def lstm_fx() -> dict:
    keep = L["f"] * L["c_prev"]
    write = L["i"] * L["g"]
    c = keep + write
    return {"keep": keep, "write": write, "c": c, "tanh_c": math.tanh(c), "h": L["o"] * math.tanh(c)}


_ROLES = (("keep", "decides how much of the OLD cell state to keep"), ("write", "decides how much of the NEW candidate to write"), ("cand", "proposes the new content"), ("show", "decides how much of the cell to expose as h"))
G.add("m4_roles", "CC6-M4", "Four controls", "An LSTM step has a forget gate f, an input gate i, a candidate g and an output gate o. Match each to its job.",
      (match("roles", "Gate → job", (("f", "forget gate f"), ("i", "input gate i"), ("g", "candidate g"), ("o", "output gate o")), _ROLES, {"f": "keep", "i": "write", "g": "cand", "o": "show"},
             feedback={("f", "write"): "f multiplies the OLD cell state.", ("i", "keep"): "i scales what is newly written."}),), pass_message="Forget scales the past, input scales the new, the candidate is the new content, output scales what is shown.")


def _forget_fields(card):
    return (num("keep", "Retained part f·c_prev (f = 0.9, c_prev = 0.5)", lstm_fx()["keep"], tol=0.002), one("meaning", "f = 0.9 means…", O(("most", "most of the old cell state is kept"), ("little", "little of the old cell state is kept"), ("all", "the cell is erased")), "most", feedback={"little": "A gate near 1 on the old state keeps it.", "all": "Erasing corresponds to f near 0."}))


G.add("m4_forget", "CC6-M4", "Forget the old state", "Compute the retained part of the old cell state: f·c_{t−1}.", fields_for=_forget_fields, pass_message="Forget scales the old cell state: closer to 1 means more is kept.")


def _write_fields(card):
    return (num("write", "Newly written part i·g (i = 0.3, g = 0.8)", lstm_fx()["write"], tol=0.002), one("sign", "A positive g writes…", O(("pos", "a positive amount into the cell"), ("neg", "a negative amount"), ("zero", "nothing")), "pos", feedback={"neg": "Sign follows the candidate.", "zero": "i is not zero."}))


G.add("m4_write", "CC6-M4", "Write new information", "Compute the new contribution to the cell: i·g.", fields_for=_write_fields, pass_message="The input gate scales the candidate before it is added to the cell.")


def _cell_fields(card):
    x = lstm_fx()
    return (num("keep", "f·c_prev", x["keep"], tol=0.002), num("write", "i·g", x["write"], tol=0.002), num("c", "c_t = f·c_prev + i·g", x["c"], tol=0.002))


G.add("m4_cell", "CC6-M4", "Add and preserve", "Combine the retained and written parts: c_t = f_t·c_{t−1} + i_t·g_t with f = 0.9, i = 0.3, g = 0.8, c_{t−1} = 0.5. Enter every intermediate.", fields_for=_cell_fields,
      worked="c = 0.9·0.5 + 0.3·0.8 = 0.45 + 0.24 = 0.69.", pass_message="The cell state is a gated sum: scaled past plus scaled new content.")


def _hid_fields(card):
    x = lstm_fx()
    return (num("tanh_c", "tanh(c_t)", x["tanh_c"], tol=0.002), num("h", "h_t = o·tanh(c_t) with o = 0.7", x["h"], tol=0.002), one("diff", "The cell state c_t and the hidden state h_t are…", O(("diff", "different quantities: c is internal, h is the gated view of it"), ("same", "the same number"), ("c_out", "both outputs")), "diff",
                                                                                                                                 feedback={"same": "You just computed two different values.", "c_out": "Only h leaves the cell."}))


G.add("m4_hidden", "CC6-M4", "Expose the hidden state", "Compute the hidden state from the cell state computed in the previous stage (c = 0.69).", fields_for=_hid_fields, pass_message="h = o·tanh(c): the output gate decides how much of the cell is exposed.")


def _keep_fields(card):
    c0 = 0.3 * 0.8
    return (num("c5", "Cell state after 5 steps with f = 0.9 and no new writes (c₀ = i·g = 0.24)", c0 * 0.9 ** 5, tol=0.002, fb=hint("Multiply c₀ by 0.9 five times.")),
            one("interp", "That persistence is…", O(("ctrl", "controlled by hand-set gate values - not learned behaviour"), ("learned", "evidence that the LSTM learned to remember"), ("law", "a property of every LSTM")), "ctrl", feedback={"learned": "No weights were trained here.", "law": "It is a property of these gate values."}))


G.add("m4_keepcue", "CC6-M4", "Keep a cue alive", "Hold a high forget gate across a short controlled trace: write the cue once (c₀ = 0.24), then f = 0.9 and the input gate closed.", fields_for=_keep_fields,
      pass_message="With f near 1 and the input gate closed, the cell carries the cue; this is a controlled demonstration, not training.")


def profile_stats(name: str) -> dict:
    r = M.lstm_run(S.GATE_SEQ, S.PROFILES[name])
    c0 = r[0]["c"]
    return {"c0": c0, "cT": r[-1]["c"], "ratio": r[-1]["c"] / c0, "pollution": sum(abs(s["write"]) for s in r[1:]) / abs(c0), "h_T": r[-1]["h"]}


def profile_behaviour(name: str) -> str:
    s = profile_stats(name)
    if abs(s["ratio"]) < 0.3:
        return "forgets"
    return "clean" if s["pollution"] < 0.5 else "polluted"


G.add("m4_profiles", "CC6-M4", "Open and close deliberately", "Three hand-set gate schedules run on the same cue-plus-distractors sequence. Match each schedule to the behaviour its cell trace shows.",
      (match("behaviour", "Schedule → behaviour", (("forgetful", "forgetful (f ≈ 0.27, input open)"), ("keeper", "keeper (f ≈ 0.98, input open only for the cue)"), ("open_all", "open-all (f ≈ 0.98, input always open)")),
             (("forgets", "forgets the cue"), ("clean", "keeps the cue, writes little else"), ("polluted", "keeps the cue but is polluted by every distractor")), {n: profile_behaviour(n) for n in S.PROFILES},
             feedback={("keeper", "polluted"): "Look at how much the distractors write in this schedule.", ("open_all", "clean"): "The input gate stays open, so every distractor is written.", ("forgetful", "clean"): "Compare the last cell value with the first."}),),
      pass_message="Gate schedules, not magic: what the cell keeps is set by how it is gated at each step.")


def _lcav_fields(card):
    inv1 = M.inventory(1)
    return (num("lstm", "Parameters in a 1-unit LSTM (4 gate blocks of Wx, Wh, b)", inv1["lstm"]["params"], tol=0.1), num("elman", "Parameters in a 1-unit Elman cell", inv1["elman"]["params"], tol=0.1),
            one("claim", "Which statement does this evidence support?", (("a", "A gated cell costs more parameters per unit and can hold a cue under controlled gating; neither fact shows it always wins."), ("b", "An LSTM always beats a simple RNN."), ("c", "More gates means better recall.")), "a",
                feedback={"b": "Nothing here tests 'always'.", "c": "Cost and quality are different things."}))


G.add("m4_caveats", "CC6-M4", "LSTM caveats", "Record the cost of the extra machinery: parameter counts for one unit, one scalar input.", fields_for=_lcav_fields, pass_message="Gating buys controllable memory at a cost; whether it wins depends on the task and on training.")


# =================================================================================== Mission 5 · A Smaller Set of Gates =======================================================
Gr = S.GRU_STEP


def gru_fx() -> dict:
    reset_h = Gr["r"] * Gr["h_prev"]
    pre = Gr["Wn_x"] + Gr["Un_h"] * reset_h + Gr["bn"]
    n = math.tanh(pre)
    nr = math.tanh(Gr["Wn_x"] + Gr["Un_h"] * Gr["h_prev"] + Gr["bn"])
    keep, write = Gr["z"] * Gr["h_prev"], (1 - Gr["z"]) * n
    return {"reset_h": reset_h, "pre": pre, "n": n, "n_no_reset": nr, "keep": keep, "write": write, "h": keep + write}


def _greset_fields(card):
    x = gru_fx()
    return (num("reset_h", "Reset-modulated state r·h_prev (r = 0.4, h_prev = 0.8)", x["reset_h"], tol=0.002), num("pre", "Candidate pre-activation 0.6 + 0.5·(r·h_prev)", x["pre"], tol=0.002), one("role", "The reset gate controls…", O(("cand", "how much of the old state the CANDIDATE sees"), ("mix", "how old and new states are mixed"), ("out", "the output size")), "cand",
                                                                                                                                                     feedback={"mix": "That is the update gate's job.", "out": "A GRU has no output gate."}))


G.add("m5_reset", "CC6-M5", "Reset gate", "GRU convention used here: z = σ(…), r = σ(…), n = tanh(Wn·x + Un·(r⊙h_prev) + b), h = (1 − z)⊙n + z⊙h_prev. Given r = 0.4, h_prev = 0.8, Wn·x = 0.6, Un = 0.5, b = 0, compute the candidate's input.",
      fields_for=_greset_fields, pass_message="r gates the old state before it enters the candidate.")


def _gupd_fields(card):
    x = gru_fx()
    return (num("keep", "Old part z·h_prev (z = 0.7)", x["keep"], tol=0.002), num("write", "New part (1 − z)·n with n = 0.6411", x["write"], tol=0.002), num("h", "h = (1 − z)·n + z·h_prev", x["h"], tol=0.002),
            one("conv", "In this course's convention z multiplies…", O(("old", "the OLD state (z near 1 keeps it)"), ("new", "the NEW candidate")), "old", feedback={"new": "Other references swap the roles of z and 1 − z; here z multiplies the old state."}))


G.add("m5_update", "CC6-M5", "Update gate", "Mix the old state and the candidate with the update gate: z = 0.7, h_prev = 0.8, candidate n = 0.6411. State the convention - other references swap z and 1 − z.", fields_for=_gupd_fields,
      worked="h = 0.3·0.6411 + 0.7·0.8 = 0.1923 + 0.56 = 0.7523.", pass_message="The update gate interpolates between keeping and rewriting - in this course, z near 1 keeps.")


def _gfull_fields(card):
    x = gru_fx()
    return (num("reset_h", "r·h_prev", x["reset_h"], tol=0.002), num("n", "Candidate n = tanh(0.6 + 0.5·r·h_prev)", x["n"], tol=0.002), num("h", "New state h", x["h"], tol=0.002))


G.add("m5_full", "CC6-M5", "A full GRU step", "Fill the whole ledger: reset-modulated state, candidate, new state (z = 0.7, r = 0.4, h_prev = 0.8, Wn·x = 0.6, Un = 0.5).", fields_for=_gfull_fields, pass_message="A GRU step: reset → candidate → update mixture.")


def _gcmp_fields(card):
    ls, gs = M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])[-1]["h"], M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])[-1]["h"]
    return (num("lstm", "LSTM (keeper) final hidden state", ls, tol=0.003), num("gru", "GRU (keeper) final hidden state", gs, tol=0.003), one("higher", "On THIS trace the larger final state belongs to the…", O(("lstm", "LSTM"), ("gru", "GRU"), ("tie", "neither")), "lstm" if ls > gs else "gru",
                                                                                                                                       feedback={"lstm": "Compare the two numbers you read.", "gru": "Compare the two numbers you read.", "tie": "They differ."}),
            one("claim", "What may you conclude?", (("a", "Only what these two hand-set traces show; it is not a ranking of the architectures."), ("b", "That GRUs remember better than LSTMs."), ("c", "That LSTMs remember better than GRUs.")), "a",
                feedback={"b": "One matched trace cannot rank architectures.", "c": "One matched trace cannot rank architectures."}))


G.add("m5_compare", "CC6-M5", "LSTM versus GRU", "Both scalar cells run the same cue-and-distractors sequence with hand-set keeper schedules. Read the final states.", fields_for=_gcmp_fields,
      pass_message="Cite the observed trace; do not turn it into a universal ranking.")


def _ginv_fields(card):
    inv = M.inventory(3)
    return (num("gru", "Parameters in a GRU with 3 units", inv["gru"]["params"], tol=0.1), num("lstm", "Parameters in an LSTM with 3 units", inv["lstm"]["params"], tol=0.1), num("ratio", "LSTM ÷ GRU parameter ratio", inv["lstm"]["params"] / inv["gru"]["params"], tol=0.01,
            fb=hint("Four gate blocks versus three.")))


G.add("m5_inventory", "CC6-M5", "Fewer state variables?", "Per unit and scalar input a gate block has Wx (H×1), Wh (H×H) and b (H) = H + H² + H parameters. Take H = 3: GRU has 3 blocks, LSTM has 4.", fields_for=_ginv_fields,
      worked="Block = 3 + 9 + 3 = 15; GRU 3×15 = 45; LSTM 4×15 = 60; ratio 4/3.", pass_message="A GRU has fewer gate blocks, hence fewer parameters; that is an operations proxy, not a wall-clock claim.")


def _gnore_fields(card):
    x = gru_fx()
    return (num("n_wrong", "Candidate WITHOUT the reset (r treated as 1)", x["n_no_reset"], tol=0.002), num("dh", "Change in the new state h caused by omitting the reset", (1 - Gr["z"]) * (x["n_no_reset"] - x["n"]), tol=0.002),
            one("why", "The candidate changes because…", O(("full", "it now sees the full old state instead of the reset-scaled one"), ("z", "the update gate changed"), ("input", "the input changed")), "full", feedback={"z": "z is unchanged in this fixture.", "input": "The input is the same."}))


G.add("m5_noreset", "CC6-M5", "Forget the reset", "A deliberately wrong fixture omits the reset gate. Same numbers as before (z = 0.7, r = 0.4, h_prev = 0.8, Wn·x = 0.6, Un = 0.5).", fields_for=_gnore_fields,
      pass_message="Skipping the reset changes the candidate - always check which equation a diagram assumes.")


def _gone_fields(card):
    n = gru_fx()["n"]
    hl, hh = 0.2 * n + 0.8 * Gr["h_prev"], 0.1 * n + 0.9 * Gr["h_prev"]
    return (num("h_low", "h with z = 0.8 (other values fixed; n = 0.6411)", (1 - 0.8) * n + 0.8 * Gr["h_prev"], tol=0.002), num("h_high", "h with z = 0.1", (1 - 0.1) * n + 0.1 * Gr["h_prev"], tol=0.002),
            one("claim", "Changing ONLY z from 0.1 to 0.8 shows that…", O(("causal", "z moves the new state toward the old state, all else equal"), ("always", "high z is always better"), ("nothing", "nothing, because the input also changed")), "causal",
                feedback={"always": "A controlled change supports a mechanism claim, not a quality ranking.", "nothing": "Only z changed."}))


G.add("m5_onefactor", "CC6-M5", "Which gate matters here?", "Change one gate at a time while the others stay fixed. Compute the new state for two settings of z.", fields_for=_gone_fields, pass_message="One-factor-at-a-time changes support causal statements about a mechanism.")

G.add("m5_memo", "CC6-M5", "Model choice memo", "Task: carry a single cue across five distractors with as few parameters as possible. Choose a cell for the memo and the caveats it must carry.",
      (one("choice", "Which cell would you try first?", (("gru", "GRU"), ("lstm", "LSTM"), ("none", "neither, because the cue cannot be stored")), {"gru", "lstm"}, feedback={"none": "Both controlled traces carried the cue."}),
       many("caveats", "Caveats", O(("handset", "the gate schedules were hand-set, not trained"), ("tiny", "one scalar unit and one short sequence"), ("wins", "the choice is proven best"), ("law", "the result holds for every task")), {"handset", "tiny"}, feedback={"wins": "A memo states a choice and its limits.", "law": "One controlled task is not every task."})),
      pass_message="A memo names a task fit and a caveat; it does not claim a winner.")


# =================================================================================== Mission 6 · The Long-Delay Trial =========================================================
def _ladder_fields(card):
    return (num("r4", "Validation recall at delay 4", ladder_row(4)["val_recall"], tol=0.01), num("r8", "Validation recall at delay 8", ladder_row(8)["val_recall"], tol=0.02), one("first", "The first delay at which recall drops below 1.0", tuple((str(d), f"delay {d}") for d in (3, 4, 5, 8)), str(first_fail()),
                                                                                                                                              feedback={"3": "Check the plot for that delay.", "4": "Check the plot for that delay.", "8": "That is far past the first drop."}))


G.add("m6_ladder", "CC6-M6", "Delay ladder", "A one-unit Elman cell is trained with identical settings (η = 0.1, 150 epochs, fixed seed) at each delay from 1 to 10 and scored on the validation sequences. Read the recall-by-delay plot.",
      fields_for=_ladder_fields, pass_message="With one hidden unit this cell remembers short delays and stops remembering past a point - an observation about THIS cell and data.")


def _train_fields(card):
    r = _run(4)
    h = r["history"][-1]
    return (num("loss", "Final training loss (delay 4, 150 epochs)", h["train_loss"], tol=0.0005), num("recall", "Final validation recall", h["val_recall"], tol=0.01), one("contract", "Gradients in this run come from…", O(("train", "the training sequences only"), ("all", "training and validation sequences"), ("val", "the validation sequences")), "train",
                                                                                                                                                      feedback={"all": "Validation sequences only evaluate.", "val": "That would be leakage."}))


G.add("m6_train", "CC6-M6", "Train the tiny Elman", "Train the one-unit cell with BPTT on the delay-4 training sequences (η = 0.1, 150 epochs). The run is deterministic.", fields_for=_train_fields, pass_message="A deterministic bounded run: same settings, same curves.")


def _hor_fields(card):
    r = _run(8)
    p = M.final_params(r)
    seq = S.build_sequences(8)["train"][0]
    hz = M.horizon(p, seq["x"], seq["target"])
    return (num("log_ratio", "log₁₀ of (gradient contribution at the readout step ÷ at the cue step)", math.log10(hz[-1] / hz[0]), tol=0.15, fb=hint("Divide the last bar by the first, then take log₁₀.")),
            one("dominant", "Which steps dominate the gradient?", O(("late", "the latest steps"), ("early", "the earliest steps"), ("even", "all equally")), "late", feedback={"early": "Look at the bars: they grow toward the readout.", "even": "The contributions differ by orders of magnitude."}))


G.add("m6_horizon", "CC6-M6", "Look at the gradient horizon", "For the cell trained at delay 8 (the one that failed), the per-step gradient contributions of one sequence are plotted on a log scale.", fields_for=_hor_fields,
      pass_message="The gradient that should teach the cue at t = 0 is orders of magnitude smaller than the gradient at the readout.")


def _gated_fields(card):
    ls, gs = M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])[-1]["h"], M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])[-1]["h"]
    return (num("lstm", "LSTM keeper: final hidden state", ls, tol=0.003), num("gru", "GRU keeper: final hidden state", gs, tol=0.003), one("label", "How should these two traces be described?", O(("diag", "hand-set gate diagnostics - not trained models"), ("trained", "trained comparators")), "diag", feedback={"trained": "No gate weights were trained anywhere in this arc."}))


G.add("m6_gated", "CC6-M6", "Gated trace comparison", "The three-model timeline shows the trained Elman and two controlled gate profiles on the same sequence. Read the final states of the gated cells.", fields_for=_gated_fields,
      pass_message="Hand-set gate traces are diagnostics; only the Elman cell was trained.")


def _dist_fields(card):
    p = M.final_params(_run(4))
    seq = S.build_sequences(4)["val"][0]
    y0 = M.predict(p, seq["x"])
    y1 = M.predict(p, M.with_distractor(seq, 4, 1.0)["x"])
    return (num("dy", "Change in the readout when the distractor at step 4 becomes +1.0", y1 - y0, tol=0.01, fb=hint("Replay the same validation sequence with only that one input changed.")), one("real", "That change is…", O(("obs", "an observed effect of one controlled change"), ("law", "proof the model is unreliable"), ("none", "zero")), "obs",
                                                                                                                                                                            feedback={"law": "One controlled change measures sensitivity; it does not prove a general claim.", "none": "The two readouts differ."}))


G.add("m6_distractor", "CC6-M6", "Distractor stress test", "Replay the first validation sequence of the delay-4 model with exactly one controlled change: step 4 set to +1.0.", fields_for=_dist_fields, pass_message="A controlled replay records a real observed change.")


def _carry6_fields(card):
    p = M.final_params(_run(4))
    tr = S.build_sequences(4)["train"]
    return (num("reset", "Recall with a state reset before every training sequence", M.stream_recall(p, tr, True), tol=0.01), num("carry", "Recall with the state carried from one sequence into the next", M.stream_recall(p, tr, False), tol=0.01),
            one("diag", "The drop is…", O(("bug", "contamination from a software boundary bug"), ("forget", "the model forgetting"), ("none", "no drop")), "bug", feedback={"forget": "The model is unchanged; only the evaluation boundary changed.", "none": "Compare the two numbers."}))


G.add("m6_carry", "CC6-M6", "Carry-state bug", "Evaluate the delay-4 model on the TRAINING sequences with a correct reset and with the state deliberately carried between independent sequences.", fields_for=_carry6_fields,
      pass_message="Boundary leakage is a software bug that changes the measurement - not a neural phenomenon.")


def _conf() -> dict:
    p = M.final_params(_run(6))
    out = {"tp": 0, "fn": 0, "tn": 0, "fp": 0}
    for s in S.build_sequences(6)["val"]:
        y = M.predict(p, s["x"])
        if s["target"] > 0:
            out["tp" if y > 0 else "fn"] += 1
        else:
            out["tn" if y < 0 else "fp"] += 1
    return out


def _metric_fields(card):
    c = _conf()
    return (num("tp", "True positives (cue +1, readout > 0)", c["tp"], tol=0.1), num("fn", "False negatives (cue +1, readout ≤ 0)", c["fn"], tol=0.1), num("tn", "True negatives (cue −1, readout < 0)", c["tn"], tol=0.1), num("fp", "False positives (cue −1, readout ≥ 0)", c["fp"], tol=0.1),
            one("metric", "Which summary suits this toy target?", O(("acc", "recall (accuracy): the cues are balanced, so chance is 0.5"), ("mae", "mean absolute error alone"), ("none", "no metric is needed")), "acc", feedback={"mae": "The target is a ±1 label; the readout's sign is what is compared.", "none": "A score needs a metric."}))


G.add("m6_metric", "CC6-M6", "Interpret the metric", "The delay-6 model's validation readouts are sorted into a confusion table (sign of the readout against the cue).", fields_for=_metric_fields, pass_message="With balanced cues, accuracy against the 0.5 chance rate is an honest summary.")


def _follow_fields(card):
    w1, w2 = _run(8)["history"][-1]["val_recall"], _run(8, 2)["history"][-1]["val_recall"]
    return (one("variable", "The one variable to change", O(("hidden", "hidden size"), ("many", "hidden size and learning rate together"), ("nothing", "nothing")), "hidden", feedback={"many": "Change one variable and hold the rest.", "nothing": "A follow-up must change one thing."}),
            many("fixed", "Factors to hold fixed", O(("delay", "delay"), ("seed", "random seed"), ("lr", "learning rate"), ("epochs", "epochs"), ("data", "dataset and split"), ("mood", "the learner's mood")), {"delay", "seed", "lr", "epochs", "data"}, feedback={"mood": "Not a factor of the experiment."}),
            one("prediction", "A falsifiable prediction for delay 8 when hidden goes from 1 to 2", (("up", "validation recall rises"), ("down", "validation recall falls"), ("same", "validation recall is unchanged")), "up" if w2 > w1 else "down" if w2 < w1 else "same",
                feedback={"up": "Run the follow-up before committing to a direction.", "down": "Run the follow-up before committing to a direction.", "same": "Run the follow-up before committing to a direction."}))


G.add("m6_followup", "CC6-M6", "Design a follow-up", "Specify one next experiment with a control: the delay-8 failure of the one-unit cell. Choose the variable, the fixed factors and a falsifiable prediction.", fields_for=_follow_fields,
      pass_message="A follow-up changes one variable, holds the others and states a prediction that the result can contradict.")


# =================================================================================== Mission 7 · Where Memory Breaks ==========================================================
def _m7reset_fields(card):
    p = M.final_params(_run(4))
    va = S.build_sequences(4)["val"]
    return (num("carry", "Validation recall with the state carried across sequences", M.stream_recall(p, va, False), tol=0.01), one("cause", "The drop is caused by…", O(("bug", "state leaking across examples - a software bug, not long memory"), ("memory", "a very long memory"), ("noise", "random noise")), "bug",
                                                                                                                                      feedback={"memory": "Leakage hurts here; it is not memory.", "noise": "Everything is deterministic."}))


G.add("m7_reset", "CC6-M7", "Reset boundary", "Switch the reset policy at the boundary between independent examples and read the recall.", fields_for=_m7reset_fields, pass_message="Reset between examples; leakage is a bug and must not be confused with long memory.")


def _m7sat_fields(card):
    return (num("prime", "tanh′(z) = 1 − tanh²(z) at z = 2.5", 1 - math.tanh(2.5) ** 2, tol=0.0005), one("flow", "A small local derivative means gradient flow is…", O(("weak", "weak through that unit"), ("strong", "strong"), ("neg", "reversed")), "weak", feedback={"strong": "It multiplies the path by a small number.", "neg": "It is positive but small."}))


G.add("m7_saturation", "CC6-M7", "Saturation trap", "Push the pre-activation toward the saturated region of tanh and read the derivative.", fields_for=_m7sat_fields, pass_message="Saturation shrinks the factor at every step the unit sits in it.")


@lru_cache(maxsize=1)
def _flood() -> dict:
    p = M.final_params(_run(4))
    seq = S.build_sequences(4)["val"][0]
    base = M.predict(p, seq["x"])
    return {pos: M.predict(p, M.with_distractor(seq, pos, 1.0)["x"]) - base for pos in range(1, 5)}


def _flood_fields(card):
    d = _flood()
    top = max(d, key=lambda k: abs(d[k]))
    return (one("pos", "Which single distractor position shifts the output most when set to +1?", tuple((str(i), f"step {i}") for i in range(1, 5)), str(top), feedback={str(i): "Toggle one distractor at a time and compare the shifts." for i in range(1, 5) if i != top}),
            num("dy", "The size |Δy| of that largest shift", abs(d[top]), tol=0.02))


G.add("m7_flood", "CC6-M7", "Distractor flood", "Set one distractor at a time to +1 in the first validation sequence of the delay-4 model (cue and target preserved) and compare the output shift.", fields_for=_flood_fields,
      pass_message="Controlled one-at-a-time changes identify which input caused the shift.")


def _bound_fields(card):
    return (num("first", "The first delay at which the ladder model's recall falls below 1", first_fail(), tol=0.5), one("claim", "That boundary is…", O(("obs", "the observed boundary for this cell, data and seed"), ("law", "a universal limit of recurrent networks")), "obs", feedback={"law": "Another size, seed or task moves it."}))


G.add("m7_boundary", "CC6-M7", "Long delay failure", "Sweep only the delay for the one-unit cell trained as in Mission 6 and find where it stops recalling perfectly.", fields_for=_bound_fields, pass_message="Report the boundary you observed under the conditions you tested - nothing more.")

_SYMP = (("big", "gradient norm is 100× larger than usual"), ("far", "contributions from distant steps are negligible and costly to compute"), ("nan", "the loss became NaN after a step"))
G.add("m7_clip_trunc", "CC6-M7", "Clip or truncate?", "Pair each symptom with the intervention that addresses it.",
      (match("fix", "Symptom → intervention", _SYMP, (("clip", "clip the global gradient norm"), ("trunc", "truncate the backward window"), ("refuse", "refuse the setting and lower the learning rate")), {"big": "clip", "far": "trunc", "nan": "refuse"},
             feedback={("big", "trunc"): "Truncation drops terms; it does not bound a large norm.", ("far", "clip"): "Clipping keeps every contribution."}),), pass_message="Clipping rescales a large gradient; truncation omits distant contributions; neither fixes bad settings.")


def _rep_fields(card):
    a, b = _run(8)["history"][-1]["val_recall"], _run(8, 2)["history"][-1]["val_recall"]
    return (num("base", "Validation recall at delay 8 (hidden = 1)", a, tol=0.02), num("new", "Validation recall at delay 8 after changing ONLY hidden to 2", b, tol=0.02), one("controlled", "That comparison is controlled because…", O(("one", "only one setting changed and the same case was rerun"), ("two", "several settings changed"), ("fresh", "a new dataset was used")), "one",
                                                                                                                                                                     feedback={"two": "Only the hidden size differs.", "fresh": "The dataset is the same."}))


G.add("m7_repair", "CC6-M7", "One-variable repair", "Change one setting and rerun the same failing case (delay 8).", fields_for=_rep_fields, pass_message="One change, same case, recorded before and after.")

_PM = {"symptom": (("a", "validation recall at delay 8 is near chance"), ("b", "validation recall at delay 8 is perfect"), ("c", "training crashed")), "cause": (("a", "the gradient path from the readout to the cue is too weak for this cell to learn the cue"), ("b", "the dataset is mislabelled"), ("c", "the seed is unlucky")),
       "evidence": (("a", "the gradient-horizon bars and the recall-by-delay plot"), ("b", "the learner's opinion"), ("c", "the colour of the plot")), "uncertainty": (("a", "one seed and eight validation sequences: the boundary could move with another"), ("b", "none"), ("c", "the code is certainly right"))}
G.add("m7_postmortem", "CC6-M7", "Failure postmortem", "Write the four-part report for the delay-8 failure of the one-unit cell.",
      (one("symptom", "Symptom", _PM["symptom"], "a"), one("cause", "Most plausible cause", _PM["cause"], "a", feedback={"b": "Nothing in the data is mislabelled.", "c": "Check against the horizon evidence."}), one("evidence", "Evidence", _PM["evidence"], "a", feedback={"b": "Opinion is not evidence.", "c": "A colour is not evidence."}),
       one("uncertainty", "Remaining uncertainty", _PM["uncertainty"], "a", feedback={"b": "There is always some.", "c": "Certainty is not available."})), pass_message="Symptom, cause, evidence and what is still uncertain - all four.")


def _range_fields(card):
    m = supported_max()
    return (one("range", "The supported delay range for this cell and data", tuple((str(k), f"delays 1–{k}") for k in sorted({3, m, 8, 10})), str(m), feedback={str(k): "Extrapolating beyond the tested, perfectly recalled delays is not supported." for k in {3, 8, 10} - {m}}),
            one("caveat", "A caveat that must accompany it", O(("seed", "one seed, one cell size, eight validation sequences"), ("none", "none needed"), ("proof", "it is proven for all delays")), "seed", feedback={"none": "Every boundary has one.", "proof": "Nothing here proves it."}))


G.add("m7_range", "CC6-M7", "Draw the boundary", "State where the evidence stops supporting the claim 'this cell recalls the cue'.", fields_for=_range_fields, pass_message="A claim is only as wide as the conditions that were tested.")


# =================================================================================== Mission 8 · The Missing Beacon Case (capstone) ==========================================
G.add("m8_hypothesis", "CC6-M8", "Open the case file", "A beacon's cue must reach the readout past distractors. Before any training: which failure risk do you expect for a long delay? It is recorded with the evidence.",
      (any_choice("risk", "My hypothesis", O(("grad", "the cell will fail because its gradient path from the readout to the cue shrinks"), ("fine", "the cell will succeed at any delay"), ("data", "the failure will be caused by the dataset"))),), pass_message="Hypothesis recorded - the evidence will decide.")

G.add("m8_delay", "CC6-M8", "Set the delay", "Choose the readout delay (1–10 steps after the cue). The cue is x₀ and the readout is taken after x_delay.",
      (bounded("delay", "Delay (steps)", 1, 10), one("align", "Readout step T equals…", O(("delay", "the delay: the last input's index"), ("zero", "0, the cue's index"), ("half", "half the delay")), "delay", feedback={"zero": "The readout comes after the distractors.", "half": "T is the last step."})),
      custom=_whole("delay"), pass_message="Delay recorded; the readout is aligned to the last step.")


def _base_fields(card):
    d = cap_cfg(card)["delay"]
    va = S.build_sequences(d)["val"]
    maj = max(sum(1 for s in va if s["target"] > 0), sum(1 for s in va if s["target"] < 0)) / len(va)
    return (num("maj", "Recall of the majority (always-guess) baseline on the validation sequences", maj, tol=0.01), num("persist", "Recall of the persistent-cue baseline (repeat the first input)", 1.0, tol=0.01),
            one("fair", "A fair comparison scores each model on…", O(("same", "the same validation sequences and the same metric"), ("easy", "whichever sequences it does best on"), ("train", "the training sequences")), "same", feedback={"easy": "That is cherry-picking.", "train": "Training scores flatter every model."}))


G.add("m8_baseline", "CC6-M8", "Select the baseline", "Score the two reference rules on your validation sequences.", fields_for=_base_fields, pass_message="The baselines set the scale: chance for guessing, perfect for a persistent cue.")

G.add("m8_train", "CC6-M8", "Train the Elman reference", "Choose the one-unit-to-three-unit Elman settings: hidden size (1–3), learning rate (0.001–0.2) and epochs (1–300). The seed is fixed; gradients use the training sequences only.",
      (bounded("hidden", "Hidden units", *S.HIDDEN_RANGE), bounded("lr", "Learning rate η", *S.LR_RANGE), bounded("epochs", "Epochs", 1, S.EPOCH_MAX),
       one("contract", "Validation sequences are used to…", O(("eval", "evaluate only; never to compute a gradient"), ("fit", "fit together with training sequences")), "eval", feedback={"fit": "That would be leakage."})), custom=_whole("hidden", "epochs"), pass_message="Settings recorded; the run is recomputed from them.")


def _gm_fields(card):
    return (num("c_final", "Final cell state of the LSTM keeper schedule", M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])[-1]["c"], tol=0.003), num("h_gru", "Final state of the GRU keeper schedule", M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])[-1]["h"], tol=0.003),
            one("label", "These gated traces are…", O(("diag", "hand-set diagnostics - not trained models"), ("trained", "trained comparators")), "diag", feedback={"trained": "They run fixed gate schedules; nothing is trained."}))


G.add("m8_gates", "CC6-M8", "Inspect gate mechanics", "Run the controlled keeper schedules on the cue-and-distractors sequence and read their final states.", fields_for=_gm_fields, pass_message="Gate mechanics inspected: controlled diagnostics, clearly labelled.")


def _fail_fields(card):
    r = cap_run(card)
    p = M.final_params(r)
    va = S.build_sequences(cap_cfg(card)["delay"])["val"]
    return (num("ref", "Validation recall of YOUR reference run", r["history"][-1]["val_recall"], tol=0.01), num("carry", "Its recall if the state is carried across sequences (the boundary bug)", M.stream_recall(p, va, False), tol=0.01),
            one("which", "Which is a software bug rather than a model property?", O(("carry", "carrying the state across sequences"), ("delay", "a long delay"), ("hidden", "a small hidden size")), "carry", feedback={"delay": "A long delay is a property of the task.", "hidden": "Capacity is a property of the model."}))


G.add("m8_failure", "CC6-M8", "Compare failure cases", "Quantify two ways your reference can go wrong: the delay you chose and the state-carry bug.", fields_for=_fail_fields, pass_message="One failure is a model-and-task property; the other is a software bug - keep them apart.")


def verdict_for(card) -> str:
    r = cap_run(card)["history"][-1]["val_recall"]
    return "clear" if r >= 0.875 else "weak" if r > 0.625 else "none"


CLAIM_TEXT = {"clear": "On these 8 validation sequences the reference recalled the cue clearly above chance.", "weak": "On these 8 validation sequences the reference recalled the cue only somewhat above chance.",
              "none": "On these 8 validation sequences the reference did not recall the cue better than chance."}


def _limit_fields(card):
    v = verdict_for(card)
    opts = tuple(CLAIM_TEXT.items()) + (("always", "Recurrent networks always forget."), ("proof", "Gated cells are proven to fix this."))
    return (one("claim", "The claim your evidence supports", opts, v, feedback={"always": "One cell, one task, one seed does not show that.", "proof": "The gated traces were hand-set diagnostics.", **{k: "Compare with the recall you recorded." for k in CLAIM_TEXT if k != v}}),
            many("caveats", "Caveats that must accompany it", O(("tiny", "8 training and 8 validation sequences, one seed"), ("handset", "gated cells were hand-set, not trained"), ("syn", "synthetic data"), ("general", "it generalises to real systems")), {"tiny", "handset", "syn"}, feedback={"general": "Nothing here tests real systems."}))


G.add("m8_limit", "CC6-M8", "Write the limitation", "Separate evidence from inference: choose the supported claim and its caveats.", fields_for=_limit_fields, pass_message="Claim and caveats recorded.")


def _commit_custom(answers: dict, card: dict | None) -> dict:
    from components.cognitive_computing import cc6_journal as J                                   # local import: the journal module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    return {"ok": not fails, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)] if fails else []}


G.add("m8_commit", "CC6-M8", "Commit the recall dossier", "Everything in the dossier is recomputed from your inputs. Confirm what you reviewed, then commit.",
      (many("review", "I reviewed…", O(("case", "the delay and baselines"), ("run", "the reference training settings and recall"), ("gates", "the controlled gate diagnostics"), ("limits", "the claim and its caveats")), {"case", "run", "gates", "limits"}, wrong="Review every part before committing."),
       one("stored", "When this dossier is loaded again…", O(("recompute", "the traces, recall and checks are recomputed from my settings; a stored 'validated' flag is ignored"), ("trust", "the saved numbers are trusted")), "recompute", feedback={"trust": "The dossier never trusts a stored value."})),
      custom=_commit_custom, pass_message="Recall dossier committed.")


# =================================================================================== stage map =================================================================================================
_LABS = {1: ("cc6_cue_lab", "cue"), 2: ("cc6_cue_lab", "tape"), 3: ("cc6_bptt_lab", "trail"), 4: ("cc6_gate_lab", "lstm"), 5: ("cc6_gate_lab", "gru"), 6: ("cc6_trial_lab", "trial"), 7: ("cc6_trial_lab", "breaks"), 8: ("cc6_trial_lab", "capstone")}
_VIEWS_BY_MISSION = {1: ("opener", "delay", "state", "distractor", "readout", "reset", "baseline", "hypothesis"), 2: ("shared", "forward", "carry", "output", "loss", "back", "accumulate", "tape"),
                     3: ("local", "product", "vanish", "explode", "clip", "truncate", "saturation", "audit"), 4: ("roles", "forget", "write", "cell", "hidden", "keepcue", "profiles", "caveats"),
                     5: ("reset", "update", "full", "compare", "inventory", "noreset", "onefactor", "memo"), 6: ("ladder", "train", "horizon", "gated", "distractor", "carry", "metric", "followup"),
                     7: ("reset", "saturation", "flood", "boundary", "clip_trunc", "repair", "postmortem", "range"), 8: ("hypothesis", "delay", "baseline", "train", "gates", "failure", "limit", "commit")}
STAGES: list[tuple[str, str, str, str, str | None]] = []                       # (stage id, component, mode, view, gate id; None for the one ungated opener)
for _m in range(1, 9):
    for _s, _view in enumerate(_VIEWS_BY_MISSION[_m], start=1):
        STAGES.append((f"CC6-M{_m}-S{_s}", _LABS[_m][0], _LABS[_m][1], _view, None if (_m, _s) == (1, 1) else f"m{_m}_{_view}"))
GATE_VIEWS = {(mode, view): gid for _sid, _c, mode, view, gid in STAGES if gid}
assert len(STAGES) == 64 and len(GATES) == 63 and {g for *_x, g in STAGES if g} == set(GATES), (len(STAGES), len(GATES), set(GATES) ^ {g for *_x, g in STAGES if g})
