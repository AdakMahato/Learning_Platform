"""Structured assessment gates for Cognitive Computing Arc 1 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic
feedback, staged hints, worked path) plus a pure checker. Answer keys are computed here from the production engine and stay
server-side: YAML config only names a gate id. Wrong-answer messages diagnose the misconception and never contain the correct value.

Field/validation primitives are reused from the (frozen) Arc 0 gate module rather than duplicated; Arc 1 owns its own Gate type
because several Arc 1 gates validate against the learner's model card (experiments, earlier evidence).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing.aster_gates import MISSING, OK, WRONG, Field, O
from components.cognitive_computing.aster_gates import _check_field as check_field

Card = dict[str, Any]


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
    fields_for: Callable[[Card | None], tuple[Field, ...]] | None = None   # card-dependent fields (e.g. computed from a saved experiment)
    custom: Callable[[dict, Card | None], dict] | None = None              # extra validation: {"ok": bool, "fields": {...}, "messages": [...]}


GATES: dict[str, Gate] = {}


def _add(g: Gate) -> Gate:
    assert g.id not in GATES, g.id
    GATES[g.id] = g
    return g


def num(fid: str, label: str, answer: float, tol: float = 0.011, wrong: str = "That value is not right - recheck this step.",
        fb: Callable[[float, dict], str | None] | None = None, unit: str = "") -> Field:
    return Field(id=fid, label=label, kind="number", answer=float(answer), tol=tol, wrong=wrong, number_feedback=fb, unit=unit)


def one(fid: str, label: str, options: tuple, answer: Any, wrong: str = "Not quite - think about what this step really does.",
        feedback: dict | None = None) -> Field:
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=answer, wrong=wrong, feedback=feedback or {})


def many(fid: str, label: str, options: tuple, answer: Any, wrong: str = "Check your selection again.",
         feedback: dict | None = None, lo: int = 1, hi: int = 99) -> Field:
    return Field(id=fid, label=label, kind="multi", options=tuple(options), answer=frozenset(answer), wrong=wrong,
                 feedback=feedback or {}, min_select=lo, max_select=hi)


def _near(x: float, target: float, tol: float = 0.011) -> bool:
    return abs(x - target) <= tol


# --- Mission 1 -----------------------------------------------------------------------------------------------------------------------
_n1 = m.m1_neuron()                                         # x=(0.8,0.6), w=(1.5,-0.5), b=-0.4, ReLU
_c = _n1["contributions"]

_add(Gate(
    "m1_hand", "CC1-M1", "Work one neuron by hand",
    "Inputs **x₁ = 0.8, x₂ = 0.6**; weights **w₁ = 1.5, w₂ = −0.5**; bias **b = −0.4**; activation **ReLU**. "
    "Work in order: the two products, their sum, then the bias, then the activation.",
    (num("c1", "w₁ × x₁", _c[0], fb=lambda x, a: "Multiply the first weight by the first input only."),
     num("c2", "w₂ × x₂", _c[1], fb=lambda x, a: "A negative weight times a positive input must give a negative contribution." if x > 0 else None),
     num("sum", "Weighted sum  w₁x₁ + w₂x₂", _n1["weighted_sum"], fb=lambda x, a: "Add the two contributions you found - keep their signs."),
     num("z", "Pre-activation  z = weighted sum + b", _n1["z"],
         fb=lambda x, a: "The bias has to be added to the weighted sum before anything else happens." if _near(x, _n1["weighted_sum"]) else None),
     num("a", "ReLU(z)", _n1["a"],
         fb=lambda x, a: "ReLU keeps a positive pre-activation and replaces a negative one with 0 - apply it to z, not to the sum." )),
    hints=("Do the four steps in order and write each intermediate value; do not skip to z.",
           "Signs matter: contributions are 1.5 × 0.8 and (−0.5) × 0.6. Then z = (sum) + (−0.4).",
           "The first contribution is positive, the second negative; their sum is between them in size, and ReLU of a positive number is that number."),
    worked="1.5 × 0.8 = 1.2; (−0.5) × 0.6 = −0.3; 1.2 + (−0.3) = 0.9; z = 0.9 + (−0.4) = 0.5; ReLU(0.5) = 0.5.",
    pass_message="The neuron calculation is correct at every step: products, sum, bias, activation."))

_x = (0.5, 0.4)
_n1b = m.neuron(_x, (1.0, -2.0), 0.5, "relu")
_add(Gate(
    "m1_check", "CC1-M1", "First neuron check",
    "A different neuron: inputs **x = (0.5, 0.4)**, weights **w = (1.0, −2.0)**, bias **b = 0.5**, activation **ReLU**. "
    "Supply the missing values and the role of the bias.",
    (num("c2", "w₂ × x₂", _n1b["contributions"][1], fb=lambda x, a: "Multiply the second weight by the second input - keep the sign."),
     num("z", "Pre-activation z", _n1b["z"], fb=lambda x, a: "z = (w₁x₁ + w₂x₂) + b. Add the bias to the weighted sum."),
     num("a", "ReLU(z)", _n1b["a"], fb=lambda x, a: "Apply the activation to z."),
     one("bias_role", "What does the bias do?", O(("after_sum", "It is added to the weighted sum, before the activation"),
                                                ("mult", "It multiplies one of the inputs"),
                                                ("after_act", "It is added after the activation has been applied"),
                                                ("replaces", "It replaces the weights")), "after_sum",
         feedback={"mult": "A weight multiplies an input. The bias is a separate additive term.",
                   "after_act": "z already includes the bias; the activation is applied to z.",
                   "replaces": "Weights and bias are different parameters with different jobs."})),
    hints=("Compute the two contributions first (0.5 × 1.0 and 0.4 × −2.0), then add them.",
           "z = (0.5 + second contribution) + 0.5."),
    worked="0.5 × 1.0 = 0.5; 0.4 × (−2.0) = −0.8; sum = −0.3; z = −0.3 + 0.5 = 0.2; ReLU(0.2) = 0.2.",
    pass_message="Neuron check passed: inputs, weights, bias and activation each played their own part."))

# --- Mission 2 -----------------------------------------------------------------------------------------------------------------------
_b3 = {"m04": -0.4, "m10": -1.0, "p00": 0.0}
_calc = {k: m.m1_neuron(b=b) for k, b in _b3.items()}
_add(Gate(
    "m2_calc", "CC1-M2", "The bias calculation",
    "Keep **x = (0.8, 0.6)** and weights **(1.5, −0.5)**. The weighted sum is 0.9 each time. Compute z and ReLU(z) for three biases.",
    tuple(f for k, b in _b3.items() for f in (
        num(f"z_{k}", f"z when b = {b:g}", _calc[k]["z"], fb=lambda x, a: "z = (weighted sum) + b, with the same weighted sum every time."),
        num(f"a_{k}", f"ReLU(z) when b = {b:g}", _calc[k]["a"], fb=lambda x, a: "Apply ReLU to that z: negative → 0, otherwise unchanged."))),
    hints=("The weighted sum does not change; only the bias term does.", "Add each bias to 0.9, then apply ReLU."),
    worked="b = −0.4: z = 0.5, ReLU = 0.5.  b = −1.0: z = −0.1, ReLU = 0.  b = 0: z = 0.9, ReLU = 0.9.",
    pass_message="All three bias settings computed correctly."))

_add(Gate(
    "m2_shift", "CC1-M2", "Predict the shift",
    "The weights stay fixed at (1.5, −0.5) and the class-1 region is z ≥ 0. You **increase** the bias. What happens to the zero-score line on the plot, "
    "and to the class-1 region? Use the bias slider to check your prediction.",
    (one("move", "The boundary line…", O(("up_same_slope", "moves up and stays parallel"), ("down_same_slope", "moves down and stays parallel"),
                                         ("rotates", "rotates about the origin"), ("none", "does not move")), "up_same_slope",
         feedback={"down_same_slope": "Rearrange the boundary as x₂ = (slope)x₁ + (intercept) and see how the intercept depends on b.",
                   "rotates": "Rotation needs the ratio of the weights to change. Which parameter did you change?",
                   "none": "z changes when b changes, so the place where z = 0 must move."}),
     one("region", "The class-1 region (z ≥ 0)…", O(("grows", "grows"), ("shrinks", "shrinks"), ("same", "stays the same")), "grows",
         feedback={"shrinks": "Raising b raises z everywhere, so more points reach z ≥ 0.", "same": "Raising b raises z everywhere - check a point near the line."})),
    hints=("From 1.5x₁ − 0.5x₂ + b = 0, solve for x₂ and see what b does to the intercept.",),
    worked="x₂ = 3x₁ + 2b: the slope 3 depends only on the weights, the intercept 2b moves with the bias; raising b lifts the line and enlarges the z ≥ 0 region.",
    pass_message="Correct: the bias shifts the boundary without changing its slope."))

_add(Gate(
    "m2_diag", "CC1-M2", "Parameter diagnosis",
    "The neuron from before (x = (0.8, 0.6), w = (1.5, −0.5)) has its bias changed from **−0.4** to **−1.0**. Give the before/after pre-activation and say what changed.",
    (num("z_before", "z before (b = −0.4)", 0.5, fb=lambda x, a: "Weighted sum 0.9, then add the bias."),
     num("z_after", "z after (b = −1.0)", -0.1, fb=lambda x, a: "Use the same weighted sum and the new bias."),
     many("changed", "Which of these changed?", O(("contributions", "The weighted contributions w₁x₁ and w₂x₂"), ("z", "The pre-activation z"),
                                                 ("intercept", "The boundary's x₂-intercept"), ("slope", "The boundary's slope")), {"z", "intercept"},
          feedback={"contributions": "The contributions depend only on weights and inputs; the bias is added after they are formed.",
                    "slope": "The slope is set by the ratio of the two weights, which did not change."}, lo=1)),
    hints=("Which parameters did you edit? Only the bias.", "Things computed from weights and inputs alone cannot change."),
    worked="z = 0.9 − 0.4 = 0.5 before; z = 0.9 − 1.0 = −0.1 after. Contributions and slope are unchanged; z and the intercept move.",
    pass_message="Diagnosis correct: a bias change moves z and the boundary offset, not the contributions or slope."))

# --- Mission 3 -----------------------------------------------------------------------------------------------------------------------
_zt = -0.5
_sign = lambda v: "zero" if abs(v) < 1e-12 else ("positive" if v > 0 else "negative")   # noqa: E731
_t = m.activation_table(_zt)
_SGN = O(("negative", "negative"), ("zero", "exactly zero"), ("positive", "positive"))
_add(Gate(
    "m3_compare", "CC1-M3", "Predict the outputs",
    "All four activations receive the same pre-activation **z = −0.5**. Predict the sign of each output, then use the slider above to check.",
    tuple(one(n, f"{n.capitalize()}(−0.5) is…", _SGN, _sign(_t[n]),
              feedback={"negative": "Check the formula: what does this function do to an input below zero?",
                        "zero": "Only one of the four functions can output exactly 0 for an input below zero.",
                        "positive": "Check this function's range and what it does to an input below zero."}) for n in m.ACTIVATIONS),
    hints=("Identity returns z. ReLU zeroes negatives. Sigmoid is always between 0 and 1. Tanh keeps the sign of z.",),
    worked="Identity(−0.5) = −0.5; ReLU = 0; sigmoid ≈ 0.378 (positive); tanh ≈ −0.462.",
    pass_message="All four predictions match the calculation."))

_ROLES = O(("identity", "Identity"), ("relu", "ReLU"), ("sigmoid", "Sigmoid"), ("tanh", "Tanh"))
_add(Gate(
    "m3_roles", "CC1-M3", "Which activation for which role?",
    "Match each requirement to the activation whose **defining property** satisfies it. There is no universally best activation.",
    (one("nonneg_hidden", "A hidden signal that passes positive values unchanged and outputs exactly 0 for negatives", _ROLES, "relu",
         feedback={"identity": "Identity passes negatives through too.", "sigmoid": "Sigmoid never outputs exactly 0 and squashes positives.", "tanh": "Tanh outputs negative values."}),
     one("bounded_score", "An output that must lie strictly between 0 and 1 (a score)", _ROLES, "sigmoid",
         feedback={"identity": "Identity is unbounded.", "relu": "ReLU is unbounded above.", "tanh": "Tanh's range is (−1, 1)."}),
     one("centred_signed", "A signed output centred on zero and bounded strictly between −1 and 1", _ROLES, "tanh",
         feedback={"identity": "Identity is unbounded.", "relu": "ReLU is never negative.", "sigmoid": "Sigmoid is never negative."}),
     one("regression_output", "An output that should equal the pre-activation exactly (an unbounded numeric output)", _ROLES, "identity",
         feedback={"relu": "ReLU changes negatives.", "sigmoid": "Sigmoid bounds the output.", "tanh": "Tanh bounds the output."}),
     one("depends_on", "Which activation is best?", O(("role", "It depends on the unit's role and the task's objective"), ("always_relu", "ReLU, in every layer"),
                                                      ("always_sigmoid", "Sigmoid, because it is bounded"), ("deepest", "Whichever was invented most recently")), "role",
         feedback={"always_relu": "A bounded score output needs a different property than a hidden signal does.",
                   "always_sigmoid": "Sigmoid saturates and is not the right property for every role.",
                   "deepest": "Recency is not a property of the function."})),
    hints=("Match on the property in the sentence: range, sign behaviour, or 'exactly equal to z'.",),
    worked="Hidden pass-through-or-zero → ReLU; bounded (0,1) score → sigmoid; signed bounded (−1,1) → tanh; unbounded identity of z → identity.",
    pass_message="Roles matched to properties - and the choice depends on the role."))

_add(Gate(
    "m3_score", "CC1-M3", "Score is not truth",
    "A network with **hand-set weights** outputs a sigmoid value of 0.62 for some input. Which statements are supported? Select **all** that are.",
    (many("supported", "Supported statements", O(
        ("bounded_number", "It is a number strictly between 0 and 1."),
        ("needs_threshold", "It becomes a class label only after a separate threshold rule is applied."),
        ("calibrated_prob", "It is a calibrated probability that the event occurs."),
        ("proves_hazard", "It proves that a hazard exists."),
        ("hand_set_freq", "Hand-set weights make it equal to a measured frequency.")), {"bounded_number", "needs_threshold"},
        feedback={"calibrated_prob": "Calibration means scores agree with observed frequencies when evaluated on data. Nothing like that has happened here.",
                  "proves_hazard": "A score from a model is not evidence of the physical event it is named after.",
                  "hand_set_freq": "Nothing was measured to set these weights, so no frequency is implied."}, lo=1),),
    hints=("What would you have to do to a score before calling it a probability?",),
    worked="Sigmoid only guarantees the range (0,1). A label needs a stated threshold; a probability needs calibration against observed outcomes.",
    pass_message="Correct: a bounded number and a separate threshold - not a calibrated probability."))

_add(Gate(
    "m3_reason", "CC1-M3", "Activation reasoning",
    "Use the switchboard if you wish. Give values to four decimal places where needed.",
    (num("sig1", "sigmoid(1)", m.sigmoid(1.0), tol=0.002, fb=lambda x, a: "sigmoid(z) = 1 / (1 + e^(−z)); evaluate e^(−1) first."),
     num("tanh_m1", "tanh(−1)", m.activate("tanh", -1.0), tol=0.002, fb=lambda x, a: "Tanh is an odd function: its sign follows z."),
     num("relu_m25", "ReLU(−2.5)", 0.0, tol=0.01, fb=lambda x, a: "What does ReLU do with a negative input?"),
     one("sigmoid_limit", "For finite z, sigmoid(z)…", O(("approaches_not_reaches", "gets arbitrarily close to 0 or 1 but never equals them"),
                                                       ("reaches_at_10", "equals exactly 1 once z reaches 10"), ("negative", "can be negative"),
                                                       ("unbounded", "grows without limit")), "approaches_not_reaches",
         feedback={"reaches_at_10": "e^(−10) is tiny but not zero, so the denominator is never exactly 1.", "negative": "Check the range of 1/(1 + e^(−z)).",
                   "unbounded": "The denominator is always larger than 1."})),
    hints=("Read the values off the table in the switchboard if you are unsure.",),
    worked="sigmoid(1) ≈ 0.7311, tanh(−1) ≈ −0.7616, ReLU(−2.5) = 0; sigmoid approaches but never reaches 0 or 1.",
    pass_message="Activation values and the range property are correct."))

# --- Mission 4 -----------------------------------------------------------------------------------------------------------------------
_add(Gate(
    "m4_scale", "CC1-M4", "Scale a raw value",
    "Illustrative teaching range **0 – 6 °C**. Min–max scaling: x′ = (x − x_min) / (x_max − x_min). Scale a **3 °C** rise and a **1.5 °C** rise.",
    (num("s3", "x′ for 3 °C", m.min_max_scale(3, 0, 6), tol=0.005, fb=lambda x, a: "Divide the distance from the minimum by the width of the range."),
     num("s15", "x′ for 1.5 °C", m.min_max_scale(1.5, 0, 6), tol=0.005, fb=lambda x, a: "Same formula, a smaller numerator.")),
    hints=("The range width is 6 − 0.",), worked="(3 − 0)/(6 − 0) = 0.5; (1.5 − 0)/(6 − 0) = 0.25.",
    pass_message="Scaling correct. (These bounds are illustrative; real bounds must come from training data and be applied consistently.)"))

_STEP = O(*((str(i), str(i)) for i in range(1, 6)))
_add(Gate(
    "m4_order", "CC1-M4", "Order the forward pass",
    "Number the computations 1–5 in the order the network performs them.",
    tuple(one(k, label, _STEP, pos, wrong="Think about which values each step needs as its input.") for k, label, pos in (
        ("input", "Read the input vector x", "1"), ("affine1", "Compute z⁽¹⁾ = W⁽¹⁾x + b⁽¹⁾", "2"), ("relu", "Apply ReLU to get a⁽¹⁾", "3"),
        ("affine2", "Compute z⁽²⁾ = W⁽²⁾a⁽¹⁾ + b⁽²⁾", "4"), ("sigmoid", "Apply sigmoid to get the score", "5"))),
    hints=("Each step consumes the previous step's result.",), worked="x → z⁽¹⁾ → a⁽¹⁾ → z⁽²⁾ → s.",
    pass_message="Order correct: the forward pass runs layer by layer from input to output."))

_ops = O(("affine1", "Computing W⁽¹⁾x (first layer)"), ("relu", "Applying ReLU"), ("affine2", "Computing W⁽²⁾a⁽¹⁾ (second layer)"), ("sigmoid", "Applying sigmoid"))
_add(Gate(
    "m4_shapes", "CC1-M4", "Architecture and shapes",
    "Network: 2 inputs → 2 hidden ReLU units → 1 sigmoid output, column-vector convention. Give the sizes, then diagnose a faulty design.",
    (num("n_in", "Input features", 2, tol=0), num("n_hidden", "Hidden units", 2, tol=0), num("n_out", "Output units", 1, tol=0),
     num("w1_rows", "Rows of W⁽¹⁾", 2, tol=0, fb=lambda x, a: "Rows = units in this layer."), num("w1_cols", "Columns of W⁽¹⁾", 2, tol=0, fb=lambda x, a: "Columns = units in the previous layer."),
     num("b1_rows", "Rows of b⁽¹⁾ (a column vector)", 2, tol=0), num("w2_rows", "Rows of W⁽²⁾", 1, tol=0), num("w2_cols", "Columns of W⁽²⁾", 2, tol=0),
     one("direction", "Data flows…", O(("input_to_output", "from the input layer toward the output layer"), ("output_to_input", "from the output back to the input")),
         "input_to_output", feedback={"output_to_input": "Evaluation (the forward pass) goes input → output. Going backwards is a different procedure."}),
     one("first_bad", "A student stores W⁽¹⁾ with shape (2, 3) but the input x has shape (2, 1). Which operation fails first?", _ops, "affine1",
         feedback={"relu": "ReLU is applied to a vector that does not exist yet.", "affine2": "That comes later.", "sigmoid": "That comes much later."})),
    hints=("W has shape (units in this layer, units in the previous layer).", "For W·x to exist, W's columns must equal x's rows."),
    worked="W⁽¹⁾ is (2,2), b⁽¹⁾ (2,1), W⁽²⁾ (1,2). A (2,3) times a (2,1) fails at the first affine step because 3 ≠ 2.",
    pass_message="Shapes and data flow are consistent - and you found where a mismatch would break the pass."))

# --- Mission 5 (canonical P1 = (0.8, 0.6)) ----------------------------------------------------------------------------------------------
_t1 = m.forward_canonical("FFN-P1")
_l1, _l2 = _t1["layers"]
_add(Gate(
    "m5_h1", "CC1-M5", "Hidden unit 1",
    "Input **P1 = (0.8, 0.6)**. Hidden unit 1 uses the first row of W⁽¹⁾ = [1, 1] and b₁⁽¹⁾ = −0.8.",
    (num("c1", "1 × 0.8", _l1["contributions"][0][0], fb=lambda x, a: "Multiply this row's first weight by x₁."),
     num("c2", "1 × 0.6", _l1["contributions"][0][1], fb=lambda x, a: "Multiply this row's second weight by x₂."),
     num("z", "z₁⁽¹⁾ = sum + bias", _l1["z"][0], fb=lambda x, a: "Add the two products, then the bias −0.8.")),
    hints=("Do the two products first.", "z = (product₁ + product₂) + (−0.8)."),
    worked="1(0.8) + 1(0.6) − 0.8 = 0.6.", pass_message="Hidden unit 1: z = 0.6 verified."))
_add(Gate(
    "m5_h2", "CC1-M5", "Hidden unit 2",
    "Hidden unit 2 uses the **second** row of W⁽¹⁾ = [1, −1] and b₂⁽¹⁾ = +0.2.",
    (num("c1", "1 × 0.8", _l1["contributions"][1][0], fb=lambda x, a: "First weight of this row times x₁."),
     num("c2", "(−1) × 0.6", _l1["contributions"][1][1], fb=lambda x, a: "A negative weight times a positive input is negative." if x > 0 else None),
     num("z", "z₂⁽¹⁾ = sum + bias", _l1["z"][1], fb=lambda x, a: "Add the two (signed) products, then the bias +0.2.")),
    hints=("The weight on x₂ in this row is negative.",), worked="1(0.8) + (−1)(0.6) + 0.2 = 0.4.", pass_message="Hidden unit 2: z = 0.4 verified."))
_add(Gate(
    "m5_relu", "CC1-M5", "Apply ReLU",
    "z⁽¹⁾ = (0.6, 0.4). Apply ReLU element-wise to get a⁽¹⁾, then test your understanding on a negative value.",
    (num("a1", "a₁⁽¹⁾ = ReLU(0.6)", _l1["a"][0], fb=lambda x, a: "ReLU of a positive number."),
     num("a2", "a₂⁽¹⁾ = ReLU(0.4)", _l1["a"][1], fb=lambda x, a: "ReLU of a positive number."),
     num("relu_neg", "ReLU(−0.2)", 0.0, tol=0.01, fb=lambda x, a: "What happens to negative values?")),
    hints=("ReLU(z) = max(0, z).",), worked="ReLU(0.6) = 0.6; ReLU(0.4) = 0.4; ReLU(−0.2) = 0.", pass_message="Hidden activations a⁽¹⁾ = (0.6, 0.4)."))
_add(Gate(
    "m5_logit", "CC1-M5", "Output logit",
    "Output layer: W⁽²⁾ = [1.2, 0.5], b⁽²⁾ = −0.4, with a⁽¹⁾ = (0.6, 0.4).",
    (num("p1", "1.2 × 0.6", _l2["contributions"][0][0], fb=lambda x, a: "Output weight 1 times hidden activation 1."),
     num("p2", "0.5 × 0.4", _l2["contributions"][0][1], fb=lambda x, a: "Output weight 2 times hidden activation 2."),
     num("z2", "z⁽²⁾ = p₁ + p₂ + bias", _t1["output_z"], fb=lambda x, a: "Add both products and then the bias −0.4.")),
    hints=("This is the same weighted-sum-plus-bias pattern, applied to the hidden activations.",), worked="0.72 + 0.20 − 0.4 = 0.52.",
    pass_message="Output logit z⁽²⁾ = 0.52 verified."))
_bd = m.sigmoid_breakdown(_t1["output_z"])
_add(Gate(
    "m5_sigmoid", "CC1-M5", "Apply sigmoid",
    "s = 1 / (1 + e^(−z⁽²⁾)) with z⁽²⁾ = 0.52. A calculator is fine; give 3–4 decimals.",
    (num("exp", "e^(−0.52)", _bd["exp_neg_z"], tol=0.005, fb=lambda x, a: "Evaluate the exponential of −0.52 (a number below 1)."),
     num("den", "1 + e^(−0.52)", _bd["denominator"], tol=0.005, fb=lambda x, a: "Add 1 to the exponential."),
     num("s", "s = 1 / denominator", _t1["score"], tol=0.006, fb=lambda x, a: "Take the reciprocal of the denominator.")),
    hints=("Keep intermediate precision; round only at the end.",), worked="e^(−0.52) ≈ 0.5945; denominator ≈ 1.5945; s ≈ 0.6271.",
    pass_message="Score s ≈ 0.627 verified."))
_add(Gate(
    "m5_read", "CC1-M5", "Read the result responsibly",
    "The lab's convention: demo class 1 if s ≥ 0.5. Choose the best-supported reading of s ≈ 0.627, then flag every unsupported claim.",
    (one("label", "Best-supported reading", O(("class1_pattern_score", "Under the lab's 0.5 convention this input is demo class 1, and 0.627 is an illustrative pattern score from hand-set parameters"),
                                             ("prob62", "There is a 62.7% chance that the event is occurring"),
                                             ("learned", "The network has learned to detect the event"),
                                             ("hazard", "A hazard has been confirmed")), "class1_pattern_score",
         feedback={"prob62": "Nothing calibrated this score against observed frequencies.", "learned": "These weights were set by hand, not learned.",
                   "hazard": "A score is a model output, not a confirmation."}),
     many("unsupported", "Unsupported claims (select all)", O(("prob_63", "'This is a 63% real-world probability.'"), ("learned", "'The network learned these weights.'"),
                                                              ("hazard", "'A hazard is confirmed.'"), ("threshold_sep", "'The 0.5 threshold is a separate convention.'")),
          {"prob_63", "learned", "hazard"}, feedback={"threshold_sep": "That one is supported: the threshold is a separate, stated convention."}, lo=1)),
    hints=("Which claims would need calibration, training data, or confirmation that you do not have?",),
    worked="Supported: demo class 1 at the 0.5 convention; pattern score. Unsupported: real probability, learned weights, confirmed hazard.",
    pass_message="Interpreted carefully: a pattern score and a stated threshold - nothing more."))

_t2 = m.forward_canonical("FFN-P2")
_add(Gate(
    "m5_p2", "CC1-M5", "A second input",
    "Same parameters, new input **P2 = (0.2, 0.1)**. Compute the whole pass.",
    (num("z1_1", "z₁⁽¹⁾", _t2["layers"][0]["z"][0], fb=lambda x, a: "1(0.2) + 1(0.1) − 0.8."),
     num("z1_2", "z₂⁽¹⁾", _t2["layers"][0]["z"][1], fb=lambda x, a: "1(0.2) + (−1)(0.1) + 0.2."),
     num("a1_1", "a₁⁽¹⁾", _t2["layers"][0]["a"][0], fb=lambda x, a: "Apply ReLU to z₁⁽¹⁾."),
     num("a1_2", "a₂⁽¹⁾", _t2["layers"][0]["a"][1], fb=lambda x, a: "Apply ReLU to z₂⁽¹⁾."),
     num("z2", "z⁽²⁾", _t2["output_z"], fb=lambda x, a: "Use your a⁽¹⁾ in 1.2 a₁ + 0.5 a₂ − 0.4."),
     num("s", "s", _t2["score"], tol=0.006, fb=lambda x, a: "Sigmoid of your z⁽²⁾.")),
    hints=("One hidden pre-activation is negative - what does ReLU do to it?",),
    worked="z⁽¹⁾ = (−0.5, 0.3); a⁽¹⁾ = (0, 0.3); z⁽²⁾ = 0 + 0.15 − 0.4 = −0.25; s ≈ 0.4378 → demo class 0.",
    pass_message="Second pass verified: ReLU silenced hidden unit 1, and the score is lower."))

_xi = (0.6, 0.9)
_ti = m.forward(m.CANONICAL, _xi)
_add(Gate(
    "m5_indep", "CC1-M5", "Independent forward pass",
    "A new input **x = (0.6, 0.9)** with the same network. Show your intermediate values - the score alone is not enough.",
    (num("z1_1", "z₁⁽¹⁾", _ti["layers"][0]["z"][0], fb=lambda x, a: "First row of W⁽¹⁾ is [1, 1]; bias −0.8."),
     num("z1_2", "z₂⁽¹⁾", _ti["layers"][0]["z"][1], fb=lambda x, a: "Second row is [1, −1]; bias +0.2. Watch the sign of the x₂ term."),
     num("a1_2", "a₂⁽¹⁾", _ti["layers"][0]["a"][1], fb=lambda x, a: "Apply ReLU to your z₂⁽¹⁾."),
     num("z2", "z⁽²⁾", _ti["output_z"], fb=lambda x, a: "Combine your a⁽¹⁾ with [1.2, 0.5] and add −0.4."),
     num("s", "Score s", _ti["score"], tol=0.006, fb=lambda x, a: "Sigmoid of your z⁽²⁾."),
     one("label", "Demo label (s ≥ 0.5)", O(("1", "class 1"), ("0", "class 0")), str(_ti["label"]), feedback={"0": "Compare your score with the 0.5 convention.", "1": "Compare your score with the 0.5 convention."})),
    hints=("A hidden unit can be silenced by ReLU - check each z before moving on.", "Work: z⁽¹⁾ first, then a⁽¹⁾, then z⁽²⁾, then s."),
    worked="z⁽¹⁾ = (0.7, −0.1); a⁽¹⁾ = (0.7, 0); z⁽²⁾ = 0.84 − 0.4 = 0.44; s ≈ 0.6082 → class 1.",
    pass_message="Independent forward pass verified, including a ReLU-silenced unit."))

# --- Mission 6 -----------------------------------------------------------------------------------------------------------------------
_p2 = m.CANONICAL_POINTS["FFN-P2"]
_net_s = m.set_parameter(m.CANONICAL, "W1[1,1]", 1.6)
_ts = m.forward(_net_s, _p2)
_add(Gate(
    "m6_surprise", "CC1-M6", "Explain a surprising result",
    "At **P2 = (0.2, 0.1)** we change one first-layer weight, W⁽¹⁾[1,1], from 1.0 to **1.6** (everything else unchanged). Predict, then trace it.",
    (num("z_new", "New z₁⁽¹⁾ at P2", _ts["layers"][0]["z"][0], fb=lambda x, a: "1.6 × 0.2 + 1 × 0.1 − 0.8."),
     num("delta", "Change in the score (new − old)", _ts["score"] - m.forward(m.CANONICAL, _p2)["score"], tol=0.002,
         fb=lambda x, a: "Compare the new output with 0.4378 after tracing every layer."),
     one("reason", "Why?", O(("relu_zero", "Hidden unit 1 stays at ReLU output 0, so nothing downstream changes"),
                            ("no_effect", "First-layer weights never affect the output"), ("bias", "The output bias absorbed the change"),
                            ("rounding", "The difference is lost to rounding")), "relu_zero",
         feedback={"no_effect": "They can - at inputs where the unit is active. Trace this one.", "bias": "The bias was not touched.", "rounding": "Compute the values exactly."})),
    hints=("Compute the new z for hidden unit 1 first; what does ReLU do if it is still negative?",),
    worked="z₁⁽¹⁾ = 0.32 + 0.1 − 0.8 = −0.38 → ReLU gives 0, exactly as before; the output is unchanged.",
    pass_message="Traced: a parameter change can have no effect when ReLU keeps a unit at zero."))

_OBS = O(("changed_all", "The score changed at every input I chose"), ("changed_some", "The score changed at some inputs but not others"),
         ("unchanged_all", "The score did not change at any input I chose"))
_LAYER = O(("hidden", "In the hidden layer's pre-activation (or its activation)"), ("output", "Only at the output layer"))


def _experiment(card: Card | None) -> dict | None:
    exps = (card or {}).get("experiments") or []
    return exps[-1] if exps else None


def experiment_outcome(exp: dict) -> dict | None:
    """Recompute an experiment's before/after from the engine. None when the record is unusable."""
    try:
        pid, value = exp["parameter"], float(exp["value"])
        net = m.set_parameter(m.CANONICAL, pid, value)
        pts = [m.CANONICAL_POINTS[p] for p in exp["inputs"]]
    except Exception:
        return None
    if len(pts) < 2 or abs(value - m.get_parameter(m.CANONICAL, pid)) < 1e-12:
        return None
    rows = []
    for name, p in zip(exp["inputs"], pts):
        a, b = m.forward(m.CANONICAL, p), m.forward(net, p)
        rows.append({"input": name, "x": p, "before": a["score"], "after": b["score"], "changed": abs(a["score"] - b["score"]) > 1e-9})
    n_changed = sum(1 for r in rows if r["changed"])
    obs = "changed_all" if n_changed == len(rows) else ("unchanged_all" if n_changed == 0 else "changed_some")
    return {"parameter": pid, "value": value, "rows": rows, "observation": obs, "first_layer": "hidden" if pid[1] == "1" else "output"}


