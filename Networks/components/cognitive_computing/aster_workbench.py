"""Aster workbench: the generic, data-driven renderer for Arc 0's structured gates plus the exploration/dossier modes.

render(config):  mode "gate" (config.gate = a gate id from aster_gates), or one of
    mechanism_compare | mechanism_map | blueprint_view | handover_dossier | commit
is_complete(instance_id): True only after the gate validated this session, or when the Blueprint's stored evidence re-validates.
Answer keys live in aster_gates (server side); nothing here knows a correct answer.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_evidence as ev
from components.cognitive_computing import aster_figures as figs
from components.cognitive_computing import aster_gates as gates
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc
from components.cognitive_computing import aster_state as state
from components.cognitive_computing import aster_ui as ui

MODES = ("gate", "mechanism_compare", "mechanism_map", "blueprint_view", "handover_dossier", "commit")
_EXPLORED = "cc_aster_explored"


def is_complete(instance_id: str) -> bool:
    if instance_id in st.session_state.get(_EXPLORED, {}) and st.session_state[_EXPLORED][instance_id] == "done":
        return True
    return state.is_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "gate")
    iid = config.get("instance_id", "default")
    ui.inject_css()
    if mode == "gate":
        _render_gate(config["gate"], iid)
    elif mode == "mechanism_compare":
        _render_mechanism_compare(iid)
    elif mode == "mechanism_map":
        _render_mechanism_map(iid)
    elif mode == "blueprint_view":
        _render_gate("m8_basis", iid, pre=lambda: render_blueprint(state.get_blueprint()))
    elif mode == "handover_dossier":
        _render_gate("m8_dossier", iid, pre=lambda: _render_dossier(state.get_blueprint()))
    elif mode == "commit":
        _render_gate("m8_commit", iid, pre=lambda: _render_commit_context(iid))
    else:
        st.error(f"Unknown aster_workbench mode: {mode!r}. Expected one of {MODES}.")


# --- generic gate renderer ------------------------------------------------------------------------------------------------------------

def _key(iid: str, fid: str, rid: str | None = None) -> str:
    return f"{iid}__{fid}" + (f"__{rid}" if rid else "")


def _labels(f: gates.Field) -> dict[str, str]:
    return dict(f.options)


def _collect(gate: gates.Gate, iid: str) -> dict[str, Any]:
    """Current answers, read from widget state under this instance's keys."""
    answers: dict[str, Any] = {}
    for f in (_all_dynamic_fields(gate, iid) if gate.dynamic else gate.fields):
        if f.kind == "rows":
            row = {rid: st.session_state.get(_key(iid, f.id, rid)) for rid, _ in f.rows}
            answers[f.id] = {r: v for r, v in row.items() if v}
        else:
            answers[f.id] = st.session_state.get(_key(iid, f.id))
    return answers


def _all_dynamic_fields(gate: gates.Gate, iid: str) -> tuple[gates.Field, ...]:
    """Dynamic gates reveal fields from earlier answers: iterate until the field list is stable (bounded)."""
    answers: dict[str, Any] = {}
    fields = gate.dynamic(answers)
    for _ in range(3):
        answers = {f.id: st.session_state.get(_key(iid, f.id)) for f in fields}
        new = gate.dynamic(answers)
        if [f.id for f in new] == [f.id for f in fields]:
            break
        fields = new
    return fields


def _prepopulate(gate: gates.Gate, iid: str, art: dict[str, Any]) -> None:
    """Resuming: when the Blueprint already holds validated answers for this gate, show them (once) instead of an empty form."""
    flag = f"{iid}__prepopulated"
    if st.session_state.get(flag):
        return
    st.session_state[flag] = True
    stored = (art.get("gate_evidence", {}).get(gate.id) or {}).get("answers")
    if not stored or not gates.gate_passed(art, gate.id):
        return
    fields = gate.dynamic(stored) if gate.dynamic else gate.fields
    for f in fields:
        v = stored.get(f.id)
        if v is None:
            continue
        if f.kind == "rows":
            for rid, rv in (v or {}).items():
                st.session_state.setdefault(_key(iid, f.id, rid), rv)
        else:
            st.session_state.setdefault(_key(iid, f.id), v)


