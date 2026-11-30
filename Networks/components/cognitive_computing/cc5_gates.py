"""Structured assessment gates for Cognitive Computing Arc 5 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback, staged hints, worked path) plus a
pure checker. Answer keys are computed here from the production engine (and, in tests, cross-checked against the independent oracle), lazily and once, and stay server-side: the
mission YAML only names a view; the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and never contain the correct value.
`STAGES` is the single map from every instructional stage to its lab view and gate."""

from __future__ import annotations

import math
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing.cclab_gates import (OK, WRONG, Field, GateSet, O, any_choice, f4, hint, many, match, num, one)

G = GateSet("CC5")
GATES = G.gates
gate_fields = G.fields
check_gate = G.check
TOL = 0.002
BENCH = {"w": 0.2, "b": 0.4}                      # Mission 1's hand-set bench model: yhat = 0.4 + 0.2 x
B_FIX = 0.5                                        # Mission 2's loss curve fixes the bias at 0.5 and varies the weight


# --- shared canonical quantities (lazy; every one comes from the engine) ---------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def K() -> SimpleNamespace:
    D, N = S.build_dataset(), S.build_dataset(S.NOISY_ID)
    xtr, ttr = M.split_xy(D, "train")
    pred = [BENCH["w"] * x + BENCH["b"] for x in D["x"]]
    rows = {D["ids"][i]: {"id": D["ids"][i], "x": D["x"][i], "t": D["t"][i], "yhat": pred[i], "e": pred[i] - D["t"][i], "loss": 0.5 * (pred[i] - D["t"][i]) ** 2} for i in range(S.N_ROWS)}
    k = SimpleNamespace(D=D, N=N, xtr=xtr, ttr=ttr, rows=rows, bp=M.backprop_trace(M.bp_params(), S.BP["x"], S.BP["t"]), worked=M.linear_step(**{k_: S.WORKED[k_] for k_ in ("w", "b", "x", "t", "eta")}))
    return k


@lru_cache(maxsize=32)
def run_for(name: str) -> dict:
    r = S.RUNS[name]
    return M.train(S.build_dataset(r["dataset"]), {x: r[x] for x in ("width", "lr", "epochs", "seed")})


@lru_cache(maxsize=64)
def cap_run(width: int, lr: float, epochs: int) -> dict:
    return M.train(S.build_dataset(S.NOISY_ID), {"width": width, "lr": lr, "epochs": epochs, "seed": S.SEED_DEFAULT})


def cap_cfg(card: dict | None) -> dict:
    """The capstone settings the learner validated (width, rate, epochs); defaults until they have, so later keys are always defined."""
    ev = (card or {}).get("gate_evidence") or {}

    def val(gid: str, fid: str, default):
        return ((ev.get(gid) or {}).get("answers") or {}).get(fid, default)
    try:
        c = {"width": int(round(float(val("m8_model", "width", S.WIDTH_DEFAULT)))), "lr": round(float(val("m8_rate", "lr", S.LR_DEFAULT)), 6), "epochs": int(round(float(val("m8_run", "epochs", S.EPOCHS_DEFAULT))))}
        M.TrainConfig(width=c["width"], lr=c["lr"], epochs=c["epochs"]).validate()
    except (TypeError, ValueError):
        c = {"width": S.WIDTH_DEFAULT, "lr": S.LR_DEFAULT, "epochs": S.EPOCHS_DEFAULT}
    return c


def cap_for(card: dict | None) -> dict:
    c = cap_cfg(card)
    return cap_run(c["width"], c["lr"], c["epochs"])


@lru_cache(maxsize=1)
def cap_baseline() -> dict:
    """The scalar linear baseline fitted by least squares on the TRAINING rows of the noisy bench (same split as the network)."""
    N = S.build_dataset(S.NOISY_ID)
    xs, ts = M.split_xy(N, "train")
    xv, tv = M.split_xy(N, "val")
    A = np.vstack([xs, np.ones(len(xs))]).T
    w, b = (float(v) for v in np.linalg.lstsq(A, np.asarray(ts), rcond=None)[0])
    return {"w": w, "b": b, "train_loss": M.linear_loss(w, b, xs, ts), "val_loss": M.linear_loss(w, b, xv, tv)}


def bounded(fid: str, label: str, lo: float, hi: float, integer: bool = False, unit: str = "") -> Field:
    """A free choice inside a declared range: any value in [lo, hi] is accepted; there is no answer key, only the bounds (and, if `integer`, whole numbers)."""
    return Field(id=fid, label=label, kind="number", answer=(lo + hi) / 2.0, tol=(hi - lo) / 2.0, wrong=f"Choose a value between {lo:g} and {hi:g}" + (" (a whole number)." if integer else "."), unit=unit)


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


def _rid(i: int) -> str:
    return S.ROW_IDS[i]


def _ids(rows) -> tuple:
    return tuple((r["id"], f"{r['id']}  (x = {r['x']:+.2f})") for r in rows)


# =================================================================================== Mission 1 · Error Radar ===================================================================
def _m1_residual_fields(card):
    r = K().rows["r2"]
    return (num("yhat", "Prediction ŷ at x = −0.5", r["yhat"], fb=hint("ŷ = 0.4 + 0.2·x.")), num("e", "Residual e = ŷ − t", r["e"], fb=hint("Prediction minus target, in that order; the sign matters.")),
            one("meaning", "A positive e means the prediction is…", O(("above", "above the target"), ("below", "below the target"), ("equal", "equal to the target")), "above",
                feedback={"below": "e = ŷ − t is positive when ŷ is the larger number.", "equal": "Equal values give e = 0."}),
            num("e_flip", "The same miss written with the opposite convention, e′ = t − ŷ", -r["e"], fb=hint("Only the sign changes, never the size.")))


G.add("m1_residual", "CC5-M1", "Target, prediction, residual",
      "The bench model predicts ŷ = 0.4 + 0.2x. Row r2 has x = −0.5 and target t = 0.17. This course writes the residual as e = ŷ − t.", fields_for=_m1_residual_fields,
      hints=("Substitute x into the line first; then subtract the target.",), worked="ŷ = 0.4 + 0.2(−0.5) = 0.30; e = 0.30 − 0.17 = +0.13; the other convention gives −0.13.",
      pass_message="e = ŷ − t = +0.13: the prediction sits above the target. The size of a miss does not depend on the sign convention; the direction label does.")


def _m1_rowloss_fields(card):
    r = K().rows
    ls = [r[i]["loss"] for i in ("r0", "r4", "r8")]
    return (num("loss_r0", "Per-row loss ½e² for r0 (x = −1.0)", ls[0], tol=0.0005, fb=hint("First e = ŷ − t, then ½e².")), num("mean3", "Mean half-squared loss over r0, r4 and r8", sum(ls) / 3, tol=0.0005,
            fb=hint("Add the three per-row losses and divide by 3.")), one("worst", "Which of the three rows contributes most?", tuple((i, i) for i in ("r0", "r4", "r8")), "r0"))


G.add("m1_rowloss", "CC5-M1", "One miss or many?", "Rows r0 (x = −1.0, t = 0.58), r4 (x = 0.0, t = 0.58) and r8 (x = 1.0, t = 0.58) with ŷ = 0.4 + 0.2x. Work one row, then aggregate.",
      fields_for=_m1_rowloss_fields, hints=("r0: ŷ = 0.20, e = −0.38. Square it, halve it.",), worked="ℓ(r0) = ½(0.20 − 0.58)² = 0.0722; ℓ(r4) = 0.0162; ℓ(r8) = 0.0002; mean = 0.0295.",
      pass_message="One row's loss and the batch score are different numbers: the batch score is the mean of the per-row losses.")

G.add("m1_shape", "CC5-M1", "Square or absolute?", "Compare how a squared loss and an absolute loss grow when a residual goes from 0.1 to 0.4 (four times larger).",
      (num("ratio_sq", "Squared loss of e = 0.4 divided by squared loss of e = 0.1", 16.0, tol=0.05, fb=hint("(0.4/0.1)² for squared losses.")), num("ratio_abs", "Absolute loss ratio |0.4| / |0.1|", 4.0, tol=0.05),
       one("heavier", "Which loss punishes one large miss more heavily, relative to several small misses?", O(("sq", "squared error"), ("abs", "absolute error"), ("same", "they treat it the same")), "sq",
           feedback={"abs": "Absolute loss grows in proportion to the miss; squared loss grows faster.", "same": "The ratios you just computed differ."})),
      worked="Squared: (0.4/0.1)² = 16. Absolute: 0.4/0.1 = 4.", pass_message="Squaring makes a miss four times larger cost sixteen times more, so large misses dominate the score.")


def _m1_halfsq_fields(card):
    return (num("e", "Residual e = ŷ − t for ŷ = 0.7, t = 0.3", 0.4), num("loss", "Loss L = ½e²", 0.08, tol=0.001, fb=hint("Square e, then take half.")),
            one("half", "Why is there a ½ in front?", O(("deriv", "so the derivative with respect to ŷ is exactly ŷ − t"), ("prob", "so the loss is a probability"), ("avg", "because there are two parameters")), "deriv",
                feedback={"prob": "The loss is not a probability.", "avg": "The ½ is unrelated to the number of parameters."}))