def _record_fields(card: Card | None) -> tuple[Field, ...]:
    out = experiment_outcome(_experiment(card)) if _experiment(card) else None
    return (one("observation", "What did you observe across the inputs you chose?", _OBS, out["observation"] if out else "__none__",
                feedback={k: "Compare the 'before' and 'after' scores in your recorded experiment row by row." for k in ("changed_all", "changed_some", "unchanged_all")}),
            one("first_layer", "Where does the effect of your edited parameter first show up?", _LAYER, out["first_layer"] if out else "__none__",
                feedback={"hidden": "Which layer does the edited parameter belong to?", "output": "Which layer does the edited parameter belong to?"}))


def _record_custom(answers: dict, card: Card | None) -> dict:
    exp = _experiment(card)
    if exp is None or experiment_outcome(exp) is None:
        return {"ok": False, "fields": {}, "messages": ["Record an experiment in the playground first: change exactly one parameter and compare at least two inputs."]}
    return {"ok": True, "fields": {}, "messages": []}


_add(Gate(
    "m6_record", "CC1-M6", "Experiment record",
    "Describe your **recorded experiment** from the playground, using its actual before/after scores.",
    (), hints=("Look at each input's before and after score in the experiment table.", "Which layer is the parameter you edited in?"),
    worked="Compare the table row by row; the layer index in the parameter name (W1/b1 = hidden layer, W2/b2 = output layer) says where the change enters.",
    pass_message="Experiment recorded and explained from actual before/after values.", fields_for=_record_fields, custom=_record_custom))

