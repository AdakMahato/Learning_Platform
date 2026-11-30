"""ML-062 "Leakage or Safe?": a generic, config-driven case-classification
game. Each case describes one scenario; the learner classifies it into
one of a fixed set of verdicts and must justify the call before it's
checked. Reused as-is for ML-065's independent capstone (a single
self-check case about the learner's own pipeline), and reused again for
Arc 7's rule-audit exercise (MLX-7.6) via the optional `options`/`labels`
overrides below - same mechanism, different verdict set, so a second
near-identical component wasn't needed.

Config:
    instance_id: str
    cases: [
        {
            "id": str,
            "text": str,
            "answer": <one of `options`>,
            "explanation": str,
        }, ...
    ]
    options: [str, ...] (default ["safe", "leakage", "investigate"]) -
        the raw verdict values `answer` must match.
    labels: {option: display_label} (default the leakage-specific
        labels below) - only needs entries for the options actually used.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_DEFAULT_OPTIONS = ["safe", "leakage", "investigate"]
_DEFAULT_LABELS = {"safe": "✅ Safe", "leakage": "🚨 Leakage", "investigate": "🔎 Investigate further"}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_leakage_classifier_instances", {})
    return all_instances.setdefault(instance_id, {"correct": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_leakage_classifier_instances", {}).get(instance_id, {})
    return len(state.get("correct", set())) >= state.get("_total", 999)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    cases: list[dict[str, Any]] = config.get("cases", [])
    options: list[str] = config.get("options", _DEFAULT_OPTIONS)
    labels: dict[str, str] = {**_DEFAULT_LABELS, **config.get("labels", {})}
    state = _state(instance_id)
    state["_total"] = len(cases)

    st.markdown("##### 🕵️ Classify each situation")

    for case in cases:
        cid = case["id"]
        key = f"{instance_id}_{cid}"
        already_correct = cid in state["correct"]
        with st.container(border=True):
            st.markdown(case["text"])
            choice = st.radio(
                "Verdict:", options, format_func=lambda o: labels.get(o, o),
                key=f"{key}_choice", horizontal=True, index=None, disabled=already_correct,
            )
            justification = st.text_input("Why?", key=f"{key}_reason", disabled=already_correct)
            if st.button("Check", key=f"{key}_check", disabled=already_correct or choice is None or not justification.strip()):
                if choice == case["answer"]:
                    state["correct"].add(cid)
                    st.rerun()
                else:
                    st.error("Not quite - think it through again before choosing.")
            if already_correct:
                st.success(f"{labels.get(case['answer'], case['answer'])} — {case['explanation']}")

    if is_complete(instance_id):
        st.success(f"All {len(cases)} cases classified correctly - you can now recognize this pattern in situations you haven't seen before.")