def _render_field(f: gates.Field, iid: str, disabled: bool) -> None:
    labels = _labels(f)
    values = [v for v, _ in f.options]
    k = _key(iid, f.id)
    if f.kind == "single":
        st.radio(f.label, values, index=None, key=k, format_func=lambda v, L=labels: L.get(v, v), disabled=disabled, help=f.help or None)
    elif f.kind == "multi":
        st.multiselect(f.label, values, key=k, format_func=lambda v, L=labels: L.get(v, v), disabled=disabled,
                       max_selections=f.max_select if f.max_select < 99 else None, placeholder="Choose…", help=f.help or None)
    elif f.kind == "number":
        st.number_input(f.label, value=None, step=0.1, key=k, disabled=disabled, placeholder="Enter a number", help=f.help or None)
    elif f.kind == "rows":
        st.markdown(f"**{f.label}**")
        cols = st.columns(2) if len(f.rows) > 4 else [st.container()]
        for n, (rid, rlabel) in enumerate(f.rows):
            with cols[n % len(cols)]:
                st.selectbox(rlabel, values, index=None, placeholder="Choose…", key=_key(iid, f.id, rid), disabled=disabled,
                             format_func=lambda v, L=labels: L.get(v, v))


def _show_feedback(gate: gates.Gate, result: dict[str, Any]) -> None:
    for fid, r in result["fields"].items():
        if r["state"] == gates.WRONG and r.get("message"):
            st.warning(r["message"])
        for rid, rr in (r.get("rows") or {}).items():
            if rr["state"] == gates.WRONG and rr.get("message"):
                st.warning(rr["message"])
    for m in result["messages"]:
        st.warning(m)
    wrong = [fid for fid, r in result["fields"].items() if r["state"] == gates.WRONG]
    missing = [fid for fid, r in result["fields"].items() if r["state"] == gates.MISSING]
    if not result["passed"] and not any(r.get("message") for r in result["fields"].values()) and not result["messages"] and not wrong and missing:
        st.info("Some items are still unanswered.")


def _render_gate(gate_id: str, iid: str, pre=None) -> None:
    gate = gates.GATES[gate_id]
    state.register_instance(iid, gate_id)
    art = state.get_blueprint()
    _prepopulate(gate, iid, art)
    st.markdown(f"#### {gate.title}")
    if pre is not None:
        pre()
    ctx = _CONTEXT.get(gate_id)
    if ctx is not None:
        ctx(iid, art)
    st.markdown(gate.prompt)
    done = state.is_instance_complete(iid)
    editing = bool(st.session_state.get(f"{iid}__editing"))
    disabled = done and not editing
    fields = _all_dynamic_fields(gate, iid) if gate.dynamic else gate.fields
    for f in fields:
        _render_field(f, iid, disabled)
    answers = _collect(gate, iid)
    last_key = f"{iid}__last"
    if done and not editing:
        ui.passed_box(gate.pass_message)
        if gate_id not in ("m8_commit",) and st.button("Edit my answers", key=f"{iid}__edit"):
            st.session_state[f"{iid}__editing"] = True
            st.rerun()
        AFTER = _AFTER_PASS.get(gate_id)
        if AFTER:
            AFTER(iid, state.get_blueprint())
        return
    if st.button("Check my answers", key=f"{iid}__check", type="primary"):
        result = state.commit_gate(iid, gate_id, answers)
        st.session_state[last_key] = result
        if result["passed"]:
            st.session_state[f"{iid}__editing"] = False
    result = st.session_state.get(last_key)
    if result is None:
        return
    if result["passed"]:
        ui.passed_box(gate.pass_message)
        AFTER = _AFTER_PASS.get(gate_id)
        if AFTER:
            AFTER(iid, state.get_blueprint())
        return
    _show_feedback(gate, result)
    n = state.attempts(iid)
    if n >= 2 and gate.hints:
        ui.hint_box(gate.hints[min(n - 2, len(gate.hints) - 1)])
    if n >= 3 and gate.worked:
        if st.toggle("Show the worked path", key=f"{iid}__worked"):
            st.markdown(gate.worked)