# --- Mission 7 -----------------------------------------------------------------------------------------------------------------------
_fix = m.xor_fix_attempt()
_PTS = O(("00", "(0, 0)"), ("01", "(0, 1)"), ("10", "(1, 0)"), ("11", "(1, 1)"))
_add(Gate(
    "m7_counter", "CC1-M7", "Find the counterexample",
    "A single unit with **w = (1, 1), b = −0.5** classifies z ≥ 0 as class 1. Use the truth table and plot: which XOR point does it get wrong, and what breaks if you shift the line to fix it?",
    (one("wrong_point", "The misclassified point is", _PTS, "".join(str(v) for v in _fix["start_wrong"][0]),
         feedback={"00": "Compare each prediction with the XOR target.", "01": "Compare each prediction with the XOR target.", "10": "Compare each prediction with the XOR target."}),
     many("positives_lost", "Lowering b until that point flips to class 0 also flips which currently-correct class-1 points?", _PTS,
          {"".join(str(v) for v in p) for p in _fix["positives_lost"]}, wrong="Check z at each class-1 point after the shift.", lo=1)),
    hints=("Compute z at (0,1) and (1,0) once b has been lowered enough to make z(1,1) negative.",),
    worked="Only (1,1) is wrong (z = 1.5). To push z(1,1) below 0 b must drop by more than 1.5, which makes z(0,1) and z(1,0) negative as well.",
    pass_message="Counterexample found: fixing one corner breaks the others."))