G.add("m1_halfsq", "CC5-M1", "Build half-squared loss", "Substitute into L = ½(ŷ − t)² for a prediction ŷ = 0.7 and a target t = 0.3.", fields_for=_m1_halfsq_fields,
      worked="e = 0.7 − 0.3 = 0.4; L = ½(0.4)² = 0.08.", pass_message="L = 0.08 in squared target units; the ½ is only a convenience that makes d L / d ŷ = ŷ − t.")


def _m1_batch_fields(card):
    r = K().rows
    ls = [r[i]["loss"] for i in ("r1", "r4", "r7")]
    return (num("l1", "ℓ(r1), x = −0.75", ls[0], tol=0.0005), num("l4", "ℓ(r4), x = 0.0", ls[1], tol=0.0005), num("l7", "ℓ(r7), x = 0.75", ls[2], tol=0.0005),
            num("mean", "Batch score: mean of the three", sum(ls) / 3, tol=0.0005, fb=hint("Divide the sum by the number of rows, N = 3.")),
            one("n", "The 1/(2N) in the batch loss uses N =", O(("rows", "the number of rows averaged"), ("params", "the number of parameters"), ("epochs", "the number of epochs")), "rows"))


G.add("m1_batch", "CC5-M1", "Batch score", "Rows r1 (x = −0.75, t = 0.3232), r4 (x = 0.0, t = 0.58) and r7 (x = 0.75, t = 0.6768) with ŷ = 0.4 + 0.2x. The batch loss is L = (1/(2N))Σ(ŷ − t)².",
      fields_for=_m1_batch_fields, worked="ŷ = 0.25, 0.40, 0.55; e = −0.0732, −0.18, −0.1268; ℓ = 0.00268, 0.0162, 0.00804; mean = 0.00897.",
      pass_message="Batch loss = mean of the per-row half-squared errors; N counts the rows in the batch.")

_CLAIMS = (("c1", "“A loss of 0.04 means the model is 4% wrong.”"), ("c2", "“On the same rows, a lower mean half-squared loss means a smaller average squared miss.”"),
           ("c3", "“A loss of 0.08 means the model is 92% confident.”"), ("c4", "“The loss is measured in squared units of the target.”"))
G.add("m1_notprob", "CC5-M1", "Loss is not a probability", "Sort each claim about a regression loss. A claim is supported only if the numbers and the definition justify it.",
      (match("claims", "Is each claim supported?", _CLAIMS, O(("yes", "supported"), ("no", "not supported")), {"c1": "no", "c2": "yes", "c3": "no", "c4": "yes"},
             feedback={("c1", "yes"): "A loss is not a percentage of anything.", ("c3", "yes"): "A regression output has no confidence attached to the loss.", ("c2", "no"): "Comparing two losses on the same rows is exactly what the loss is for.",
                       ("c4", "no"): "Squaring the residual squares its units too."}),),
      pass_message="Regression loss is a comparison tool in squared target units - never a probability or a confidence.")


def _m1_clue_fields(card):
    return (one("b_dir", "Raising the bias b by 0.1 moves every prediction…", O(("up", "up by 0.1"), ("down", "down by 0.1"), ("tilt", "tilts the line")), "up", feedback={"tilt": "A bias is added to every prediction equally."}),
            num("w_left", "Raising the weight w by 0.1 changes the prediction at x = −1 by", -0.1, tol=0.005, fb=hint("Change in ŷ = Δw · x.")),
            num("w_right", "…and at x = +1 by", 0.1, tol=0.005))


G.add("m1_clue", "CC5-M1", "Take the first clue", "Predict before you drag the dials: ŷ = w·x + b with w = 0.2 and b = 0.4. No training yet.", fields_for=_m1_clue_fields,
      worked="ŷ changes by Δb for every x; it changes by Δw·x, which is negative on the left and positive on the right.", pass_message="Each parameter moves the prediction in its own way - gradient descent will pick the direction that lowers the loss.")


# =================================================================================== Mission 2 · The Slope of a Mistake ========================================================
def _L(w: float, b: float = B_FIX) -> float:
    k = K()
    return M.linear_loss(w, b, k.xtr, k.ttr)


def _g(w: float, b: float = B_FIX) -> tuple[float, float]:
    k = K()
    return M.linear_gradient(w, b, k.xtr, k.ttr)


G.add("m2_secant", "CC5-M2", "A curve has a slope", "With the bias fixed at b = 0.5, the training loss L(w) is a curve in w. Read the rise over the run between w = 0.2 and w = 0.5.",
      (num("slope", "Secant slope [L(0.5) − L(0.2)] / 0.3", (_L(0.5) - _L(0.2)) / 0.3, tol=0.005, fb=hint("Read L at both points from the curve, subtract, divide by 0.3.")),
       one("sign", "A positive slope means that, between these points, L…", O(("rises", "rises as w increases"), ("falls", "falls as w increases"), ("flat", "stays flat")), "rises", feedback={"falls": "Rise over run is positive when the curve goes up to the right."})),
      worked="The engine's loss values at w = 0.2 and w = 0.5, then (L₂ − L₁)/(0.5 − 0.2).", pass_message="A secant slope is rise over run between two points.")


def _tangent_fields(card):
    est = {h: (_L(0.6 + h) - _L(0.6)) / h for h in (0.4, 0.2, 0.1, 0.02)}
    return (num("est_02", "Forward-difference slope at w = 0.6 with h = 0.2", est[0.2], tol=0.005), one("closest", "Which probe distance h gives the estimate closest to the true local slope?", tuple((str(h), f"h = {h}") for h in (0.4, 0.2, 0.1, 0.02)), "0.02",
            feedback={"0.4": "A wide probe measures the average slope over a wide stretch of the curve.", "0.2": "Compare the four estimates with the slope of the tangent.", "0.1": "Compare the four estimates with the slope of the tangent."}),
            one("kind", "A finite difference is…", O(("approx", "an approximation that improves as h shrinks"), ("exact", "always exactly the derivative"), ("random", "a random guess")), "approx", feedback={"exact": "Only for a straight line; here the curve bends."}))


G.add("m2_tangent", "CC5-M2", "Derivative as local change", "At w = 0.6 compare forward differences [L(w + h) − L(w)]/h for four probe distances with the tangent slope.", fields_for=_tangent_fields,
      worked="Estimates for h = 0.4, 0.2, 0.1, 0.02 approach the tangent slope as h shrinks.", pass_message="The derivative is the limit of the secant slope as the probe distance goes to zero.")


def _sign_fields(card):
    return (num("g_hi", "dL/dw at w = 0.9", _g(0.9)[0], tol=0.005, fb=hint("Use the gradient arrow in the plot; sign first, then size.")), num("g_lo", "dL/dw at w = −0.3", _g(-0.3)[0], tol=0.005),
            one("down", "At w = 0.9 the locally downhill direction is…", O(("dec", "decrease w"), ("inc", "increase w")), "dec", feedback={"inc": "A positive slope means L increases as w increases; downhill is the other way."}))


G.add("m2_sign", "CC5-M2", "Sign tells direction", "Move the weight a little left and right and read the gradient dL/dw of the training loss (bias fixed at 0.5).", fields_for=_sign_fields,
      worked="The loss is a parabola with its minimum near w = 0.1; the gradient is positive to its right and negative to its left.", pass_message="Gradient descent moves against the sign of the gradient.")


def _flat_fields(card):
    return (num("g", "dL/dw at w = 0.12", _g(0.12)[0], tol=0.005), one("claim", "A tiny gradient tells you…", O(("local", "the curve is nearly flat here (a stationary point of this slice); it does not by itself prove a global minimum"),
            ("global", "this is certainly the global minimum"), ("bad", "the model is useless")), "local", feedback={"global": "A flat patch can be a minimum, a maximum or a plateau, and the curve only shows one slice.", "bad": "A small gradient is about slope, not quality."}))


G.add("m2_flat", "CC5-M2", "A flat patch", "Slide the probe through the flat region near the bottom of the curve.", fields_for=_flat_fields, pass_message="Small gradient = nearly flat locally. It is evidence about slope, not a guarantee about the global minimum.")


def _central_fields(card):
    h = 0.1
    fwd, cen = (_L(0.6 + h) - _L(0.6)) / h, (_L(0.6 + h) - _L(0.6 - h)) / (2 * h)
    return (num("fwd", "Forward difference at w = 0.6, h = 0.1", fwd, tol=0.003), num("cen", "Central difference [L(w + h) − L(w − h)] / (2h), h = 0.1", cen, tol=0.003, fb=hint("Probe both sides of w by the same h.")),
            one("better", "Which estimate is closer to the analytic slope for this parabola?", O(("central", "the central difference"), ("forward", "the forward difference")), "central", feedback={"forward": "Its error is first order in h."}))


