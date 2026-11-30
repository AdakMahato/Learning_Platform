"""Registry adapter: ONE logical visualization component id, `qc_stage`, through which the platform's mission engine renders every UCS619 stage.
A mission YAML stage is:   type: visualization / component: qc_stage / require_completion: true / config: {stage_id: QC0-M2-S3}
render(config) draws that stage; is_complete(instance_id) is True for a passed gate (course-owned evidence) and always True for formative,
optional and hand-off stages, so only an assessed gate can hold the learner back. Exploring never completes anything."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.quantum_computing import qc_content, qc_stage_ui

_MAP = "qc_instance_stage"


def _mission_of(stage_id: str) -> str:
    parts = stage_id.split("-")
    if len(parts) != 3 or not stage_id.startswith("QC"):
        raise qc_content.ContentError(f"qc_stage: malformed stage_id {stage_id!r}; expected QCa-Mm-Sn")
    return "-".join(parts[:2])


def _stage(stage_id: str) -> dict:
    return qc_content.stage_by_id(qc_content.load_mission(_mission_of(stage_id)), stage_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    stage_id = config.get("stage_id")
    if not stage_id:
        st.error("qc_stage: the stage configuration has no stage_id.")
        return
    st.session_state.setdefault(_MAP, {})[config.get("instance_id", stage_id)] = stage_id
    stage = _stage(stage_id)
    # Accessibility (axe color-contrast finding): Streamlit's default caption colour is a 60%-alpha grey (below 4.5:1 on white). The course puts numeric
    # twins and feedback notes in captions, so inherit the theme's text colour instead (works in light and dark themes). Scoped: only rendered by this course.
    st.markdown('<style>[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] *{color:inherit !important;opacity:0.9}[data-testid="stSliderThumbValue"],[data-testid="stSliderThumbValue"] *,[data-testid="stSliderTickBarMin"],[data-testid="stSliderTickBarMax"],[data-testid="stSliderTickBarMin"] *,[data-testid="stSliderTickBarMax"] *{color:inherit !important}[data-testid="stTable"] th,[data-testid="stTable"] th *,th.col_heading,th.col_heading *,th.row_heading,th.row_heading *{color:inherit !important}[data-testid="stMetricLabel"] *,[data-testid="stMetricValue"] *{white-space:normal !important;overflow:visible !important;text-overflow:clip !important}[data-testid="stTable"],[data-testid="stTable"]>div,[data-testid="stTable"] table{overflow-x:auto !important;max-width:100%}[data-testid="stMetricValue"]{font-size:1.5rem !important}[data-testid="stTable"] td,[data-testid="stTable"] th{white-space:normal !important;word-break:break-word}.modebar-container{display:none !important}[data-testid="stHorizontalBlock"]:has([data-testid="stTextInput"]){align-items:flex-end}@media (max-width:900px){[data-testid="stMarkdownContainer"] table{table-layout:fixed;width:100% !important;font-size:0.8rem}[data-testid="stMarkdownContainer"] td,[data-testid="stMarkdownContainer"] th{overflow-wrap:anywhere;padding:0.3rem 0.4rem}[data-testid="stTable"],[data-testid="stTable"]>div{width:100% !important;max-width:100% !important}[data-testid="stTable"] table{font-size:0.8rem;table-layout:fixed;width:100% !important;min-width:0 !important}[data-testid="stTable"] td,[data-testid="stTable"] th{overflow-wrap:anywhere}[data-testid="stTable"] td,[data-testid="stTable"] th{padding:0.3rem 0.4rem}}</style>', unsafe_allow_html=True)
    if stage["cls"] == "G" and not st.session_state.get("qc_evidence", {}).get(stage_id) and _persisted_pass(config.get("instance_id", stage_id)):
        st.info("You already passed this gate (your saved progress). You can still work through it again; your attempts in this session start fresh.")
    qc_stage_ui.render_stage(stage, show_heading=False)


def _persisted_pass(instance_id: str) -> bool:
    """True if the platform's persisted `mission_states` already records this stage index as completed. The mission engine writes an index there
    only after is_complete() was True for it, so this is how gate completion survives a refresh (the attempts/hints themselves are session-only)."""
    try:
        mid, idx = instance_id.rsplit("_", 1)
        return int(idx) in set(st.session_state.get("mission_states", {}).get(mid, {}).get("completed_stages", ()))
    except (ValueError, AttributeError):
        return False


def is_complete(instance_id: str) -> bool:
    stage_id = st.session_state.get(_MAP, {}).get(instance_id)
    if stage_id is None:
        return False                      # never rendered in this session: do not let the learner skip an unseen gate
    if _stage(stage_id)["cls"] != "G":
        return True
    return bool(st.session_state.get("qc_evidence", {}).get(stage_id)) or _persisted_pass(instance_id)