_add(Gate(
    "m7_proof", "CC1-M7", "A guided impossibility argument",
    "For z = w₁x₁ + w₂x₂ + b (class 1 iff z ≥ 0), translate the XOR labels into inequalities and follow them to a contradiction.",
    (one("c1", "(0,0) must be class 0", O(("b_neg", "b < 0"), ("b_nonneg", "b ≥ 0")), "b_neg", wrong="At (0,0) every term except b is multiplied by 0."),
     one("c2", "(1,0) must be class 1", O(("w1_ge", "w₁ ≥ −b"), ("w1_lt", "w₁ < −b")), "w1_ge", wrong="Class 1 means w₁ + b ≥ 0."),
     one("c3", "(0,1) must be class 1", O(("w2_ge", "w₂ ≥ −b"), ("w2_lt", "w₂ < −b")), "w2_ge", wrong="Class 1 means w₂ + b ≥ 0."),
     one("c4", "(1,1) must be class 0", O(("sum_lt", "w₁ + w₂ + b < 0"), ("sum_ge", "w₁ + w₂ + b ≥ 0")), "sum_lt", wrong="Class 0 means z < 0."),
     one("implied", "Adding w₁ ≥ −b and w₂ ≥ −b implies w₁ + w₂ + b ≥ …", O(("neg_b", "−b"), ("pos_b", "b"), ("zero", "0"), ("two_neg_b", "−2b")), "neg_b",
         wrong="w₁ + w₂ ≥ −2b; subtract one more b from the right side to match w₁ + w₂ + b."),
     one("neg_b_sign", "Since b < 0, the number −b is…", O(("positive", "positive"), ("negative", "negative"), ("zero", "zero")), "positive"),
     one("verdict", "Conclusion", O(("contradiction", "w₁ + w₂ + b would have to be both ≥ a positive number and < 0 - impossible, so no single (w₁, w₂, b) works"),
                                    ("consistent", "A solution exists with larger weights"), ("training", "Training could find parameters that satisfy all four")),
         "contradiction", feedback={"consistent": "The contradiction does not depend on the size of the weights.",
                                    "training": "Training chooses parameters; it cannot satisfy mutually contradictory inequalities."})),
    hints=("Write each label as 'class 1 ⇒ z ≥ 0' or 'class 0 ⇒ z < 0' at that corner's coordinates.",),
    worked="b < 0; w₁ + b ≥ 0; w₂ + b ≥ 0; w₁ + w₂ + b < 0. Adding the middle two: w₁ + w₂ + 2b ≥ 0, so w₁ + w₂ + b ≥ −b > 0, contradicting the fourth.",
    pass_message="Proof complete: a single linear threshold unit cannot represent XOR. (This is a statement about one unit, not about all networks.)"))