G.add("m2_central", "CC5-M2", "Central difference check", "Use h = 0.1 at w = 0.6 and compare the one-sided and two-sided probes with the analytic slope.", fields_for=_central_fields,
      worked="Forward: [L(0.7) − L(0.6)]/0.1; central: [L(0.7) − L(0.5)]/0.2.", pass_message="A symmetric probe cancels the first-order error; it is exact for a parabola.")

G.add("m2_deriv", "CC5-M2", "Derivative of half-square", "For L = ½(ŷ − t)² the derivative with respect to the prediction is dL/dŷ = ŷ − t. Evaluate it at ŷ = 0.8 with t = 0.3.",
      (num("d", "dL/dŷ", 0.5), one("sign", "Its sign means that increasing ŷ would…", O(("worse", "increase the loss"), ("better", "decrease the loss")), "worse", feedback={"better": "A positive derivative means L rises with ŷ."}),
       num("d_at_target", "dL/dŷ when ŷ = t", 0.0, tol=0.001)), worked="d/dŷ ½(ŷ − t)² = ½·2·(ŷ − t)·1 = ŷ − t = 0.8 − 0.3 = 0.5.", pass_message="dL/dŷ = ŷ − t: positive above the target, negative below it, zero at it.")


def _gradmap_fields(card):
    gw, gb = _g(0.6, 0.9)
    return (num("gw", "∂L/∂w at (w, b) = (0.6, 0.9)", gw, tol=0.005), num("gb", "∂L/∂b at (w, b) = (0.6, 0.9)", gb, tol=0.005, fb=hint("∂L/∂b is the mean residual.")),
            one("descent", "The descent step changes (w, b) by signs…", O(("mm", "w down, b down"), ("mp", "w down, b up"), ("pm", "w up, b down"), ("pp", "w up, b up")), "mm", feedback={"pp": "Descent subtracts the gradient.", "pm": "Check each partial derivative's sign.", "mp": "Check each partial derivative's sign."}))


G.add("m2_gradmap", "CC5-M2", "Gradient map", "On the two-parameter loss surface (training rows, linear model ŷ = wx + b) compute the gradient at one point and choose the descent direction.", fields_for=_gradmap_fields,
      worked="∂L/∂w = mean(e·x), ∂L/∂b = mean(e), with e = ŷ − t on the five training rows.", pass_message="The gradient is a vector of partial derivatives; descent moves opposite to it.")


@lru_cache(maxsize=1)
def _precision() -> dict:
    """Error of forward and central differences against the analytic slope of the one-hidden-unit fixture's loss in W, for several h."""
    fx = S.BP
    f = lambda W: M.total_loss({"W": [W], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}, [fx["x"]], [fx["t"]])        # noqa: E731
    exact = M.backprop_trace(M.bp_params(), fx["x"], fx["t"])["d_W"]
    out = {}
    for h in (1e-1, 1e-3, 1e-5, 1e-8, 1e-13):
        out[h] = {"central": abs(M.central_difference(f, fx["W"], h) - exact), "forward": abs(M.forward_difference(f, fx["W"], h) - exact)}
    return {"exact": exact, "errors": out, "best": min(out, key=lambda h: out[h]["central"])}


def _report_fields(card):
    p = _precision()
    return (one("h", "Which step h gives the smallest central-difference error here?", tuple((str(h), f"h = {h:g}") for h in p["errors"]), str(p["best"]),
                feedback={str(h): "Compare the error column for every h: it falls, then rounding error takes over." for h in p["errors"]}),
            one("why", "Why does the error grow again for a tiny h?", O(("round", "subtracting two nearly equal numbers loses digits (rounding error)"), ("math", "the derivative itself changes"), ("seed", "the random seed changes")), "round",
                feedback={"math": "The derivative is fixed; the arithmetic is what degrades.", "seed": "Nothing random is involved."}))


G.add("m2_report", "CC5-M2", "Slope report", "Estimate ∂L/∂W for the one-hidden-unit fixture with central differences and inspect the error for different h. This is a diagnostic: the model uses the analytic gradient.",
      fields_for=_report_fields, pass_message="Central differences check a gradient; truncation error shrinks with h until rounding error takes over.")


# =================================================================================== Mission 3 · Chain of Responsibility =======================================================
def _bp() -> dict:
    return K().bp


def _m3_graph_fields(card):
    b = _bp()
    return (num("z", "z = W·x + b", b["z"]), num("h", "h = tanh(z)", b["h"], fb=hint("tanh of the pre-activation.")), num("yhat", "ŷ = V·h + c", b["yhat"]))


G.add("m3_graph", "CC5-M3", "Draw the computation", "One sample x = 1.5 enters a one-hidden-unit network with W = 0.5, b = 0.1, V = 0.8, c = 0.2. Follow x → z → h → ŷ → L and fill in the forward values.",
      fields_for=_m3_graph_fields, worked="z = 0.5·1.5 + 0.1 = 0.85; h = tanh(0.85) = 0.6911; ŷ = 0.8·0.6911 + 0.2 = 0.7529.", pass_message="The forward pass builds the chain; each node's value is needed later by the backward pass.")


def _m3_local_fields(card):
    b = _bp()
    return (num("dy_dh", "∂ŷ/∂h", S.BP["V"]), num("dh_dz", "∂h/∂z = 1 − h²", b["tanh_prime"], fb=hint("The derivative of tanh uses the value of h you already have.")), num("dz_dW", "∂z/∂W", S.BP["x"]))


G.add("m3_local", "CC5-M3", "Local responsibility", "Each edge of the graph has a local derivative. Fill in the three local sensitivities of this network (units: change in the later node per unit change in the earlier one).",
      fields_for=_m3_local_fields, worked="∂ŷ/∂h = V = 0.8; ∂h/∂z = 1 − 0.6911² = 0.5224; ∂z/∂W = x = 1.5.", pass_message="Local derivatives only describe one step; the chain rule multiplies them along a path.")


def _m3_path_fields(card):
    b = _bp()
    return (num("dy_dz", "∂ŷ/∂z = ∂ŷ/∂h · ∂h/∂z", S.BP["V"] * b["tanh_prime"], fb=hint("Multiply the two local derivatives you just found.")),
            one("meaning", "∂ŷ/∂z is…", O(("per_z", "the change in the output per unit change in the pre-activation"), ("per_w", "the change in the output per unit change in W"), ("loss", "the loss itself")), "per_z",
                feedback={"per_w": "W is not involved until the next link of the chain.", "loss": "It is a derivative, not a value."}))


G.add("m3_path", "CC5-M3", "Multiply along a path", "Apply the chain rule through two functions: z → h → ŷ.", fields_for=_m3_path_fields, pass_message="Chain rule: the derivative of a composition is the product of the local derivatives, with matching units.")


def _act_fields(card):
    return (num("tanh_z", "tanh′(z) at z = 2.5", 1 - math.tanh(2.5) ** 2, tol=0.0005, fb=hint("1 − tanh(z)².")), num("sig_z", "σ′(z) = σ(z)(1 − σ(z)) at z = 1.5", M.sigmoid_deriv(1.5), tol=0.001),
            one("sat", "At z = 2.5 a tanh unit is nearly saturated, so gradients flowing through it are…", O(("tiny", "tiny"), ("huge", "huge"), ("same", "unchanged")), "tiny", feedback={"huge": "The derivative of tanh falls toward 0 at large |z|.", "same": "Compare the two derivative values."}))


G.add("m3_activation", "CC5-M3", "Activation changes the trail", "Compare the tanh and sigmoid derivatives as the pre-activation moves.", fields_for=_act_fields, worked="tanh′(2.5) = 1 − 0.98661² ≈ 0.0133; σ′(1.5) = 0.8176 · 0.1824 ≈ 0.1491.",
      pass_message="Saturation shrinks the local derivative; every shrunken factor shrinks the whole chain.")


def _outdelta_fields(card):
    b = _bp()
    return (num("dL_dy", "∂L/∂ŷ = ŷ − t (N = 1)", b["d_yhat"], fb=hint("Prediction minus target; the target here is 0.1.")), num("dL_dc", "∂L/∂c", b["d_c"], fb=hint("ŷ depends on c with slope 1.")),
            one("lin", "Why is ∂ŷ/∂z_out = 1?", O(("linear", "the output unit is linear"), ("tanh", "the output unit is tanh"), ("zero", "the bias is zero")), "linear", feedback={"tanh": "The output of this network is a plain weighted sum."}))


G.add("m3_outdelta", "CC5-M3", "Follow the output error", "Start at the loss: L = ½(ŷ − t)² with t = 0.1 for the same sample. Propagate into the linear output.", fields_for=_outdelta_fields,
      worked="∂L/∂ŷ = 0.7529 − 0.1 = 0.6529; ∂ŷ/∂c = 1 so ∂L/∂c = 0.6529.", pass_message="The output delta is the first factor of every gradient in the network.")


