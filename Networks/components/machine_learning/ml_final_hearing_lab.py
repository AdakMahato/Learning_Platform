"""Arc 13's Final Hearing (MLX-13.8) - adaptive stakeholder questions
plus the auto-compiled ML Field Investigation Report, both built from
the learner's own real case state (components.machine_learning._ml_arc13_data.get_case()).

Modes via config["mode"]:
    "hearing" - a fixed panel of stakeholder questions; a few are shown
               only when a condition against the real case is true
               (e.g. a metric-choice question only appears if the
               learner actually chose accuracy earlier), so the
               question set genuinely reacts to prior decisions.
    "report"  - the 23-section ML Field Investigation Report: sections
               that can be pulled from real recorded case data are
               auto-filled as facts; sections requiring judgment are
               short learner-written fields, clearly separated from
               the auto-filled facts.

Config:
    instance_id: str
    mode: "hearing" | "report"
    questions: [{"persona": str, "text": str, "condition": str|None}, ...]  ("hearing")
        condition, if present, is one of:
            "metric_is_accuracy" | "used_pca" | "used_tree" | "used_forest"
            | "used_neural_network" | "used_clustering" | "used_association"
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.machine_learning._ml_arc13_data import get_case

_CONDITION_CHECKS = {
    "metric_is_accuracy": lambda case: "accuracy" in str(case.get("framing", {}).get("metric", "")).lower(),
    "used_pca": lambda case: any("PCA" in e.get("method", "") for e in case.get("experiments", [])),
    "used_tree": lambda case: any("Tree" in e.get("method", "") for e in case.get("experiments", [])),
    "used_forest": lambda case: any("Forest" in e.get("method", "") for e in case.get("experiments", [])),
    "used_neural_network": lambda case: any("Neural" in e.get("method", "") or "MLP" in e.get("method", "") for e in case.get("experiments", [])),
    "used_clustering": lambda case: any("KMeans" in e.get("method", "") for e in case.get("experiments", [])),
    "used_association": lambda case: str(case.get("toolkit", {}).get("primary_method", "")).lower().startswith("apriori"),
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_final_hearing_lab_instances", {})
    return all_instances.setdefault(instance_id, {"answers": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_final_hearing_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "hearing":
        applicable = state.get("_applicable", [])
        return len(applicable) > 0 and all(state["answers"].get(q) for q in applicable)
    if mode == "report":
        return bool(state.get("generated"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "hearing")
    state = _state(instance_id)
    state["_mode"] = mode
    case = get_case()
    if mode == "hearing":
        _render_hearing(instance_id, state, config, case)
    elif mode == "report":
        _render_report(instance_id, state, case)
    else:
        st.error(f"Unknown ml_final_hearing_lab mode: '{mode}'")


def _render_hearing(instance_id: str, state: dict[str, Any], config: dict[str, Any], case: dict) -> None:
    questions = config.get("questions", [])
    applicable = []
    for i, q in enumerate(questions):
        cond = q.get("condition")
        if cond and cond in _CONDITION_CHECKS and not _CONDITION_CHECKS[cond](case):
            continue
        applicable.append(i)
    state["_applicable"] = applicable

    for i in applicable:
        q = questions[i]
        with st.container(border=True):
            st.markdown(f"**{q['persona']}:** {q['text']}")
            key = f"{instance_id}_q{i}"
            answer = st.text_area("Your answer:", value=state["answers"].get(i, ""), key=key, height=80)
            state["answers"][i] = answer

    if is_complete(instance_id):
        st.success(f"You've answered all {len(applicable)} questions raised for your specific investigation.")


_REPORT_SECTIONS = [
    "Executive Summary", "Business / Scientific Question", "Why This Question", "Dataset Summary",
    "Data-Quality Findings", "Leakage Audit", "Feature Strategy", "Candidate Methods",
    "Why Some Methods Were Rejected", "Baseline", "Validation Strategy", "Experiment Log",
    "Model Comparison", "Diagnostic Findings", "Failed Experiments", "Final Model / Analytical Approach",
    "Final Test Result", "What Generalized", "Interpretation", "Limitations", "Uncertainty",
    "Final Recommendation", "What I Would Investigate Next",
]

_AUTO_SECTIONS = {
    "Business / Scientific Question": lambda case: case.get("framing", {}).get("primary_question", "(not recorded)"),
    "Dataset Summary": lambda case: "PulseMart customer dataset - 1,200 rows, mixed numeric/categorical, real missingness, one suspicious field.",
    "Data-Quality Findings": lambda case: "; ".join(f"{k}: {v}" for k, v in case.get("data_policy", {}).items()) or "(not recorded)",
    "Leakage Audit": lambda case: case.get("diagnosis", {}).get("audit_gap", "(not recorded)"),
    "Baseline": lambda case: "Majority-class baseline (see Model Lab).",
    "Experiment Log": lambda case: f"{len(case.get('experiments', []))} experiments logged." if case.get("experiments") else "(none recorded)",
    "Model Comparison": lambda case: "; ".join(f"{e['method']}: {e['result']}" for e in case.get("experiments", []) if e.get("method")) or "(not recorded)",
    "Failed Experiments": lambda case: "; ".join(e["method"] for e in case.get("experiments", []) if "reject" in e.get("decision", "").lower() or "no meaningful" in e.get("decision", "").lower()) or "(none recorded)",
    "Final Test Result": lambda case: case.get("models", {}).get("final_test_auc", "(not yet revealed)"),
}

_JUDGMENT_SECTIONS = [
    "Executive Summary", "Why This Question", "Feature Strategy", "Candidate Methods",
    "Why Some Methods Were Rejected", "Validation Strategy", "Diagnostic Findings",
    "Final Model / Analytical Approach", "What Generalized", "Interpretation", "Limitations",
    "Uncertainty", "Final Recommendation", "What I Would Investigate Next",
]


def _render_report(instance_id: str, state: dict[str, Any], case: dict) -> None:
    st.markdown("### ML FIELD INVESTIGATION REPORT")
    state.setdefault("judgment", {})

    for section in _REPORT_SECTIONS:
        st.markdown(f"#### {section}")
        if section in _AUTO_SECTIONS:
            st.info(f"**Fact (auto-compiled):** {_AUTO_SECTIONS[section](case)}")
        if section in _JUDGMENT_SECTIONS:
            key = f"{instance_id}_{section}"
            state["judgment"][section] = st.text_area("Your interpretation:", value=state["judgment"].get(section, ""), key=key, height=70)

    if st.button("Generate final report", key=f"{instance_id}_generate"):
        missing = [s for s in _JUDGMENT_SECTIONS if not state["judgment"].get(s, "").strip()]
        if missing:
            st.error(f"Fill in every judgment section first - missing: {', '.join(missing)}")
        else:
            case["final"]["report_complete"] = True
            state["generated"] = True
            st.rerun()

    if state.get("generated"):
        st.success("Report generated and saved to the case file.")

    if is_complete(instance_id):
        st.success("You've produced a complete, fact-and-judgment-separated final investigation report.")