_xr = {r["input"]: r for r in m.xor_rows()}
_add(Gate(
    "m7_exec", "CC1-M7", "The XOR network executes",
    "Hidden units are known from the previous step. Now compute the **output layer**: z = h₁ − 2h₂ − 0.5, s = sigmoid(z), class 1 iff s ≥ 0.5.",
    (num("z11", "z at (1,1)", _xr[(1, 1)]["z_out"], fb=lambda x, a: "At (1,1): h₁ = 2 and h₂ = 1; then z = h₁ − 2h₂ − 0.5."),
     num("z01", "z at (0,1)", _xr[(0, 1)]["z_out"], fb=lambda x, a: "At (0,1): h₁ = 1 and h₂ = 0."),
     num("s01", "s at (0,1)", _xr[(0, 1)]["score"], tol=0.002, fb=lambda x, a: "Apply sigmoid to your z at (0,1)."),
     num("s11", "s at (1,1)", _xr[(1, 1)]["score"], tol=0.002, fb=lambda x, a: "Apply sigmoid to your z at (1,1); a negative z gives a value below one half."),
     one("label11", "Class at (1,1)", O(("1", "class 1"), ("0", "class 0")), str(_xr[(1, 1)]["label"]), feedback={"1": "Is the score at or above 0.5?"})),
    hints=("Two hidden units are driven by the same sum x₁ + x₂ but with different offsets.",),
    worked="(1,1): h₁ = 2, h₂ = 1, z = 2 − 2 − 0.5 = −0.5 → s ≈ 0.3775 → class 0. (0,1): h₁ = 1, h₂ = 0, z = 0.5 → s ≈ 0.6225 → class 1.",
    pass_message="Two rows computed correctly; all four rows match the XOR truth table."))

