"""Structured assessment gates for Cognitive Computing Arc 4 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback, staged hints,
worked path) plus a pure checker. Answer keys are computed here from the production engine, lazily and once, and stay server-side: mission YAML only names a view;
the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and never contain the correct value. Field primitives come from
the (frozen, importable) Arc 0 gate module rather than being duplicated."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_scenarios as S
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
    """A recorded prediction/hypothesis: every option is accepted (it is committed, then compared with the evidence), but an unanswered field never passes."""
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=frozenset(v for v, _ in options))


def gate_fields(gate: Gate, card: Card | None = None) -> tuple[Field, ...]:
    return gate.fields_for(card) if gate.fields_for else gate.fields


def _hint(msg: str) -> Callable[[float, dict], str]:
    return lambda x, a: msg


def f4(v: float, n: int = 4) -> str:
    return f"{v:.{n}f}"


# --- shared canonical quantities (lazy; every one comes from the engine) ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def K() -> SimpleNamespace:
    D = S.build_dataset()
    B = M.fit_baseline(D)
    run = M.grow(D, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.0))
    sn, pools = run["snapshots"], run["pools"]
    k = SimpleNamespace(D=D, B=B, run=run, sn=sn, pools=pools, rows={r["id"]: r for r in M.rows(B, D)}, terms=M.baseline_terms(D))
    k.win = [M.candidate_by_id(p, p["winner"]) for p in pools]
    k.trial1 = M.trial_install(sn[1]["model"], D, k.win[1])                       # installing the stage-1 winner as a second unit
    k.trial0 = M.trial_install(B, D, k.win[0])
    return k


@lru_cache(maxsize=64)
def cap_run(max_units: int, patience: int, target: float) -> dict:
    return M.grow(S.build_dataset(S.CAPSTONE_ID), None, M.GrowthConfig(max_units=max_units, patience=patience, error_target=target))


@lru_cache(maxsize=1)
def cap_base() -> dict:
    return M.fit_baseline(S.build_dataset(S.CAPSTONE_ID))


def cap_cfg(card: Card | None) -> dict:
    a = (((card or {}).get("gate_evidence") or {}).get("m8_config") or {}).get("answers") or {}
    c = dict(S.CAPSTONE_DEFAULT_CONFIG)
    try:
        c = {"max_units": int(a["max_units"]), "patience": int(a["patience"]), "error_target": float(a["error_target"])}
        M.GrowthConfig(**c).validate()
    except (KeyError, TypeError, ValueError):
        c = dict(S.CAPSTONE_DEFAULT_CONFIG)
    return c


def cap_for(card: Card | None) -> dict:
    c = cap_cfg(card)
    return cap_run(c["max_units"], c["patience"], round(c["error_target"], 6))


STOP_OPTS = O(("error_target", "the validation-MSE target was reached"), ("max_units", "the maximum number of units was reached"), ("patience", "patience ran out (no validation improvement)"),
              ("no_viable_candidate", "no candidate was viable"))
_ROLE = O(("frozen", "frozen after installation"), ("refit", "refitted after installation"), ("absent", "not a connection in this network"))
_TERMS = O(("sum", "Σ(…) over the rows"), ("mean", "a mean"), ("abs", "the absolute value"))


def _ids(rows_: list[dict]) -> tuple:
    return tuple((r["id"], f"{r['id']}  (x = {r['x']:+.1f})") for r in rows_)


# =============================================================================== Mission 1 ======================================================================
_add(Gate("m1_predict", "CC4-M1", "Predict before the fit",
          "You have seen the bench's sample positions but not yet a model. Can **one straight-line score** (a single monotonic trend in x) represent a target that is high in two separated windows?",
          (any_choice("prediction", "My hypothesis", O(("yes", "yes - a good line can follow both windows"), ("no", "no - a line cannot rise and fall"), ("unsure", "I am not sure yet"))),
           any_choice("reason", "My main reason", O(("monotonic", "a line only goes one way as x increases"), ("effort", "it depends on how long it is trained"), ("data", "it needs more data"), ("none", "no particular reason")))),
          pass_message="Hypothesis committed. It is saved with your journal and compared with the evidence later - it is not graded as right or wrong now."))


def _split_fields(card):
    k = K()
    return (num("n_train", "Training rows", len(k.D["train"]), tol=0.01), num("n_val", "Validation rows", len(k.D["val"]), tol=0.01),
            num("pos_train", "Training rows with target 1", sum(k.D["t"][i] for i in k.D["train"]), tol=0.01))


_add(Gate("m1_split", "CC4-M1", "Read the split", "The grid has 21 values of x. Count the rows by split using the shapes in the plot (circles = training, diamonds = validation).", fields_for=_split_fields,
          hints=("The split alternates: every second row is training, starting from the first.",), pass_message="Training rows fit the model; validation rows only judge it."))


def _line_fields(card):
    k = K()
    r = k.rows["r14"]                                                                    # x = 0.4, a positive row
    return (num("score", "Fitted score at x = 0.4", r["score"], tol=0.002, fb=_hint("Substitute x = 0.4 into the fitted line: intercept plus slope times x.")),
            one("cls", "Class under the convention (class = 1 iff score ≥ 0.5)", O(("0", "class 0"), ("1", "class 1")), str(r["class"]), feedback={"1": "Compare the score with 0.5, not with the target."}),
            one("right", "For this row (target 1) the line is…", O(("right", "right"), ("wrong", "wrong")), "wrong"))


_add(Gate("m1_line", "CC4-M1", "Score, class and target are three things", "The baseline line is ŷ = β₀ + β₁x, fitted by least squares on the training rows. Evaluate it at the training row x = 0.4 (target 1).", fields_for=_line_fields,
          hints=("The score is a number; the class is a label made from it; the target is the truth.",), pass_message="A score is not a probability; the class is only a convention applied to it."))


def _b0_fields(card):
    k = K()
    return (num("sum_t", "Σ t over the training rows", sum(k.D["t"][i] for i in k.D["train"]), tol=0.01), num("n", "Number of training rows n", len(k.D["train"]), tol=0.01),
            num("beta0", "β₀ = mean(t)", k.terms["beta0"], tol=0.002, fb=_hint("β₀ is the sum of targets divided by the number of rows (the mean of x is zero here, so the line passes through the mean target).")))


_add(Gate("m1_b0", "CC4-M1", "Work β₀", "On the training rows mean(x) = 0, so the fitted line passes through the point (0, mean target). Compute the mean target.", fields_for=_b0_fields,
          worked="Σt = 4 positive rows, n = 11, so β₀ = 4/11.", pass_message="β₀ = 4/11 ≈ 0.3636."))


def _b1_fields(card):
    k = K()
    return (num("sum_xt", "Σ x·t over the training rows", k.terms["sum_xt"], tol=0.01, fb=_hint("Only the four rows with t = 1 contribute; add their x values.")),
            num("sum_xx", "Σ x² over the training rows", k.terms["sum_xx"], tol=0.01),
            num("beta1", "β₁ = Σxt / Σx²", k.terms["beta1"], tol=0.002),
            one("sign", "The slope's sign says…", O(("down", "the score falls slightly as x rises"), ("up", "the score rises as x rises"), ("none", "the line is exactly flat")), "down",
                feedback={"up": "A negative slope falls as x increases.", "none": "The slope is small but not zero."}))


_add(Gate("m1_b1", "CC4-M1", "Work β₁", "With mean(x) = 0 the least-squares slope is β₁ = Σ(x·t) / Σ(x²). The positive training rows are at x = −0.8, −0.6, 0.4, 0.6.", fields_for=_b1_fields,
          worked="Σxt = −0.8 − 0.6 + 0.4 + 0.6 = −0.4 and Σx² = 4.4, so β₁ = −0.4/4.4 = −1/11.", pass_message="β₁ = −0.4/4.4 ≈ −0.0909."))


def _resid_fields(card):
    k = K()
    r = k.rows["r04"]
    return (num("e", "Residual e = t − score at x = −0.6", r["residual"], tol=0.002, fb=_hint("Residual is target minus score, not score minus target.")),
            one("in", "Inside the two positive windows the residuals are…", O(("pos", "mostly positive"), ("neg", "mostly negative"), ("zero", "near zero")), "pos", feedback={"neg": "Check the sign convention: the line is below the target of 1 there.", "zero": "Look at the stems inside the windows."}),
            one("out", "Far from the windows (target 0) the residuals are…", O(("pos", "mostly positive"), ("neg", "mostly negative"), ("zero", "near zero")), "neg", feedback={"pos": "There the line is above the target of 0."}))


_add(Gate("m1_resid", "CC4-M1", "Read the residual pattern", "Select points in the stem plot. The residual of a row is e = t − ŷ. Work one row and describe the pattern.", fields_for=_resid_fields,
          pass_message="The leftover errors are structured: positive in both windows, negative elsewhere."))

_add(Gate("m1_capacity", "CC4-M1", "Optimisation versus capacity",
          "The least-squares line is already the best straight line for these training rows. Why can't more fitting effort remove the remaining pattern?",
          (one("why", "The limit is…", O(("form", "the model's form: a straight line cannot bend to follow two windows"), ("time", "too little training time"), ("lr", "a poor learning rate"), ("seed", "an unlucky random start")), "form",
               feedback={"time": "Least squares has no training time: the solution is exact.", "lr": "There is no learning rate here - the fit is exact.", "seed": "Nothing random is involved in this fit."}),
           many("helps", "Which changes could actually reduce the training error?", O(("feature", "adding a nonlinear feature such as a hidden unit"), ("opt", "running the same fit again"), ("more", "re-fitting the same two parameters longer")), {"feature"},
                feedback={"opt": "Re-fitting the same form returns the same line.", "more": "Same form, same optimum."})),
          hints=("The optimiser already found the best two numbers; what is missing is a different kind of ingredient.",), pass_message="Optimisation cannot create capacity the model form lacks - the network needs a new feature."))

# =============================================================================== Mission 2 ======================================================================
_add(Gate("m2_predict", "CC4-M2", "Predict the residual signs",
          "Before you look: the baseline line is nearly flat at about 0.36. Where do you expect the residuals e = t − score to be positive, and where negative?",
          (any_choice("inside", "Inside the positive windows (target 1)", O(("pos", "positive"), ("neg", "negative"), ("zero", "about zero"))),
           any_choice("outside", "Away from the windows (target 0)", O(("pos", "positive"), ("neg", "negative"), ("zero", "about zero")))),
          pass_message="Prediction committed; the residual plot now shows the evidence."))

_add(Gate("m2_define", "CC4-M2", "What a residual means",
          "A residual is e = target − score (the order matters: it stays this way in every mission).",
          (one("pos", "A positive residual means the score is…", O(("below", "below the target (under-scored)"), ("above", "above the target (over-scored)")), "below", feedback={"above": "Residual = target − score; a positive value means the target is larger."}),
           one("neg", "A negative residual means the score is…", O(("below", "below the target (under-scored)"), ("above", "above the target (over-scored)")), "above"),
           one("form", "The residual is computed as…", O(("tm", "e = t − ŷ"), ("mt", "e = ŷ − t")), "tm", feedback={"mt": "That is the opposite sign convention; this course uses target minus score."})),
          pass_message="e = t − ŷ throughout the course."))


def _worked_fields(card):
    r = K().rows["r04"]
    return (num("score", "Score ŷ at x = −0.6", r["score"], tol=0.002, fb=_hint("ŷ = β₀ + β₁x with β₀ = 4/11 and β₁ = −1/11.")), num("e", "Residual e", r["residual"], tol=0.002, fb=_hint("Target is 1 for this row.")),
            one("sign", "Sign of e", O(("pos", "positive"), ("neg", "negative")), "pos"))


_add(Gate("m2_worked", "CC4-M2", "One residual, fully worked", "Row r04 has x = −0.6 and target t = 1. Using ŷ = 4/11 − x/11, compute its score and its residual.", fields_for=_worked_fields,
          worked="ŷ = 4/11 + 0.6/11 = 4.6/11 = 0.4182; e = 1 − 0.4182 = 0.5818 > 0.", pass_message="e = 1 − 0.4182 = 0.5818."))

SQ_ROWS = ("r04", "r10", "r14", "r16")


def _sq_fields(card):
    k = K()
    sq = [k.rows[i]["residual"] ** 2 for i in SQ_ROWS]
    return (num("sq_a", "e² for r04 (x = −0.6)", sq[0], tol=0.002), num("sq_b", "e² for r10 (x = 0.0, target 0)", sq[1], tol=0.002), num("mse", "Mean of the four squared errors", float(np.mean(sq)), tol=0.002, fb=_hint("Add the four squares and divide by four.")))


_add(Gate("m2_squares", "CC4-M2", "Squared errors and a small MSE", "MSE = (1/N)Σe². Use four rows: r04 (x = −0.6), r10 (x = 0.0), r14 (x = 0.4), r16 (x = 0.6).", fields_for=_sq_fields,
          pass_message="MSE is the average squared residual."))


def _metrics_fields(card):
    k = K()
    return (num("train", "Training MSE of the baseline", M.mse(k.B, k.D, "train"), tol=0.002), num("val", "Validation MSE of the baseline", M.mse(k.B, k.D, "val"), tol=0.002),
            one("fit", "Which rows were used to FIT β₀ and β₁?", O(("train", "training rows only"), ("val", "validation rows only"), ("all", "all rows")), "train", feedback={"all": "Validation rows are held out so they can judge the fit.", "val": "The fit uses the training rows."}),
            one("use", "Validation MSE is used for…", O(("eval", "evaluation and stopping decisions"), ("fit", "fitting the output weights")), "eval", feedback={"fit": "Validation labels never enter any fit in this arc."}))


_add(Gate("m2_metrics", "CC4-M2", "Training and validation separately", "Compute both MSEs from the two panels of per-row squared residuals (the engine shows the rows; you supply the means).", fields_for=_metrics_fields,
          pass_message="Training and validation error are different numbers computed from different rows."))
REGIONS = {"edge": ("left edge, x ∈ [−1.0, −0.9]", (-1.0, -0.9)), "wa": ("first window, x ∈ [−0.8, −0.5]", (-0.8, -0.5)), "mid": ("middle, x ∈ [−0.3, 0.3]", (-0.3, 0.3)), "wb": ("second window, x ∈ [0.4, 0.7]", (0.4, 0.7))}


def _region_means() -> dict[str, float]:
    k = K()
    return {rid: float(np.mean([r["residual"] for r in k.rows.values() if lo - 1e-9 <= r["x"] <= hi + 1e-9])) for rid, (_l, (lo, hi)) in REGIONS.items()}


def _region_fields(card):
    m = _region_means()
    top = max(m, key=lambda r: m[r])
    return (one("region", "The region with the largest mean residual (all rows in it) is…", tuple((r, REGIONS[r][0]) for r in REGIONS), top, feedback={r: "Compute the mean residual of each region; the largest wins." for r in REGIONS}),
            one("sign", "That region's residuals are mostly…", O(("pos", "positive"), ("neg", "negative")), "pos"))


_add(Gate("m2_region", "CC4-M2", "Where the errors are patterned", "Select regions in the filtered error map and compare their mean residual.", fields_for=_region_fields, pass_message="The largest, most consistent errors sit inside a positive window."))


def _alt_fields(card):
    k = K()
    alt = M.with_output(k.B, S.ALT_BETA)
    ta, tf = M.mse(alt, k.D, "train"), M.mse(k.B, k.D, "train")
    return (num("alt", f"Training MSE of the altered line (β₀ = {S.ALT_BETA[0]}, β₁ = {S.ALT_BETA[1]})", ta, tol=0.002, fb=_hint("Recompute every residual with the altered line, then average the squares.")),
            num("delta", "Altered minus fitted training MSE", ta - tf, tol=0.002),
            one("why", "The fitted line has the lower training MSE because…", O(("ls", "least squares chooses the pair that minimises training MSE"), ("luck", "it happened to be closer"), ("val", "it was tuned on validation rows")), "ls", feedback={"val": "Validation rows are never used to fit."}))


_add(Gate("m2_altered", "CC4-M2", "A deliberately altered baseline", "Compare the fitted line with a hand-altered one. The plot, residuals and metrics are recomputed for whichever line you choose.", fields_for=_alt_fields,
          pass_message="Least squares gives the lowest training MSE any line can reach on these rows."))
_add(Gate("m2_reasoning", "CC4-M2", "Residuals guide, they do not decide",
          "Residuals point at *where* the model is wrong.",
          (many("true", "Which statements are justified?", O(("where", "residuals show where the current model is wrong"), ("many", "several different new features could reduce the same residuals"), ("unique", "the residuals determine one unique best feature"), ("sign", "a positive residual proves a new unit must have a positive output weight")), {"where", "many"},
                feedback={"unique": "Different features can explain the same residual pattern.", "sign": "The output weight is fitted afterwards; it is not dictated by one residual."}),
           one("use", "So residuals are best used to…", O(("guide", "guide the search for a useful feature"), ("define", "define the best feature uniquely")), "guide", feedback={"define": "They guide; they do not define."})),
          pass_message="Residuals are clues, not a recipe."))

# =============================================================================== Mission 3 ======================================================================
_add(Gate("m3_pool", "CC4-M3", "Candidates are not connected yet",
          "A candidate hidden unit is built and scored against the current residuals before it joins the network.",
          (one("conn", "During an audition a candidate is…", O(("no", "not connected to the active output"), ("yes", "already part of the active prediction")), "no", feedback={"yes": "Only an explicit install changes the active model."}),
           one("pred", "Auditioning a whole pool changes the active predictions…", O(("no", "not at all"), ("some", "slightly"), ("yes", "completely")), "no"),
           one("data", "A candidate is scored on…", O(("train", "the training rows and their residuals"), ("val", "the validation rows"), ("all", "all 21 rows")), "train", feedback={"val": "Validation labels never score a candidate.", "all": "Validation rows are excluded from every fit and score."})),
          pass_message="An audition reads the model; it never writes to it."))
WALK = (S.WALK_X, S.WALK_W, S.WALK_B)


def _tanh_fields(card):
    w = M.tanh_walk(*WALK)
    return (num("contrib", "w·x (input contribution)", w["contribution"], tol=0.002), num("pre", "Pre-activation  w·x + b", w["pre"], tol=0.002, fb=_hint("Add the bias to the input contribution.")),
            num("v", "Activation  v = tanh(pre)", w["v"], tol=0.003, fb=_hint("Apply tanh to the pre-activation; the result lies strictly between −1 and +1.")))


_add(Gate("m3_tanh", "CC4-M3", "A candidate activation, step by step", f"A candidate with weight w = {S.WALK_W}, bias b = {S.WALK_B} reads one row with x = {S.WALK_X}. Compute v = tanh(w·x + b).", fields_for=_tanh_fields,
          worked="w·x = 1.5 × 0.5 = 0.75; pre = 0.75 − 0.2 = 0.55; v = tanh(0.55) ≈ 0.5005.", pass_message="v = tanh(0.55) ≈ 0.5005."))
MINI_V, MINI_E = (0.2, 0.8, 0.4, 0.6), (-0.3, 0.5, -0.1, 0.3)


def _means_fields(card):
    t = M.cov_table(MINI_V, MINI_E)
    return (num("vbar", "Mean activation v̄", t["v_mean"], tol=0.002), num("ebar", "Mean residual ē", t["e_mean"], tol=0.002), num("sum", "Σ (v − v̄)(e − ē)", t["sum"], tol=0.002, fb=_hint("Centre both vectors first, multiply row by row, then add.")),
            one("abs", "The score S is…", O(("abs", "the absolute value of that sum"), ("sum", "the signed sum"), ("r", "the correlation r (between −1 and 1)")), "abs", feedback={"r": "S is not normalised; it is an unscaled covariance sum.", "sum": "The sign is discarded - the output weight can supply either sign."}))


_add(Gate("m3_means", "CC4-M3", "Means and centred values", f"v = {list(MINI_V)} and e = {list(MINI_E)} (a different mini example). Centre each vector by its own mean, multiply row by row, and add.", fields_for=_means_fields,
          pass_message="S = |Σ (v − v̄)(e − ē)|."))


def _four_fields(card):
    t = M.cov_table(S.FOUR_ROW_V, S.FOUR_ROW_E)
    return (num("vbar", "v̄", t["v_mean"], tol=0.001), num("p1", "Centred product of row 1", t["products"][0], tol=0.001), num("sum", "Sum of the four products", t["sum"], tol=0.001), num("score", "Score S", t["score"], tol=0.001))


_add(Gate("m3_four", "CC4-M3", "The four-row covariance example", "v = (−1, −1, +1, +1) and e = (−0.5, −0.5, +0.5, +0.5). Complete the table: means, one centred product, the sum, and S.", fields_for=_four_fields,
          worked="v̄ = ē = 0; each product (±1)(±0.5) = 0.5; the four products sum to 2.0; S = |2.0| = 2.0.", pass_message="S = 2.0. (Exact ±1 activations are only for transparent arithmetic; real tanh outputs lie strictly inside (−1, 1).)"))


def _compare_fields(card):
    return (num("rev", "Score of the sign-reversed candidate v = (+1, +1, −1, −1)", M.cov_score([-v for v in S.FOUR_ROW_V], S.FOUR_ROW_E), tol=0.001), num("const", "Score of a constant candidate v = (0.3, 0.3, 0.3, 0.3)", M.cov_score([0.3] * 4, S.FOUR_ROW_E), tol=0.001),
            one("coef", "For the sign-reversed candidate the fitted output weight is…", O(("opp", "the opposite sign of the aligned candidate's"), ("same", "the same sign"), ("zero", "zero")), "opp", feedback={"same": "The two activations are mirror images; the weight must flip to give the same prediction."}))


_add(Gate("m3_compare", "CC4-M3", "Aligned, sign-reversed and constant", "Compare three candidates against the same residuals e = (−0.5, −0.5, +0.5, +0.5).", fields_for=_compare_fields,
          pass_message="Sign does not matter to S; a constant candidate scores zero."))


def _audition_fields(card):
    k = K()
    c = k.win[0]
    return (num("best", "The best candidate's covariance score S", c["score"], tol=0.005, fb=_hint("Run the pool and read the ranking.")), num("n_flat", "How many candidates are constant?", sum(1 for x in k.pools[0]["candidates"] if x["flat"]), tol=0.01),
            one("unchanged", "After the audition the active predictions are…", O(("same", "unchanged"), ("diff", "changed")), "same"))


_add(Gate("m3_audition", "CC4-M3", "Run the pool", "Run the deterministic pool (default: 6 candidates, seed 17, bounds ±4) on the baseline's training residuals.", fields_for=_audition_fields, pass_message="The pool is deterministic: the same settings give the same candidates."))


def _rank_fields(card):
    k = K()
    p = k.pools[0]
    return (any_choice("pred", "My prediction (made before the ranking was shown)", O(*[(f"C{i}", f"C{i}") for i in range(1, 7)])),
            one("winner", "The top-ranked candidate is…", tuple((f"C{i}", f"C{i}") for i in range(1, 7)), p["winner"], feedback={f"C{i}": "Check the sorted table: highest score first." for i in range(1, 7)}),
            one("tie", "When scores are equal to six decimals…", O(("id", "the lower candidate ID ranks first"), ("rand", "a random one is picked"), ("last", "the last one run wins")), "id", feedback={"rand": "Nothing random: ties break by ID."}))


_add(Gate("m3_rank", "CC4-M3", "Rank the candidates", "Predict the winner first, then read the ranking built from the actual scores.", fields_for=_rank_fields, pass_message="Ranking is by score, with ties broken by stable ID."))
_add(Gate("m3_limit", "CC4-M3", "What the score is - and is not",
          "Candidate scores are a *search signal*.",
          (many("true", "Which statements are correct?", O(("cov", "S is an unnormalised centred covariance sum"), ("pearson", "S is Pearson's correlation r"), ("val", "a high S guarantees lower validation error"), ("search", "a high S is a useful signal for choosing what to install")), {"cov", "search"},
                feedback={"pearson": "Pearson r is normalised to [−1, 1]; S is not.", "val": "A high S says nothing certain about held-out error."}),
           num("scaled", "If every activation in the four-row example is multiplied by 10, the new S is", 20.0, tol=0.01, fb=_hint("Each centred product scales by the same factor; Pearson r would not change.")),
           one("meaning", "So S scaled by 10 shows that S…", O(("scale", "depends on the activation's scale"), ("same", "is unchanged")), "scale")),
          pass_message="S is a heuristic, not a probability, a correlation or a promise about validation."))

# =============================================================================== Mission 4 ======================================================================


def _inspect_fields(card):
    c = K().win[0]
    return (num("n_in", "How many incoming weights does the winner have?", len(c["w"]), tol=0.01), num("bias", "Its bias b", c["b"], tol=0.02, fb=_hint("Read the incoming-parameter table.")),
            one("freeze", "Before installation these parameters are…", O(("train", "still free to change (trainable)"), ("frozen", "frozen")), "train"))


_add(Gate("m4_inspect", "CC4-M4", "Inspect the winner", "Read the winning candidate's incoming weights and bias, and its activation trace, before installing anything.", fields_for=_inspect_fields, pass_message="The winner reads only x (no hidden units exist yet)."))


def _roles_fields(card):
    return (one("e1", "x → H1 (the winner's incoming connection)", _ROLE, "frozen"), one("e2", "x → output", _ROLE, "refit"), one("e3", "H1 → output", _ROLE, "refit"), one("e4", "H1 → x", _ROLE, "absent"))


_add(Gate("m4_roles", "CC4-M4", "Predict which connections freeze", "Mark each connection of the grown network as frozen, refitted, or absent.", fields_for=_roles_fields,
          hints=("Frozen means the hidden unit's own incoming parameters; connections into the output are fitted after each install.",), pass_message="Incoming weights freeze; output connections refit."))


def _install_fields(card):
    m1 = K().sn[1]["model"]
    return (num("units", "Hidden units after installation", m1["units"], tol=0.01), num("params", "Incoming parameters frozen by this install (weights + bias)", len(m1["hidden"][0]["w"]) + 1, tol=0.01),
            num("ncols", "Columns of the output design matrix Φ now", len(m1["columns"]), tol=0.01, fb=_hint("Φ has an intercept column, x, and one column per hidden unit.")))


_add(Gate("m4_install", "CC4-M4", "Install exactly one unit", "Use **Install the winner** in the lab, then read the new graph.", fields_for=_install_fields, pass_message="One install adds one hidden unit and freezes its incoming parameters."))


def _refit_fields(card):
    m1 = K().sn[1]["model"]
    return (many("cols", "The design-matrix columns are", O(("1", "1 (intercept)"), ("x", "x"), ("H1", "H1"), ("H2", "H2"), ("t", "target t")), {"1", "x", "H1"}, feedback={"t": "The target is the thing being fitted, not a column of Φ.", "H2": "No second unit exists yet."}),
            num("coef", "Fitted output coefficient on H1", m1["beta"][2], tol=0.01, fb=_hint("Read the coefficient table after the refit.")),
            one("solver", "The coefficients come from…", O(("ls", "ordinary least squares on the training rows"), ("gd", "gradient descent on all rows"), ("hand", "hand-set values")), "ls"))


_add(Gate("m4_refit", "CC4-M4", "Refit the output layer", "After the install the output coefficients are refitted by least squares on Φ = [1, x, H1].", fields_for=_refit_fields, pass_message="β* = argmin ‖Φβ − t‖² on the training rows."))


def _train_fields(card):
    k = K()
    a, b = k.sn[0], k.sn[1]
    return (num("before", "Training MSE before", a["train_mse"], tol=0.002), num("after", "Training MSE after", b["train_mse"], tol=0.002), num("gain", "Improvement (before − after)", a["train_mse"] - b["train_mse"], tol=0.002),
            one("mono", "Can training MSE rise after adding a feature and refitting by least squares?", O(("no", "no - the old feature space is still available"), ("yes", "yes, always can")), "no", feedback={"yes": "The previous fit is still a possible solution, so the new optimum is at least as good."}))


_add(Gate("m4_train", "CC4-M4", "Training error before and after", "Compare the training MSE of snapshot 0 (no hidden units) and snapshot 1.", fields_for=_train_fields, pass_message="Training MSE cannot increase after an unregularised least-squares refit with an added feature."))


def _val_fields(card):
    k = K()
    return (num("first", "Validation change after the first install (after − before)", k.sn[1]["val_mse"] - k.sn[0]["val_mse"], tol=0.002), num("next", "Validation change if the next winner is installed as a second unit", k.trial1["val_change"], tol=0.002, fb=_hint("Use the 'trial install' of the next pool's winner; it does not alter the active model.")),
            one("guar", "Is a validation improvement guaranteed on every install?", O(("no", "no - it can get worse while training error falls"), ("yes", "yes - always")), "no", feedback={"yes": "Only the training MSE has the guarantee."}))


_add(Gate("m4_val", "CC4-M4", "Validation changes independently", "Validation labels were not used to fit anything, so the validation change is separate evidence. Look at the first install and a trial of the next one.", fields_for=_val_fields,
          pass_message="Training error never rises; validation error has no such rule."))


def _frozen_fields(card):
    k = K()
    return (one("changed", "After you tried to edit the installed unit's weight, the installed unit…", O(("same", "is unchanged (the edit was rejected)"), ("diff", "now holds the new value")), "same", feedback={"diff": "Installed incoming weights are immutable."}),
            one("where", "A what-if edit can only live in…", O(("clone", "a separate clone"), ("orig", "the original model")), "clone"),
            num("orig_w", "The installed H1 incoming weight (original) is still", k.sn[1]["model"]["hidden"][0]["w"][0], tol=0.01))


_add(Gate("m4_frozen", "CC4-M4", "Try to edit a frozen weight", "Use the controls to attempt to change H1's incoming weight, then try the same edit in an isolated clone.", fields_for=_frozen_fields,
          pass_message="Frozen incoming weights are rejected for edit; a clone is an experiment, not a repair."))
_add(Gate("m4_explain", "CC4-M4", "Frozen versus refittable",
          "Explain the difference in your own terms by classifying statements.",
          (many("frozen", "Frozen after installation", O(("in", "a hidden unit's incoming weights and bias"), ("out", "the output coefficients"), ("hid", "which earlier hidden units it reads")), {"in", "hid"}, feedback={"out": "Output coefficients are refitted after every install."}),
           many("refit", "Refitted after every installation", O(("in", "a hidden unit's incoming weights and bias"), ("out", "the output coefficients on 1, x and every H")), {"out"}, feedback={"in": "Those never change after installation."}),
           one("why", "Refitting outputs does NOT unfreeze earlier units because…", O(("sep", "output coefficients and incoming weights are different parameters"), ("same", "they are the same parameters")), "sep")),
          pass_message="Incoming side frozen; output side refitted."))

# =============================================================================== Mission 5 ======================================================================
_add(Gate("m5_signals", "CC4-M5", "What can the next candidate read?",
          "After H1 is installed a second candidate is auditioned.",
          (many("reads", "Signals the second candidate may read", O(("x", "the raw input x"), ("h1", "H1's activation"), ("out", "the current output prediction"), ("vt", "validation targets")), {"x", "h1"},
                feedback={"out": "A candidate reads signals, not the output layer.", "vt": "Validation labels never enter a candidate."}),
           num("fanin", "How many incoming weights does the second candidate have?", 2, tol=0.01)),
          pass_message="A cascade candidate sees the raw input and every installed hidden activation."))


def _calc_fields(card):
    k = K()
    c, m1 = k.win[1], k.sn[1]["model"]
    row = k.D["ids"].index("r06")
    sig = M.signals(m1["hidden"], np.asarray([k.D["x"][row]]))[0]
    cx, ch, pre = c["w"][0] * sig[0], c["w"][1] * sig[1], c["w"][0] * sig[0] + c["w"][1] * sig[1] + c["b"]
    return (num("h1", "H1's activation on row r06 (x = −0.4)", sig[1], tol=0.003), num("cx", "w_x · x", cx, tol=0.003), num("ch", "w_H1 · H1", ch, tol=0.003), num("pre", "Pre-activation", pre, tol=0.004), num("v", "Candidate activation v", float(np.tanh(pre)), tol=0.004))


def _calc_prompt() -> str:
    k = K()
    c = k.win[1]
    return f"The next winner has w_x = {c['w'][0]:+.4f}, w_H1 = {c['w'][1]:+.4f}, b = {c['b']:+.4f}. Compute its activation on row r06 (x = −0.4), starting from H1 = tanh(w·x + b) of the installed unit."


_add(Gate("m5_calc", "CC4-M5", "A candidate that reads an earlier unit", "Compute a second candidate's activation from x and H1 (the winner of the refreshed pool is shown in the lab).", fields_for=_calc_fields,
          hints=("First compute H1 on this row, then each contribution, then the sum plus bias, then tanh.",), pass_message="The new activation depends on x and on H1."))


def _aud2_fields(card):
    k = K()
    return (num("best", "Best covariance score at stage 1 (after H1)", k.win[1]["score"], tol=0.005), one("fresh", "The residuals used now are…", O(("new", "the residuals of the model with H1 (refreshed)"), ("old", "the baseline's residuals")), "new", feedback={"old": "H1 changed the predictions, so the residuals changed."}),
            one("same", "Is the stage-1 winner the same candidate as stage 0's?", O(("no", "no - a new pool was searched on new residuals"), ("yes", "yes")), "no"))


_add(Gate("m5_aud2", "CC4-M5", "Audition against refreshed residuals", "Run the pool for stage 1. It sees the same x plus H1, and the residuals of the model that already contains H1.", fields_for=_aud2_fields, pass_message="Each growth stage uses its own refreshed residuals."))


def _inst2_fields(card):
    m2 = K().sn[2]["model"]
    return (num("units", "Hidden units after the second install", m2["units"], tol=0.01), num("fanin", "Incoming weights of H2", len(m2["hidden"][1]["w"]), tol=0.01), many("inputs", "H2 reads", O(("x", "x"), ("h1", "H1"), ("h2", "H2 itself")), {"x", "h1"}, feedback={"h2": "A unit cannot read itself."}),
            num("frozen", "Frozen hidden units now", sum(1 for u in m2["hidden"] if u["frozen"]), tol=0.01))


_add(Gate("m5_inst2", "CC4-M5", "Install the second unit", "Install the stage-1 winner as H2 and inspect the deeper graph.", fields_for=_inst2_fields, pass_message="Both units' incoming weights are frozen; H2 reads H1."))


def _matrix_fields(card):
    k = K()
    m2 = k.sn[2]["model"]
    row = k.D["ids"].index("r06")
    phi = M.design(m2["hidden"], np.asarray([k.D["x"][row]]))[0]
    return (num("before", "Columns of Φ with one unit", len(k.sn[1]["model"]["columns"]), tol=0.01), num("after", "Columns of Φ with two units", len(m2["columns"]), tol=0.01), num("entry", "Φ[r06, H2] (the new column's value on row r06)", phi[3], tol=0.004))


_add(Gate("m5_matrix", "CC4-M5", "Compare the design matrix", "Φ gains one named column per installed unit. Read the table before and after growth.", fields_for=_matrix_fields, pass_message="Φ = [1, x, H1, H2]: growth adds a column; the old columns are unchanged."))


def _diff_fields(card):
    k = K()
    a, b = k.sn[1]["model"], k.sn[2]["model"]
    changed = sum(1 for i in range(len(a["beta"])) if abs(a["beta"][i] - b["beta"][i]) > 1e-9)
    return (num("frozen_changes", "Incoming parameters of H1 that changed", len(M.frozen_diff(b, a)), tol=0.01), num("coef_changes", "Of the old coefficients (1, x, H1), how many changed", changed, tol=0.01),
            one("group", "So after growth, what moved?", O(("out", "the output coefficients"), ("in", "H1's incoming weights"), ("both", "both")), "out", feedback={"in": "Those are frozen.", "both": "Only one of the two groups can move."}))


_add(Gate("m5_diff", "CC4-M5", "Output weights move, old inputs stay", "Compare the parameters before and after installing H2.", fields_for=_diff_fields, pass_message="Refit moves output coefficients; frozen incoming weights are bit-for-bit identical."))


def _first_rise(run) -> int:
    v = [s["val_mse"] for s in run["snapshots"]]
    return next(i + 1 for i in range(len(v) - 1) if v[i + 1] > v[i])


def _replay_fields(card):
    k = K()
    return (num("n", "Snapshots in a run grown to six units (including the baseline)", len(k.sn), tol=0.01), num("rise", "The first snapshot whose validation MSE is higher than the one before", _first_rise(k.run), tol=0.01),
            num("cx", "Complexity at three units", k.sn[3]["complexity"], tol=0.01, fb=_hint("Complexity = output coefficients + every installed unit's incoming weights and bias.")))


_add(Gate("m5_replay", "CC4-M5", "Replay the growth", "Grow to a chosen maximum and step through the snapshots (topology, metrics and coefficients stay in sync).", fields_for=_replay_fields, pass_message="Each snapshot is a complete, replayable model."))
_add(Gate("m5_cascade", "CC4-M5", "Cascade versus a fixed hidden layer",
          "In a fixed hidden layer every unit reads only the input; in a cascade a unit also reads earlier units.",
          (num("fan3", "Incoming weights of the third cascade unit H3", 3, tol=0.01, fb=_hint("It reads x, H1 and H2.")), num("fan_fixed", "Incoming weights of any unit in a fixed one-input hidden layer", 1, tol=0.01),
           many("true", "Which statements are correct?", O(("depth", "a cascade's later units can compose earlier features"), ("indep", "units in a fixed hidden layer do not read each other"), ("same", "the two designs are identical"), ("fanin", "cascade fan-in grows with every installed unit")), {"depth", "indep", "fanin"},
                feedback={"same": "They differ in what a unit may read."})),
          pass_message="A cascade builds depth and fan-in as it grows."))

# =============================================================================== Mission 6 ======================================================================


def _m6_compare_fields(card):
    k = K()
    return (num("base", "Baseline validation MSE", k.sn[0]["val_mse"], tol=0.002), num("best", "Number of hidden units at the best-validation snapshot", k.run["best_index"], tol=0.01), one("low", "The snapshot with the LOWEST training MSE is…", O(("first", "the baseline"), ("last", "the largest model"), ("best", "the best-validation snapshot")), "last", feedback={"best": "Training MSE keeps falling as units are added.", "first": "It is the highest."}))


_add(Gate("m6_compare", "CC4-M6", "Baseline and grown snapshots", "Read the growth dashboard: training MSE, validation MSE and the star marking the best validation checkpoint.", fields_for=_m6_compare_fields, pass_message="The lowest training error and the lowest validation error are different snapshots."))


def _settings_fields(card):
    g = lambda **c: cap_free_run(c["max_units"], c["patience"], c["error_target"])["stop_reason"]               # noqa: E731
    return (one("r1", "max units 2, patience 6, target 0 stops because…", STOP_OPTS, g(max_units=2, patience=6, error_target=0.0)), one("r2", "max units 6, patience 1, target 0 stops because…", STOP_OPTS, g(max_units=6, patience=1, error_target=0.0)),
            one("r3", "max units 6, patience 6, validation target 0.1 stops because…", STOP_OPTS, g(max_units=6, patience=6, error_target=0.1)))


_add(Gate("m6_settings", "CC4-M6", "Choose the stopping settings", "Try the controls (error target, maximum units, patience), then predict three configurations.", fields_for=_settings_fields, hints=("Check each rule in order: target, maximum, then patience.",),
          pass_message="Each stopping rule is a real, separately testable condition."))


def _patience_fields(card):
    r = cap_free_run(6, 2, 0.0)
    return (num("best", "Units at the best checkpoint", r["best_index"], tol=0.01), num("stop", "Units installed when it stopped", r["snapshots"][-1]["units"], tol=0.01), one("why", "It stopped because…", STOP_OPTS, r["stop_reason"]))


_add(Gate("m6_patience", "CC4-M6", "Patience-based stopping", "With maximum 6 units, patience 2 and target 0: watch the timeline and read the best checkpoint and the stop.", fields_for=_patience_fields, pass_message="Patience stops growth after validation fails to improve for two installs."))


def _gap_fields(card):
    k = K()
    return (num("tr", "Training MSE at six units", k.sn[6]["train_mse"], tol=0.002), num("va", "Validation MSE at six units", k.sn[6]["val_mse"], tol=0.002),
            one("read", "Training error near zero but validation higher than at three units means…", O(("no", "we cannot conclude it generalises better"), ("yes", "it is the best model")), "no", feedback={"yes": "Low training loss alone is insufficient evidence."}))


_add(Gate("m6_gap", "CC4-M6", "Training down, validation up", "This is a genuine run from the same engine (no stored illustration): inspect snapshots 3 through 6.", fields_for=_gap_fields, pass_message="Falling training error is not evidence of better generalisation."))


def _cx_fields(card):
    k = K()
    return (num("cx", "Complexity at the best checkpoint", k.sn[k.run["best_index"]]["complexity"], tol=0.01), num("cx6", "Complexity at six units", k.sn[6]["complexity"], tol=0.01),
            one("meaning", "Complexity counts…", O(("all", "output coefficients plus every frozen incoming weight and bias"), ("hid", "just the number of hidden units")), "all", feedback={"hid": "Fan-in grows in a cascade, so the unit count understates it."}))


_add(Gate("m6_complexity", "CC4-M6", "Complexity versus fit", "Read the complexity/error plot. Complexity here is explicit: output coefficients + every frozen incoming parameter.", fields_for=_cx_fields, pass_message="Complexity grows faster than the unit count in a cascade."))


def _rerun_fields(card):
    r = cap_free_run(6, 3, 0.0)
    return (one("why", "With max 6, patience 3, target 0 growth stops because…", STOP_OPTS, r["stop_reason"]), num("units", "Units when it stops", r["snapshots"][-1]["units"], tol=0.01), num("best", "Units at the best checkpoint", r["best_index"], tol=0.01))


_add(Gate("m6_rerun", "CC4-M6", "Change a setting and rerun", "Change patience or the maximum and rerun; every run is recomputed (nothing is cached across settings). Then predict this configuration.", fields_for=_rerun_fields, pass_message="A new setting gives a new deterministic trace."))
SELECT_LIMIT = 0.10


def _select_fields(card):
    k = K()
    ok = [s for s in k.sn if s["val_mse"] <= SELECT_LIMIT]
    best = min(ok, key=lambda s: (s["complexity"], s["index"]))
    return (one("pick", f"The simplest snapshot whose validation MSE is ≤ {SELECT_LIMIT}", tuple((str(s["index"]), f"{s['units']} unit{'s' if s['units'] != 1 else ''}") for s in k.sn), str(best["index"]), feedback={str(s["index"]): "Check both constraints in the table: validation limit first, then lowest complexity." for s in k.sn}),
            one("why", "Because…", O(("c", "it meets the validation limit with the fewest parameters"), ("t", "it has the lowest training MSE")), "c", feedback={"t": "Training MSE is not a selection criterion here."}))


_add(Gate("m6_select", "CC4-M6", "Select a model by constraints", f"Constraint: validation MSE ≤ {SELECT_LIMIT}; among models that satisfy it, prefer the lowest complexity. Compare the actual snapshots.", fields_for=_select_fields, pass_message="Select by stated constraints, not by training error."))
_add(Gate("m6_claim", "CC4-M6", "Does growth guarantee the best model?",
          "A teammate says: \"it keeps adding useful units, so the final model is the smallest and generalises best.\"",
          (many("true", "Which statements are justified by your runs?", O(("train", "training MSE never rises after a refit"), ("min", "growth finds the smallest possible model"), ("gen", "the final model generalises best"), ("stop", "stopping rules are needed")), {"train", "stop"},
                feedback={"min": "Nothing minimises size; units are added greedily.", "gen": "In the six-unit run validation error was lower at three units."}),
           one("rule", "The best checkpoint is chosen by…", O(("val", "the lowest validation MSE"), ("tr", "the lowest training MSE")), "val")),
          pass_message="Growth is greedy: bigger is not automatically better."))

# =============================================================================== Mission 7 ======================================================================


def _const_fields(card):
    k = K()
    c = M.constant_candidate(k.B, k.D)
    t = M.trial_install(k.B, k.D, c)
    return (num("score", "Score of the constant candidate", c["score"], tol=0.001), one("inst", "Should it be installed?", O(("no", "no - choose 'do not install'"), ("yes", "yes, it is free")), "no", feedback={"yes": "A constant column duplicates the intercept: it adds nothing."}),
            one("rank", "Forcing it into Φ makes the matrix…", O(("def", "rank-deficient (a redundant column)"), ("full", "full rank")), "def" if t["rank_deficient"] else "full"))


_add(Gate("m7_constant", "CC4-M7", "A constant candidate", "A candidate with zero incoming weight outputs the same value for every row.", fields_for=_const_fields, pass_message="No variation means no covariance: S = 0."))


def _dup_fields(card):
    k = K()
    c = M.duplicate_candidate(k.win[0], k.B, k.D)
    cos = abs(M.centred_cosine(c["train_activation"], k.win[0]["train_activation"]))
    return (num("cos", "|cosine| of the centred activations of the winner and its near-duplicate", cos, tol=0.003), one("both", "Installing both…", O(("little", "adds little new information (a redundant unit)"), ("lots", "doubles the useful information")), "little", feedback={"lots": "Their activations are almost identical."}),
            num("score", "Score of the near-duplicate", c["score"], tol=0.005))


_add(Gate("m7_duplicate", "CC4-M7", "Near-duplicate candidates", "The pool often contains candidates that are almost the same feature. Compare the winner with a slightly nudged copy.", fields_for=_dup_fields, pass_message="Near-identical scores can hide the same feature twice."))


def _gains_fields(card):
    t = K().trial1
    return (num("train", "Training improvement from installing the stage-1 winner", t["train_improvement"], tol=0.001), num("val", "Validation change (after − before)", t["val_change"], tol=0.002), one("read", "This shows a high score can come with…", O(("worse", "a small training gain and worse validation error"), ("better", "a guaranteed validation gain")), "worse", feedback={"better": "Look at the sign of the validation change."}))


_add(Gate("m7_gains", "CC4-M7", "High score, little benefit", "Compare score, training improvement and validation change for the stage-1 winner.", fields_for=_gains_fields, pass_message="Score, training improvement and validation change are three different quantities."))
_PARAMS = O(("H1.w0", "H1 weight on x"), ("H1.b", "H1 bias"), ("H2.w0", "H2 weight on x"), ("H2.w1", "H2 weight on H1"), ("H2.b", "H2 bias"))
BUG = ("H1", 1, 0.0)                                                                       # (unit, index (== len(w) means the bias), the corrupted value)


def bug_models() -> tuple[dict, dict]:
    k = K()
    stored = k.sn[2]["model"]
    return M.edit_in_clone(stored, k.D, *BUG), stored


def _bug_fields(card):
    bad, stored = bug_models()
    d = M.frozen_diff(bad, stored)
    pid = d[0]["unit"] + "." + (d[0]["param"].replace("[", "").replace("]", "") if d[0]["param"] != "b" else "b")
    return (one("param", "The parameter that no longer matches the stored snapshot", _PARAMS, pid, feedback={p: "Compare the current and stored parameter tables." for p, _ in _PARAMS}), num("stored", "Its stored value", d[0]["stored"], tol=0.02),
            one("fix", "The correct repair is…", O(("restore", "restore the stored snapshot (frozen weights) and refit the outputs"), ("edit", "edit the weight back by hand"), ("ignore", "ignore it")), "restore", feedback={"edit": "Frozen weights are never edited; restore the stored snapshot.", "ignore": "A mutated frozen weight breaks the invariant."}))


_add(Gate("m7_frozen", "CC4-M7", "Find the frozen-weight mutation", "A corrupted copy of the 2-unit model is compared with its stored snapshot. Find the changed parameter, then repair it.", fields_for=_bug_fields, pass_message="Frozen parameters must equal the stored snapshot."))


def _noise_fields(card):
    nz = S.build_dataset(S.NOISE_ID)
    b = M.fit_baseline(nz)
    return (one("row", "The corrupted training label is row", tuple((f"r{i:02d}", f"r{i:02d}  (x = {nz['x'][i]:+.1f})") for i in (6, 8, 10, 12, 14)), f"r{S.NOISE_FLIP_ROW:02d}", feedback={f"r{i:02d}": "Compare the noisy dataset with the canonical targets row by row." for i in (6, 8, 10, 12, 14)}),
            num("b0", "The baseline's β₀ on the noisy data", b["beta"][0], tol=0.002), one("canon", "Were the canonical rows edited?", O(("no", "no - this is a separate, named variant"), ("yes", "yes")), "no"),
            one("kind", "This is best called…", O(("label", "a label-noise (single corrupted label) scenario"), ("outlier", "a feature outlier")), "label", feedback={"outlier": "The input x is normal; the target label is wrong."}))


_add(Gate("m7_noise", "CC4-M7", "A label-noise variant", "A separate variant corrupts one training label (target 0 → 1) at x = 0.0. The canonical data are untouched.", fields_for=_noise_fields, pass_message="Label noise changes the fit and can mislead growth."))


def _stopping_fields(card):
    k = K()
    s = cap_free_run(S.STRICT["max_units"], S.STRICT["patience"], S.STRICT["error_target"])
    p = cap_free_run(S.PERMISSIVE["max_units"], S.PERMISSIVE["patience"], S.PERMISSIVE["error_target"])
    return (num("sb", "Best-checkpoint units under the strict rule (patience 1)", s["best_index"], tol=0.01), num("pb", "Best-checkpoint units under the permissive rule (patience 6, up to 6 units)", p["best_index"], tol=0.01),
            one("early", "The strict rule…", O(("early", "stopped before the best snapshot was reached"), ("ok", "stopped exactly at the best")), "early"))


_add(Gate("m7_stopping", "CC4-M7", "Strict versus permissive stopping", "Compare the two growth timelines on the canonical data.", fields_for=_stopping_fields, pass_message="Too strict stops early; too permissive wastes complexity."))


def _repair_fields(card):
    return (Field(id="max_units", label="Maximum units", kind="number", answer=0.0, tol=0, wrong="Choose a whole number from 0 to 6."), Field(id="patience", label="Patience", kind="number", answer=0.0, tol=0, wrong="Choose 1 to 6."),
            Field(id="error_target", label="Validation-MSE target", kind="number", answer=0.0, tol=0, wrong="Choose a target between 0 and 0.3."))


def _repair_custom(answers: dict, card: Card | None) -> dict:
    try:
        cfg = M.GrowthConfig(max_units=int(float(answers["max_units"])), patience=int(float(answers["patience"])), error_target=float(answers["error_target"])).validate()
    except (KeyError, TypeError, ValueError) as e:
        return {"ok": False, "fields": {}, "messages": [] if isinstance(e, KeyError) else [f"Those settings are not valid: {e}"]}
    run = cap_free_run(cfg.max_units, cfg.patience, round(cfg.error_target, 6))
    best = run["snapshots"][run["best_index"]]
    fields = {k: {"state": OK, "message": ""} for k in ("max_units", "patience", "error_target")}
    if best["val_mse"] > 0.10:
        return {"ok": False, "fields": fields, "messages": [f"With your settings the best checkpoint's validation MSE is {best['val_mse']:.4f}, not yet ≤ 0.10: the flawed configuration is not repaired."]}
    if best["units"] > 4:
        return {"ok": False, "fields": fields, "messages": ["The best checkpoint uses more than 4 hidden units - repair the configuration so a smaller model reaches the target."]}
    return {"ok": True, "fields": fields}


@lru_cache(maxsize=64)
def cap_free_run(max_units: int, patience: int, target: float) -> dict:
    return M.grow(S.build_dataset(), None, M.GrowthConfig(max_units=max_units, patience=patience, error_target=target))


_add(Gate("m7_repair", "CC4-M7", "Repair a flawed configuration",
          "A teammate's run used max units = 6, patience = 1 and target = 0.3: it stops at the baseline because the target is already met. Choose settings so that the best checkpoint of the canonical growth has validation MSE ≤ 0.10 with at most 4 hidden units.",
          fields_for=_repair_fields, custom=_repair_custom, hints=("Look at which stopping rule fired in the teammate's run; two settings were wrong.",), pass_message="A configuration that reaches the stated target with a small model."))
_add(Gate("m7_limits", "CC4-M7", "Limits of the teaching optimiser and of the family",
          "Be precise about what this teaching variant and Cascade-Correlation in general can and cannot do.",
          (many("opt", "About the bounded coordinate search", O(("miss", "it can miss a better candidate"), ("qp", "it is not the historical gradient-ascent / Quickprop procedure"), ("best", "it always finds the best possible candidate")), {"miss", "qp"}, feedback={"best": "Bounded local search carries no such guarantee."}),
           many("fam", "About cascade growth", O(("deep", "it can become deep with high fan-in"), ("red", "it can install redundant or low-value units"), ("self", "it always stops at the best size by itself")), {"deep", "red"}, feedback={"self": "Stopping criteria are a design choice and matter."}),
           one("data", "About the evidence", O(("syn", "the data are synthetic and tiny, so results do not establish real-world performance"), ("real", "the results prove real-world performance")), "syn")),
          pass_message="Limits stated for the teaching optimiser, the cascade family and the evidence."))

# =============================================================================== Mission 8 ======================================================================
_CAP_POS = ("-0.8", "-0.6", "-0.4", "0.4", "0.6", "0.8")


def _req_fields(card):
    cap = S.build_dataset(S.CAPSTONE_ID)
    pos = {f"{cap['x'][i]:.1f}" for i in cap["train"] if cap["t"][i]}
    return (any_choice("hyp", "Initial hypothesis: on this shifted variant the linear baseline's training MSE will be…", O(("lower", "lower than on the canonical bench"), ("same", "about the same"), ("higher", "higher"))),
            one("shift", "The shifted variant moves both positive windows…", O(("right", "to the right by 0.1"), ("left", "to the left by 0.1"), ("wider", "wider")), "right"),
            many("pos", "Training rows with target 1 in the shifted variant (x values)", tuple((v, v) for v in _CAP_POS), pos, feedback={"-0.8": "Check the shifted band edges: −0.7 to −0.4.", "0.4": "The second band is now 0.5 to 0.8."}))


_add(Gate("m8_request", "CC4-M8", "Receive the shifted bench", "A second bench has the same grid and split, but both positive windows moved by +0.1: [−0.7, −0.4] and [0.5, 0.8]. Record a hypothesis, then identify the new positives.", fields_for=_req_fields,
          pass_message="Hypothesis saved; the shifted variant is a separate named dataset."))


def _config_fields(card):
    return (Field(id="max_units", label="Maximum units", kind="number", answer=0.0, wrong="Choose 0 to 6."), Field(id="patience", label="Patience", kind="number", answer=0.0, wrong="Choose 1 to 6."),
            Field(id="error_target", label="Validation-MSE target", kind="number", answer=0.0, wrong="Choose 0 to 0.3."),
            any_choice("why", "My main reason for these settings", O(("budget", "a small complexity budget"), ("val", "stop when validation stops improving"), ("target", "reach a validation target"), ("explore", "explore the whole growth trace"))))


def _config_custom(answers: dict, card: Card | None) -> dict:
    try:
        M.GrowthConfig(max_units=int(float(answers["max_units"])), patience=int(float(answers["patience"])), error_target=float(answers["error_target"])).validate()
    except (KeyError, TypeError, ValueError) as e:
        return {"ok": False, "fields": {}, "messages": [] if isinstance(e, KeyError) else [f"Those settings are not valid: {e}"]}
    return {"ok": True, "fields": {k: {"state": OK, "message": ""} for k in ("max_units", "patience", "error_target")}}


_add(Gate("m8_config", "CC4-M8", "Configure bounded growth", "Choose the growth limits. Every setting is bounded; the run is deterministic.", fields_for=_config_fields, custom=_config_custom, pass_message="Configuration saved (bounded and deterministic)."))


def _cbase_fields(card):
    b = cap_base()
    D = S.build_dataset(S.CAPSTONE_ID)
    return (num("b1", "β₁ of the baseline on the shifted data", b["beta"][1], tol=0.002), one("flip", "Compared with the canonical baseline the slope sign…", O(("flip", "has flipped"), ("same", "is the same")), "flip", feedback={"same": "The windows moved right, so the training positives tilt the other way."}),
            num("val", "Baseline validation MSE", M.mse(b, D, "val"), tol=0.002))


_add(Gate("m8_baseline", "CC4-M8", "Fit the baseline and predict residual structure", "Fit the zero-hidden-unit baseline on the shifted data (training rows only).", fields_for=_cbase_fields, pass_message="Same form, new data, a different line."))


def _grow_fields(card):
    r = cap_for(card)
    return (num("units", "Hidden units installed in your run", r["snapshots"][-1]["units"], tol=0.01), num("best", "Units at the best checkpoint", r["best_index"], tol=0.01),
            num("first", "Covariance score of the first installed unit", r["snapshots"][1]["candidate_score"] if len(r["snapshots"]) > 1 else 0.0, tol=0.005), one("why", "Your run stopped because…", STOP_OPTS, r["stop_reason"]))


_add(Gate("m8_growth", "CC4-M8", "Run the candidate auditions and growth", "Run your configuration. Read the score history, the installed IDs and the frozen record.", fields_for=_grow_fields, pass_message="Growth trace recorded."))


def _ccompare_fields(card):
    r = cap_for(card)
    b = r["snapshots"][r["best_index"]]
    base = r["snapshots"][0]
    return (num("tr", "Training MSE at your best checkpoint", b["train_mse"], tol=0.002), num("va", "Validation MSE at your best checkpoint", b["val_mse"], tol=0.002), num("gain", "Validation improvement over the baseline (baseline − best)", base["val_mse"] - b["val_mse"], tol=0.002))


_add(Gate("m8_compare", "CC4-M8", "Compare with the baseline on held-out rows", "Compare the baseline and your best checkpoint on training and validation rows.", fields_for=_ccompare_fields, pass_message="Training and held-out results compared."))


def _climit_row(card) -> str:
    r = cap_for(card)
    best = r["snapshots"][r["best_index"]]["model"]
    D = S.build_dataset(S.CAPSTONE_ID)
    rs = [x for x in M.rows(best, D) if x["split"] == "val"]
    return max(rs, key=lambda x: (round(abs(x["residual"]), 9), x["id"]))["id"]


def _climit_fields(card):
    D = S.build_dataset(S.CAPSTONE_ID)
    opts = tuple((D["ids"][i], f"{D['ids'][i]}  (x = {D['x'][i]:+.1f})") for i in D["val"])
    return (one("row", "The validation row where your best checkpoint is least accurate (largest |residual|)", opts, _climit_row(card), feedback={i: "Compute |t − score| for each validation row; the largest wins." for i, _ in opts}),
            one("caveat", "An accurate caveat", O(("syn", "the data are synthetic and tiny; this is not evidence of real-world performance"), ("prob", "the score is a probability of a real fault")), "syn", feedback={"prob": "Scores are least-squares outputs, not probabilities."}))


_add(Gate("m8_limit", "CC4-M8", "A remaining limitation", "Identify where your best checkpoint is still least accurate on held-out rows.", fields_for=_climit_fields, pass_message="A specific, evidence-based limitation."))


def _just_fields(card):
    r = cap_for(card)
    return (one("decision", "My decision", O(("stop_best", "stop at the best-validation checkpoint"), ("stop_simple", "stop at a simpler checkpoint that is almost as good"), ("extend", "extend growth and test again")), frozenset({"stop_best", "stop_simple", "extend"})),
            one("snap", "The checkpoint I choose", tuple((str(s["index"]), f"{s['units']} unit{'s' if s['units'] != 1 else ''}") for s in r["snapshots"]), frozenset(str(s["index"]) for s in r["snapshots"])),
            any_choice("basis", "My main evidence", O(("val", "validation MSE across snapshots"), ("cx", "complexity versus validation MSE"), ("stop", "the stopping reason"))))


def _just_custom(answers: dict, card: Card | None) -> dict:
    r = cap_for(card)
    sn, dec = r["snapshots"], answers.get("decision")
    try:
        snap = sn[int(answers.get("snap"))]
    except (TypeError, ValueError, IndexError):
        return {"ok": False, "fields": {}, "messages": []}
    best = sn[r["best_index"]]
    if dec == "stop_best":
        ok = snap["index"] == best["index"]
        msg = "The best-validation checkpoint is the one with the lowest validation MSE in your run."
    elif dec == "stop_simple":
        ok = snap["complexity"] < best["complexity"] and snap["val_mse"] <= best["val_mse"] + 0.01 + 1e-12
        msg = "A simpler checkpoint is defensible only if it has lower complexity and its validation MSE is within 0.01 of the best."
    elif dec == "extend":
        ok = r["stop_reason"] == "max_units" and r["best_index"] == len(sn) - 1 and snap["index"] == r["best_index"]
        msg = "Extending is defensible only if growth was cut off by the maximum while the last snapshot was still the best."
    else:
        return {"ok": False, "fields": {}, "messages": []}
    return {"ok": True, "fields": {}} if ok else {"ok": False, "fields": {"snap": {"state": WRONG, "message": msg}}, "messages": []}


_add(Gate("m8_justify", "CC4-M8", "Justify stopping or the next experiment", "Choose a decision and the checkpoint that goes with it. More than one decision can be defensible if the trace and constraints support it.", fields_for=_just_fields, custom=_just_custom,
          hints=("Match the decision to your run's best checkpoint, its complexity and why it stopped.",), pass_message="A decision supported by your own growth trace."))


def _commit_custom(answers: dict, card: Card | None) -> dict:
    from components.cognitive_computing import cc4_journal as J                          # local import: the journal module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    if fails:
        return {"ok": False, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)]}
    return {"ok": True}


_add(Gate("m8_commit", "CC4-M8", "Review and commit the Cascade Growth Journal", "Everything in the dossier is recomputed from your inputs. Confirm what you reviewed, then commit.",
          (many("review", "I reviewed…", O(("data", "the dataset and split"), ("search", "the search settings and candidate history"), ("model", "the installed topology and frozen parameters"), ("limits", "the limitation and decision")), {"data", "search", "model", "limits"}, wrong="Review every part before confirming.", lo=4, hi=4),
           one("stored", "When this journal is loaded again…", O(("recompute", "the models and checks are recomputed from my inputs; a stored 'validated' flag is ignored"), ("trust", "the saved flags are trusted")), "recompute", feedback={"trust": "The journal never trusts a stored flag."})),
          custom=_commit_custom, pass_message="Journal committed."))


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