render_gate = _render_gate      # public alias: other Aster components embed a validated gate inside their own view


# --- context panels (shown above a gate's form) -------------------------------------------------------------------------------------------

def _ctx_telemetry(sid: str):
    def f(iid, art):
        ui.telemetry_cards(sid)
    return f


def _ctx_states(iid, art):
    rows = [{"state": v["label"], "symbol": v["symbol"], "what it allows": v["allows"], "what it does not allow": v["does_not_allow"]}
            for v in ev.SMOKE_STATES.values()]
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def _ctx_alignment(iid, art):
    cols = st.columns(2)
    with cols[0]:
        st.markdown("**Unordered, no timestamps** (as a careless merge might show it)")
        st.code("28.4 °C\n26.0 °C\n27.2 °C")
    with cols[1]:
        st.markdown("**Aligned by time** - step through the event")
        events = ev.time_alignment_events("B")
        n = st.slider("Step", 1, len(events), 1, key=f"{iid}__align_step", help="Reveal one reading at a time in time order.")
        shown = events[:n]
        st.table(pd.DataFrame([{"time": e["label"], "T07 (°C)": e["value"]} for e in shown]))
        if n >= 2:
            st.caption(f"Change so far: {shown[-1]['value']:.1f} - {shown[0]['value']:.1f} = {model._clean(shown[-1]['value'] - shown[0]['value']):.1f} °C "
                       f"over {shown[-1]['t'] - shown[0]['t']} min - possible only because the order and times are kept.")


def _ctx_trace(iid, art):
    st.latex(r"A(T_{07}) = \begin{cases} 1, & T_{07} \ge \tau \\ 0, & T_{07} < \tau \end{cases}")
    st.caption("T07 is the probe reading in °C; τ is the configured threshold in °C; A = 1 means the rule emits an alert, A = 0 means this rule "
               "does not emit that alert. Neither proves a fire or its absence.")
    ui.telemetry_cards("A", include_report=False)


def _ctx_delta(iid, art):
    st.latex(r"\Delta T = T_{07} - T_{03}")
    ui.telemetry_cards("A", include_report=False)


def _ctx_rate(iid, art):
    st.latex(r"r = \frac{T_{\text{end}} - T_{\text{start}}}{t_{\text{end}} - t_{\text{start}}}")
    st.dataframe(pd.DataFrame([{"time": e["label"], "T07 (°C)": e["value"]} for e in ev.time_alignment_events("B")]), hide_index=True)
    st.caption("Scenario B: T07 has been verified as correctly positioned in this separate incident. The rate describes this window only.")


def _calc_text(value, unit):
    return f"{value} {unit}" if value is not None else "not yet recorded"


def _ctx_save_baseline(iid, art):
    calc = art["calculations"]
    st.caption(f"Current baseline in your Blueprint: τ = {art['baseline_rule']['threshold_c']:.1f} °C, "
               f"ΔT = {_calc_text(calc['sensor_difference_c'], '°C')}, r = {_calc_text(calc['temperature_rate_c_per_min'], '°C/min')}.")
    if st.button("Reset baseline to canonical defaults", key=f"{iid}__reset_baseline",
                 help="Restores τ = 30.0 °C only; every other Blueprint section is kept."):
        state.mutate(bp.reset_baseline)
        st.toast("Baseline reset to τ = 30.0 °C. Other Blueprint content is unchanged.")