def _hid_fields(card):
    b = _bp()
    return (num("h", "Hidden activation h", b["h"]), num("yhat", "Output ŷ", b["yhat"]), num("dL_dW", "∂L/∂W = ∂L/∂ŷ · V · (1 − h²) · x", b["d_W"], fb=hint("Four factors: output delta, V, tanh′, then x.")))


G.add("m3_hidden", "CC5-M3", "One hidden unit", "Set x = 1.5, W = 0.5, b = 0.1, V = 0.8, c = 0.2, t = 0.1 and expand every formula to reach the gradient for the input weight.", fields_for=_hid_fields,
      worked="0.6529 · 0.8 · 0.5224 · 1.5 = 0.4093.", pass_message="∂L/∂W = (ŷ − t)·V·(1 − h²)·x: four local factors multiplied along the path.")

_SH = S.SHARED
G.add("m3_shared", "CC5-M3", "Two paths meet", "A value u feeds two branches: s = u·p + u·q with u = 1.5, p = 2.0, q = −0.5. A node that feeds several paths receives the SUM of the path contributions.",
      (num("p1", "Contribution through the first branch ∂s/∂u|₁", _SH["p"]), num("p2", "Contribution through the second branch ∂s/∂u|₂", _SH["q"]), num("total", "Total ∂s/∂u", _SH["p"] + _SH["q"], fb=hint("Add the contributions; do not pick one.")),
       one("rule", "The rule for a node used twice is…", O(("sum", "sum the path contributions"), ("last", "use only the last path"), ("mult", "multiply the paths together")), "sum", feedback={"last": "Every path carries part of the sensitivity.", "mult": "Different paths add; links within one path multiply."})),
      pass_message="Branches add, links multiply - the same rule makes shared weights collect gradients from every use.")


def _m3_check_fields(card):
    b = _bp()
    return (num("f1", "Factor 1: ∂L/∂ŷ", b["d_yhat"]), num("f2", "Factor 2: ∂ŷ/∂h", S.BP["V"]), num("f3", "Factor 3: ∂h/∂z", b["tanh_prime"]), num("f4", "Factor 4: ∂z/∂W", S.BP["x"]), num("total", "Product ∂L/∂W", b["d_W"]))


G.add("m3_checkpoint", "CC5-M3", "Chain rule checkpoint", "Rebuild the three-link derivative trail for this network from scratch: list every local factor, then multiply.", fields_for=_m3_check_fields,
      pass_message="No shortcut needed: write the factors, multiply, and the gradient follows.")


# =================================================================================== Mission 4 · One Careful Step ==============================================================
W_ = S.WORKED


def _rule_fields(card):
    return (one("dir", "With ∂L/∂w = −1.0 the update w′ = w − η·∂L/∂w moves w…", O(("up", "up (increases)"), ("down", "down (decreases)")), "up", feedback={"down": "Subtracting a negative number adds."}),
            num("w_new", "w′ for w = 0.2, ∂L/∂w = −1.0, η = 0.05", 0.2 - 0.05 * -1.0, fb=hint("w′ = 0.2 − 0.05 × (−1.0).")))


G.add("m4_rule", "CC5-M4", "The update rule", "Use θ′ = θ − η·g. Preview the step before committing: a negative gradient and a positive one point in opposite directions.", fields_for=_rule_fields, pass_message="The minus sign sends the parameter downhill: negative gradient → increase, positive gradient → decrease.")


def _m4_worked_fields(card):
    s = K().worked
    return (num("yhat", "Prediction ŷ", s["yhat"]), num("e", "Error e = ŷ − t", s["e"]), num("loss", "Loss ½e²", s["loss"], tol=0.001), num("d_w", "∂L/∂w = e·x", s["d_w"]), num("d_b", "∂L/∂b = e", s["d_b"]),
            num("w2", "Updated w′", s["w2"]), num("b2", "Updated b′", s["b2"]), num("yhat2", "New prediction ŷ′", s["yhat2"]), num("loss2", "New loss ½e′²", s["loss2"], tol=0.001))


G.add("m4_worked", "CC5-M4", "Work the one-weight example", "One sample x = 2, target t = 1, model ŷ = wx + b, start w = 0.2, b = 0.1, half-squared error, η = 0.1. Enter every intermediate value (N = 1).",
      fields_for=_m4_worked_fields, hints=("Go in order: prediction, error, loss, the two derivatives, the two updates, then re-evaluate.",),
      worked="ŷ = 0.5; e = −0.5; L = 0.125; ∂L/∂w = −1.0, ∂L/∂b = −0.5; w′ = 0.3, b′ = 0.15; ŷ′ = 0.75; L′ = 0.03125.",
      pass_message="One careful step: L fell from 0.125 to 0.03125 on this sample. It does not prove every later step - or validation error - will improve.")


def _tiny_fields(card):
    f = M.contraction_factor(0.01)
    return (num("factor", "Error multiplier per step, 1 − η(x² + 1), for η = 0.01", f, tol=0.001), num("e6", "Error e after 6 steps", -0.5 * f ** 6, tol=0.01), num("n_half", "Steps for the error to halve", math.ceil(math.log(0.5) / math.log(f)), tol=0.6, fb=hint("Solve factor^n = 0.5.")),
            one("diag", "The evidence points to…", O(("under", "a learning rate that is too small for the budget"), ("over", "overshooting"), ("bug", "a corrupted gradient")), "under", feedback={"over": "The error keeps its sign and shrinks slowly.", "bug": "The loss does fall; it is just slow."}))


G.add("m4_tiny", "CC5-M4", "Learning rate too tiny", "Run the single-sample problem from the worked example with η = 0.01 and watch the error. For this linear model the error is multiplied by 1 − η(x² + 1) every step.",
      fields_for=_tiny_fields, worked="1 − 0.01·5 = 0.95; e₆ = −0.5·0.95⁶ = −0.3675; n = ln 0.5 / ln 0.95 ≈ 13.5 → 14.", pass_message="A tiny η is safe but slow: progress per step is proportional to η.")


def _large_fields(card):
    f = M.contraction_factor(S.WORKED_BIG_ETA)
    return (num("factor", "Multiplier per step for η = 0.8", f, tol=0.01), num("e3", "Error after 3 steps", -0.5 * f ** 3, tol=0.05), num("eta_crit", "The largest stable η is 2/(x² + 1) =", 2.0 / 5.0, tol=0.005),
            one("diag", "Each step now…", O(("over", "overshoots the minimum and lands farther away on the other side"), ("slow", "creeps toward the minimum"), ("exact", "lands exactly on the minimum")), "over", feedback={"slow": "The multiplier has magnitude above 1.", "exact": "That happens only when the multiplier is 0."}))


G.add("m4_large", "CC5-M4", "Learning rate too large", "Replay the same problem with η = 0.8 (outside the capstone trainer's range - a what-if sandbox).", fields_for=_large_fields,
      worked="1 − 0.8·5 = −3; e₃ = −0.5·(−3)³ = 13.5; stability needs |1 − 5η| < 1, i.e. η < 0.4.", pass_message="Overshoot is not 'any large η': it depends on the curvature (here x² + 1). Past 2/curvature the steps diverge.")


def _surface_fields(card):
    k = K()
    p = M.descent_path(0.8, -0.5, 0.2, 1, k.xtr, k.ttr)
    return (num("gw", "∂L/∂w at (0.8, −0.5)", p[0]["gw"], tol=0.005), num("gb", "∂L/∂b at (0.8, −0.5)", p[0]["gb"], tol=0.005), num("w1", "w after one step, η = 0.2", p[1]["w"], tol=0.005), num("b1", "b after one step, η = 0.2", p[1]["b"], tol=0.005))


G.add("m4_surface", "CC5-M4", "Two parameters, one surface", "On the training-row loss surface (ŷ = wx + b), start at (w, b) = (0.8, −0.5). Predict the next bounded step with η = 0.2.", fields_for=_surface_fields,
      pass_message="Each step uses the gradient at the current point; the path bends toward the bottom of the bowl.")


def _mom_fields(card):
    k = K()
    p = M.momentum_path(0.8, -0.5, S.MOMENTUM["eta"], S.MOMENTUM["mu"], 2, k.xtr, k.ttr)
    return (num("v1w", "Velocity v_w after the first update", p[1]["vw"], tol=0.002), num("v2w", "Velocity v_w after the second update", p[2]["vw"], tol=0.002), one("what", "Momentum differs from plain descent because it…", O(("state", "keeps a running direction (velocity) as extra state"), ("sign", "flips the gradient sign"), ("rate", "just multiplies η")), "state", feedback={"sign": "The sign convention is unchanged.", "rate": "The update now depends on past gradients, not only the current one."}))


G.add("m4_momentum", "CC5-M4", "Momentum preview", "Heavy-ball update: v ← μv − η·g, then θ ← θ + v, with μ = 0.9 and η = 0.05 from (0.8, −0.5). A conceptual preview only.", fields_for=_mom_fields,
      worked="v₁ = 0.9·0 − 0.05·g₀; v₂ = 0.9·v₁ − 0.05·g₁.", pass_message="Momentum adds a velocity state: the update remembers earlier gradients.")


