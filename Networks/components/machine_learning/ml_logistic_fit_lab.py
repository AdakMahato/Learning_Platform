"""MLX-5.7 capstone: real scikit-learn LogisticRegression on small,
fixed, developer-controlled data (never arbitrary user code - the same
safe pattern as ml_regression_fit_lab in Arc 4).

Sections via config["section"]:
    "fit_predict" - fit(), then predict_proba() on the held-out test
                    rows, displayed as raw probabilities before any
                    threshold is applied.
    "predict_class" - apply a learner-chosen threshold to those same
                    probabilities to get final predicted classes -
                    explicitly separating predict_proba() from
                    predict() to reinforce MLX-5.3's core distinction.

Config:
    instance_id: str
    section: "fit_predict" | "predict_class"
    x: [[f1, f2], ...]   - training features (2D list, e.g. [tenure, monthly_charges])
    y: [0/1, ...]         - training labels
    test_x: [[f1, f2], ...]
    test_y: [0/1, ...]
    feature_names: [str, str]
    class_names: [neg, pos]
"""

from __future__ import annotations

from typing import Any

import streamlit as st
from sklearn.linear_model import LogisticRegression


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_logistic_fit_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_logistic_fit_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "fit_predict":
        return bool(state.get("viewed_probs"))
    if section == "predict_class":
        return len(state.get("tries", set())) >= 2
    return False


def _fit(x: list[list[float]], y: list[int]) -> LogisticRegression:
    model = LogisticRegression()
    model.fit(x, y)
    return model


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "fit_predict")
    state = _state(instance_id)
    state["_last_section"] = section

    x, y = config.get("x", []), config.get("y", [])
    test_x, test_y = config.get("test_x", []), config.get("test_y", [])
    feature_names = config.get("feature_names", ["feature 1", "feature 2"])
    class_names = config.get("class_names", ["Negative", "Positive"])

    model = _fit(x, y)
    probs = [p[1] for p in model.predict_proba(test_x)]

    if section == "fit_predict":
        st.markdown("```python\nfrom sklearn.linear_model import LogisticRegression\n\nmodel = LogisticRegression()\nmodel.fit(X_train, y_train)\nprobabilities = model.predict_proba(X_test)\n```")
        st.caption(f"Trained on {len(x)} examples with features {', '.join(feature_names)}.")
        rows = [
            {feature_names[0]: tx[0], feature_names[1]: tx[1], "actual": class_names[ty], f"P({class_names[1]})": round(p, 3)}
            for tx, ty, p in zip(test_x, test_y, probs)
        ]
        st.dataframe(rows, width="stretch", hide_index=True)
        st.info("Notice: `predict_proba()` returns a probability for every test example - no class decision has been made yet.")
        if st.button("I've inspected the probabilities", key=f"{instance_id}_viewed"):
            state["viewed_probs"] = True
            st.rerun()
        if is_complete(instance_id):
            st.success("Probabilities inspected - the model has scored every example, but hasn't committed to a class yet.")

    else:
        threshold = st.slider("Decision threshold", 0.0, 1.0, 0.5, step=0.05, key=f"{instance_id}_t")
        state.setdefault("tries", set()).add(round(threshold, 2))
        predicted = [class_names[1] if p >= threshold else class_names[0] for p in probs]
        rows = [
            {feature_names[0]: tx[0], feature_names[1]: tx[1], "actual": class_names[ty], f"P({class_names[1]})": round(p, 3), "predicted": pred}
            for tx, ty, p, pred in zip(test_x, test_y, probs, predicted)
        ]
        st.markdown("```python\npredicted_class = model.predict(X_test)  # applies the threshold for you\n```")
        st.caption("`predict()` is exactly `predict_proba() >= threshold` - here you control that threshold directly.")
        st.dataframe(rows, width="stretch", hide_index=True)
        correct = sum(1 for ty, pred in zip(test_y, predicted) if class_names[ty] == pred)
        st.metric("Correct at this threshold", f"{correct} / {len(test_y)}")
        if is_complete(instance_id):
            st.success("You've seen the same probabilities produce different predicted classes at different thresholds.")
