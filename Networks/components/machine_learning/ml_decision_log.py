"""Arc 8's decision-recording component - the "Decision Board", "Decision
Log", and final "Case File" are all the same underlying mechanism (record
structured evidence, read it back later) so this is one component with
three modes rather than three near-identical widgets.

Modes via config["mode"]:
    "board"  - a fixed set of named fields (e.g. Task, Target, Metric,
               Method) the learner fills in once. With
               `final_recommendation: true`, also appends a required
               deploy/pilot/revise/reject/collect-more-data choice plus
               a justification - this is exactly what the Case File
               (MLX-8.6) needs, so no separate "case file" component
               was built.
    "log"    - an append-only list of {decision, reason, evidence, risk}
               entries the learner adds one at a time - the running
               Decision Log carried across an investigation.
    "review" - read-only: pulls forward and displays other
               ml_decision_log instances' already-recorded state (by
               instance_id) from earlier in the SAME mission, so a later
               stage (like the Case File) can show everything decided
               so far without re-entering it.

Config:
    instance_id: str
    mode: "board" | "log" | "review"

    # "board"
    fields: [{"key": str, "label": str, "type": "text" | "select",
              "options": [str, ...] (for "select")}, ...]
    final_recommendation: bool (default False)

    # "log"
    labels: {"decision": str, "reason": str, "evidence": str, "risk": str} (optional overrides)
    min_entries: int (default 1)

    # "review"
    sources: [{"instance_id": str, "mode": "board" | "log", "title": str}, ...]
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_RECOMMENDATIONS = ["Deploy", "Pilot", "Revise", "Reject", "Collect more data"]
_DEFAULT_LOG_LABELS = {"decision": "Decision", "reason": "Reason", "evidence": "Evidence", "risk": "Risk"}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_decision_log_instances", {})
    return all_instances.setdefault(instance_id, {"values": {}, "entries": []})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_decision_log_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "board":
        fields = state.get("_fields", [])
        values = state.get("values", {})
        if any(not str(values.get(f["key"], "")).strip() for f in fields):
            return False
        if state.get("_final_recommendation"):
            if not values.get("_recommendation") or not str(values.get("_justification", "")).strip():
                return False
        return True
    if mode == "log":
        return len(state.get("entries", [])) >= state.get("_min_entries", 1)
    if mode == "review":
        return True
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "board")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "board":
        _render_board(instance_id, state, config)
    elif mode == "log":
        _render_log(instance_id, state, config)
    elif mode == "review":
        _render_review(instance_id, state, config)
    else:
        st.error(f"Unknown ml_decision_log mode: '{mode}'")


def _render_board(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    fields: list[dict[str, Any]] = config.get("fields", [])
    final_recommendation = config.get("final_recommendation", False)
    state["_fields"] = fields
    state["_final_recommendation"] = final_recommendation
    values = state["values"]

    for field in fields:
        key, label = field["key"], field["label"]
        if field.get("type") == "select":
            options = field.get("options", [])
            current = values.get(key)
            index = options.index(current) if current in options else 0
            values[key] = st.selectbox(label, options, index=index, key=f"{instance_id}_{key}")
        else:
            values[key] = st.text_input(label, value=values.get(key, ""), key=f"{instance_id}_{key}")

    if final_recommendation:
        st.divider()
        st.markdown("##### Final Recommendation")
        current_rec = values.get("_recommendation")
        rec_index = _RECOMMENDATIONS.index(current_rec) if current_rec in _RECOMMENDATIONS else 0
        values["_recommendation"] = st.radio("Recommendation:", _RECOMMENDATIONS, index=rec_index, key=f"{instance_id}_rec")
        values["_justification"] = st.text_area("Justification:", value=values.get("_justification", ""), key=f"{instance_id}_just", height=100)

    if is_complete(instance_id):
        st.success("Every field is recorded.")


def _render_log(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    labels = {**_DEFAULT_LOG_LABELS, **config.get("labels", {})}
    min_entries = config.get("min_entries", 1)
    state["_min_entries"] = min_entries

    with st.form(key=f"{instance_id}_form", clear_on_submit=True):
        decision = st.text_input(labels["decision"], key=f"{instance_id}_d")
        reason = st.text_input(labels["reason"], key=f"{instance_id}_r")
        evidence = st.text_input(labels["evidence"], key=f"{instance_id}_e")
        risk = st.text_input(labels["risk"], key=f"{instance_id}_k")
        submitted = st.form_submit_button("Add entry")
        if submitted and decision.strip():
            state["entries"].append({"decision": decision, "reason": reason, "evidence": evidence, "risk": risk})

    if state["entries"]:
        st.table(state["entries"])

    if is_complete(instance_id):
        st.success(f"{len(state['entries'])} entr{'y' if len(state['entries'])==1 else 'ies'} logged.")


def _render_review(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    sources: list[dict[str, Any]] = config.get("sources", [])
    all_instances = st.session_state.get("ml_decision_log_instances", {})

    for source in sources:
        source_state = all_instances.get(source["instance_id"], {})
        with st.container(border=True):
            st.markdown(f"**{source['title']}**")
            if source.get("mode") == "log":
                entries = source_state.get("entries", [])
                if entries:
                    st.table(entries)
                else:
                    st.caption("Nothing recorded yet.")
            else:
                values = source_state.get("values", {})
                fields = source_state.get("_fields", [])
                if not fields:
                    st.caption("Nothing recorded yet.")
                for field in fields:
                    st.markdown(f"- **{field['label']}:** {values.get(field['key'], '(not set)')}")
                if source_state.get("_final_recommendation"):
                    st.markdown(f"- **Recommendation:** {values.get('_recommendation', '(not set)')}")
                    st.markdown(f"- **Justification:** {values.get('_justification', '(not set)')}")