def _clip_fields(card):
    v, thr = S.CLIP_VECTOR, S.CLIP_THRESHOLD
    norm = math.hypot(*v)
    s = thr / norm
    return (num("norm", "Gradient norm ‖g‖ for g = (3, 4)", norm), num("cx", "Clipped first component for threshold 2", v[0] * s), num("cy", "Clipped second component", v[1] * s),
            one("effect", "Clipping…", O(("dir", "keeps the direction but shrinks the length, so the update differs from the unclipped one"), ("none", "does not change the update"), ("sign", "reverses the direction")), "dir", feedback={"none": "The step is shorter after clipping.", "sign": "Scaling by a positive number keeps the direction."}))


G.add("m4_clip", "CC5-M4", "Clip the step", "Global-norm clipping rescales a gradient whose length exceeds a threshold. Clip g = (3, 4) to norm 2.", fields_for=_clip_fields, worked="‖g‖ = 5; scale = 2/5 = 0.4; clipped = (1.2, 1.6).",
      pass_message="Clipping is a safety control: same direction, bounded length - and therefore a different update.")


def _choose_rates() -> dict:
    out = {}
    for eta in S.RATE_SET:
        p = M.sandbox_path(eta, S.SANDBOX_STEPS)
        out[eta] = abs(p[-1]["e"])
    return out


def _choose_fields(card):
    r = _choose_rates()
    ok = {str(e) for e, v in r.items() if v < 0.05}
    fastest = min(r, key=lambda e: r[e])
    opts = tuple((str(e), f"η = {e}") for e in S.RATE_SET)
    return (many("ok", "Rates whose error is below 0.05 after 12 steps", opts, ok, wrong="Compare the error column after 12 steps with 0.05."),
            one("fast", "The fastest of these rates over 12 steps is…", opts, str(fastest), feedback={str(e): "Compare the 12-step errors." for e in S.RATE_SET}))


G.add("m4_choose", "CC5-M4", "Choose a step", "Compare five rates on the single-sample problem: speed, stability and the final error. Choose the supported range, not a universal 'best' number.", fields_for=_choose_fields,
      pass_message="A supported range, not one magic value: too small is slow, too large is unstable, and the best rate depends on the problem's curvature.")


# =================================================================================== Mission 5 · Send the Signal Backward ======================================================
def _p2() -> dict:
    fx = S.BP2
    return {"W": [fx["W"]], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}


@lru_cache(maxsize=1)
def bp2() -> dict:
    fx = S.BP2
    t = M.backprop_trace(_p2(), fx["x"], fx["t"])
    g = M.gradients(_p2(), [fx["x"]], [fx["t"]])
    new = M.apply_step(_p2(), g, fx["eta"])
    return {**t, "g": g, "new": new, "loss_new": M.data_loss(new, [fx["x"]], [fx["t"]])}


T5 = 0.001
G.add("m5_hidden", "CC5-M5", "Hidden means hidden state", "A tiny network: x = −1.0, W = 0.7, b = −0.2, V = −0.6, c = 0.3, target t = 0.5. Fill in the forward values.",
      (num("z", "Pre-activation z = W·x + b", bp2()["z"], tol=T5), num("h", "Hidden activation h = tanh(z)", bp2()["h"], tol=T5), num("yhat", "Output ŷ = V·h + c", bp2()["yhat"], tol=T5)),
      worked="z = 0.7(−1) − 0.2 = −0.9; h = tanh(−0.9) = −0.7163; ŷ = −0.6(−0.7163) + 0.3 = 0.7298.", pass_message="The forward values are the cache the backward pass reuses.")
G.add("m5_outdelta", "CC5-M5", "Output delta", "Calculate the signal at the output, then the two gradients that touch it directly.",
      (num("d_yhat", "∂L/∂ŷ = ŷ − t", bp2()["d_yhat"], tol=T5), num("d_V", "∂L/∂V = (∂L/∂ŷ)·h", bp2()["d_V"], tol=T5, fb=hint("Multiply the output delta by the hidden activation, sign included.")),
       num("d_c", "∂L/∂c", bp2()["d_c"], tol=T5)), worked="0.7298 − 0.5 = 0.2298; ×(−0.7163) = −0.1646; ∂L/∂c = 0.2298.", pass_message="The output delta is ŷ − t; the output weight's gradient also carries the hidden activation.")
G.add("m5_hiddendelta", "CC5-M5", "Hidden delta", "Send the output error back through V and through the tanh derivative.",
      (num("d_h", "∂L/∂h = (∂L/∂ŷ)·V", bp2()["d_h"], tol=T5, fb=hint("The downstream weight V scales the error as it travels back.")), num("prime", "tanh′(z) = 1 − h²", bp2()["tanh_prime"], tol=T5), num("delta", "Hidden delta δ = ∂L/∂h · tanh′(z)", bp2()["delta"], tol=T5)),
      worked="0.2298·(−0.6) = −0.1379; 1 − 0.7163² = 0.4869; δ = −0.0671.", pass_message="δ = (output delta)·V·tanh′: the error reaches the hidden unit already weighted by V.")
G.add("m5_gradV", "CC5-M5", "Gradient for V", "Pick the factor order for the hidden-to-output weight and evaluate it (the output bias c was handled in the previous stage).",
      (num("d_V", "∂L/∂V", bp2()["d_V"], tol=T5), one("order", "∂L/∂V is the output delta times…", O(("h", "the hidden activation h"), ("x", "the input x"), ("v", "V itself")), "h", feedback={"x": "x multiplies the hidden delta for the input weights.", "v": "V is the parameter being differentiated."}),
       ), pass_message="A weight's gradient is the delta at its output times the value at its input.")
G.add("m5_gradW", "CC5-M5", "Gradient for W", "Use the hidden delta and the input to get the input-side gradients.",
      (num("d_W", "∂L/∂W = δ·x", bp2()["d_W"], tol=T5, fb=hint("Hidden delta times the input x.")), num("d_b", "∂L/∂b = δ", bp2()["d_bh"], tol=T5),
       one("why", "x = −1.0 flips the sign of ∂L/∂W relative to δ because…", O(("input", "∂z/∂W = x, which is negative here"), ("tanh", "tanh′ is negative"), ("loss", "the loss is negative")), "input", feedback={"tanh": "tanh′ is never negative.", "loss": "A half-squared loss is never negative."})),
      pass_message="Input-side gradients are δ times the input (for W) or δ alone (for the bias).")


def _upd_fields(card):
    n = bp2()["new"]
    return (num("W", "New W", n["W"][0], tol=T5), num("bh", "New b", n["bh"][0], tol=T5), num("V", "New V", n["V"][0], tol=T5), num("c", "New c", n["c"], tol=T5),
            one("loss", "After the update the sample's loss is…", O(("lower", "lower than before"), ("higher", "higher than before")), "lower" if bp2()["loss_new"] < bp2()["loss"] else "higher"))


G.add("m5_update", "CC5-M5", "Update every weight", "Apply θ′ = θ − η·g to all four parameters with η = 0.1 and the gradients you just found.", fields_for=_upd_fields,
      worked="W′ = 0.7 − 0.1(0.0671); b′ = −0.2 − 0.1(−0.0671); V′ = −0.6 − 0.1(−0.1646); c′ = 0.3 − 0.1(0.2298).", pass_message="One simultaneous step on every parameter lowered this sample's loss (it need not for every sample or step).")


@lru_cache(maxsize=1)
def oracle_table() -> dict:
    from components.cognitive_computing import cc5_reference as R
    fx = S.BP2
    ref = R.ref_backprop_fixture(fx["x"], fx["t"], fx["W"], fx["bh"], fx["V"], fx["c"])
    g = bp2()["g"]
    eng = {"dW": g["W"][0], "dbh": g["bh"][0], "dV": g["V"][0], "dc": g["c"]}
    refv = {"dW": ref["d_W"], "dbh": ref["d_bh"], "dV": ref["d_V"], "dc": ref["d_c"]}
    buggy = dict(eng, dW=eng["dW"] + 0.05)                          # the deliberately faulty run: one gradient off by 0.05
    return {"ref": refv, "run_a": eng, "run_b": buggy, "max_a": max(abs(eng[k] - refv[k]) for k in eng), "max_b": max(abs(buggy[k] - refv[k]) for k in eng)}


G.add("m5_oracle", "CC5-M5", "Oracle versus engine", "An independent scalar calculation (the oracle) and two runs of the engine are compared row by row. Rounding differences near 1e-12 are expected; anything much larger is a defect.",
      (one("bad_run", "Which run disagrees with the oracle beyond rounding?", O(("a", "run A"), ("b", "run B"), ("both", "both"), ("neither", "neither")), "b", feedback={"a": "Check the largest absolute difference of each run.", "both": "One run is within rounding.", "neither": "One column differs by far more than rounding."}),
       one("param", "Which gradient is wrong in that run?", O(("dW", "∂L/∂W"), ("dbh", "∂L/∂b"), ("dV", "∂L/∂V"), ("dc", "∂L/∂c")), "dW"),
       one("tol", "A sensible tolerance for this comparison is…", O(("tiny", "around 1e-9: far above rounding, far below a bug"), ("zero", "exactly 0"), ("big", "0.1")), "tiny", feedback={"zero": "Floating-point rounding makes exact equality unrealistic.", "big": "That would hide a real defect."})),
      pass_message="A trusted oracle plus a stated tolerance turns 'the numbers look right' into a test.")

