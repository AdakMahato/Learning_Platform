"""Generic guided-calculation lab for a single metric, reused across
Arc 5 for accuracy (MLX-5.4), precision/recall/F1 (MLX-5.5), and FPR
(MLX-5.6), and across Arc 6/7 for support/confidence/lift (MLX-7.2 -
MLX-7.7) - the same worked -> guided -> independent mechanism each
time, only the formula/values/copy differ by config, so there is
exactly one place that implements "show a formula, substitute real
numbers, check the arithmetic."

Config:
    instance_id: str
    metric: "accuracy" | "precision" | "recall" | "f1" | "fpr"
    mode: "worked" | "guided" | "independent"
        "worked"      - every intermediate value is shown; the learner
                        only enters the final result.
        "guided"      - the learner enters the numerator and denominator
                        substitution themselves, then the final result.
        "independent" - only the final inputs are given; the learner
                        does the whole calculation with no scaffolding.
    inputs: dict of the raw counts/values needed for this metric, e.g.
        {"tp": 40, "tn": 50, "fp": 5, "fn": 5}               (accuracy)
        {"tp": 16, "fp": 4}                                  (precision)
        {"tp": 16, "fn": 16}                                 (recall)
        {"precision": 0.80, "recall": 0.50}                  (f1)
        {"fp": 100, "tn": 900}                                (fpr)
        {"count_x": 6, "total": 20}                           (support)
        {"support_xy": 0.30, "support_x": 0.50}               (confidence)
        {"confidence": 0.60, "support_y": 0.30}                (lift)
        {"pos": 5, "neg": 5}                                   (gini, entropy - raw counts)
        {"n_l": 5, "g_l": 0.32, "n_r": 5, "g_r": 0.32}          (weighted_impurity)
        {"parent": 0.50, "weighted": 0.32}                      (information_gain)
        {"mse": 10, "b1": 2, "b2": 3, "lam": 1}                 (ridge_loss)
        {"mse": 10, "b1": 2, "b2": 3, "lam": 1}                 (lasso_loss)
        {"numerator": 600, "denominator": 10}                   (ratio)
        {"eigenvalues": [8, 2], "index": 1}                     (evr, 1-indexed)
        {"eigenvalues": [40, 25, 15, 10, 5, 5], "k": 3}          (cumulative_evr)
        {"z": 2}                                                 (sigmoid, tanh, relu, leaky_relu)
        {"actual": [10,20,30], "predicted": [12,17,33]}          (mae, mse)
        {"error": 2, "delta": 1}                                  (huber)
        {"y": 1, "p": 0.8}                                        (bce_simple)
        {"p_true": 0.7}                                           (categorical_ce_simple)
    hints: [str, ...] - progressive hints on a wrong answer
"""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components import guidance_panel

_FORMULAS = {
    "accuracy": "Accuracy = (TP + TN) / (TP + TN + FP + FN)",
    "precision": "Precision = TP / (TP + FP)",
    "recall": "Recall = TP / (TP + FN)",
    "f1": "F1 = 2 × (Precision × Recall) / (Precision + Recall)",
    "fpr": "FPR = FP / (FP + TN)",
    "support": "Support(X) = (transactions containing X) / (total transactions)",
    "confidence": "Confidence(X→Y) = Support(X∪Y) / Support(X)",
    "lift": "Lift(X→Y) = Confidence(X→Y) / Support(Y)",
    "gini": "Gini = 1 - Σ p_k²",
    "entropy": "H = -Σ p_k log₂(p_k)",
    "weighted_impurity": "G_split = (n_L/n)·G_L + (n_R/n)·G_R",
    "information_gain": "Gain = Impurity_parent - Impurity_split",
    "ridge_loss": "Ridge Loss = MSE + λ·Σβⱼ²",
    "lasso_loss": "Lasso Loss = MSE + λ·Σ|βⱼ|",
    "ratio": "Ratio = numerator / denominator",
    "evr": "EV_i = λ_i / Σⱼ λⱼ",
    "cumulative_evr": "CEV_k = Σ (i=1 to k) EV_i",
    "sigmoid": "σ(z) = 1 / (1 + e^-z)",
    "tanh": "tanh(z) = (e^z - e^-z) / (e^z + e^-z)",
    "relu": "ReLU(z) = max(0, z)",
    "leaky_relu": "LeakyReLU(z) = z if z>0 else 0.01z",
    "mae": "MAE = (1/n) Σ |y - ŷ|",
    "mse": "MSE = (1/n) Σ (y - ŷ)²",
    "huber": "Huber(e) = 0.5e² if |e|≤δ else δ(|e|-0.5δ)",
    "bce_simple": "L = -[y·log(p) + (1-y)·log(1-p)]",
    "categorical_ce_simple": "L = -log(p_true)",
}

