"""Structured assessment gates for Cognitive Computing Arc 3 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback,
staged hints, worked path) plus a pure checker. Answer keys are computed here from the production engine and stay server-side: mission YAML only
names a view; the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and never contain the
correct value. Field primitives come from the (frozen, importable) Arc 0 gate module rather than being duplicated."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M
from components.cognitive_computing.aster_gates import MISSING, OK, WRONG, Field, O
from components.cognitive_computing.aster_gates import _check_field as check_field

Card = dict[str, Any]
TOL = 0.002


@dataclass(frozen=True)
class Gate:
    id: str
    mission: str
    title: str
    prompt: str
    fields: tuple[Field, ...] = ()
    hints: tuple[str, ...] = ()
    worked: str = ""
    pass_message: str = "Validated."
    fields_for: Callable[[Card | None], tuple[Field, ...]] | None = None
    custom: Callable[[dict, Card | None], dict] | None = None


GATES: dict[str, Gate] = {}


def _add(g: Gate) -> Gate:
    assert g.id not in GATES, g.id
    GATES[g.id] = g
    return g


def num(fid, label, answer, tol=TOL, wrong="That value is not right - recheck this step.", fb=None) -> Field:
    return Field(id=fid, label=label, kind="number", answer=float(answer), tol=tol, wrong=wrong, number_feedback=fb)


def one(fid, label, options, answer, wrong="Not quite - think about what this step really does.", feedback=None) -> Field:
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=answer, wrong=wrong, feedback=feedback or {})


def many(fid, label, options, answer, wrong="Check your selection again.", feedback=None, lo=1, hi=99) -> Field:
    return Field(id=fid, label=label, kind="multi", options=tuple(options), answer=frozenset(answer), wrong=wrong, feedback=feedback or {}, min_select=lo, max_select=hi)


def any_choice(fid, label, options) -> Field:
    """A recorded prediction: every option is accepted (it is committed, then compared with the evidence), but an unanswered field never passes."""
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=frozenset(v for v, _ in options))


def gate_fields(gate: Gate, card: Card | None = None) -> tuple[Field, ...]:
    return gate.fields_for(card) if gate.fields_for else gate.fields


def fmt(v: float, places: int = 4) -> str:
    return f"{v:.{places}f}"


def sym(x: int) -> str:
    return S.LABEL[int(x)]


def seq_text(seq) -> str:
    return " → ".join(sym(x) for x in seq)


def _hint_num(msg: str) -> Callable[[float, dict], str]:
    return lambda x, a: msg


# --- shared canonical quantities (all from the engine) ---------------------------------------------------------------------------------------------------
R = M.run_scalar(S.CANON_SEQ)
CTX = M.context_contrast(*S.CONTEXT_PRIOR)
VEC = M.forward(S.VECTOR, S.VECTOR_SEQ)
CAP_P = M.run_scalar(S.CAP_P)
CAP_Q = M.run_scalar(S.CAP_Q)
BND_RESET = M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "reset")
BND_CARRY = M.boundary(S.SCALAR, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
CAP_RESET = M.boundary(S.SCALAR, S.CAP_P, S.CAP_Q, "reset")
CAP_CARRY = M.boundary(S.SCALAR, S.CAP_P, S.CAP_Q, "carry")
_SCORE_NOTE = "It is an illustrative score from fixed teaching weights, not a calibrated probability."


def y1(b: dict) -> float:
    return b["b"]["steps"][0]["y"][0]


def current_pair(card: Card | None) -> str:
    pid = (((card or {}).get("order_experiment") or {}).get("pair_id"))
    return pid if pid in S.PAIRS else S.DEFAULT_PAIR


def pair_compare(pid: str) -> dict:
    a, b = S.PAIRS[pid]
    return M.compare(S.SCALAR, a, b)


# =============================================================================== Mission 1 ======================================================================
_add(Gate("m1_predict", "CC3-M1", "Predict before you see any model",
          f"Two Aster snippets both end in **FLAT**. One follows `{seq_text(S.RISING_HISTORY[:2])}`, the other `{seq_text(S.COOLING_HISTORY[:2])}`. "
          "Before any computation, what do you expect a good interpretation of the final FLAT reading to be?",
          (any_choice("prediction", "My hypothesis", O(("same", "the same for both - FLAT is FLAT"), ("differ", "possibly different - the earlier readings may change what FLAT means"),
                                                       ("unsure", "I am not sure yet"))),),
          pass_message="Hypothesis committed. It is saved with your notebook and compared with the evidence later - it is not graded as right or wrong now."))

_add(Gate("m1_why", "CC3-M1", "Why a current-only model cannot tell them apart",
          "A model that sees only the **current** symbol is applied to both snippets. What does it output for the final FLAT in each case, and why?",
          (one("same_output", "The current-only outputs for the two snippets are…", O(("equal", "identical - the input is identical"), ("differ", "different - it can sense the earlier readings")), "equal",
               feedback={"differ": "A current-only model receives nothing but x_t. What differs between the two snippets at that moment?"}),
           one("missing", "The information it lacks is…", O(("history", "the earlier readings (the history), which are not part of its input"), ("noise", "less noise in the final reading"),
                                                            ("weights", "different weights for each snippet"), ("size", "a larger output layer")), "history",
               feedback={"noise": "Noise is not the issue: both final readings are the same exact symbol.", "weights": "The same model and weights are applied to both.",
                         "size": "A bigger layer still only sees x_t."})),
          hints=("Write down exactly which numbers the model receives at the final step in each snippet.",),
          worked="Both final inputs are x = 0, the model is the same, so its output is the same. Only the history differs, and the history is not an input.",
          pass_message="Right: identical input and identical weights give an identical output, so the history has to enter some other way."))

_add(Gate("m1_context", "CC3-M1", "What is 'context'?",
          "Context is not a mystery. Choose the best description, and what a model needs before context can help.",
          (one("context_is", "Context, in this arc, is…", O(("summary", "relevant information from earlier steps, compressed into something carried forward"), ("thought", "an inner thought or feeling of the model"),
                                                              ("copy", "an exact copy of the entire earlier sequence"), ("again", "the current input repeated")), "summary",
               feedback={"thought": "There is no inner experience here - just numbers kept from one step to the next.", "copy": "The carried state is a compressed summary, not a lossless copy.",
                         "again": "The current input is not history."}),
           many("needs", "For context to help, which are true?", O(("order", "the order of earlier inputs can matter"), ("carry", "something must be carried from one step to the next"),
                                                                   ("exact", "every earlier input must be stored exactly"), ("future", "the future inputs must be known")), {"order", "carry"},
                feedback={"exact": "A small carried state cannot store everything exactly - that is a limitation, not a requirement.", "future": "Context here means the past, not the future."})),
          hints=("Think about what you would keep in your head while reading a sentence word by word.",), worked="Context = a compressed carried summary of earlier steps; helping requires order to matter and something to be carried.",
          pass_message="Context means a compressed, carried summary of what came before."))

_add(Gate("m1_loop", "CC3-M1", "Find the loop",
          "In the sketch, one arrow brings information from the previous step into the current one.",
          (one("edge", "Which connection makes memory possible?", O(("rec", "the arrow from the hidden layer back into the hidden layer at the next step"), ("hy", "hidden layer → output"), ("xh", "input → hidden layer")), "rec",
               feedback={"hy": "That arrow produces an output at the same step; it does not carry anything forward.", "xh": "That arrow brings in only the current reading."}),
           one("carries", "What travels around the loop?", O(("state", "the previous hidden state"), ("raw", "the whole raw sequence"), ("weights", "the weights")), "state",
               feedback={"raw": "The loop carries a compressed state, not the raw readings.", "weights": "Weights are fixed parameters; they do not travel."})),
          pass_message="The recurrent edge carries the previous hidden state."))

_add(Gate("m1_transfer", "CC3-M1", "Where does order matter?",
          "Choose the tasks where the order of earlier items can change how later items should be read.",
          (many("order_matters", "Order matters in…", O(("sentence", "reading a sentence word by word"), ("steps", "following recipe steps"), ("sum", "adding a list of daily totals"), ("count", "counting how many red cars pass")),
                {"sentence", "steps"}, feedback={"sum": "Addition gives the same total in any order.", "count": "A count does not depend on order."}),
           one("why", "The key difference is that…", O(("later", "earlier items change how a later item should be interpreted"), ("long", "those tasks are longer"), ("noise", "those tasks are noisier")), "later",
               feedback={"long": "Length is not the issue; order-dependence is.", "noise": "Noise is not the issue; order-dependence is."})),
          pass_message="Order matters when earlier items change how later ones should be read."))

_ROLES = O(("x", "the current input x_t"), ("hprev", "the carried state from the previous step"), ("h", "the updated state"), ("y", "the output score"))
_add(Gate("m1_reflect", "CC3-M1", "Name the parts",
          "Match each description to the right quantity.",
          (one("q1", "The reading arriving right now", _ROLES, "x"), one("q2", "What was carried from the step before", _ROLES, "hprev"),
           one("q3", "The new summary kept for the next step", _ROLES, "h"), one("q4", "The model's illustrative score at this step", _ROLES, "y")),
          hints=("The state kept for the next step is not the score.",), pass_message="Input, carried state, new state and output are four different things."))

# =============================================================================== Mission 2 ======================================================================
_add(Gate("m2_ff", "CC3-M2", "Recall the feedforward network",
          "Arc 1's networks computed a layer, then the next.",
          (one("flow", "Information moves…", O(("forward", "only forward: input → hidden → output"), ("loop", "around a loop")), "forward"),
           one("depends", "A feedforward output at time t depends on the input at time t−1…", O(("no", "not at all"), ("yes", "always")), "no",
               feedback={"yes": "Nothing in a feedforward pass stores the earlier input."})),
          pass_message="A feedforward pass has no path from earlier inputs to the current output."))

_add(Gate("m2_build", "CC3-M2", "Build the Elman network",
          "Choose every connection an Elman simple recurrent network has.",
          (many("edges", "Connections", O(("xh", "input → hidden"), ("hh", "hidden (previous step) → hidden (this step)"), ("hy", "hidden → output"), ("yh", "output → hidden"), ("yx", "output → input")), {"xh", "hh", "hy"},
                feedback={"yh": "That would feed the output back. The Elman network feeds back the hidden state.", "yx": "Nothing feeds an output back into the input layer.", "_missing": "One of the three needed connections is missing - is there a path for memory?"}),),
          pass_message="Input→hidden, hidden→hidden (recurrent) and hidden→output."))

_add(Gate("m2_handoff", "CC3-M2", "Trace the state handoff",
          "At step t the recurrent edge delivers a state into the hidden update.",
          (one("which", "The state delivered into step t is…", O(("prev", "h at step t−1"), ("cur", "h at step t"), ("init", "always h₀"), ("raw", "all earlier x values")), "prev",
               feedback={"cur": "h at step t is what step t is about to compute.", "init": "Only the very first step uses h₀. Later steps use the state computed just before.", "raw": "Only the compressed state is delivered."}),
           one("raw", "Does the loop carry the raw earlier inputs?", O(("no", "no - only the state"), ("yes", "yes - all of them")), "no")),
          pass_message="The recurrent edge hands over the previous hidden state, nothing more."))

_add(Gate("m2_terms", "CC3-M2", "Match the terms of the equation",
          "z_t = W_x x_t + W_h h_(t−1) + b_h and then h_t = tanh(z_t).",
          (one("t1", "Uses the current input", O(("wx", "W_x x_t"), ("wh", "W_h h_(t−1)"), ("bh", "b_h"), ("tanh", "tanh")), "wx"),
           one("t2", "Uses the previous hidden state", O(("wx", "W_x x_t"), ("wh", "W_h h_(t−1)"), ("bh", "b_h"), ("tanh", "tanh")), "wh"),
           one("t3", "Is added whatever the input or state", O(("wx", "W_x x_t"), ("wh", "W_h h_(t−1)"), ("bh", "b_h"), ("tanh", "tanh")), "bh"),
           one("t4", "Squashes the sum into (−1, 1)", O(("wx", "W_x x_t"), ("wh", "W_h h_(t−1)"), ("bh", "b_h"), ("tanh", "tanh")), "tanh")),
          pass_message="Each term has a distinct job."))

_VEC_SHAPES = M.shapes(S.VECTOR)
_SHAPE_OPTS = O(("1x1", "1 × 1"), ("1x2", "1 × 2"), ("2x1", "2 × 1"), ("2x2", "2 × 2"))


def _sh(name: str) -> str:
    r, c = _VEC_SHAPES[name]
    return f"{r}x{c}"


_add(Gate("m2_dims", "CC3-M2", "Check the dimensions",
          "A small vector model has d_x = 1 input, d_h = 2 hidden units and d_y = 1 output. Give each shape as (rows × columns).",
          (one("wx", "W_x  (maps x_t to the hidden layer)", _SHAPE_OPTS, _sh("Wx")), one("wh", "W_h  (maps h_(t−1) to the hidden layer)", _SHAPE_OPTS, _sh("Wh")),
           one("wy", "W_y  (maps h_t to the output)", _SHAPE_OPTS, _sh("Wy")), one("ht", "h_t  (a column vector)", _SHAPE_OPTS, _sh("h_t")),
           one("why", "W_h must be square because…", O(("same", "h_(t−1) and h_t have the same length d_h"), ("inputs", "there are as many inputs as hidden units"), ("rule", "square matrices are faster")), "same",
               feedback={"inputs": "W_h multiplies the previous hidden state, not the input.", "rule": "It is about the lengths of the vectors it connects."})),
          hints=("For (rows × columns), rows = length of the result, columns = length of the vector being multiplied.",),
          worked="W_x: (d_h, d_x) = 2×1. W_h: (d_h, d_h) = 2×2. W_y: (d_y, d_h) = 1×2. h_t: (d_h, 1) = 2×1.", pass_message="All shapes agree, and a mismatch would be rejected rather than silently broadcast."))

_Q = O(("z", "z_t"), ("h", "h_t"), ("o", "o_t"), ("y", "y_t"))
_add(Gate("m2_lanes", "CC3-M2", "Order of computation inside one step",
          "The step starts with x_t and h_(t−1) already known. Put the four quantities in the order they are computed.",
          (one("p1", "First", _Q, "z", wrong="Something has to be computed before this."), one("p2", "Second", _Q, "h", wrong="What does this need that has not been computed yet?"),
           one("p3", "Third", _Q, "o", wrong="What does this need that has not been computed yet?"), one("p4", "Fourth", _Q, "y", wrong="What does this need that has not been computed yet?")),
          hints=("Each quantity is built from the one before it.",), pass_message="z → h → o → y."))

_add(Gate("m2_weight_state", "CC3-M2", "Fixed parameters versus changing state",
          "Across the steps of one sequence, which quantities stay the same and which change?",
          (one("wx", "W_x", O(("fixed", "stays the same at every step"), ("changes", "changes every step")), "fixed"), one("wh", "W_h", O(("fixed", "stays the same at every step"), ("changes", "changes every step")), "fixed"),
           one("ht", "h_t", O(("fixed", "stays the same at every step"), ("changes", "changes every step")), "changes"), one("yt", "y_t", O(("fixed", "stays the same at every step"), ("changes", "changes every step")), "changes")),
          pass_message="Weights are fixed here; state and output change with every step."))

_add(Gate("m2_mech", "CC3-M2", "What is carried through time?",
          "Explain the mechanism in one choice.",
          (one("carried", "The recurrent connection carries…", O(("summary", "a compressed numeric summary of the past"), ("exact", "the exact entire past"), ("meaning", "the human-readable meaning of the past")), "summary",
               feedback={"exact": "A fixed-size state cannot keep everything exactly.", "meaning": "The state is numbers; any 'meaning' would have to be shown separately."}),
           one("weights", "The weights, during one sequence…", O(("fixed", "stay fixed"), ("update", "are updated by the sequence")), "fixed",
               feedback={"update": "No training happens in this arc - only the hidden state is updated."})),
          pass_message="A compressed numeric state is carried; the weights stay fixed."))

# =============================================================================== Mission 3 ======================================================================
_add(Gate("m3_ack", "CC3-M3", "The teaching model",
          f"Model **{S.SCALAR_ID}**: one input, one hidden unit, one output, with w_x = 0.8, w_h = 0.5, b_h = −0.1, w_y = 1.2, b_y = 0.05. Encoding: RISE = +1, FLAT = 0, FALL = −1.",
          (one("model", "This model has…", O(("scalar", "one input, one hidden unit and one output"), ("vector", "two hidden units")), "scalar"),
           one("trained", "Its weights were…", O(("hand", "set by hand for teaching; nothing was trained"), ("trained", "learned from Aster's data")), "hand",
               feedback={"trained": "Nothing was trained on any data in this arc."}),
           num("fall", "Encoded value of FALL", -1, tol=0.01), num("flat", "Encoded value of FLAT", 0, tol=0.01)),
          pass_message="Model and encoding acknowledged."))

_add(Gate("m3_terms", "CC3-M3", "Name the three terms",
          "z_t = 0.8·x_t + 0.5·h_(t−1) − 0.1.",
          (one("a", "0.8·x_t", O(("in", "input contribution"), ("rec", "recurrent contribution"), ("bias", "bias")), "in"), one("b", "0.5·h_(t−1)", O(("in", "input contribution"), ("rec", "recurrent contribution"), ("bias", "bias")), "rec"),
           one("c", "−0.1", O(("in", "input contribution"), ("rec", "recurrent contribution"), ("bias", "bias")), "bias"),
           one("zero", "At step 1 (h₀ = 0) which term is exactly zero?", O(("rec", "the recurrent contribution - there is no earlier state yet"), ("in", "the input contribution"), ("bias", "the bias")), "rec")),
          pass_message="Input, recurrent and bias contributions identified."))

_add(Gate("m3_step1_z", "CC3-M3", "Step 1: the pre-activation",
          "Given x₁ = +1 (RISE) and h₀ = 0, find z₁ = 0.8·x₁ + 0.5·h₀ − 0.1.",
          (num("z1", "z₁", R[0]["z"], fb=_hint_num("Add all three terms: input contribution, recurrent contribution and bias.")),),
          hints=("0.8 × 1 = ?  0.5 × 0 = ?  then add the bias.",), worked="0.8×1 = 0.8; 0.5×0 = 0; bias −0.1; z₁ = 0.8 + 0 − 0.1.", pass_message="z₁ is right."))

_add(Gate("m3_step1_h", "CC3-M3", "Step 1: the hidden state",
          "Apply the activation to z₁ to get h₁ = tanh(z₁).",
          (num("h1", "h₁", R[0]["h"], fb=_hint_num("Use tanh on the full-precision z₁ (not on a single term).")),
           one("when", "tanh is applied…", O(("after", "after adding all three terms"), ("before", "to each term before adding")), "after", feedback={"before": "The three terms are summed first; tanh then squashes the total."})),
          hints=("tanh(0) = 0, tanh of a positive number is positive and below 1.",), worked="h₁ = tanh(0.7).", pass_message="h₁ is right."))

_add(Gate("m3_step2_rec", "CC3-M3", "Step 2: the recurrent contribution",
          f"Now x₂ = 0 (FLAT). Use the state the network computed at step 1 (h₁ ≈ {fmt(R[0]['h'])}). Which state belongs in the recurrent term, and what is 0.5·h?",
          (one("which", "The state to use is…", O(("h1", "h₁, computed in step 1"), ("h0", "h₀ = 0")), "h1", feedback={"h0": "h₀ was only the starting value. Step 2 receives what step 1 produced."}),
           num("rec2", "0.5·h_(t−1) at step 2", R[1]["recurrent_term"], fb=_hint_num("Multiply the recurrent weight by the state that arrives at step 2."))),
          hints=("The state that arrives at step 2 is the one that left step 1.",), worked="0.5 × h₁.", pass_message="The recurrent term uses the computed h₁."))

_add(Gate("m3_step2_h", "CC3-M3", "Step 2: update the state",
          "Combine the three terms for step 2 and apply tanh. Keep full precision from step 1.",
          (num("z2", "z₂", R[1]["z"], fb=_hint_num("z₂ = input contribution + recurrent contribution + bias.")), num("h2", "h₂", R[1]["h"], fb=_hint_num("h₂ = tanh(z₂)."))),
          hints=("The input contribution at step 2 is 0.8 × 0.",), worked="z₂ = 0 + 0.5·h₁ − 0.1; h₂ = tanh(z₂).", pass_message="z₂ and h₂ are right."))

_add(Gate("m3_out", "CC3-M3", "From state to output score",
          "o₂ = 1.2·h₂ + 0.05 and y₂ = 1/(1 + e^(−o₂)).",
          (num("o2", "o₂", R[1]["o"], fb=_hint_num("Multiply the output weight by h₂ and add the output bias.")), num("y2", "y₂", R[1]["y"], fb=_hint_num("Apply the sigmoid to o₂ (not to h₂).")),
           one("score", "y₂ is…", O(("score", "an illustrative model score from fixed weights, not a calibrated probability"), ("prob", "the probability that a hazard is present")), "score",
               feedback={"prob": "The weights were set by hand. " + _SCORE_NOTE})),
          hints=("The sigmoid squashes o into (0, 1); sigmoid(0) = 0.5.",), worked="o₂ = 1.2×h₂ + 0.05, then y₂ = sigmoid(o₂).", pass_message="Output score computed, and read honestly."))


def _trace_fields(card: Card | None) -> tuple[Field, ...]:
    out = []
    for k in range(3):
        out.append(num(f"h{k + 1}", f"h_{k + 1}", R[k]["h"], fb=_hint_num(f"Re-check step {k + 1}: its recurrent term must use the state computed at step {k}." if k else "Re-check step 1.")))
    for k in range(3):
        out.append(num(f"y{k + 1}", f"y_{k + 1}", R[k]["y"], fb=_hint_num(f"Re-check the output at step {k + 1}: it comes from that step's own hidden state.")))
    return tuple(out)


_add(Gate("m3_trace", "CC3-M3", "The full trace for [RISE, FLAT, RISE]",
          "Complete the trace. At each step the recurrent term uses the hidden state computed at the previous step. Compare the numbers you compute with the trace table afterwards.",
          (), fields_for=_trace_fields, hints=("Work one step at a time and carry the full-precision h forward.",),
          worked="Step 1 gives h₁; step 2 uses h₁; step 3 uses h₂. Then each y comes from its own h.", pass_message="The whole trace is right."))

# =============================================================================== Mission 4 ======================================================================


def _predict_fields(card: Card | None) -> tuple[Field, ...]:
    return (any_choice("first", "The two runs will first differ in hidden state at…", O(("1", "step 1"), ("2", "step 2"), ("3", "step 3"), ("never", "they never differ"))),)


_add(Gate("m4_predict", "CC3-M4", "Predict where the runs first diverge", "Same symbols, different order, same weights and h₀ = 0. Before running them, predict.", (), fields_for=_predict_fields,
          pass_message="Prediction committed before the run."))


def _cmp_fields(card: Card | None) -> tuple[Field, ...]:
    c = pair_compare(current_pair(card))
    return (num("first", "First step at which the hidden states differ", c["first_state_difference"], tol=0.01, fb=_hint_num("Compare h₁, h₂, h₃ of the two runs one step at a time.")),
            num("dy_last", "Absolute difference of the step-3 output scores |y₃(A) − y₃(B)|", c["dy"][2], tol=0.003, fb=_hint_num("Subtract the two step-3 scores and ignore the sign.")),
            one("changed", "Between the runs, what changed?", O(("order", "only the order of the inputs"), ("weights", "the weights"), ("both", "weights and order")), "order",
                feedback={"weights": "Both runs use the same weights.", "both": "Both runs use the same weights."}))


_add(Gate("m4_compare", "CC3-M4", "Read the comparison", "Use the side-by-side traces of YOUR chosen pair.", (), fields_for=_cmp_fields, hints=("Look for the first column where the two hidden-state values are not equal.",),
          worked="Subtract the two h rows step by step; the first non-zero difference is the first divergence.", pass_message="Divergence located from the traces."))


def _cause_fields(card: Card | None) -> tuple[Field, ...]:
    c = pair_compare(current_pair(card))
    a, b = c["a"]["steps"][1], c["b"]["steps"][1]
    return (one("cause", "At step 2 both runs read the same symbol. Their step-2 outputs differ because…",
                O(("prev", "the previous hidden states differ, so the recurrent term differs"), ("input", "the input contribution differs"), ("bias", "the bias differs"), ("noise", "random noise")), "prev",
                feedback={"input": "Check the two step-2 inputs: are they different?", "bias": "The bias is a fixed parameter.", "noise": "There is no randomness in this model."}),
            num("rec_gap", "|recurrent term(A) − recurrent term(B)| at step 2", abs(a["recurrent_term"][0] - b["recurrent_term"][0]), tol=0.003,
                fb=_hint_num("Compute 0.5 × h₁ for each run and subtract.")))


_add(Gate("m4_cause", "CC3-M4", "Name the cause", "Both runs read the same symbol at step 2.", (), fields_for=_cause_fields,
          hints=("If the inputs match at step 2, what else enters the update?",), pass_message="The prior state carried through w_h explains the difference."))

_TA, _TB = M.run_scalar(S.TRANSFER_PAIR[0]), M.run_scalar(S.TRANSFER_PAIR[1])
_add(Gate("m4_transfer", "CC3-M4", "A new pair",
          f"Run `{seq_text(S.TRANSFER_PAIR[0])}` and `{seq_text(S.TRANSFER_PAIR[1])}` (h₀ = 0, same weights) with the trace tool, then answer from the traces.",
          (num("first", "First step where the hidden states differ", next(i + 1 for i in range(3) if abs(_TA[i]["h"] - _TB[i]["h"]) > 1e-12), tol=0.01, fb=_hint_num("The first symbols are the same - so check step 1, then step 2.")),
           num("h2a", "h₂ of the first sequence", _TA[1]["h"], fb=_hint_num("Step 2 uses the h you computed at step 1.")), num("h2b", "h₂ of the second sequence", _TB[1]["h"], fb=_hint_num("Step 2 uses the h you computed at step 1.")),
           one("why", "The runs diverge at that step because…", O(("rec", "the carried states entering that step differ or the inputs differ - the recurrent update sees both"), ("same", "they do not really diverge")), "rec",
               feedback={"same": "Your own numbers differ."})),
          hints=("When the first symbols are equal, the first step is identical; look at step 2.",), pass_message="A trace-grounded explanation of a new pair."))

# =============================================================================== Mission 5 ======================================================================
_PW = M.probe(0.5)
_add(Gate("m5_decay", "CC3-M5", "Baseline decay",
          "Probe: x = 0 and b_h = 0, so h_t = tanh(w_h·h_(t−1)). With w_h = 0.5 and h₀ = 0.8, find h₁ and h₂.",
          (num("h1", "h₁", _PW[1], fb=_hint_num("h₁ = tanh(0.5 × 0.8).")), num("h2", "h₂", _PW[2], fb=_hint_num("h₂ uses h₁, not h₀.")),
           one("trend", "With w_h = 0.5 the state…", O(("shrinks", "shrinks toward 0"), ("grows", "grows"), ("holds", "stays exactly the same")), "shrinks")),
          worked="h₁ = tanh(0.4); h₂ = tanh(0.5·h₁).", pass_message="With modest recurrence the starting state fades."))

_P9 = M.probe(0.9)
_add(Gate("m5_step", "CC3-M5", "Step through w_h = 0.9",
          "Same probe with w_h = 0.9 and h₀ = 0.8.",
          (num("h1", "h₁", _P9[1], fb=_hint_num("h₁ = tanh(0.9 × 0.8).")), num("h2", "h₂", _P9[2], fb=_hint_num("h₂ uses h₁, not h₀.")),
           one("dep", "Each step uses…", O(("prev", "the previous step's computed state"), ("start", "the starting state h₀ every time")), "prev", feedback={"start": "That would never let the state evolve."})),
          pass_message="Each recurrent update uses the state just computed."))

_S = {w: M.probe_sensitivity(w) for w in (0.5, 0.9, 1.2)}
_best = max(_S, key=lambda w: _S[w]["diff"][-1])
_add(Gate("m5_sens", "CC3-M5", "Two nearby starting states",
          "Start the probe from h₀ = 0.80 and from h₀ = 0.90. Look at how far apart the two runs are after the 8th step.",
          (num("d1", "|difference| after step 1 with w_h = 1.2", _S[1.2]["diff"][1], tol=0.004, fb=_hint_num("Compute tanh(1.2×0.8) and tanh(1.2×0.9), then subtract.")),
           one("most", "After step 8, the two starting states are still farthest apart for w_h =", O(("0.5", "0.5"), ("0.9", "0.9"), ("1.2", "1.2")), f"{_best:g}",
               feedback={"0.5": "At w_h = 0.5 both runs fade to nearly zero together.", "1.2": "Large recurrence can pull both runs toward the same value.", "0.9": "Check the 8th-step differences in the table."})),
          hints=("Read the difference column at step 8 for each w_h, not the size of the state.",), pass_message="Sensitivity read from the numbers."))

_add(Gate("m5_claim", "CC3-M5", "'Larger recurrence is always better memory'",
          "Test that claim against the probe.",
          (num("d12", "|difference| after step 8 with w_h = 1.2", _S[1.2]["diff"][-1], tol=0.0007, fb=_hint_num("Read it from the sensitivity table (4 decimals).")),
           one("flaw", "The best qualification is…", O(("counter", "a larger w_h can keep the state large yet make different starting states converge, so it can forget which start it had"), ("always", "the claim is correct"),
                                                      ("zero", "w_h = 0 keeps the most memory")), "counter",
               feedback={"always": "Compare the step-8 differences for w_h = 0.9 and 1.2.", "zero": "With w_h = 0 the state is erased after one step."})),
          pass_message="A counterexample from your own numbers."))

_add(Gate("m5_limit", "CC3-M5", "Limits of a basic recurrent state",
          "Which caveats are justified?",
          (many("caveats", "Justified caveats", O(("fade", "the state can fade over many steps"), ("saturate", "tanh saturation compresses sensitivity"), ("hand", "these are hand-set values in a tiny probe - a trained network may behave differently"),
                                                  ("guarantee", "a basic recurrent state guarantees long-term memory"), ("general", "this probe proves how every trained network behaves")), {"fade", "saturate", "hand"},
                feedback={"guarantee": "Nothing here guarantees long-term memory.", "general": "A tiny hand-set probe cannot establish general behaviour."}),),
          pass_message="Honest caveats: LSTM/GRU-style fixes are a later topic."))

# =============================================================================== Mission 6 ======================================================================
_IND = O(("indep", "independent - start from a fresh state"), ("linked", "linked - one continues the other"))
_add(Gate("m6_boundary", "CC3-M6", "Where is the boundary?",
          "A sequence boundary is where the model stops reading one thing and starts another. Classify each situation.",
          (one("s1", "Two unrelated incident reports", _IND, "indep"), one("s2", "One continuous stream cut into two files only for storage", _IND, "linked"), one("s3", "Two different sensors' logs", _IND, "indep")),
          pass_message="Independent items need a boundary; a continuous stream does not."))

_RB, _CB = BND_RESET["b"]["steps"], BND_CARRY["b"]["steps"]
_add(Gate("m6_reset", "CC3-M6", "Start B from a reset state",
          f"Sequence A = `{seq_text(S.BOUNDARY_A)}` has finished. Now B = `{seq_text(S.BOUNDARY_B)}` begins as an unrelated incident with a correct reset.",
          (num("h0", "Initial hidden state for B", 0, tol=0.01), num("y1", "B's first output score y₁", _RB[0]["y"][0], fb=_hint_num("With the reset state the first step is just x = 0 with h₀ = 0.")),
           one("params", "A reset changes…", O(("state", "only the hidden state, not the weights or biases"), ("all", "the hidden state and the weights")), "state", feedback={"all": "Weights and biases belong to the model and are untouched."})),
          pass_message="Reset: state back to its start, parameters unchanged."))

_add(Gate("m6_compare", "CC3-M6", "Reset versus carry",
          "B was also run after deliberately carrying A's final hidden state into it.",
          (num("gap", "|y₁(carry) − y₁(reset)| for B's first step", abs(_CB[0]["y"][0] - _RB[0]["y"][0]), tol=0.003, fb=_hint_num("Subtract B's first scores in the two runs and ignore the sign.")),
           one("when", "A's influence on B's outputs is…", O(("early", "largest in B's first steps and then fading"), ("late", "largest at the end of B"), ("none", "absent")), "early",
               feedback={"late": "Check how the two B traces approach each other.", "none": "The first scores differ."})),
          pass_message="The leak is largest right after the boundary."))

_POL = O(("reset", "reset the hidden state"), ("carry", "carry the hidden state"))
_add(Gate("m6_policy", "CC3-M6", "Choose a policy",
          "Pick reset or carry for each situation.",
          (one("p1", "Evaluate 100 unrelated incident reports one after another", _POL, "reset"),
           one("p2", "Process a continuous stream in consecutive windows where each window continues the last", _POL, "carry"),
           one("p3", "Run the model again after the station restarts and the history is lost", _POL, "reset"),
           one("p4", "Compare two scenarios fairly, from the same starting condition", _POL, "reset")),
          pass_message="Unrelated items reset; a deliberate contiguous stream may carry."))

_add(Gate("m6_leak", "CC3-M6", "Diagnose the stale-state bug",
          "A pipeline was meant to reset between incidents but B's scores look off. The 'buggy' run started B from A's final state.",
          (one("cause", "The most likely cause is…", O(("stale", "B started from A's final hidden state instead of a reset state"), ("weights", "B's weights were changed"), ("noise", "sensor noise")), "stale",
               feedback={"weights": "The weights are identical in both runs - compare the model cards.", "noise": "The two runs share the same inputs."}),
           num("first_gap", "|buggy y₁ − correct y₁| for B", abs(_CB[0]["y"][0] - _RB[0]["y"][0]), tol=0.003, fb=_hint_num("Subtract the first B scores in the buggy and the correct run."))),
          pass_message="Diagnosed: stale state crossed the boundary."))

_add(Gate("m6_repair", "CC3-M6", "Repair and verify",
          "Repair the pipeline and verify the result.",
          (one("fix", "The fix is to…", O(("reset", "set B's initial hidden state to the reset value at the boundary"), ("weights", "reset the weights"), ("remove", "remove the recurrent connection")), "reset",
               feedback={"weights": "The weights were never the problem and resetting them would erase the model.", "remove": "That destroys the model's memory entirely."}),
           num("y1", "B's first score after the repair", _RB[0]["y"][0], fb=_hint_num("It should equal what an isolated B produces.")),
           one("carry_ok", "An explicit carry option is still appropriate for…", O(("stream", "a deliberately contiguous stream"), ("unrelated", "unrelated incidents")), "stream", feedback={"unrelated": "That is exactly the leak you just fixed."})),
          pass_message="Repaired: isolated incidents are reproducible and an explicit carry still works for a real stream."))

# =============================================================================== Mission 7 ======================================================================
_add(Gate("m7_dims", "CC3-M7", "Dimensions of the two-unit model",
          f"Model **{S.VECTOR_ID}** has two hidden units.",
          (num("dx", "d_x", 1, tol=0.01), num("dh", "d_h", 2, tol=0.01), num("dy", "d_y", 1, tol=0.01),
           one("hshape", "Shape of h_t", O(("2x1", "2 × 1"), ("1x2", "1 × 2"), ("2x2", "2 × 2")), "2x1")),
          pass_message="Dimensions agree."))

_V = VEC["steps"]
_add(Gate("m7_step", "CC3-M7", "Step the vector model",
          f"Sequence `{seq_text(S.VECTOR_SEQ)}` from h₀ = (0, 0). Give the hidden units. Remember z = W_x x + W_h h_(t−1) + b_h, applied to both units.",
          (num("h1_1", "Step 1, unit 1: h₁⁽¹⁾", _V[0]["h"][0], fb=_hint_num("Unit 1: z = 0.9·x + 0.5·0 + (−0.3)·0 + 0.")), num("h1_2", "Step 1, unit 2: h₁⁽²⁾", _V[0]["h"][1], fb=_hint_num("Unit 2 has its own W_x entry and bias.")),
           num("h2_1", "Step 2, unit 1: h₂⁽¹⁾", _V[1]["h"][0], fb=_hint_num("Unit 1 at step 2 receives BOTH step-1 units through the first row of W_h."))),
          hints=("W_h row 1 is (0.5, −0.3): multiply by (h₁⁽¹⁾, h₁⁽²⁾) and add.",), worked="z₂⁽¹⁾ = 0.9·0 + 0.5·h₁⁽¹⁾ − 0.3·h₁⁽²⁾ + 0.", pass_message="Vector steps match."))

_VC = {k: M.forward(S.VECTOR, v) for k, v in S.VECTOR_CONTEXTS.items()}
_d = [abs(a - b) for a, b in zip(_VC["after_rise"]["steps"][2]["h"], _VC["after_fall"]["steps"][2]["h"])]
_add(Gate("m7_contrast", "CC3-M7", "Same input, different history",
          f"`{seq_text(S.VECTOR_CONTEXTS['after_rise'])}` and `{seq_text(S.VECTOR_CONTEXTS['after_fall'])}` both end in FLAT. Weights are identical.",
          (num("d1", "|h₃⁽¹⁾(A) − h₃⁽¹⁾(B)|  (unit 1 at step 3)", _d[0], tol=0.003, fb=_hint_num("Read unit 1's step-3 value in each run and subtract.")),
           one("larger", "The larger difference is in…", O(("u1", "unit 1"), ("u2", "unit 2"), ("same", "they are equal")), "u1" if _d[0] > _d[1] else "u2", wrong="Compare the two units' differences at step 3.")),
          pass_message="Different history → different hidden vector, with identical current input and weights."))

_add(Gate("m7_limits", "CC3-M7", "What the numbers do not say",
          "Hidden unit 2 goes up after FALL inputs in this tiny run.",
          (one("meaning", "Can we conclude that unit 2 'detects falling readings'?", O(("no", "no - a value in a representation is not a label; that would need further experiments"), ("yes", "yes - the pattern shows its meaning")), "no",
               feedback={"yes": "One tiny run is not evidence that a unit has a stable meaning."}),
           one("recolor", "Relabelling or recolouring the units in a chart changes the model's computed outputs…", O(("no", "no"), ("yes", "yes")), "no")),
          pass_message="A hidden-unit value is a number, not an explanation."))

_CLAIMS = O(("a", "At step 3 the two histories give different hidden vectors even though x₃ is identical."), ("b", "Unit 2 is the model's 'falling detector'."),
            ("c", "The output score is the probability that the sensor is failing."), ("d", "The hidden state is a complete record of the sequence."))
_add(Gate("m7_claims", "CC3-M7", "A supported and an unsupported claim",
          "Choose one claim the trace supports and one it does not justify.",
          (one("supported", "Supported by the trace", _CLAIMS, "a", wrong="Which claim can you point to numbers for?"),
           one("unsupported", "NOT justified by the trace", _CLAIMS, frozenset({"b", "c", "d"}), wrong="Which claim goes beyond the numbers?")),
          pass_message="Claims separated by what the trace shows."))

# =============================================================================== Mission 8 ======================================================================
_add(Gate("m8_ack", "CC3-M8", "Handover request",
          f"New case. The same FLAT arrives after `{seq_text(S.CAP_P[:2])}` (P) and after `{seq_text(S.CAP_Q[:2])}` (Q). The model card is **{S.SCALAR_ID}**.",
          (one("task", "The task is to…", O(("trace", "trace what each history does to the model's state and score, and say what that does and does not show"), ("diagnose", "diagnose a real sensor failure")), "trace",
               feedback={"diagnose": "The data are synthetic and the model hand-set; it cannot diagnose a real failure."}),
           one("scope", "The model is…", O(("hand", "hand-set, untrained, for illustration"), ("deployed", "a validated predictor")), "hand")),
          pass_message="Request acknowledged."))

_add(Gate("m8_define", "CC3-M8", "Define the run",
          "Record the configuration you will trace.",
          (one("model", "Model", O((S.SCALAR_ID, "srn_scalar_v1 (one hidden unit)"), (S.VECTOR_ID, "srn_vec2_v1 (two hidden units)")), S.SCALAR_ID, wrong="The handover case uses the scalar teaching model."),
           one("h0", "Initial hidden state for each incident", O(("zero", "0 (reset at the boundary)"), ("carry", "the other incident's final state")), "zero", feedback={"carry": "P and Q are unrelated incidents."}),
           num("steps", "Number of steps per sequence", 3, tol=0.01), num("wh", "Recurrent weight w_h in this model", S.SCALAR["wh"], tol=0.01)),
          pass_message="Configuration validated."))

_add(Gate("m8_predict", "CC3-M8", "Predict before the trace",
          "At step 3 both P and Q read the same FLAT. Before tracing, what do you expect their output scores to be?",
          (any_choice("prediction", "Prediction", O(("same", "the same score"), ("p", "P's score will be higher"), ("q", "Q's score will be higher"))),),
          pass_message="Prediction retained."))

_add(Gate("m8_trace", "CC3-M8", "Trace the key updates",
          f"Trace P = `{seq_text(S.CAP_P)}` and Q = `{seq_text(S.CAP_Q)}` from h₀ = 0.",
          (num("p_h2", "P: h₂", CAP_P[1]["h"], fb=_hint_num("P's step 2 uses P's own h₁.")), num("p_h3", "P: h₃", CAP_P[2]["h"], fb=_hint_num("Step 3 of P uses P's h₂.")),
           num("q_h2", "Q: h₂", CAP_Q[1]["h"], fb=_hint_num("Q's step 2 uses Q's own h₁.")), num("q_h3", "Q: h₃", CAP_Q[2]["h"], fb=_hint_num("Step 3 of Q uses Q's h₂."))),
          hints=("Do the two sequences separately - they are unrelated incidents.",), pass_message="Both traces are correct."))

_add(Gate("m8_boundary", "CC3-M8", "Boundary policy",
          "Now run Q once after P with a reset, and once after P with deliberate carry.",
          (num("gap", "|y₁(Q, carry) − y₁(Q, reset)|", abs(CAP_CARRY["b"]["steps"][0]["y"][0] - CAP_RESET["b"]["steps"][0]["y"][0]), tol=0.003, fb=_hint_num("Run Q's first step from each starting state and subtract the two scores.")),
           one("policy", "For unrelated incidents P and Q the right policy is…", O(("reset", "reset"), ("carry", "carry")), "reset", feedback={"carry": "Carrying P's state into Q is the leak from Mission 6."})),
          pass_message="Reset and carry compared on this case."))

_LIM = O(("init", "sensitivity to the initial hidden state"), ("hand", "hand-set, untrained weights"), ("compress", "a one-number state compresses the whole history"))
_EVID = O(("carry_gap", "carrying P's final state into Q changes Q's first output"), ("fixed", "the weights are fixed by hand in the model card"), ("one_number", "a single number h is all that is kept of P's history"))
_PAIRS = {"init": "carry_gap", "hand": "fixed", "compress": "one_number"}


def _limit_fields(card: Card | None) -> tuple[Field, ...]:
    return (one("limit", "A limitation", _LIM, frozenset(_PAIRS)), one("evidence", "The evidence from this case", _EVID, frozenset(_PAIRS.values())),
            one("caveat", "An accurate caveat about the score", O(("score", "y₃ is a model score from fixed weights, not a calibrated probability of any real hazard"), ("prob", "y₃ is the probability of a hazard")), "score",
                feedback={"prob": "Nothing here is calibrated or trained."}))


def _limit_custom(answers: dict, card: Card | None) -> dict:
    lim, ev = answers.get("limit"), answers.get("evidence")
    if lim in (None, "") or ev in (None, ""):
        return {"ok": False, "fields": {}, "messages": []}
    if _PAIRS.get(lim) != ev:
        return {"ok": False, "fields": {"evidence": {"state": WRONG, "message": "That observation does not support that limitation - match the claim to what you can show."}}, "messages": []}
    return {"ok": True}


_add(Gate("m8_limit", "CC3-M8", "Limits and caveats", "Choose a limitation your case supports with its evidence, and the right caveat about the output score.", (), fields_for=_limit_fields, custom=_limit_custom,
          hints=("Match each claim to the observation that backs it.",), pass_message="A supported limitation and an honest caveat."))

_add(Gate("m8_next", "CC3-M8", "A controlled next experiment",
          "You want to learn how much w_h matters for P and Q.",
          (one("design", "The best next experiment…", O(("one", "changes only w_h and keeps the sequences, h₀ and other weights the same"), ("many", "changes w_h, the sequences and h₀ together"), ("none", "needs no new run")), "one",
               feedback={"many": "If several things change at once you cannot tell which one caused the difference.", "none": "A claim about w_h needs a run that varies it."}),
           any_choice("variable", "The one factor to change", O(("wh", "w_h"), ("h0", "the initial state h₀"), ("seq", "the input sequence")))),
          pass_message="One factor at a time."))


def _commit_custom(answers: dict, card: Card | None) -> dict:
    from components.cognitive_computing import cc3_notebook as J                 # local import: the notebook module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    if fails:
        return {"ok": False, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)]}
    return {"ok": True}


_add(Gate("m8_commit", "CC3-M8", "Review and commit the notebook",
          "Everything in the dossier is recomputed from your inputs. Confirm what you reviewed, then commit.",
          (many("review", "I reviewed…", O(("config", "the model, sequences and initial state"), ("trace", "the traces and scores"), ("boundary", "the reset / carry comparison"), ("limits", "the limitation and next experiment")),
                {"config", "trace", "boundary", "limits"}, wrong="Review every part before confirming.", lo=4, hi=4),
           one("stored", "When this notebook is loaded again…", O(("recompute", "the traces and checks are recomputed from my inputs; a stored 'validated' flag is ignored"), ("trust", "the saved flags are trusted")), "recompute",
               feedback={"trust": "The notebook never trusts a stored flag."})),
          custom=_commit_custom, pass_message="Notebook committed."))


def check_gate(gate_id: str, answers: dict | None, card: Card | None = None) -> dict:
    """Pure validation: {passed, fields: {fid: {state, message}}, messages, answered}. Missing answers never pass."""
    gate = GATES[gate_id]
    answers = dict(answers or {})
    results = {f.id: check_field(f, answers) for f in gate_fields(gate, card)}
    ok = bool(results) and all(r["state"] == OK for r in results.values())
    messages: list[str] = []
    if gate.custom is not None:
        extra = gate.custom(answers, card)
        results.update(extra.get("fields", {}))
        messages.extend(extra.get("messages", []))
        ok = bool(results) and all(r["state"] == OK for r in results.values()) and bool(extra.get("ok", True))
    answered = any(r["state"] != MISSING for r in results.values())
    return {"passed": bool(ok), "fields": results, "messages": messages, "answered": answered}