_add(Gate(
    "m7_transfer", "CC1-M7", "Transfer",
    "Explain the limitation and trace one more row of the XOR network - the row (1, 0).",
    (one("why", "Why can one linear threshold unit not represent XOR?",
         O(("no_single_line", "No single straight line has (0,1) and (1,0) on the class-1 side and (0,0) and (1,1) on the class-0 side"),
           ("too_few", "Four points are too few to fit a line"), ("need_training", "It has not been trained long enough"),
           ("any_hidden", "Only because it has no hidden layer - any hidden layer would fix any task")), "no_single_line",
         feedback={"too_few": "More or fewer points do not matter; the geometry of these four labels does.", "need_training": "No parameter values exist, however they are found.",
                   "any_hidden": "A hidden layer with a nonlinearity makes this representable; it does not automatically solve every task."}),
     num("h1", "h₁ at (1,0)", 1.0, tol=0.011, fb=lambda x, a: "x₁ + x₂ = 1; apply ReLU."),
     num("z", "z at (1,0)", 0.5, tol=0.011, fb=lambda x, a: "h₁ − 2h₂ − 0.5 with h₂ = ReLU(0) = 0."),
     one("label", "Class at (1,0)", O(("1", "class 1"), ("0", "class 0")), "1", feedback={"0": "Check the sign of z."})),
    hints=("The row (1,0) has the same hidden values as (0,1).",),
    worked="(1,0): h₁ = 1, h₂ = 0, z = 0.5, s ≈ 0.6225, class 1.", pass_message="Limitation explained and the nonlinear construction traced."))