def _ctx_terms(iid, art):
    st.markdown("- **False positive** *relative to a target label*: the rule flags the target, but the label says it is absent.\n"
                "- **False negative** *relative to a target label*: the rule does not flag the target, but the label says it is present.\n"
                "- **Detection delay**: a warning arrives later than a more useful signal or policy would have given it.\n"
                "- The same output can be right for one target and wrong for another. Four hand-designed cases are not an accuracy estimate.")
    st.dataframe(pd.DataFrame(figs.scenario_comparison_rows(hindsight=True)).drop(columns=["is_threshold_alert", "needs_investigation"]),
                 hide_index=True)


def _ctx_policy_rules(iid, art):
    st.markdown("**Starter policy " + model.POLICY_VERSION + "** (a deterministic teaching policy; highest fired level wins)\n"
                "1. R1 - fresh smoke detection → URGENT INVESTIGATION\n"
                "2. R2 - rising trend + abnormal load + concerning report → URGENT INVESTIGATION (even if τ is not crossed)\n"
                "3. R3 - smoke UNKNOWN plus at least two independent risk signals → URGENT INVESTIGATION, unknown retained\n"
                "4. R4 - smoke UNKNOWN → at least INSPECT / VERIFY\n"
                "5. R5 - threshold crossing, concerning trend, abnormal load, concerning report or large sensor difference → at least INSPECT / VERIFY\n"
                "6. R6 - nothing anomalous and nothing critical unknown → MONITOR")


def _ctx_policy_matrix(iid, art):
    st.dataframe(pd.DataFrame(figs.policy_matrix_rows()), hide_index=True)
    st.caption("Performance on this tiny designed scenario set - not a general accuracy estimate.")


def _ctx_unseen(iid, art):
    ui.telemetry_cards("E")
    st.plotly_chart(figs.timeline_figure("E"), key=f"{iid}__e_timeline")
    st.caption("No ground truth is shown for this case: the evidence alone does not establish one.")


def _ctx_improve(iid, art):
    if art["limitations"]:
        st.markdown("**Limitations you recorded:** " + "; ".join(l["text"] for l in art["limitations"]))
    else:
        st.info("You have not recorded any limitation yet - revisit Missions 4 and 7.")


def _ctx_reflect(iid, art):
    hyp = art["initial_hypothesis"]
    st.markdown(f"**Your Mission 1 hypothesis:** status = `{hyp['status']}`; evidence = {', '.join(hyp['evidence_ids']) or '-'}; "
                f"next check = {', '.join(hyp['requested_checks']) or '-'}.")
    if art.get("revised_hypothesis"):
        st.markdown(f"**Your revised hypothesis (Mission 4):** `{art['revised_hypothesis'].get('status')}`")


_CONTEXT = {
    "m1_first_call": _ctx_telemetry("A"), "m2_conflict": _ctx_telemetry("A"), "m2_states": _ctx_states, "m2_alignment": _ctx_alignment, "m3_trace": _ctx_trace, "m3_delta": _ctx_delta,
    "m3_rate": _ctx_rate, "m3_save": _ctx_save_baseline, "m4_predict": _ctx_telemetry("A"), "m4_missed": _ctx_telemetry("B"), "m4_terms": _ctx_terms,
    "m7_predict": _ctx_policy_rules, "m7_compare": _ctx_policy_matrix, "m8_unseen": _ctx_unseen, "m8_improve": _ctx_improve, "m8_reflect": _ctx_reflect,
}


def _after_missed(iid, art):
    st.markdown("**Later investigation (revealed after your prediction):** " + sc.get_scenario("B")["later_record"]["text"])


_AFTER_PASS = {"m4_missed": _after_missed}


# --- Blueprint / dossier / commit -----------------------------------------------------------------------------------------------------------

