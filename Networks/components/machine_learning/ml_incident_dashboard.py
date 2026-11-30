"""Arc 13's persistent Case Header + Case File - the "incident room" UI
shell shown across all eight MLX-13.x missions. Reads and writes the
single shared case dict from components.machine_learning._ml_arc13_data.get_case(), so
decisions recorded in one mission are visible in every later one.

Modes via config["mode"]:
    "header"    - the Case Header bar: current incident, investigation
                  status, remaining experiment budget, current leading
                  hypothesis (pulled live from case state).
    "case_file" - the persistent Known Facts / Assumptions / Open
                  Questions / Rejected Hypotheses / Leading Explanation
                  board, auto-compiled from every prior decision
                  recorded anywhere in the case.

Config:
    instance_id: str
    mode: "header" | "case_file"
    incident_title: str   ("header" only)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.machine_learning._ml_arc13_data import get_case


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_incident_dashboard_instances", {})
    return all_instances.setdefault(instance_id, {"viewed": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_incident_dashboard_instances", {}).get(instance_id, {})
    return bool(state.get("viewed"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "header")
    state = _state(instance_id)
    if mode == "header":
        _render_header(config)
    elif mode == "case_file":
        _render_case_file(config)
    else:
        st.error(f"Unknown ml_incident_dashboard mode: '{mode}'")
    state["viewed"] = True


def _render_header(config: dict[str, Any]) -> None:
    case = get_case()
    incident_title = config.get("incident_title", "PulseMart Q3 Analytics Review")

    remaining = case["budget_total"] - case["budget_spent"]
    n_experiments = len(case["experiments"])
    hypothesis = case.get("diagnosis", {}).get("leading_hypothesis") or case.get("framing", {}).get("primary_question") or "Not yet established"

    st.markdown(f"### 🗂️ {incident_title}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Investigation status", "OPEN" if not case.get("final") else "CLOSED")
    c2.metric("Experiment budget", f"{remaining} / {case['budget_total']}")
    c3.metric("Experiments logged", n_experiments)
    c4.metric("Case entries", len(case["evidence"]))
    st.caption(f"**Current leading line of thinking:** {hypothesis}")
    st.divider()


def _render_case_file(config: dict[str, Any]) -> None:
    case = get_case()

    st.markdown("#### 📋 Case File")

    facts = []
    if case["data_policy"]:
        for k, v in case["data_policy"].items():
            facts.append(f"Data decision - {k}: {v}")
    if case["models"]:
        for k, v in case["models"].items():
            facts.append(f"Model result - {k}: {v}")
    if not facts:
        facts = ["(No confirmed facts recorded yet.)"]

    assumptions = [case["framing"].get("assumptions", "(none recorded yet)")] if case.get("framing") else ["(none recorded yet)"]

    open_qs = [case["framing"].get("key_uncertainty")] if case.get("framing", {}).get("key_uncertainty") else []
    if case.get("diagnosis", {}).get("open_question"):
        open_qs.append(case["diagnosis"]["open_question"])
    if not open_qs:
        open_qs = ["(none recorded yet)"]

    rejected = [e["method"] for e in case["experiments"] if e.get("decision", "").lower().startswith("reject")]
    if not rejected:
        rejected = ["(none recorded yet)"]

    leading = case.get("diagnosis", {}).get("leading_hypothesis") or case.get("framing", {}).get("primary_question") or "(not yet established)"

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Known facts**")
        for f in facts:
            st.markdown(f"- {f}")
        st.markdown("**Assumptions**")
        for a in assumptions:
            st.markdown(f"- {a}")
    with c2:
        st.markdown("**Open questions**")
        for q in open_qs:
            st.markdown(f"- {q}")
        st.markdown("**Rejected hypotheses / methods**")
        for r in rejected:
            st.markdown(f"- {r}")

    st.markdown(f"**Current leading explanation:** {leading}")
