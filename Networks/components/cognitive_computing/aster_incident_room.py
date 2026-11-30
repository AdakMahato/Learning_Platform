"""Aster incident room: the timeline, evidence wall and scenario comparison views.

Modes: incident_header | incident_overview | evidence_wall | hindsight_reveal | scenario_comparison
Every view derives from aster_scenarios / aster_evidence / aster_model; selecting or filtering changes the plotted data and the records shown.
Completion for the gated modes is recorded only after genuine interaction (a changed widget), never because the view rendered.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.cognitive_computing import aster_evidence as ev
from components.cognitive_computing import aster_figures as figs
from components.cognitive_computing import aster_gates as gates
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc
from components.cognitive_computing import aster_state as state
from components.cognitive_computing import aster_ui as ui
from components.cognitive_computing import aster_workbench as wb

MODES = ("incident_header", "incident_overview", "evidence_wall", "hindsight_reveal", "scenario_comparison")
_DONE = "cc_aster_room_done"
_SIGNAL_CHOICES = ("all", "T07", "T03", "smoke", "load_kw", "operator_report", "legacy_rule")
_SIGNAL_NAMES = {"all": "All channels", "T07": "T07 temperature", "T03": "T03 temperature", "smoke": "Smoke detector", "load_kw": "Electrical load",
                 "operator_report": "Operator report", "legacy_rule": "Legacy rule output"}
_SIGNAL_TO_EVID = {"T07": "T07", "T03": "T03", "smoke": "smoke", "load_kw": "load_kw", "operator_report": "operator_report", "legacy_rule": "legacy_rule"}


def is_complete(instance_id: str) -> bool:
    return st.session_state.get(_DONE, {}).get(instance_id, False) or state.is_instance_complete(instance_id)


def _finish(iid: str) -> None:
    st.session_state.setdefault(_DONE, {})[iid] = True


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "incident_overview")
    iid = config.get("instance_id", "default")
    ui.inject_css()
    dispatch = {"incident_header": _render_header, "incident_overview": _render_overview, "evidence_wall": _render_wall,
                "hindsight_reveal": _render_hindsight, "scenario_comparison": _render_comparison}
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown aster_incident_room mode: {mode!r}. Expected one of {MODES}.")
        return
    fn(config, iid)


def _note_choice(iid: str, name: str, widget_key: str) -> None:
    st.session_state.setdefault(f"{iid}__touched_{name}", set()).add(str(st.session_state.get(widget_key)))


# --- header ---------------------------------------------------------------------------------------------------------------------------

def _render_header(config: dict[str, Any], iid: str) -> None:
    sid = config.get("scenario", "A")
    s = sc.get_scenario(sid)
    st.markdown(f"##### Aster Control Room — {s['decision_clock'] or 'decision time'}")
    if config.get("narrative"):
        st.markdown(config["narrative"])
    legacy = model.run_legacy(s)
    if legacy["alert"]:
        st.error("**EAST EQUIPMENT TEMPERATURE ALERT** — legacy rule: T07 ≥ 30.0 °C", icon="🚨")
    ui.telemetry_cards(sid)
    ui.banner()


# --- overview timeline ------------------------------------------------------------------------------------------------------------------

def _render_overview(config: dict[str, Any], iid: str) -> None:
    sid = config.get("scenario", "A")
    s = sc.get_scenario(sid)
    st.markdown("**Read the incident pulse.** Pick a channel to focus it; narrow the time window to change which records are shown.")
    c1, c2 = st.columns([1, 1])
    fk = f"{iid}__focus"
    focus = c1.radio("Focus a channel", _SIGNAL_CHOICES, key=fk, format_func=_SIGNAL_NAMES.get, horizontal=False,
                     on_change=_note_choice, args=(iid, "signals", fk))
    wk = f"{iid}__window"
    window = c2.slider("Time window (minutes relative to decision time)", -6, 2, (-6, 2), key=wk,
                       on_change=_note_choice, args=(iid, "windows", wk), help="Records outside the window are hidden from the plot and the table.")
    focus_sig = None if focus == "all" else focus
    st.plotly_chart(figs.timeline_figure(sid, window=window, focus=focus_sig), key=f"{iid}__fig")
    items = ev.filter_evidence(ev.visible_evidence(sid), window=window)
    st.caption(f"{len(items)} of {len(ev.visible_evidence(sid))} decision-time records fall inside the window." +
               (" Scenario A has no earlier numeric history: only the readings at decision time were kept." if sid == "A" and len(window) == 2 else ""))
    if focus_sig:
        detail = [i for i in ev.visible_evidence(sid) if i["signal"] == _SIGNAL_TO_EVID[focus_sig]]
        if detail:
            d = detail[-1]
            st.markdown(f"**{_SIGNAL_NAMES[focus]}** — source: {ev.SOURCE_LABELS[d['source']]} · time: {d['time_label']} · status: {ev.STATUS_LABELS[d['status']]}  \n"
                        f"value: {d['value_or_summary']}  \n_Known limit:_ {d['known_limit']}")
        elif focus_sig == "legacy_rule":
            st.markdown("**Legacy rule output** — emitted by the configured alarm rule, not measured.")
    else:
        t07 = next(i for i in ev.visible_evidence(sid) if i["id"] == f"{sid}-T07")
        t03 = next(i for i in ev.visible_evidence(sid) if i["id"] == f"{sid}-T03")
        st.markdown(f"At {sc.time_label(s, 0)} the high **T07 = {t07['value_or_summary']}** and the lower **T03 = {t03['value_or_summary']}** coexist.")
    seen = st.session_state.get(f"{iid}__touched_signals", set())
    moved = bool(st.session_state.get(f"{iid}__touched_windows"))
    if len(seen) >= 3 and {"T07", "T03"} <= seen and moved:
        _finish(iid)
    else:
        st.caption(f"Inspect T07, T03 and at least one more channel, and adjust the time window, to continue ({len(seen)} channels inspected).")


# --- evidence wall ---------------------------------------------------------------------------------------------------------------------

def _render_wall(config: dict[str, Any], iid: str) -> None:
    sid = config.get("scenario", "A")
    s = sc.get_scenario(sid)
    allow_hindsight = bool(config.get("allow_hindsight", False))
    st.markdown("**The evidence wall.** One tile per evidence item. Filter by source, status and time; select a tile to see it on the timeline.")
    everything = ev.build_evidence(sid)
    cols = st.columns(3)
    sk, stk, wk = f"{iid}__src", f"{iid}__stat", f"{iid}__win"
    srcs = cols[0].multiselect("Source", list(ev.SOURCE_KINDS), default=list(ev.SOURCE_KINDS), key=sk, format_func=ev.SOURCE_LABELS.get,
                               on_change=_note_choice, args=(iid, "filters", sk))
    stats = cols[1].multiselect("Status", list(ev.STATUS_LABELS), default=list(ev.STATUS_LABELS), key=stk, format_func=ev.STATUS_LABELS.get,
                                on_change=_note_choice, args=(iid, "filters", stk))
    window = cols[2].slider("Time window (min)", -6, 2, (-6, 2), key=wk, on_change=_note_choice, args=(iid, "filters", wk))
    show_all_time = window == (-6, 2)
    shown = ev.filter_evidence(everything, sources=set(srcs), statuses=set(stats), window=None if show_all_time else window)
    visible_ids = [i["id"] for i in shown]
    selk = f"{iid}__sel"
    if visible_ids:
        names = {i["id"]: f"{i['time_label']} · {i['signal']}" for i in shown}
        sel = st.selectbox("Inspect an evidence item", visible_ids, key=selk, format_func=names.get, index=None, placeholder="Choose a tile…",
                           on_change=_note_choice, args=(iid, "tiles", selk))
    else:
        sel = None
        st.info("No evidence matches these filters.")
    grid = st.columns(3)
    for n, item in enumerate(shown):
        locked = item["status"] == "later" and not allow_hindsight
        with grid[n % 3]:
            if locked:
                st.markdown(ui.card("Later record", "⏳ Available later", "Not known at decision time; locked until hindsight is requested.", "later"), unsafe_allow_html=True)
            else:
                st.markdown(ui.evidence_card_html(item, selected=item["id"] == sel), unsafe_allow_html=True)
    chosen = next((i for i in shown if i["id"] == sel), None)
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(figs.timeline_figure(sid, highlight_t=chosen["t"] if chosen and chosen["t"] is not None else None), key=f"{iid}__fig")
    with right:
        if chosen is None:
            st.caption("Select a tile to see its provenance.")
        elif chosen["status"] == "later" and not allow_hindsight:
            st.markdown("**Available later.** This record was created after the decision. It cannot inform the 02:17 call.")
        else:
            st.markdown(f"**{chosen['id']}**  \nsource: {ev.SOURCE_LABELS[chosen['source']]}  \ntime: {chosen['time_label']}  \n"
                        f"value: {chosen['value_or_summary']}  \nstatus: {ev.STATUS_LABELS[chosen['status']]}  \nrole: {ev.ROLE_LABELS[chosen['role']]}  \n"
                        f"_Known limit:_ {chosen['known_limit']}")
    st.caption(f"{len(shown)} of {len(everything)} tiles shown.")
    tiles = st.session_state.get(f"{iid}__touched_tiles", set()) - {"None"}
    filt = bool(st.session_state.get(f"{iid}__touched_filters"))
    if len(tiles) >= 3 and filt:
        _finish(iid)
    else:
        st.caption(f"To continue: inspect at least three tiles and use a filter ({len(tiles)} tiles inspected).")


# --- hindsight reveal (Mission 4) -----------------------------------------------------------------------------------------------------------

def _render_hindsight(config: dict[str, Any], iid: str) -> None:
    sid = config.get("scenario", "A")
    art = state.get_blueprint()
    if not gates.gate_passed(art, "m4_predict"):
        st.info("🔒 The later record unlocks after you commit your prediction in the previous step.")
        return
    s = sc.get_scenario(sid)
    on = st.toggle("Reveal the later record (hindsight)", key=f"{iid}__hind")
    st.plotly_chart(figs.timeline_figure(sid, hindsight=on), key=f"{iid}__fig")
    if on:
        st.markdown("**Investigation finding recorded after the alert** — " + s["later_record"]["text"])
        st.dataframe(pd.DataFrame([
            {"": "Known at 02:17", "evidence": "T07 32.4 °C, T03 25.1 °C, smoke 0 (fresh), load 1.1 kW, flat trend, operator report"},
            {"": "Learned later", "evidence": "The T07 bracket had loosened; the probe had moved toward the exhaust path"}]), hide_index=True)
        st.caption("The finding explains the 02:17 reading. It was not available to the duty engineer, so it cannot change what was justified then.")
        wb.render_gate("m4_reveal", iid)
    else:
        st.caption("Switch the toggle to see what hindsight adds.")


# --- scenario comparison ---------------------------------------------------------------------------------------------------------------

def _render_comparison(config: dict[str, Any], iid: str) -> None:
    hindsight = bool(config.get("hindsight", True))
    fk = f"{iid}__filter"
    flt = st.radio("Show", ["all", "threshold_alert", "requires_investigation"], key=fk, horizontal=True,
                   format_func={"all": "All scenarios", "threshold_alert": "Threshold alert", "requires_investigation": "Requires investigation"}.get,
                   on_change=_note_choice, args=(iid, "filters", fk))
    rows = figs.scenario_comparison_rows(hindsight=hindsight)
    if flt == "threshold_alert":
        rows = [r for r in rows if r["is_threshold_alert"]]
    elif flt == "requires_investigation":
        rows = [r for r in rows if r["needs_investigation"]]
    df = pd.DataFrame(rows)
    if df.empty:
        st.info("No scenario matches this filter.")
    else:
        st.dataframe(df.drop(columns=["is_threshold_alert", "needs_investigation"]), hide_index=True)
    st.plotly_chart(_agreement_figure([r["scenario"] for r in rows]), key=f"{iid}__fig")
    st.caption("Four designed cases only: this shows what each signal says, not how accurate any rule is.")
    used = st.session_state.get(f"{iid}__touched_filters", set())
    if {"threshold_alert", "requires_investigation"} <= used:
        _finish(iid)
    else:
        st.caption("To continue: view both the 'Threshold alert' and 'Requires investigation' filters.")


def _agreement_figure(scenario_ids: list[str]):
    import plotly.graph_objects as go
    fig = go.Figure()
    lo, hi = 22.0, 44.0
    fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="sensors agree (T07 = T03)", line=dict(dash="dot", color=figs.C_NEUTRAL)))
    pts = [sc.get_scenario(i) for i in scenario_ids]
    fig.add_trace(go.Scatter(x=[p["t03"] for p in pts], y=[p["t07"] for p in pts], mode="markers+text", text=[p["id"] for p in pts], textposition="top center",
                             name="scenario", marker=dict(size=15, symbol=["diamond" if model.run_legacy(p)["alert"] else "diamond-open" for p in pts],
                                                          color=[figs.C_ALERT if model.run_legacy(p)["alert"] else figs.C_NEUTRAL for p in pts]),
                             hovertemplate="Scenario %{text}: T03 %{x:.1f} °C, T07 %{y:.1f} °C<extra></extra>"))
    fig.update_xaxes(title_text="T03 core-area temperature (°C)", range=[lo, hi])
    fig.update_yaxes(title_text="T07 east-exhaust temperature (°C)", range=[lo, hi])
    return figs._base_layout(fig, "Distance above the dotted line = sensor disagreement (filled = legacy alert)", 360)