def render_blueprint(art: dict[str, Any]) -> None:
    st.caption(f"Blueprint revision {art['revision']} · stage: {art['current_stage']}")
    tabs = st.tabs(["Task & hypothesis", "Evidence ledger", "Baseline & calculations", "Architecture", "Policy experiment", "Limitations"])
    with tabs[0]:
        t = art["task"]
        st.markdown(f"**{t['name']}** - {t['objective']}  \n_{t['scope_note']}_")
        h = art["initial_hypothesis"]
        st.markdown(f"Initial hypothesis: `{h['status'] or 'not recorded'}` · evidence {', '.join(h['evidence_ids']) or '-'}")
    with tabs[1]:
        if art["evidence_ledger"]:
            st.dataframe(pd.DataFrame(art["evidence_ledger"]), hide_index=True)
        else:
            st.info("No ledger yet (Mission 2).")
    with tabs[2]:
        b, c = art["baseline_rule"], art["calculations"]
        st.markdown(f"Rule `{b['id']}`: **{b['signal']} {b['operator']} {b['threshold_c']:.1f} °C** · recorded: {b['recorded']}")
        st.markdown(f"ΔT = {_calc_text(c['sensor_difference_c'], '°C')} · r = {_calc_text(c['temperature_rate_c_per_min'], '°C/min')}")
    with tabs[3]:
        if art["architecture"]["nodes"]:
            st.plotly_chart(figs.architecture_figure(arch.state_from_artifact(art["architecture"])),
                            key=f"bp_arch_{art['revision']}")
        else:
            st.info("No architecture yet (Mission 6).")
    with tabs[4]:
        pe = art["policy_experiment"]
        if pe["scenario_runs"]:
            st.dataframe(pd.DataFrame(pe["scenario_runs"]), hide_index=True)
            st.caption(f"{pe['version']} · settings {pe['settings']}")
        else:
            st.info("No policy runs yet (Mission 7).")
    with tabs[5]:
        for l in art["limitations"] or []:
            st.markdown(f"- {l['text']} _(from {l['source']})_")
        if not art["limitations"]:
            st.info("No limitations recorded yet.")


def _render_dossier(art: dict[str, Any]) -> None:
    st.markdown("**Handover dossier - status of each required element**")
    for c in gates.dossier_checks(art):
        st.markdown(f"{'✅' if c['passed'] else '❌'} {c['label']}")
    st.markdown("**Known limitations carried into the handover:**")
    for l in art["limitations"]:
        st.markdown(f"- {l['text']}")


def _render_commit_context(iid: str) -> None:
    art = state.get_blueprint()
    st.markdown("**Arc 0 completion checks (recomputed from your Blueprint)**")
    for c in gates.arc_checks(art):
        st.markdown(f"{'✅' if c['passed'] else '❌'} {c['label']}")
    hyp, rev = art["initial_hypothesis"], art.get("revised_hypothesis") or {}
    st.caption(f"Initial hypothesis: {hyp['status']} → revised: {rev.get('status', '-')}. This is an Arc 0 baseline - not a finished cognitive system.")
    export_import_panel(iid)


def export_import_panel(iid: str) -> None:
    """Course-local Blueprint backup. The ordinary progress export does NOT include this artifact."""
    with st.expander("Back up or restore your Blueprint"):
        st.caption(state.persistence_note())
        art = state.get_blueprint()
        st.download_button("Export Blueprint (JSON)", data=bp.export_json(art), file_name="aster_blueprint.json", mime="application/json",
                           key=f"{iid}__export")
        up = st.file_uploader("Import a Blueprint (JSON)", type=["json"], key=f"{iid}__upload")
        if up is not None:
            raw = up.getvalue()
            sig = (up.name, len(raw))
            if st.session_state.get(f"{iid}__upload_sig") != sig:
                st.session_state[f"{iid}__upload_sig"] = sig
                state.stage_import(raw)
            pending = state.pending_import()
            if pending is None:
                result = bp.parse_import(raw)
                st.error(result["error"] or "This file could not be imported.")
            else:
                s = pending["summary"]
                st.info(f"Preview: revision {s['revision']}, stage {s['stage']}, {s['gates_passed']} validated gates, "
                        f"{s['ledger_rows']} ledger rows, {s['architecture_stages']} architecture stages, {s['limitations']} limitations.")
                for w in pending["warnings"]:
                    st.warning(w)
                st.warning("Importing replaces your current Blueprint.")
                c1, c2 = st.columns(2)
                if c1.button("Replace my Blueprint with this file", key=f"{iid}__confirm_import"):
                    state.confirm_import()
                    st.rerun()
                if c2.button("Cancel", key=f"{iid}__cancel_import"):
                    state.cancel_import()
                    st.rerun()


