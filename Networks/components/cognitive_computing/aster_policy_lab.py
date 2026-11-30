"""Aster policy lab (Mission 7): configure, trace and compare the layered teaching response policy.

Modes: configure_policy | scenario_trace | policy_comparison
Every displayed response comes from aster_model.run_policy; changing a setting re-runs the engine. This is a deterministic TEACHING policy,
not a trained classifier and not a deployable safety system.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_figures as figs
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc
from components.cognitive_computing import aster_state as state
from components.cognitive_computing import aster_ui as ui
from components.cognitive_computing import aster_workbench as wb

MODES = ("configure_policy", "scenario_trace", "policy_comparison")
_DONE = "cc_aster_policy_done"
_SETTINGS = "cc_aster_policy_settings"
_RUN_SCENARIOS = list(sc.SEEN_SCENARIO_IDS)


def is_complete(instance_id: str) -> bool:
    return bool(st.session_state.get(_DONE, {}).get(instance_id, False)) or state.is_instance_complete(instance_id)


def _finish(iid: str) -> None:
    st.session_state.setdefault(_DONE, {})[iid] = True


def current_settings() -> dict[str, Any]:
    return dict(st.session_state.get(_SETTINGS) or model.DEFAULT_SETTINGS)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "configure_policy")
    iid = config.get("instance_id", "default")
    ui.inject_css()
    st.caption("A deterministic teaching policy — not a trained classifier, not a certified fire detector, and not suitable for real safety-critical use.")
    fn = {"configure_policy": _render_configure, "scenario_trace": _render_trace, "policy_comparison": _render_comparison}.get(mode)
    if fn is None:
        st.error(f"Unknown aster_policy_lab mode: {mode!r}. Expected one of {MODES}.")
        return
    fn(iid, config)


# --- shared settings controls --------------------------------------------------------------------------------------------------------------------

def _changed(iid: str, name: str) -> None:
    st.session_state.setdefault(f"{iid}__changed", set()).add(name)


def _reset(iid: str) -> None:
    for k, v in (("tau", model.DEFAULT_SETTINGS["threshold_c"]), ("trend", True), ("corr", True), ("unk", model.UNKNOWN_PRESERVE),
                 ("single", model.INSPECT)):
        st.session_state[f"{iid}__{k}"] = v
    st.session_state[_SETTINGS] = dict(model.DEFAULT_SETTINGS)


def settings_controls(iid: str, compact: bool = False) -> dict[str, Any]:
    """Bounded policy controls (no free-form code). Writes the chosen settings to the shared session store and returns them."""
    s0 = current_settings()
    c = st.columns(2) if not compact else st.columns(1)
    with c[0]:
        tau = st.slider("Temperature threshold τ (°C)", sc.THRESHOLD_MIN_C, sc.THRESHOLD_MAX_C, float(s0["threshold_c"]), sc.THRESHOLD_STEP_C, key=f"{iid}__tau",
                        on_change=_changed, args=(iid, "tau"))
        trend = st.toggle("Consider the T07 trend", value=bool(s0["use_trend"]), key=f"{iid}__trend", on_change=_changed, args=(iid, "trend"))
        corr = st.toggle("Consider independent corroboration (T03, load, operator report)", value=bool(s0["use_corroboration"]), key=f"{iid}__corr",
                         on_change=_changed, args=(iid, "corr"))
    with c[-1]:
        unk = st.radio("How is unknown / stale evidence represented?", list(model.UNKNOWN_HANDLING_OPTIONS), key=f"{iid}__unk",
                       index=list(model.UNKNOWN_HANDLING_OPTIONS).index(s0["unknown_handling"]),
                       format_func={model.UNKNOWN_PRESERVE: "Keep it as UNKNOWN", model.UNKNOWN_AS_ZERO: "Convert it to 0 (a mistake - try it and see)"}.get,
                       on_change=_changed, args=(iid, "unk"))
        single = st.radio("Response for a single discrepant reading", list(model.SINGLE_DISCREPANT_OPTIONS), key=f"{iid}__single",
                          index=list(model.SINGLE_DISCREPANT_OPTIONS).index(s0["single_discrepant_response"]),
                          help="A lone discrepancy can be mapped to INSPECT / VERIFY or URGENT INVESTIGATION - never silently cancelled.",
                          on_change=_changed, args=(iid, "single"))
    settings = model.validate_settings({"threshold_c": tau, "use_trend": trend, "use_corroboration": corr, "unknown_handling": unk,
                                        "single_discrepant_response": single})
    st.session_state[_SETTINGS] = settings
    st.button("Reset to the starter policy", key=f"{iid}__reset", on_click=_reset, args=(iid,))
    return settings


def policy_summary(settings: dict[str, Any]) -> list[str]:
    on = lambda b: "on" if b else "OFF"  # noqa: E731
    lines = [f"R1 fresh smoke detection → {model.URGENT}",
             f"R2 rising trend + abnormal load + concerning report → {model.URGENT}" + ("" if settings["use_trend"] and settings["use_corroboration"]
                                                                                       else "  — **cannot fire with the current settings**"),
             f"R3 smoke UNKNOWN + ≥ 2 independent risk signals → {model.URGENT}",
             f"R4 smoke UNKNOWN → at least {model.INSPECT}" + ("  — **unknown is being converted to 0, so R3/R4 cannot fire**"
                                                              if settings["unknown_handling"] == model.UNKNOWN_AS_ZERO else ""),
             f"R5 anomaly (T07 ≥ {settings['threshold_c']:.1f} °C, trend, load, report, ΔT ≥ {sc.LARGE_DELTA_C} °C) → {model.INSPECT}; "
             f"a single discrepant reading → {settings['single_discrepant_response']}",
             f"R6 nothing anomalous, nothing critical unknown → {model.MONITOR}",
             f"Settings: trend {on(settings['use_trend'])} · corroboration {on(settings['use_corroboration'])}"]
    return lines


# --- modes ----------------------------------------------------------------------------------------------------------------------------------------

def _render_configure(iid: str, config: dict[str, Any]) -> None:
    settings = settings_controls(iid)
    st.markdown("**Policy summary (reflects your settings)**")
    for line in policy_summary(settings):
        st.markdown(f"- {line}")
    rows = figs.policy_matrix_rows(settings)
    st.dataframe(pd.DataFrame(rows)[["scenario", "legacy output", "layered response", "rules fired", "unknown / ignored"]], hide_index=True)
    for sid in _RUN_SCENARIOS:
        for w in model.run_policy_by_id(sid, settings)["warnings"]:
            st.warning(f"Scenario {sid}: {w}")
    changed = st.session_state.get(f"{iid}__changed", set())
    if len(changed) >= 2:
        _finish(iid)
    else:
        st.caption(f"To continue: change at least two different settings and watch the responses move ({len(changed)} changed).")


def _step_key(iid: str) -> str:
    return f"{iid}__step"


def _render_trace(iid: str, config: dict[str, Any]) -> None:
    settings = settings_controls(iid, compact=True)
    sk = f"{iid}__scenario"
    sid = st.selectbox("Scenario", _RUN_SCENARIOS, key=sk, format_func=lambda i: f"{i} - {sc.get_scenario(i)['title']}", on_change=_reset_step, args=(iid,))
    result = model.run_policy_by_id(sid, settings)
    trace = model.decision_trace(result)
    step = int(st.session_state.get(_step_key(iid), 0))
    step = max(0, min(step, len(trace)))
    ui.telemetry_cards(sid)
    b1, b2, b3 = st.columns(3)
    b1.button("◀ Previous", key=f"{iid}__prev", disabled=step <= 0, on_click=_move, args=(iid, -1))
    b2.button("Next ▶", key=f"{iid}__next", disabled=step >= len(trace), on_click=_move, args=(iid, 1))
    b3.button("⟲ Replay from start", key=f"{iid}__replay", on_click=_reset_step, args=(iid,))
    st.caption(f"Step {step} of {len(trace)}")
    st.plotly_chart(figs.decision_ladder_figure(result, step), key=f"{iid}__fig")
    if step >= 1:
        cur = trace[step - 1]
        st.markdown(f"**{cur['rule']}** — {'fired' if cur['fired'] else 'did not fire'}: {cur['reason']}  \n_Running response:_ {cur['running_response']}")
    if step >= len(trace):
        st.markdown(f"### Response: {result['response']}")
        st.markdown(f"**Evidence behind it:** {', '.join(result['evidence_used']) or '-'}  \n**Unknown:** {', '.join(result['unknowns']) or 'none'}  \n"
                    f"**Not considered:** {', '.join(result['evidence_ignored']) or 'none'}  \n"
                    f"**Hindsight label (later, not used by the policy):** {sc.get_scenario(sid)['hindsight']['text'] if sc.get_scenario(sid)['hindsight'] else 'not established'}")
        st.session_state.setdefault(f"{iid}__finished", set()).add(sid)
    done = st.session_state.get(f"{iid}__finished", set())
    if len(done) >= 2:
        state.mutate(lambda a: bp.set_policy_runs(a, settings, _RUN_SCENARIOS))
        _finish(iid)
    else:
        st.caption(f"To continue: step through the full trace for at least two scenarios ({len(done)} finished).")


def _move(iid: str, delta: int) -> None:
    st.session_state[_step_key(iid)] = max(0, int(st.session_state.get(_step_key(iid), 0)) + delta)


def _reset_step(iid: str) -> None:
    st.session_state[_step_key(iid)] = 0


def _render_comparison(iid: str, config: dict[str, Any]) -> None:
    settings = settings_controls(iid, compact=True)
    state.mutate(lambda a: bp.set_policy_runs(a, settings, _RUN_SCENARIOS))
    st.markdown("**Legacy threshold-only rule versus the layered policy (your current settings)**")
    mine = figs.policy_matrix_rows(settings)
    st.dataframe(pd.DataFrame(mine), hide_index=True)
    legacy_alerts = sum(1 for r in mine if r["legacy output"] == "ALERT")
    flagged = sum(1 for r in mine if r["layered response"] != model.MONITOR)
    st.caption(f"On this tiny designed set (four cases): the legacy rule alerts on {legacy_alerts}; the layered policy routes {flagged} to at least "
               "INSPECT / VERIFY. This is not an accuracy estimate.")
    wb.render_gate("m7_compare", f"{iid}_compare")
    if state.is_instance_complete(f"{iid}_compare"):
        _finish(iid)