_PLAIN_LANGUAGE = {
    "accuracy": "Of every prediction made, what fraction was correct?",
    "precision": "Of everything the model predicted as positive, how much was actually positive?",
    "recall": "Of everything that was actually positive, how much did the model find?",
    "f1": "A single score balancing precision and recall together.",
    "fpr": "Of the actual negative examples, what proportion were incorrectly flagged positive?",
    "support": "How common is this itemset across all transactions?",
    "confidence": "When X occurs, how often does Y also occur?",
    "lift": "How much stronger is Y among X transactions than Y's normal baseline?",
    "gini": "How impure (mixed) is this node, using the Gini criterion?",
    "entropy": "How much uncertainty/disorder is in this node, using the entropy criterion?",
    "weighted_impurity": "Combining both children's impurity, weighted by how many observations each holds.",
    "information_gain": "How much did this split actually reduce impurity?",
    "ridge_loss": "How much does the model's error PLUS a penalty for large coefficients add up to?",
    "lasso_loss": "How much does the model's error PLUS a penalty for the SIZE (not squared) of coefficients add up to?",
    "ratio": "Dividing one quantity by another to get a per-unit rate.",
    "evr": "What fraction of the total variance does one principal component explain?",
    "cumulative_evr": "What fraction of the total variance do the first k principal components explain TOGETHER?",
    "sigmoid": "Squash a score into a 0-1 probability.",
    "tanh": "Squash a score into a -1 to 1 range, zero-centered.",
    "relu": "Pass positive values through unchanged; zero out negatives.",
    "leaky_relu": "Like ReLU, but negatives keep a small slope instead of flattening to zero.",
    "mae": "On average, how far off are the predictions (in original units)?",
    "mse": "On average, how far off are the predictions, penalizing large errors more heavily?",
    "huber": "A loss that behaves like MSE for small errors and like MAE for large ones.",
    "bce_simple": "How costly was one binary prediction, given what actually happened?",
    "categorical_ce_simple": "How costly was one multi-class prediction, given the probability assigned to the true class?",
}