# --- Mission 8 -----------------------------------------------------------------------------------------------------------------------
_ACTS = O(("identity", "identity"), ("relu", "ReLU"), ("sigmoid", "sigmoid"), ("tanh", "tanh"))
_add(Gate(
    "m8_arch", "CC1-M8", "Inspect the architecture",
    "Describe the canonical network exactly as it appears in the card preview.",
    (num("n_in", "Input features", 2, tol=0), num("n_hidden", "Hidden units", 2, tol=0), num("n_out", "Output units", 1, tol=0),
     one("hidden_act", "Hidden activation", _ACTS, "relu"), one("output_act", "Output activation", _ACTS, "sigmoid"),
     one("source", "Where did the parameters come from?", O(("explicit_demo_parameters", "They were set by hand for teaching"),
                                                           ("trained_on_aster", "They were trained on Aster data"), ("learned_calibrated", "They were learned and calibrated")),
         "explicit_demo_parameters", feedback={"trained_on_aster": "No training data or training procedure was used in this arc.", "learned_calibrated": "Nothing was learned or calibrated here."})),
    hints=("The sizes are in the architecture line of the preview.",), worked="2 inputs, 2 hidden ReLU units, 1 sigmoid output; hand-specified parameters.",
    pass_message="Architecture and parameter provenance stated correctly."))

_x3 = (0.35, 0.9)
_t3 = m.forward(m.CANONICAL, _x3)
_add(Gate(
    "m8_predict", "CC1-M8", "Run an unfamiliar input",
    "A held-back input **x = (0.35, 0.9)** - not one of the worked examples. Before looking at the trace, predict the sign of hidden unit 2's pre-activation z₂⁽¹⁾ "
    "(row [1, −1], bias +0.2).",
    (one("sign_z12", "z₂⁽¹⁾ will be…", _SGN, _sign(_t3["layers"][0]["z"][1]),
         feedback={"positive": "Look at the weight on x₂ in this row and compare the sizes of x₁ and x₂.", "zero": "Add up the three terms exactly before deciding."}),),
    hints=("Compute 0.35 × 1 + 0.9 × (−1) + 0.2.",), worked="0.35 − 0.9 + 0.2 = −0.35, so ReLU will output 0 for this unit.",
    pass_message="Prediction checked against the model."))

_xr_in = (0.15, 0.7)
_tr = m.forward(m.CANONICAL, _xr_in)
_add(Gate(
    "m8_numeric", "CC1-M8", "Numerical explanation",
    "Reference input **x = (0.15, 0.7)**. Give the intermediate values - not only the score.",
    (num("z1_1", "z₁⁽¹⁾", _tr["layers"][0]["z"][0], fb=lambda x, a: "First row [1, 1], bias −0.8."),
     num("z1_2", "z₂⁽¹⁾", _tr["layers"][0]["z"][1], fb=lambda x, a: "Second row [1, −1], bias +0.2."),
     num("a1_1", "a₁⁽¹⁾", _tr["layers"][0]["a"][0], fb=lambda x, a: "ReLU of z₁⁽¹⁾."),
     num("a1_2", "a₂⁽¹⁾", _tr["layers"][0]["a"][1], fb=lambda x, a: "ReLU of z₂⁽¹⁾."),
     num("z2", "z⁽²⁾", _tr["output_z"], fb=lambda x, a: "1.2 a₁ + 0.5 a₂ − 0.4 using your activations."),
     num("s", "Score s", _tr["score"], tol=0.006, fb=lambda x, a: "Sigmoid of your z⁽²⁾.")),
    hints=("Do each layer in turn and keep the signs.",), worked="z⁽¹⁾ = (0.05, −0.35); a⁽¹⁾ = (0.05, 0); z⁽²⁾ = 0.06 − 0.4 = −0.34; s ≈ 0.4158 (class 0).",
    pass_message="Reference pass verified with intermediate values."))

_netp = m.set_parameter(m.CANONICAL, "b1[1]", -0.3)
_tp = m.forward(_netp, _xr_in)
_add(Gate(
    "m8_perturb", "CC1-M8", "Parameter perturbation",
    "Change one parameter: **b₁⁽¹⁾ from −0.8 to −0.3** (hidden unit 1's bias). Same input **x = (0.15, 0.7)**.",
    (num("z1_1", "New z₁⁽¹⁾", _tp["layers"][0]["z"][0], fb=lambda x, a: "Only the bias of hidden unit 1 changed."),
     num("z2", "New z⁽²⁾", _tp["output_z"], fb=lambda x, a: "Recompute with the new a₁⁽¹⁾; a₂⁽¹⁾ is unchanged."),
     one("first_layer", "Which values change first?", _LAYER, "hidden", feedback={"output": "The edited bias belongs to a hidden unit; the output only sees it afterwards."}),
     one("unit2_changes", "Does hidden unit 2's pre-activation change?", O(("yes", "yes"), ("no", "no")), "no", feedback={"yes": "Which parameters feed hidden unit 2?"})),
    hints=("Recompute only what depends on the edited bias.",), worked="z₁⁽¹⁾ = 0.15 + 0.7 − 0.3 = 0.55; a⁽¹⁾ = (0.55, 0); z⁽²⁾ = 0.66 − 0.4 = 0.26.",
    pass_message="Perturbation traced: the change enters in the hidden layer and propagates forward."))

_CLAIMS = O(("supported", "supported"), ("unsupported", "unsupported"))
_add(Gate(
    "m8_claims", "CC1-M8", "What can the score tell us?",
    "Classify each claim about the canonical network and its score of about 0.63 at P1.",
    (one("hand_set", "'The parameters were set by hand for teaching.'", _CLAIMS, "supported"),
     one("trained_aster", "'The network was trained on Aster's data.'", _CLAIMS, "unsupported", feedback={"supported": "No training data was involved."}),
     one("prob_63", "'A score of 0.63 means a 63% real chance of an event.'", _CLAIMS, "unsupported", feedback={"supported": "That needs calibration against observed outcomes."}),
     one("label_demo", "'Under the 0.5 lab convention, 0.63 gives demo class 1.'", _CLAIMS, "supported"),
     one("proves_unsafe", "'A high score proves the equipment is unsafe.'", _CLAIMS, "unsupported", feedback={"supported": "A model output is not confirmation of a physical state."}),
     one("xor_trained", "'The XOR network was found by a training algorithm.'", _CLAIMS, "unsupported", feedback={"supported": "It was constructed by hand to show representability."}),
     one("why_not_prob", "A sigmoid score is not automatically a probability mainly because…",
         O(("needs_calibration", "calibration means checking scores against observed frequencies, which has not been done"), ("too_small", "its values are too small"),
           ("only_hidden", "sigmoid is only for hidden layers"), ("always_prob", "it always is")), "needs_calibration")),
    hints=("Which claims require data, training or calibration that this arc never used?",),
    worked="Supported: hand-set parameters; demo class under the stated threshold. Unsupported: trained on Aster data, 63% real probability, proof of unsafe, XOR by training.",
    pass_message="Claims classified correctly."))

