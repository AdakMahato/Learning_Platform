"""Aster threshold lab: the legacy rule A(T07) = 1 if T07 >= tau, made tangible.

Modes: rule_definition | single_threshold
The plot, the decision markers and the step trace are all generated from the same pure functions (aster_model.threshold_alert /
threshold_trace) with the same inputs, so they cannot disagree. Completion requires genuine experimentation (a threshold change that
flips at least one scenario) plus the boundary check - never merely rendering the lab.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.cognitive_computing import aster_figures as figs
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc
from components.cognitive_computing import aster_state as state
from components.cognitive_computing import aster_ui as ui
from components.cognitive_computing import aster_workbench as wb

MODES = ("rule_definition", "single_threshold")
_DONE = "cc_aster_threshold_done"


def is_complete(instance_id: str) -> bool:
    return bool(st.session_state.get(_DONE, {}).get(instance_id, False))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "single_threshold")
    iid = config.get("instance_id", "default")
    ui.inject_css()
    if mode == "rule_definition":
        _render_definition(iid)
    elif mode == "single_threshold":
        _render_lab(iid)
    else:
        st.error(f"Unknown aster_threshold_lab mode: {mode!r}. Expected one of {MODES}.")


def _scenario_picker(iid: str, label: str = "Scenario") -> str:
    return st.selectbox(label, list(sc.SEEN_SCENARIO_IDS), key=f"{iid}__scenario",
                        format_func=lambda i: f"{i} - {sc.get_scenario(i)['title']}", on_change=_note, args=(iid, f"{iid}__scenario"))


def _note(iid: str, widget_key: str) -> None:
    st.session_state.setdefault(f"{iid}__picked", set()).add(st.session_state.get(widget_key))


def _trace_panel(sid: str, tau: float) -> None:
    s = sc.get_scenario(sid)
    for step in model.threshold_trace(s["t07"], tau):
        st.markdown(f"- **{step['step']}** — {step['text']}")


def _render_definition(iid: str) -> None:
    st.latex(r"A(T_{07}) = \begin{cases} 1, & T_{07} \ge \tau \\ 0, & T_{07} < \tau \end{cases}")
    st.markdown("- **T07** — temperature from the east-exhaust probe, in °C  \n- **τ (tau)** — the configured threshold, in °C (default 30.0)  \n"
                "- **A = 1** — the rule *emits an alert*  \n- **A = 0** — *this rule does not emit that alert*")
    st.caption("Neither output is a verdict on the room: A = 0 does not prove it is safe, and A = 1 does not prove a fire. It only describes the rule's output.")
    sid = _scenario_picker(iid, "Evaluate the rule on a scenario")
    s = sc.get_scenario(sid)
    cols = st.columns([3, 2])
    with cols[0]:
        st.plotly_chart(figs.threshold_figure(sc.DEFAULT_THRESHOLD_C, sid), key=f"{iid}__fig")
    with cols[1]:
        st.markdown(f"**Scenario {sid}** — T07 = {s['t07']:.1f} °C")
        _trace_panel(sid, sc.DEFAULT_THRESHOLD_C)
    picked = {p for p in st.session_state.get(f"{iid}__picked", set()) if p}
    if len(picked) >= 2:
        st.session_state.setdefault(_DONE, {})[iid] = True
    else:
        st.caption(f"To continue: evaluate the rule on at least two different scenarios ({len(picked)} so far).")


def _reset_tau(key: str) -> None:
    st.session_state[key] = sc.DEFAULT_THRESHOLD_C


def _render_lab(iid: str) -> None:
    tau_key = f"{iid}__tau"
    st.markdown("**Change the threshold and watch the rule's outputs flip.**")
    sid = _scenario_picker(iid, "Selected scenario")
    cols = st.columns([4, 1])
    tau = cols[0].slider("Threshold τ (°C)", sc.THRESHOLD_MIN_C, sc.THRESHOLD_MAX_C, sc.DEFAULT_THRESHOLD_C, sc.THRESHOLD_STEP_C, key=tau_key,
                         help="Range 24.0–42.0 °C in 0.5 °C steps. The comparison is inclusive (≥).")
    cols[1].button("Reset to 30.0 °C", key=f"{iid}__reset", on_click=_reset_tau, args=(tau_key,))
    pts = figs.threshold_points(tau)
    base = {p["scenario_id"]: p["alert"] for p in figs.threshold_points(sc.DEFAULT_THRESHOLD_C)}
    flipped = [p["scenario_id"] for p in pts if p["alert"] != base[p["scenario_id"]]]
    if flipped:
        st.session_state[f"{iid}__flipped"] = True
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(figs.threshold_figure(tau, sid), key=f"{iid}__fig")
    with right:
        s = sc.get_scenario(sid)
        out = model.threshold_alert(s["t07"], tau)
        st.metric(f"Scenario {sid}: rule output", f"A = {out}", f"T07 − τ = {model._clean(s['t07'] - tau):+.1f} °C", delta_color="off")
        _trace_panel(sid, tau)
    st.dataframe(pd.DataFrame([{"scenario": p["scenario_id"], "T07 (°C)": p["t07"], "A at this τ": p["alert"],
                                "flipped vs τ = 30.0": "yes" if p["scenario_id"] in flipped else "no"} for p in pts]), hide_index=True)
    st.caption("A small illustrative case set (four scenarios) — not a statistically representative validation dataset. "
               "Try τ = 41.0 °C: Scenario D's T07 equals τ exactly.")
    if st.session_state.get(f"{iid}__flipped"):
        wb.render_gate("m3_boundary", f"{iid}_boundary")
        if state.is_instance_complete(f"{iid}_boundary"):
            st.session_state.setdefault(_DONE, {})[iid] = True
    else:
        st.caption("To continue: move τ until at least one scenario's output flips, then answer the boundary question.")