_PATHS = (("V", "output weight V"), ("c", "output bias c"), ("W", "input weight W"), ("b", "hidden bias b"))
G.add("m5_explain", "CC5-M5", "Explain the trail", "Count the local factors multiplied to reach each parameter's gradient (the output delta counts as one).",
      (match("factors", "How many local factors for each parameter?", _PATHS, O(("1", "1"), ("2", "2"), ("3", "3"), ("4", "4")), {"V": "2", "c": "1", "W": "4", "b": "3"},
             feedback={("W", "2"): "∂L/∂W passes through V and the tanh derivative as well as the output delta and the input.", ("c", "2"): "The output bias touches the output directly."}),
       one("why", "Downstream weights appear in upstream gradients because…", O(("path", "the error reaches an earlier parameter only by travelling back through the later weights"), ("mem", "the network remembers them"), ("rand", "of the random seed")), "path",
           feedback={"mem": "This is a feed-forward network with no memory.", "rand": "Nothing random is involved."})), pass_message="Cause and effect run along the path: the further upstream a parameter, the more factors its gradient carries.")


# =================================================================================== Mission 6 · The Training-Room Detective ====================================================
def _h(run: dict, e: int, key: str) -> float:
    return run["history"][e][key]


def _pair_fields(card):
    r = run_for("memoriser")
    last = r["final_epoch"]
    return (num("gap", "Generalisation gap (validation − training loss) at the last epoch", _h(r, last, "val_loss") - _h(r, last, "train_loss"), tol=0.002, fb=hint("Read both curves at the final epoch and subtract.")),
            one("verdict", "Run B (wide network, noisy data, 400 epochs) shows…", O(("over", "overfitting: training loss low, validation loss high"), ("under", "underfitting"), ("ok", "a healthy fit")), "over", feedback={"under": "Training loss is very low.", "ok": "The validation curve has turned upward."}))


G.add("m6_pair", "CC5-M6", "Read the curve pair", "Three recorded runs share the same split. Study run B's training and validation curves.", fields_for=_pair_fields,
      worked="Gap = validation loss − training loss at epoch 400.", pass_message="Training loss alone cannot reveal overfitting; the gap between the two curves can.")


def _ckpt_fields(card):
    r = run_for("memoriser")
    return (num("epoch", "Epoch with the lowest validation loss for run B", r["best_epoch"], tol=0.5, fb=hint("Move the cursor to the bottom of the validation curve.")), num("val", "Validation loss at that epoch", _h(r, r["best_epoch"], "val_loss"), tol=0.0005),
            one("final", "Is the final epoch the best checkpoint?", O(("no", "no - an earlier epoch is better on validation"), ("yes", "yes - training longer always helps")), "no", feedback={"yes": "Validation loss rose after its minimum."}))


G.add("m6_checkpoint", "CC5-M6", "Best checkpoint is not last", "Move the checkpoint cursor along run B's learning curve and record where validation loss is lowest.", fields_for=_ckpt_fields,
      pass_message="Keep the checkpoint with the best validation loss, not the last one.")


def _over_fields(card):
    r = run_for("memoriser")
    return (num("tr_final", "Training loss at epoch 400", _h(r, 400, "train_loss"), tol=0.0005), num("va_final", "Validation loss at epoch 400", _h(r, 400, "val_loss"), tol=0.002),
            one("trend", "From the best epoch to epoch 400 the validation loss…", O(("rises", "rises while training loss keeps falling"), ("falls", "keeps falling too")), "rises", feedback={"falls": "Compare its value at the checkpoint with its value at epoch 400."}))


G.add("m6_overfit", "CC5-M6", "Overfitting takes shape", "Run B uses a width-8 network on noisy training targets. Read the end of its curves.", fields_for=_over_fields, pass_message="The network eventually fits the noise in the training rows - and pays for it on rows it never trained on.")


def _reg_fields(card):
    d = S.build_dataset(S.NOISY_ID)
    r = M.train(d, {"width": 8, "lr": 0.2, "epochs": 400, "seed": S.SEED_DEFAULT, "l2": 0.01})
    last = r["history"][-1]
    return (num("data", "Data loss at epoch 400 with λ = 0.01", last["train_loss"], tol=0.001), num("total", "Total objective (data loss + penalty) at epoch 400", last["total_loss"], tol=0.001), num("pen", "Penalty term (λ/2)(ΣW² + ΣV²)", last["total_loss"] - last["train_loss"], tol=0.001),
            one("same", "The penalty is part of…", O(("obj", "the training objective, not of the data loss"), ("data", "the data loss only"), ("val", "the validation loss")), "obj", feedback={"data": "The data loss is the mean half-squared error; the penalty is added to it.", "val": "Validation loss is the plain data loss on held-out rows."}))


G.add("m6_regularise", "CC5-M6", "Regularisation preview", "Add a mild complexity penalty λ = 0.01 to run B and compare the objective's parts. This is a labelled teaching objective.", fields_for=_reg_fields,
      pass_message="Regularisation changes what is minimised - separate the data loss from the penalty when you report results.")

_SETS = (("a", "Set A: r0, r2, r4, r6, r8"), ("b", "Set B: r0, r2, r3, r4, r6, r8"), ("c", "Set C: all nine rows"))
G.add("m6_split", "CC5-M6", "Split before training", "Rows r0, r2, r4, r6, r8 are the training rows; r1, r3, r5, r7 are validation rows. Three gradient sets were proposed.",
      (one("valid", "Which set is a valid gradient set?", _SETS, "a", feedback={"b": "Look for a validation row in the set.", "c": "Validation rows must not feed the gradient."}),
       many("leaks", "Validation rows that leak into Set B", tuple((r, r) for r in ("r1", "r3", "r5", "r7")), {"r3"}, wrong="Compare Set B with the training rows one by one.")),
      pass_message="The gradient set contains training rows only; validation rows only evaluate.")


def _rules_fields(card):
    d = S.build_dataset(S.NOISY_ID)
    r = M.train(d, {"width": 8, "lr": 0.2, "epochs": 400, "seed": S.SEED_DEFAULT, "patience": 20})
    return (num("stop", "Stopping epoch with patience 20", r["stop_epoch"], tol=0.5), num("best", "Best checkpoint epoch", r["best_epoch"], tol=0.5),
            one("saved", "The model you keep is…", O(("best", "the parameters saved at the best checkpoint"), ("stop", "the parameters at the stopping epoch")), "best", feedback={"stop": "The stopping epoch is 20 epochs past the best one; those extra epochs did not help."}))


G.add("m6_rules", "CC5-M6", "Checkpoint rules", "Patience p stops training when validation loss has not improved for p epochs. Read the timeline of run B with p = 20.", fields_for=_rules_fields,
      pass_message="Stopping epoch ≠ best epoch: patience stops late, the checkpoint remembers the best.")


def _repro_fields(card):
    a = run_for("steady")
    b = M.train(S.build_dataset(), dict(width=3, lr=0.1, epochs=200, seed=S.SEED_DEFAULT))
    same = a["history"][-1]["val_loss"] == b["history"][-1]["val_loss"]
    return (many("fixed", "Which settings must you hold constant to reproduce a run?", O(("seed", "random seed"), ("width", "hidden width"), ("lr", "learning rate"), ("epochs", "epoch budget"), ("data", "dataset ID and split"), ("tab", "which browser tab is open")),
                 {"seed", "width", "lr", "epochs", "data"}, wrong="Reproducing needs every setting that changes the numbers - and nothing else."),
            one("same", "Re-running identical settings gives…", O(("same", "exactly the same curves"), ("diff", "different curves each time")), "same" if same else "diff", feedback={"diff": "Everything here is deterministic."}))


G.add("m6_repro", "CC5-M6", "Reproducible runs", "Repeat a fixed configuration, then change only the seed. Identify what a run fingerprint must record.", fields_for=_repro_fields,
      pass_message="A run is reproducible when its fingerprint (settings + data + seed) is recorded and the code is deterministic.")


def _verdict_fields(card):
    return (one("claim", "Which conclusion do the logs support?", (("a", "On this 4-row validation set, run B's lowest validation loss was at an early epoch; this single tiny split does not prove it generalises."),
                                                                  ("b", "Run B generalises perfectly because its training loss is almost zero."), ("c", "Run C is best because it never overfits."), ("d", "The validation loss is the probability of being right.")), "a",
                feedback={"b": "Near-zero training loss on five rows says little about unseen rows.", "c": "A model that fits too little is not 'best'.", "d": "A loss is not a probability."}),)


