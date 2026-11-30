"""Aster architecture builder (Mission 6): component tray, pipeline builder, value trace, fault injection and repair.

Modes: component_tray | pipeline_builder | value_trace | break_pipeline | repair_pipeline
The graph, the validation list and the trace are all generated from the learner's actual pipeline (and any injected fault) by the pure
aster_architecture module - nothing here is a fixed picture. A diagram describes responsibilities; it does not prove any block works.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_figures as figs
from components.cognitive_computing import aster_scenarios as sc
from components.cognitive_computing import aster_state as state
from components.cognitive_computing import aster_ui as ui
from components.cognitive_computing import aster_workbench as wb

MODES = ("component_tray", "pipeline_builder", "value_trace", "break_pipeline", "repair_pipeline")
_DONE = "cc_aster_arch_done"
_STATUS_ICON = {"ok": "✅", "degraded": "⚠️", "missing": "❌", "bypassed": "⤼"}


def is_complete(instance_id: str) -> bool:
    return bool(st.session_state.get(_DONE, {}).get(instance_id, False)) or state.is_instance_complete(instance_id)


def _finish(iid: str) -> None:
    st.session_state.setdefault(_DONE, {})[iid] = True


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "component_tray")
    iid = config.get("instance_id", "default")
    ui.inject_css()
    fn = {"component_tray": _render_tray, "pipeline_builder": _render_builder, "value_trace": _render_trace,
          "break_pipeline": _render_break, "repair_pipeline": _render_repair}.get(mode)
    if fn is None:
        st.error(f"Unknown aster_architecture_builder mode: {mode!r}. Expected one of {MODES}.")
        return
    fn(iid, config)


def _checks_panel(pipeline_state: dict[str, Any]) -> bool:
    checks = arch.validate_pipeline(pipeline_state)
    for c in checks:
        st.markdown(f"{'✅' if c['passed'] else '❌'} {c['label']}" + (f" — _{c['detail']}_" if c["detail"] and not c["passed"] else ""))
    return all(c["passed"] for c in checks)


def _note_inspected(iid: str, key: str) -> None:
    st.session_state.setdefault(f"{iid}__inspected", set()).add(st.session_state.get(key))


# --- component tray -------------------------------------------------------------------------------------------------------------------------

def _render_tray(iid: str, config: dict[str, Any]) -> None:
    st.markdown("**The component tray.** A constrained catalog - no arbitrary code. Only some responsibilities run in Arc 0; the rest are planned.")
    worked = [c for c, v in arch.CATALOG.items() if v["readiness"] == arch.RUNS]
    planned = [c for c, v in arch.CATALOG.items() if v["readiness"] == arch.PLANNED]
    for title, ids in (("Worked in Arc 0", worked), ("Planned / conceptual (not implemented in Arc 0)", planned)):
        st.markdown(f"##### {title}")
        cols = st.columns(3)
        for n, cid in enumerate(ids):
            v = arch.CATALOG[cid]
            cols[n % 3].markdown(ui.card(v["label"], v["role"][:70] + ("…" if len(v["role"]) > 70 else ""), f"in: {v['inputs']} → out: {v['outputs']}",
                                         "ok" if v["readiness"] == arch.RUNS else "neutral"), unsafe_allow_html=True)
    key = f"{iid}__sel"
    sel = st.selectbox("Inspect a component", list(arch.CATALOG), index=None, placeholder="Choose a component…", key=key,
                       format_func=lambda c: arch.CATALOG[c]["label"], on_change=_note_inspected, args=(iid, key))
    if sel:
        v = arch.CATALOG[sel]
        st.markdown(f"**{v['label']}** — _{arch.READINESS_LABELS[v['readiness']]}_  \n**Responsibility:** {v['role']}  \n**Inputs:** {v['inputs']}  \n"
                    f"**Outputs:** {v['outputs']}  \n_{v['note']}_")
    seen = {s for s in st.session_state.get(f"{iid}__inspected", set()) if s}
    has_planned = any(arch.CATALOG[s]["readiness"] == arch.PLANNED for s in seen)
    has_worked = any(arch.CATALOG[s]["readiness"] == arch.RUNS for s in seen)
    if len(seen) >= 3 and has_planned and has_worked:
        _finish(iid)
    else:
        st.caption(f"To continue: inspect at least three components, including one worked and one planned ({len(seen)} inspected).")


# --- pipeline builder ------------------------------------------------------------------------------------------------------------------------

def _render_builder(iid: str, config: dict[str, Any]) -> None:
    st.markdown("**Build the pipeline.** Choose between five and seven stages, in order. Use structured slots - the graph below is generated from your choices.")
    saved = state.get_pipeline()
    n_key = f"{iid}__n"
    if n_key not in st.session_state and saved:
        st.session_state[n_key] = min(max(len(saved), arch.MIN_STAGES), arch.MAX_STAGES)
        for k, cid in enumerate(saved):
            st.session_state.setdefault(f"{iid}__slot{k}", cid)
    n = st.slider("Number of stages", arch.MIN_STAGES, arch.MAX_STAGES, 7, key=n_key)
    cols = st.columns(2)
    chosen: list[str | None] = []
    for k in range(n):
        with cols[k % 2]:
            chosen.append(st.selectbox(f"Stage {k + 1}", list(arch.CATALOG), index=None, placeholder="Choose a component…", key=f"{iid}__slot{k}",
                                       format_func=lambda c: arch.CATALOG[c]["label"] + ("  (planned)" if arch.CATALOG[c]["readiness"] == arch.PLANNED else "")))
    stages = [c for c in chosen if c]
    if len(chosen) != len(stages):
        st.caption("Empty slots are skipped when the graph is built.")
    pstate = arch.new_state(stages)
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(figs.architecture_figure(pstate), key=f"{iid}__fig")
    with right:
        st.markdown("**Validation**")
        ok = _checks_panel(pstate)
    if ok:
        state.set_pipeline(stages)
        state.mutate(lambda a: bp.set_architecture(a, pstate))
        st.success("Valid pipeline - saved to your Blueprint (stable component IDs).", icon="✅")
        _finish(iid)
    else:
        st.caption("To continue: satisfy every check above. Each check names one responsibility the system needs.")


# --- shared: working pipeline for later stages ----------------------------------------------------------------------------------------------------

def _working_state(faults: list[str]) -> dict[str, Any] | None:
    stages = state.get_pipeline()
    if not stages or not arch.pipeline_is_valid(arch.new_state(stages)):
        st.info("Build and validate your pipeline in the earlier step first; it is carried into this step.")
        return None
    return arch.new_state(stages, faults)


def _render_trace(iid: str, config: dict[str, Any]) -> None:
    pstate = _working_state([])
    if pstate is None:
        return
    sid = config.get("scenario", "A")
    st.markdown("**Follow one value through the system.** Select the 32.4 °C T07 reading and watch what each stage does with it.")
    s = sc.get_scenario(sid)
    st.markdown(f"Following **T07 = {s['t07']:.1f} °C** ({sc.time_label(s, 0)}) from Scenario {sid}.")
    t = arch.trace_value(pstate, sid)
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(figs.architecture_figure(pstate), key=f"{iid}__fig")
    with right:
        st.dataframe(pd.DataFrame([{"stage": arch.CATALOG[x["component"]]["label"], "status": f"{_STATUS_ICON[x['status']]} {x['status']}", "what happens": x["text"]}
                                   for x in t["steps"]]), hide_index=True)
        st.markdown(f"**Result:** {t['final_text']}")
    wb.render_gate("m6_trace_reason", f"{iid}_reason")
    if state.is_instance_complete(f"{iid}_reason"):
        _finish(iid)


def _render_break(iid: str, config: dict[str, Any]) -> None:
    base = _working_state([])
    if base is None:
        return
    st.markdown("**Break the pipeline.** Inject one controlled fault at a time and watch the diagram and trace change.")
    fk = f"{iid}__fault"
    fault = st.radio("Inject a fault", list(arch.FAULTS), index=None, key=fk, format_func=lambda f: arch.FAULTS[f]["label"])
    tried = st.session_state.setdefault(f"{iid}__tried", set())
    if fault:
        tried.add(fault)
        broken = arch.inject_fault(base, fault)
        sid = arch.FAULTS[fault]["trace_scenario"]
        st.markdown(f"Tracing Scenario {sid} through the faulty pipeline.")
        t_ok, t_bad = arch.trace_value(base, sid), arch.trace_value(broken, sid)
        left, right = st.columns([3, 2])
        with left:
            st.plotly_chart(figs.architecture_figure(broken), key=f"{iid}__fig")
        with right:
            st.markdown("**Checks with the fault**")
            _checks_panel(broken)
        st.dataframe(pd.DataFrame([{"stage": arch.CATALOG[b["component"]]["label"], "intact": f"{_STATUS_ICON[a['status']]} {a['text']}",
                                    "with fault": f"{_STATUS_ICON[b['status']]} {b['text']}"} for a, b in zip(t_ok["steps"], t_bad["steps"])]), hide_index=True)
        st.markdown(f"**Result — intact:** {t_ok['final_text']}  \n**Result — with fault:** {t_bad['final_text']}")
    if len(tried) < len(arch.FAULTS):
        st.caption(f"Inject each of the three faults at least once, then say what each one removed ({len(tried)} of {len(arch.FAULTS)} tried).")
        return
    wb.render_gate("m6_break", f"{iid}_lost")
    if state.is_instance_complete(f"{iid}_lost"):
        _finish(iid)


def _render_repair(iid: str, config: dict[str, Any]) -> None:
    base = _working_state([])
    if base is None:
        return
    st.markdown("**Repair and validate.** Pick a fault, choose a repair, and see which concrete checks pass.")
    repaired = st.session_state.setdefault(f"{iid}__repaired", set())
    fk = f"{iid}__fault"
    fault = st.radio("Faulty pipeline", [f for f in arch.FAULTS], index=None, key=fk, format_func=lambda f: arch.FAULTS[f]["label"])
    if fault:
        broken = arch.inject_fault(base, fault)
        rk = f"{iid}__repair_{fault}"
        options = arch.REPAIRS[fault]
        pick = st.radio("Choose a repair", [r for r, _l, _ok in options], index=None, key=rk, format_func=dict((r, l) for r, l, _ in options).get)
        current = broken
        if st.button("Apply repair", key=f"{iid}__apply_{fault}") and pick:
            new, effective = arch.apply_repair(broken, fault, pick)
            st.session_state[f"{iid}__last_{fault}"] = (pick, effective)
            if effective:
                repaired.add(fault)
        last = st.session_state.get(f"{iid}__last_{fault}")
        if last and last[0] == pick:
            current = arch.apply_repair(broken, fault, last[0])[0]
            if last[1]:
                st.success("That repair restores the safeguard.", icon="✅")
            else:
                st.warning("That change does not restore the safeguard: the checks below still fail.")
        elif fault in repaired:
            current = base
        st.plotly_chart(figs.architecture_figure(current), key=f"{iid}__fig")
        st.markdown("**Validation**")
        _checks_panel(current)
    if len(repaired) >= len(arch.FAULTS):
        st.success("All three faults repaired; the pipeline validates with every check passing.", icon="✅")
        _finish(iid)
    else:
        st.caption(f"To continue: repair each fault with a change that makes its failing check pass ({len(repaired)} of {len(arch.FAULTS)} repaired).")
