"""Arc 9's bagging-intuition component (MLX-9.5) - bootstrap sampling,
classification voting, regression averaging, and the identical-vs-diverse
ensemble comparison, all in one file since they're four small facets of
exactly one idea: combining several imperfect models.

Modes via config["mode"]:
    "bootstrap" - draw real samples-with-replacement from a tiny labeled
                  set, showing which items repeated and which were left
                  out, one draw at a time.
    "vote"      - real vote-tallying across several trees' classification
                  predictions.
    "average"   - real mean of several trees' regression predictions,
                  with the full arithmetic shown.
    "diversity" - compares an ensemble of near-identical predictions
                  against a genuinely diverse one, computing the real
                  spread (so "diversity helps" is shown, not asserted).

Config:
    instance_id: str
    mode: "bootstrap" | "vote" | "average" | "diversity"

    # "bootstrap"
    items: [str, ...]  (default ["A","B","C","D","E"])

    # "vote"
    predictions: [{"name": str, "prediction": str}, ...]

    # "average"
    predictions: [float, ...]

    # "diversity"
    identical: [float, ...]
    diverse: [float, ...]
    true_value: float
"""

from __future__ import annotations

import random
import statistics
from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_bootstrap_lab_instances", {})
    return all_instances.setdefault(instance_id, {"draws": [], "voted": False, "averaged": False, "compared": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_bootstrap_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "bootstrap":
        return len(state.get("draws", [])) >= 3
    if mode == "vote":
        return bool(state.get("voted"))
    if mode == "average":
        return bool(state.get("averaged"))
    if mode == "diversity":
        return bool(state.get("compared"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "bootstrap")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "bootstrap":
        _render_bootstrap(instance_id, state, config)
    elif mode == "vote":
        _render_vote(instance_id, state, config)
    elif mode == "average":
        _render_average(instance_id, state, config)
    elif mode == "diversity":
        _render_diversity(instance_id, state, config)
    else:
        st.error(f"Unknown ml_bootstrap_lab mode: '{mode}'")


def _render_bootstrap(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    items: list[str] = config.get("items", ["A", "B", "C", "D", "E"])
    n = len(items)

    if st.button("Draw a bootstrap sample (with replacement)", key=f"{instance_id}_draw"):
        sample = [random.choice(items) for _ in range(n)]
        state["draws"].append(sample)
        st.rerun()

    for i, sample in enumerate(state["draws"]):
        missing = [it for it in items if it not in sample]
        counts = {it: sample.count(it) for it in items if sample.count(it) > 1}
        with st.container(border=True):
            st.markdown(f"**Draw {i+1}:** {sample}")
            st.caption(f"Repeated: {counts if counts else 'none'} · Left out entirely: {missing if missing else 'none'}")

    if is_complete(instance_id):
        st.success(f"You've drawn {len(state['draws'])} bootstrap samples - every one is a different, valid training set for one tree.")


def _render_vote(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    predictions: list[dict[str, str]] = config.get("predictions", [])
    for p in predictions:
        st.markdown(f"- **{p['name']}** → {p['prediction']}")

    tally: dict[str, int] = {}
    for p in predictions:
        tally[p["prediction"]] = tally.get(p["prediction"], 0) + 1

    if st.button("Tally the votes", key=f"{instance_id}_tally"):
        state["voted"] = True
        st.rerun()

    if state.get("voted"):
        st.divider()
        for label, count in sorted(tally.items(), key=lambda kv: -kv[1]):
            st.metric(label, count)
        winner = max(tally, key=tally.get)
        detail = " vs. ".join(f"{v}={k}" for k, v in tally.items())
        st.success(f"Forest prediction: **{winner}** ({detail})")

    if is_complete(instance_id):
        st.success("You've tallied the trees' votes into one forest prediction.")


def _render_average(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    predictions: list[float] = config.get("predictions", [])
    st.markdown("Individual tree predictions: " + ", ".join(f"{p}" for p in predictions))

    answer = st.number_input("Forest prediction (the average):", value=0.0, step=0.01, key=f"{instance_id}_ans")
    if st.button("Check", key=f"{instance_id}_check"):
        real = sum(predictions) / len(predictions)
        state["averaged"] = abs(answer - real) < 0.01
        state["real_avg"] = real
        state["checked"] = True
        st.rerun()

    if state.get("checked"):
        terms = "+".join(str(p) for p in predictions)
        detail = f"({terms}) / {len(predictions)} = {sum(predictions):.2f} / {len(predictions)} = {state['real_avg']:.3f}"
        if state["averaged"]:
            st.success(f"Correct - {detail}")
        else:
            st.error(f"Not quite - {detail}")

    if is_complete(instance_id):
        st.success("You've computed the forest's averaged regression prediction by hand.")


def _render_diversity(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    identical: list[float] = config.get("identical", [])
    diverse: list[float] = config.get("diverse", [])
    true_value = config.get("true_value", 0.0)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**5 near-identical trees**")
        st.markdown(", ".join(str(p) for p in identical))
        avg_i = sum(identical) / len(identical)
        st.metric("Ensemble average", f"{avg_i:.2f}")
        st.metric("Spread (std dev)", f"{statistics.pstdev(identical):.3f}")
    with c2:
        st.markdown("**5 genuinely diverse trees**")
        st.markdown(", ".join(str(p) for p in diverse))
        avg_d = sum(diverse) / len(diverse)
        st.metric("Ensemble average", f"{avg_d:.2f}")
        st.metric("Spread (std dev)", f"{statistics.pstdev(diverse):.3f}")

    st.caption(f"True value: {true_value}")

    if st.button("Compare which ensemble benefits more from averaging", key=f"{instance_id}_compare"):
        state["compared"] = True
        state["err_i"] = abs(avg_i - true_value)
        state["err_d"] = abs(avg_d - true_value)
        st.rerun()

    if state.get("compared"):
        st.markdown(f"Identical-trees ensemble error after averaging: **{state['err_i']:.2f}**. Diverse-trees ensemble error after averaging: **{state['err_d']:.2f}**.")
        if state["err_i"] > state["err_d"]:
            st.success("The diverse ensemble ends up closer to the truth - averaging near-identical (highly correlated) trees barely changes anything, since they're all making the SAME mistake. Averaging genuinely diverse trees lets their different mistakes partially cancel out.")
        else:
            st.info("In this particular case the identical ensemble was already close - but note it never IMPROVES via averaging (identical errors don't cancel), while diverse errors can.")

    if is_complete(instance_id):
        st.success("You've compared how averaging affects a correlated vs. a diverse ensemble.")