G.add("m6_verdict", "CC5-M6", "Training log verdict", "Summarise the evidence without overstating it.", fields_for=_verdict_fields, pass_message="Report what the split showed, name its size and refuse to claim more.")


# =================================================================================== Mission 7 · Three Bad Teachers ============================================================
def _flat_fields7(card):
    sat = M.sat_params()
    mags = M.gradient_magnitudes(sat, S.SATURATED["x"], S.SATURATED["t"])
    h = math.tanh(S.SATURATED["W"] * S.SATURATED["x"] + S.SATURATED["bh"])
    return (one("layer", "Which layer's gradient is near zero?", O(("hidden", "the hidden layer (W, b)"), ("output", "the output layer (V, c)")), "hidden" if mags["hidden layer (W, bh)"] < mags["output layer (V, c)"] else "output",
                feedback={"output": "The output weights still learn; compare the two bars."}), num("prime", "tanh′(z) of the saturated unit (z = 7)", 1 - h * h, tol=1e-5, fb=hint("1 − tanh(7)²: the unit's output is almost exactly 1.")),
            one("cause", "The most plausible cause is…", O(("sat", "tanh saturation: a huge pre-activation makes the local derivative ≈ 0"), ("lr", "a learning rate that is too large"), ("leak", "validation leakage")), "sat",
                feedback={"lr": "A too-large rate gives large or oscillating gradients, not vanishing ones.", "leak": "Leakage changes the data, not the derivative."}))


G.add("m7_flatline", "CC5-M7", "The flatline", "A network with a huge input weight (W = 6, b = 1) shows a flat loss. Inspect the gradient size per layer.", fields_for=_flat_fields7,
      pass_message="Saturated units pass back almost no gradient; the symptom is a flat loss with a healthy-looking output layer.")


def _osc_fields(card):
    p = M.sandbox_path(0.35, 6)
    flips = sum(1 for a, b in zip(p, p[1:]) if a["e"] * b["e"] < 0)
    return (num("flips", "Sign changes of the error over 6 steps with η = 0.35", flips, tol=0.1, fb=hint("Count how often e changes sign between consecutive steps.")), num("half_factor", "Multiplier per step if η is halved to 0.175", M.contraction_factor(0.175), tol=0.005),
            one("test", "A sensible next experiment is…", O(("lower", "rerun the same case with a lower η and compare the traces"), ("more", "add more epochs to the same η"), ("data", "change the dataset")), "lower", feedback={"more": "The oscillation will not fix itself.", "data": "Only one thing should change: the suspect."}))


G.add("m7_oscillator", "CC5-M7", "The oscillator", "Replay a loss trace whose error alternates in sign. The sandbox problem is the single-sample model from Mission 4.", fields_for=_osc_fields,
      pass_message="Alternating signs mean each step overshoots; change one thing (the rate) and rerun the same case.")


def _mem_fields(card):
    return (num("gap_b", "Run B's final generalisation gap", _h(run_for("memoriser"), 400, "val_loss") - _h(run_for("memoriser"), 400, "train_loss"), tol=0.002), num("gap_a", "Run A's final generalisation gap", _h(run_for("steady"), 200, "val_loss") - _h(run_for("steady"), 200, "train_loss"), tol=0.002),
            many("remedies", "Supported remedies for run B", O(("ckpt", "keep the best-validation checkpoint (or stop early)"), ("l2", "add a small complexity penalty"), ("width", "reduce the hidden width"), ("long", "train for more epochs")), {"ckpt", "l2", "width"},
                 feedback={"long": "More epochs deepen the overfit."}))


G.add("m7_memoriser", "CC5-M7", "The memoriser", "Compare two model cards: run A (steady) and run B (memoriser).", fields_for=_mem_fields, pass_message="A widening gap is the signature; checkpointing, a penalty and less capacity all address it.")

_EDGES = (("e1", "training rows → gradient step"), ("e2", "validation rows → gradient step"), ("e3", "validation rows → evaluation"), ("e4", "evaluation → checkpoint choice"))
G.add("m7_leaky", "CC5-M7", "The leaky split", "A pipeline diagram has four edges. One of them breaks the rule that validation rows must not shape the gradient.",
      (one("edge", "Which edge is invalid?", _EDGES, "e2", feedback={"e1": "Training rows are supposed to feed the gradient.", "e3": "Evaluating on validation rows is the point of holding them out.", "e4": "Choosing a checkpoint from the validation loss is the declared rule."}),
       one("cons", "What does the leak make the validation score?", O(("opt", "an optimistic estimate that cannot be trusted"), ("pess", "a pessimistic estimate"), ("exact", "exactly correct")), "opt", feedback={"pess": "The model has already seen those rows.", "exact": "No estimate on rows used for fitting is trustworthy."})),
      pass_message="Validation rows evaluate and choose checkpoints; they never feed a gradient.")


def _silent_fields(card):
    fx = S.BP2
    p = _p2()
    g = M.gradients(p, [fx["x"]], [fx["t"]])
    bad = M.apply_step(p, M.corrupt_gradient(g), fx["eta"])
    return (one("what", "Compared with the exact gradient, the corrupted one has…", O(("sign", "every component's sign flipped"), ("size", "the right signs, wrong sizes"), ("same", "the same values")), "sign", feedback={"size": "Compare the signs first.", "same": "The arrows point opposite ways."}),
            num("loss_bad", "Sample loss after one step with the corrupted gradient", M.data_loss(bad, [fx["x"]], [fx["t"]]), tol=0.001), one("effect", "Following the corrupted gradient…", O(("up", "raises the loss"), ("down", "lowers the loss")), "up", feedback={"down": "A flipped sign makes the step go uphill."}))


G.add("m7_silent", "CC5-M7", "The silent gradient", "A diagnostic fixture shows the exact gradient and a corrupted one side by side for the Mission 5 network.", fields_for=_silent_fields,
      pass_message="A sign error trains 'quietly' in the wrong direction - the loss goes up and nothing crashes. Compare against an oracle.")

NAN_CASES = (("lr_nan", "learning rate = NaN", "lr", float("nan")), ("lr_big", "learning rate = 0.5", "lr", 0.5), ("ep_big", "epochs = 1000", "epochs", 1000), ("w_zero", "width = 0", "width", 0), ("lr_ok", "learning rate = 0.1", "lr", 0.1), ("w_ok", "width = 8", "width", 8))


def _nan_fields(card):
    refused = {cid for cid, _l, name, v in NAN_CASES if M.validate_setting(name, v) is not None}
    return (many("refused", "Which settings must the trainer refuse before training?", tuple((cid, label) for cid, label, _n, _v in NAN_CASES), refused, wrong="The accepted ranges are width 1–8, learning rate 0.001–0.2, epochs 1–400, and every value finite."),
            one("how", "A refused setting should…", O(("msg", "show a clear message and not train"), ("trace", "crash with a stack trace"), ("clip", "silently be changed to a default")), "msg", feedback={"trace": "A learner should never see a stack trace.", "clip": "Silent changes hide the problem."}))


G.add("m7_nan", "CC5-M7", "The NaN incident", "The trainer has hard bounds and a finiteness check. Choose the settings it must refuse; the refusal is a safe message, not a crash.", fields_for=_nan_fields,
      pass_message="Invalid or non-finite settings are refused up front; the learner sees a message, never a stack trace.")

_FAILS = (("flat", "flat loss, saturated unit"), ("osc", "error flips sign each step"), ("mem", "training loss ≪ validation loss"), ("leak", "validation score too good to be true"))
G.add("m7_repair", "CC5-M7", "Repair the run", "Choose one bounded repair for each failure.",
      (match("repairs", "Pair each symptom with its repair", _FAILS, (("init", "smaller input weights / avoid saturation"), ("lr", "lower the learning rate"), ("stop", "early stopping or a small penalty"), ("split", "rebuild the split so validation never feeds a gradient")),
             {"flat": "init", "osc": "lr", "mem": "stop", "leak": "split"}, feedback={("leak", "stop"): "Early stopping does not fix a contaminated split.", ("flat", "lr"): "The gradient is tiny, not huge."}),),
      pass_message="Each failure has a matching one-variable repair - and a test that must confirm it.")

_CAUTION = (("a", "The checkpoint at the lowest validation loss is the best of the models we tried on this split."), ("b", "The model will predict real signals accurately."), ("c", "Training on five synthetic rows is a toy experiment."),
            ("d", "A loss of 0.005 means 99.5% accuracy."), ("e", "Results may change with another seed or split."))
G.add("m7_caution", "CC5-M7", "Write a caution label", "Build the caution label for run B: tick every claim the evidence supports, then name the key limitation.",
      (many("claims", "Supported statements", _CAUTION, {"a", "c", "e"}, feedback={"b": "Nothing here tests real signals.", "d": "A regression loss is not an accuracy."}),
       one("limit", "The most important limitation is…", O(("tiny", "five training rows and four validation rows: tiny, synthetic and single-seed"), ("none", "there is none"), ("gpu", "no GPU was used")), "tiny", feedback={"none": "Every toy experiment has one.", "gpu": "Hardware is not the limitation."})),
      pass_message="A caution label has at least one supported claim and one limitation.")