_LIMITS = O(("hand_set", "The parameters are hand-set, not learned from data"), ("synthetic_features", "The features are synthetic and normalised, not real sensor data"),
            ("no_training_data", "No training or evaluation data was used"), ("threshold_arbitrary", "The 0.5 threshold was chosen by convention"),
            ("calibration_unknown", "The score's calibration is unknown"), ("relu_broken", "ReLU cannot be used in a network"),
            ("too_many_layers", "Two layers are too many to compute by hand"), ("sigmoid_wrong", "Sigmoid always outputs 0.5"))
_VALID_LIMITS = {"hand_set", "synthetic_features", "no_training_data", "threshold_arbitrary", "calibration_unknown"}
_NEXT = O(("heldout_eval", "Evaluate a trained version on held-out labelled data"), ("vary_one", "Vary one parameter at a time and compare decision surfaces"),
          ("deploy_now", "Deploy it as Aster's alarm"), ("ignore", "Nothing further is needed"))
def _limits_custom(answers: dict, card: Card | None) -> dict:
    chosen = set(answers.get("limits") or [])
    bad = sorted(chosen - _VALID_LIMITS)
    if bad:
        fb = {"relu_broken": "ReLU is a standard activation.", "too_many_layers": "That is not a limitation on what the model can validly show.",
              "sigmoid_wrong": "Sigmoid's output depends on z."}
        return {"ok": False, "fields": {"limits": {"state": WRONG, "message": fb.get(bad[0], "That is not a real limitation of this model.")}}, "messages": []}
    return {"ok": True, "fields": {}, "messages": []}


_add(Gate(
    "m8_limits", "CC1-M8", "Limitations and next experiment",
    "Select at least **two real limitations** of this teaching model (and nothing that is not one), then a reasonable next experiment.",
    (Field(id="limits", label="Limitations", kind="multi", options=_LIMITS, answer=frozenset(_VALID_LIMITS), any_of=True, min_select=2, max_select=5,
           wrong="Choose at least two, and only statements that are true limitations.",
           feedback={"relu_broken": "ReLU is a standard activation.", "too_many_layers": "That is not a limitation of the model's validity.",
                     "sigmoid_wrong": "Sigmoid's output depends on z."}),
     one("next", "A reasonable next experiment", _NEXT, {"heldout_eval", "vary_one"}, feedback={"deploy_now": "A hand-set demonstration is not a validated alarm.", "ignore": "Open questions remain about data, threshold and calibration."})),
    hints=("A limitation is something that restricts what you may conclude.",), worked="Hand-set parameters, synthetic features, no evaluation data, a conventional threshold and unknown calibration all restrict conclusions.",
    pass_message="Specific limitations and a sensible next experiment recorded.", custom=_limits_custom))

_ACK = O(("card_saved", "The saved card holds my parameters and answers; traces and plots are recomputed when it is loaded"),
         ("plots_saved", "The saved card contains the plot images"), ("flag_editable", "The card stores a 'validated' flag that I can edit"))
_add(Gate(
    "m8_save", "CC1-M8", "Save the neural model card",
    "Review the preview. Saving records your evidence for this arc; it does not store figures or any completion flag.",
    (many("ack", "What the card holds", _ACK, {"card_saved"}, wrong="Re-read the 'what is stored' list in the preview.",
          feedback={"plots_saved": "Figures are rebuilt from parameters on load.", "flag_editable": "Completion is recomputed from evidence, never read from the file."}, lo=1),),
    hints=("Compare the three statements with the 'stored' and 'recomputed' lists in the preview.",), worked="Stored: parameters, your answers, experiment inputs. Recomputed: traces, scores, plots and every completion check.",
    pass_message="Model card saved.", custom=None))

_CONFIRM = O(("hand_set", "The weights are manually assigned in this teaching example"), ("not_probability", "The sigmoid score is not a calibrated real-world probability"),
             ("xor_representation", "The XOR construction shows representational ability, not training"),
             ("trained_weights", "The weights were learned from Aster data"), ("calibrated_probability", "The score is a calibrated probability"),
             ("aster_ready", "The model is ready to run Aster's alarm"))
_add(Gate(
    "m8_dossier", "CC1-M8", "Handover dossier",
    "Review the dossier built from your own evidence. Confirm only the statements it genuinely supports.",
    (many("confirm", "The dossier supports…", _CONFIRM, {"hand_set", "not_probability", "xor_representation"}, wrong="Check each statement against the dossier's limitation section.",
          feedback={"trained_weights": "The dossier records the parameter source as explicit demo parameters.", "calibrated_probability": "The dossier records calibration as unknown.",
                    "aster_ready": "The dossier is a model study, not a deployment claim."}, lo=1),),
    hints=("Read the 'parameter source' and 'limitations' lines of the dossier.",), worked="Only three statements follow from the dossier's recorded evidence.",
    pass_message="Arc 1 model study completed. (This is a study of a hand-set teaching network - not a deployed or validated system.)", custom=None))


# --- evaluation -------------------------------------------------------------------------------------------------------------------------

def gate_fields(gate: Gate, card: Card | None = None) -> tuple[Field, ...]:
    return gate.fields_for(card) if gate.fields_for else gate.fields


M8_PREREQ_FOR_SAVE = ("m1_hand", "m1_check", "m2_calc", "m2_shift", "m2_diag", "m3_compare", "m3_roles", "m3_score", "m3_reason", "m4_scale", "m4_order",
                      "m4_shapes", "m5_h1", "m5_h2", "m5_relu", "m5_logit", "m5_sigmoid", "m5_read", "m5_p2", "m5_indep", "m6_surprise", "m6_record",
                      "m7_counter", "m7_proof", "m7_exec", "m7_transfer", "m8_arch", "m8_predict", "m8_numeric", "m8_perturb", "m8_claims", "m8_limits")


def check_gate(gate_id: str, answers: dict | None, card: Card | None = None) -> dict:
    """Pure validation: {passed, fields: {fid: {state, message, rows?}}, messages, answered}. Missing answers never pass."""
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
    if gate_id in ("m8_save", "m8_dossier"):
        from components.cognitive_computing import cc1_ffn_card as cardmod       # local import: the card module imports this one
        if gate_id == "m8_save":
            missing = [g for g in M8_PREREQ_FOR_SAVE if not cardmod.gate_passed(card or {}, g)]
            if missing:
                ok = False
                messages.append("Some earlier evidence for this arc is not yet validated in your card, so it cannot be saved as complete: " +
                                ", ".join(GATES[g].mission[-2:] + " " + GATES[g].title for g in missing[:4]) + ("…" if len(missing) > 4 else ""))
        else:
            fails = [name for name, passed in cardmod.arc_checks(card or {}).items() if not passed]
            if fails:
                ok = False
                messages.append("The dossier cannot be confirmed until these checks pass: " + ", ".join(fails))
    answered = any(r["state"] != MISSING for r in results.values())
    return {"passed": bool(ok), "fields": results, "messages": messages, "answered": answered}