def _compute(metric: str, inputs: dict[str, float]) -> tuple[float, str]:
    if metric == "accuracy":
        tp, tn, fp, fn = inputs["tp"], inputs["tn"], inputs["fp"], inputs["fn"]
        total = tp + tn + fp + fn
        value = (tp + tn) / total if total else 0.0
        detail = f"({tp} + {tn}) / ({tp} + {tn} + {fp} + {fn}) = {tp + tn} / {total}"
    elif metric == "precision":
        tp, fp = inputs["tp"], inputs["fp"]
        value = tp / (tp + fp) if (tp + fp) else 0.0
        detail = f"{tp} / ({tp} + {fp}) = {tp} / {tp + fp}"
    elif metric == "recall":
        tp, fn = inputs["tp"], inputs["fn"]
        value = tp / (tp + fn) if (tp + fn) else 0.0
        detail = f"{tp} / ({tp} + {fn}) = {tp} / {tp + fn}"
    elif metric == "f1":
        p, r = inputs["precision"], inputs["recall"]
        value = 2 * p * r / (p + r) if (p + r) else 0.0
        detail = f"2 × ({p:.2f} × {r:.2f}) / ({p:.2f} + {r:.2f}) = {2*p*r:.3f} / {p+r:.2f}"
    elif metric == "fpr":
        fp, tn = inputs["fp"], inputs["tn"]
        value = fp / (fp + tn) if (fp + tn) else 0.0
        detail = f"{fp} / ({fp} + {tn}) = {fp} / {fp + tn}"
    elif metric == "support":
        count_x, total = inputs["count_x"], inputs["total"]
        value = count_x / total if total else 0.0
        detail = f"{count_x} / {total}"
    elif metric == "confidence":
        support_xy, support_x = inputs["support_xy"], inputs["support_x"]
        value = support_xy / support_x if support_x else 0.0
        detail = f"{support_xy:.2f} / {support_x:.2f}"
    elif metric == "lift":
        confidence, support_y = inputs["confidence"], inputs["support_y"]
        value = confidence / support_y if support_y else 0.0
        detail = f"{confidence:.2f} / {support_y:.2f}"
    elif metric == "gini":
        pos, neg = inputs["pos"], inputs["neg"]
        n = pos + neg
        p1, p2 = (pos / n, neg / n) if n else (0.0, 0.0)
        value = 1 - (p1 ** 2 + p2 ** 2)
        detail = f"1 - ({p1:.2f}² + {p2:.2f}²) = 1 - ({p1**2:.3f} + {p2**2:.3f})"
    elif metric == "entropy":
        pos, neg = inputs["pos"], inputs["neg"]
        n = pos + neg
        p1, p2 = (pos / n, neg / n) if n else (0.0, 0.0)
        terms = [p * math.log2(p) for p in (p1, p2) if p > 0]
        value = -sum(terms)
        detail = f"-[{p1:.2f}·log₂({p1:.2f}) + {p2:.2f}·log₂({p2:.2f})]"
    elif metric == "weighted_impurity":
        n_l, g_l, n_r, g_r = inputs["n_l"], inputs["g_l"], inputs["n_r"], inputs["g_r"]
        n = n_l + n_r
        value = (n_l / n) * g_l + (n_r / n) * g_r if n else 0.0
        detail = f"({n_l}/{n})×{g_l:.3f} + ({n_r}/{n})×{g_r:.3f}"
    elif metric == "information_gain":
        parent, weighted = inputs["parent"], inputs["weighted"]
        value = parent - weighted
        detail = f"{parent:.3f} - {weighted:.3f}"
    elif metric == "ridge_loss":
        mse, b1, b2, lam = inputs["mse"], inputs["b1"], inputs["b2"], inputs["lam"]
        penalty = b1 ** 2 + b2 ** 2
        value = mse + lam * penalty
        detail = f"{mse} + {lam}×({b1}² + {b2}²) = {mse} + {lam}×{penalty}"
    elif metric == "lasso_loss":
        mse, b1, b2, lam = inputs["mse"], inputs["b1"], inputs["b2"], inputs["lam"]
        penalty = abs(b1) + abs(b2)
        value = mse + lam * penalty
        detail = f"{mse} + {lam}×(|{b1}| + |{b2}|) = {mse} + {lam}×{penalty}"
    elif metric == "ratio":
        numerator, denominator = inputs["numerator"], inputs["denominator"]
        value = numerator / denominator if denominator else 0.0
        detail = f"{numerator} / {denominator}"
    elif metric == "evr":
        eigenvalues, index = inputs["eigenvalues"], inputs["index"]
        total = sum(eigenvalues)
        value = eigenvalues[index - 1] / total if total else 0.0
        detail = f"{eigenvalues[index-1]} / {' + '.join(str(v) for v in eigenvalues)} = {eigenvalues[index-1]} / {total}"
    elif metric == "cumulative_evr":
        eigenvalues, k = inputs["eigenvalues"], inputs["k"]
        total = sum(eigenvalues)
        value = sum(eigenvalues[:k]) / total if total else 0.0
        detail = f"({' + '.join(str(v) for v in eigenvalues[:k])}) / {total} = {sum(eigenvalues[:k])} / {total}"
    elif metric == "sigmoid":
        z = inputs["z"]
        value = 1 / (1 + math.exp(-z))
        detail = f"1 / (1 + e^-({z})) = 1 / (1 + {math.exp(-z):.4f})"
    elif metric == "tanh":
        z = inputs["z"]
        value = math.tanh(z)
        detail = f"tanh({z})"
    elif metric == "relu":
        z = inputs["z"]
        value = max(0.0, z)
        detail = f"max(0, {z})"
    elif metric == "leaky_relu":
        z = inputs["z"]
        value = z if z > 0 else 0.01 * z
        detail = f"{z} if {z}>0 else 0.01×{z}"
    elif metric == "mae":
        actual, predicted = inputs["actual"], inputs["predicted"]
        errs = [abs(a - p) for a, p in zip(actual, predicted)]
        value = sum(errs) / len(actual)
        detail = f"({' + '.join(str(e) for e in errs)}) / {len(actual)}"
    elif metric == "mse":
        actual, predicted = inputs["actual"], inputs["predicted"]
        errs = [(a - p) ** 2 for a, p in zip(actual, predicted)]
        value = sum(errs) / len(actual)
        detail = f"({' + '.join(str(e) for e in errs)}) / {len(actual)}"
    elif metric == "huber":
        e, delta = inputs["error"], inputs["delta"]
        if abs(e) <= delta:
            value = 0.5 * e ** 2
            detail = f"0.5×({e})² [|e|≤δ]"
        else:
            value = delta * (abs(e) - 0.5 * delta)
            detail = f"{delta}×(|{e}|-0.5×{delta}) [|e|>δ]"
    elif metric == "bce_simple":
        y, p = inputs["y"], inputs["p"]
        value = -(y * math.log(p) + (1 - y) * math.log(1 - p))
        detail = f"-[{y}×log({p}) + {1-y}×log({1-p})]"
    elif metric == "categorical_ce_simple":
        p_true = inputs["p_true"]
        value = -math.log(p_true)
        detail = f"-log({p_true})"
    else:
        raise ValueError(f"Unknown metric: {metric}")
    return value, detail


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_metric_calculator_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_metric_calculator_instances", {}).get(instance_id, {})
    return bool(state.get("checked")) and state.get("correct", False)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    metric = config.get("metric", "accuracy")
    mode = config.get("mode", "worked")
    inputs = config.get("inputs", {})
    hints = config.get("hints", [f"Start from the formula: {_FORMULAS[metric]}", "Substitute the actual numbers before dividing.", "Divide only at the very last step."])
    state = _state(instance_id)

    st.markdown(f"#### {metric.upper()}")
    st.caption(_PLAIN_LANGUAGE[metric])
    st.markdown(f"`{_FORMULAS[metric]}`")
    st.markdown("**Given:** " + ", ".join(f"{k.upper()} = {v}" for k, v in inputs.items()))

    value, detail = _compute(metric, inputs)

    if mode == "worked":
        st.markdown(f"Substituting: `{detail}`")
        answer = st.number_input("Final result (as a decimal, e.g. 0.90):", value=0.0, step=0.01, key=f"{instance_id}_ans", format="%.3f")
    elif mode == "guided":
        st.markdown("Fill in the substitution yourself, then the final result.")
        st.text_input("Substitution (e.g. '40 / (40 + 5)')", key=f"{instance_id}_sub")
        answer = st.number_input("Final result (as a decimal):", value=0.0, step=0.01, key=f"{instance_id}_ans", format="%.3f")
    else:
        answer = st.number_input("Calculate the final result yourself (as a decimal):", value=0.0, step=0.01, key=f"{instance_id}_ans", format="%.3f")

    if st.button("Check", key=f"{instance_id}_check"):
        correct = abs(answer - value) < 0.01
        state["checked"] = True
        state["correct"] = correct
        st.rerun()

    if state.get("checked"):
        if state["correct"]:
            st.success(f"Correct - {metric.upper()} = {detail} = **{value:.3f}**. {_PLAIN_LANGUAGE[metric]}")
        else:
            st.error(f"Not quite - {detail} = {value:.3f}.")
            guidance_panel.render_progressive_hints(hints)