# --- exploration modes (Mission 5) -----------------------------------------------------------------------------------------------------------

def _mark_explored(iid: str, item: str, need: int, required: set[str] | None = None) -> None:
    seen = st.session_state.setdefault(f"{iid}__seen", set())
    seen.add(item)
    if len(seen) >= need and (required is None or required <= seen):
        st.session_state.setdefault(_EXPLORED, {})[iid] = "done"


def _render_mechanism_compare(iid: str) -> None:
    st.markdown("#### Explicit rule versus learned model")
    choice = st.radio("Inspect a mechanism", ["rule", "learned", "retrieval", "probabilistic"], key=f"{iid}__mech", horizontal=True,
                      format_func={"rule": "Explicit rule", "learned": "Learned pattern detector", "retrieval": "Retrieval mechanism",
                                   "probabilistic": "Probabilistic inference"}.get)
    _mark_explored(iid, choice, need=4)
    if choice == "rule":
        st.markdown("**Who decides the behaviour?** An engineer writes it down: `T07 ≥ 30.0`.")
        v = st.slider("Try an input: T07 (°C)", 20.0, 40.0, 32.4, 0.1, key=f"{iid}__rule_t07")
        tau = st.slider("Configured threshold τ (°C)", 24.0, 42.0, 30.0, 0.5, key=f"{iid}__rule_tau")
        out = model.threshold_alert(v, tau)
        st.markdown(f"`{v:.1f} ≥ {tau:.1f}` is **{'true' if out else 'false'}** → A = {out}. Real computation: the rule is fully visible and "
                    "does not change unless someone edits it. It is **not** machine learning.")
    elif choice == "learned":
        st.markdown("**Who decides the behaviour?** Parameters are adjusted from examples, then evaluated on data.\n\n"
                    "*Upcoming (not implemented in Arc 0).* A learned detector can find patterns nobody wrote down - but it does not automatically "
                    "understand causes or give reliable explanations, and it can fail outside the examples it saw.")
    elif choice == "retrieval":
        st.markdown("**Who decides the behaviour?** A retrieval procedure finds prior cases that resemble the current one.\n\n"
                    "*Upcoming (not implemented in Arc 0).* Useful when history matters; only as good as the cases stored and the notion of 'similar'.")
    else:
        st.markdown("**Who decides the behaviour?** A model of dependencies and uncertainty; beliefs are updated from evidence.\n\n"
                    "*Upcoming (not implemented in Arc 0).* Makes uncertainty explicit - at the price of needing a model and numbers to put in it.")
    seen = st.session_state.get(f"{iid}__seen", set())
    st.caption(f"Inspected {len(seen)} of 4 mechanisms.")


def _render_mechanism_map(iid: str) -> None:
    data = figs.mechanism_map_data()
    ids = [m["id"] for m in data]
    names = {m["id"]: m["label"] for m in data}
    sel = st.radio("Select a mechanism to inspect", ids, key=f"{iid}__sel", horizontal=True, format_func=names.get)
    _mark_explored(iid, sel, need=4, required={"threshold"})
    st.plotly_chart(figs.mechanism_map_figure(sel), key=f"{iid}__map")
    m = next(x for x in data if x["id"] == sel)
    st.markdown(f"**{m['label']}** - _{m['status_label']}_  \n{m['blurb']}")
    seen = st.session_state.get(f"{iid}__seen", set())
    st.caption(f"Inspected {len(seen)} mechanisms (inspect at least four, including the threshold rule). "
               "Only the explicit threshold rule is worked in Arc 0; the rest are previews of upcoming arcs.")