# =================================================================================== Mission 8 · The Repair Docket (capstone) ===================================================
G.add("m8_hypothesis", "CC5-M8", "Open the docket", "Before any training: which claim will this docket test on the noisy bench? Your choice is recorded with the evidence.",
      (any_choice("claim", "My claim", O(("width", "a wider network will beat the straight-line baseline on validation"), ("ckpt", "the best-validation checkpoint will beat the final epoch"), ("rate", "a larger learning rate will always win"))),),
      pass_message="Hypothesis recorded - the evidence will decide.")

G.add("m8_model", "CC5-M8", "Choose a model", "Set the hidden width within the allowed range (1–8). Width is the network's capacity.",
      (bounded("width", "Hidden width", *S.WIDTH_RANGE, integer=True), one("tradeoff", "Increasing the width…", O(("cap", "raises capacity - including the capacity to fit noise"), ("always", "always lowers validation loss"), ("none", "has no effect")), "cap",
                                                                          feedback={"always": "Run B had width 8 and overfit.", "none": "More units mean more parameters."})), custom=_whole("width"), pass_message="Width recorded.")


def _rate_fields(card):
    c = cap_cfg(card)
    d = S.build_dataset(S.NOISY_ID)
    a, b = (M.train(d, {"width": c["width"], "lr": lr, "epochs": 50, "seed": S.SEED_DEFAULT}) for lr in (0.01, 0.1))
    return (bounded("lr", "Learning rate η", *S.LR_RANGE), one("preview", "After 50 preview epochs, which rate has the lower training loss?", O(("small", "η = 0.01"), ("large", "η = 0.1")),
            "small" if a["history"][-1]["train_loss"] < b["history"][-1]["train_loss"] else "large", feedback={"small": "Compare the two preview curves at epoch 50.", "large": "Compare the two preview curves at epoch 50."}))


G.add("m8_rate", "CC5-M8", "Choose a step size", "Compare two short preview runs for your width, then set η within 0.001–0.2.", fields_for=_rate_fields, pass_message="Step size recorded, justified by the previews.")

G.add("m8_run", "CC5-M8", "Run bounded training", "Choose the epoch budget (1–400). The seed is fixed; gradients use the five training rows only.",
      (bounded("epochs", "Epochs", 1, S.EPOCH_MAX, integer=True), one("contract", "In this run the validation rows are used to…", O(("eval", "evaluate each epoch and choose the checkpoint; never to compute a gradient"), ("fit", "fit the weights together with the training rows"), ("noise", "add noise")), "eval",
                                                                  feedback={"fit": "That would be leakage.", "noise": "Validation rows are never altered."})), custom=_whole("epochs"), pass_message="Run contract verified: training rows only feed gradients.")


def _cap_ckpt_fields(card):
    r = cap_for(card)
    return (num("epoch", "Best-validation checkpoint epoch", r["best_epoch"], tol=0.5), num("val", "Validation loss at that checkpoint", _h(r, r["best_epoch"], "val_loss"), tol=0.0005), num("train", "Training loss at that checkpoint", _h(r, r["best_epoch"], "train_loss"), tol=0.0005))


G.add("m8_checkpoint", "CC5-M8", "Inspect the checkpoint", "Open your run's saved epochs and record the checkpoint with the lowest validation loss.", fields_for=_cap_ckpt_fields, pass_message="Checkpoint recorded from your own run.")


def verdict_for(card) -> str:
    r = cap_for(card)
    mv, bv = _h(r, r["best_epoch"], "val_loss"), cap_baseline()["val_loss"]
    return "better" if mv < 0.9 * bv else "worse" if mv > 1.1 * bv else "similar"


def _cmp_fields(card):
    r = cap_for(card)
    return (num("base_val", "Baseline (least-squares line) validation loss", cap_baseline()["val_loss"], tol=0.0005), num("net_val", "Network validation loss at its checkpoint", _h(r, r["best_epoch"], "val_loss"), tol=0.0005),
            one("verdict", "On the validation rows the network is…", O(("better", "clearly better (≥10% lower loss)"), ("similar", "about the same (within 10%)"), ("worse", "clearly worse (≥10% higher loss)")), verdict_for(card)))


G.add("m8_compare", "CC5-M8", "Compare baselines", "Compare your trained network with the straight-line baseline fitted on the same training rows and scored on the same validation rows.", fields_for=_cmp_fields,
      pass_message="Same split, same metric: the comparison is fair.")

CLAIM_TEXT = {"better": "On this 4-row validation set the network had the lower validation loss.", "similar": "On this 4-row validation set the network and the baseline were about equal.",
              "worse": "On this 4-row validation set the network had the higher validation loss."}


def _limit_fields(card):
    v = verdict_for(card)
    opts = tuple(CLAIM_TEXT.items()) + (("prob", "The network is 92% likely to be correct on new signals."), ("safe", "The network is safe to deploy."))
    return (one("claim", "Choose the claim your evidence supports", opts, v, feedback={"prob": "A regression loss is not a probability.", "safe": "Nothing in a toy experiment supports a deployment claim.", **{k: "Compare with the verdict you recorded." for k in CLAIM_TEXT if k != v}}),
            many("caveats", "Caveats that must accompany it", O(("tiny", "only 5 training and 4 validation rows"), ("syn", "synthetic data"), ("seed", "a single seed and split"), ("proof", "the network is proven to generalise")), {"tiny", "syn", "seed"}, feedback={"proof": "One tiny split proves nothing of the kind."}))


G.add("m8_limit", "CC5-M8", "State the limitation", "Pick the supported claim and the caveats; language about probability, safety or proof is refused.", fields_for=_limit_fields, pass_message="Claim and caveats recorded.")


def _commit_custom(answers: dict, card: dict | None) -> dict:
    from components.cognitive_computing import cc5_journal as J                                   # local import: the journal module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    return {"ok": not fails, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)] if fails else []}


G.add("m8_commit", "CC5-M8", "Commit the repair record", "Everything in the dossier is recomputed from your inputs. Confirm what you reviewed, then commit.",
      (many("review", "I reviewed…", O(("data", "the dataset, split and baseline"), ("run", "the training configuration and checkpoint"), ("compare", "the baseline comparison"), ("limits", "the claim and its caveats")), {"data", "run", "compare", "limits"},
            wrong="Review every part before committing."), one("stored", "When this record is loaded again…", O(("recompute", "the run, metrics and checks are recomputed from my settings; a stored 'validated' flag is ignored"), ("trust", "the saved numbers are trusted")), "recompute",
                                                              feedback={"trust": "The record never trusts a stored value."})), custom=_commit_custom, pass_message="Repair record committed.")


# =================================================================================== stage map ==================================================================================================
_LABS = {1: ("cc5_error_lab", "error"), 2: ("cc5_error_lab", "slope"), 3: ("cc5_chain_lab", "chain"), 4: ("cc5_chain_lab", "step"), 5: ("cc5_trail_lab", "backprop"), 6: ("cc5_trail_lab", "training"), 7: ("cc5_trail_lab", "failures"),
         8: ("cc5_repair_lab", "capstone")}
_VIEWS_BY_MISSION = {1: ("opener", "residual", "rowloss", "shape", "halfsq", "batch", "notprob", "clue"), 2: ("secant", "tangent", "sign", "flat", "central", "deriv", "gradmap", "report"),
                     3: ("graph", "local", "path", "activation", "outdelta", "hidden", "shared", "checkpoint"), 4: ("rule", "worked", "tiny", "large", "surface", "momentum", "clip", "choose"),
                     5: ("hidden", "outdelta", "hiddendelta", "gradV", "gradW", "update", "oracle", "explain"), 6: ("pair", "checkpoint", "overfit", "regularise", "split", "rules", "repro", "verdict"),
                     7: ("flatline", "oscillator", "memoriser", "leaky", "silent", "nan", "repair", "caution"), 8: ("hypothesis", "model", "rate", "run", "checkpoint", "compare", "limit", "commit")}
STAGES: list[tuple[str, str, str, str, str | None]] = []                       # (stage id, component, mode, view, gate id; None for the one ungated opener)
for _m in range(1, 9):
    for _s, _view in enumerate(_VIEWS_BY_MISSION[_m], start=1):
        STAGES.append((f"CC5-M{_m}-S{_s}", _LABS[_m][0], _LABS[_m][1], _view, None if (_m, _s) == (1, 1) else f"m{_m}_{_view}"))
GATE_VIEWS = {(mode, view): gid for _sid, _c, mode, view, gid in STAGES if gid}
assert len(STAGES) == 64 and len(GATES) == 63 and {g for *_x, g in STAGES if g} == set(GATES), (len(STAGES), len(GATES), set(GATES) ^ {g for *_x, g in STAGES if g})
