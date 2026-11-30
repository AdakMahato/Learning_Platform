"""Shared Streamlit helpers for the Arc 5-8 components: styling, the synthetic-data banner, the intro block and the generic data-driven gate renderer.
The renderer displays a gate and calls the pure checker; it never knows an answer. `make_ui` binds the helpers to one arc's gates, journal and state."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any, Callable

import pandas as pd
import streamlit as st

from components.cognitive_computing.cclab_gates import MISSING, WRONG

SAVE_FLUSH_SECONDS = 1.0                                   # real-browser finding: an immediate st.rerun() after a localStorage write can drop the write
_CSS = """<style>
.cclab-banner{border:1px dashed rgba(128,128,128,.55);border-radius:8px;padding:.4rem .7rem;font-size:.82rem;opacity:.9;margin-bottom:.5rem}
.cclab-chip{display:inline-block;border:1px solid rgba(128,128,128,.5);border-radius:999px;padding:0 .55rem;font-size:.78rem;margin-right:.3rem}
</style>"""


def num(v: float | None, places: int = 4) -> str:
    if v is None:
        return "-"
    return f"{v:.{places}f}".rstrip("0").rstrip(".") or "0"


def table(rows: list[dict], hide_index: bool = True) -> None:
    df = pd.DataFrame(rows)
    for c in df.columns:                                   # a column that mixes numbers and text is shown as text
        if df[c].map(type).nunique() > 1:
            df[c] = df[c].map(lambda v: v if isinstance(v, str) else num(v) if isinstance(v, float) else str(v))
    st.dataframe(df, hide_index=hide_index)


def make_ui(gates: Any, journal: SimpleNamespace, state: SimpleNamespace, note: str, finale_gate: str) -> SimpleNamespace:
    """`gates` is the arc's GateSet, `journal`/`state` its APIs, `note` the synthetic-data banner, `finale_gate` the commit gate (it has no 'Edit my answers' button)."""

    def setup(config: dict[str, Any], banner: bool = True) -> None:
        st.markdown(_CSS, unsafe_allow_html=True)
        if config.get("intro"):
            st.markdown(config["intro"])
        if banner:
            st.markdown(f'<div class="cclab-banner">ⓘ {note}</div>', unsafe_allow_html=True)

    def _key(iid: str, fid: str) -> str:
        return f"{iid}__{fid}"

    def _render_field(f, iid: str, disabled: bool) -> None:
        labels, values, k = dict(f.options), [v for v, _ in f.options], _key(iid, f.id)
        if f.kind == "single":
            horizontal = len(values) <= 5 and all(len(str(labels[v])) <= 16 for v in values)
            st.radio(f.label, values, index=None, key=k, format_func=lambda v, L=labels: L.get(v, v), disabled=disabled, horizontal=horizontal)
        elif f.kind == "multi":
            st.multiselect(f.label, values, key=k, format_func=lambda v, L=labels: L.get(v, v), disabled=disabled, placeholder="Choose…")
        elif f.kind == "number":
            st.number_input(f.label + (f" ({f.unit})" if f.unit else ""), value=None, step=0.01, format="%.4f", key=k, disabled=disabled, placeholder="Enter a number")
        elif f.kind == "rows":
            st.markdown(f"**{f.label}**")
            for rid, rlabel in f.rows:
                st.selectbox(rlabel, values, index=None, key=f"{k}__{rid}", format_func=lambda v, L=labels: L.get(v, v), disabled=disabled, placeholder="Choose…")

    def _collect(fields, iid: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for f in fields:
            if f.kind == "rows":
                vals = {rid: st.session_state.get(f"{_key(iid, f.id)}__{rid}") for rid, _ in f.rows}
                out[f.id] = {r: v for r, v in vals.items() if v is not None}
            else:
                out[f.id] = st.session_state.get(_key(iid, f.id))
        return out

    def _prepopulate(gate_id: str, iid: str, jr: dict, skip: tuple = ()) -> None:
        flag = f"{iid}__prepopulated"
        if st.session_state.get(flag):
            return
        st.session_state[flag] = True
        if not journal.gate_passed(jr, gate_id):
            return
        for fid, v in journal.gate_answers(jr, gate_id).items():
            if fid in skip:
                continue
            if isinstance(v, dict):
                for rid, rv in v.items():
                    st.session_state.setdefault(f"{_key(iid, fid)}__{rid}", rv)
            else:
                st.session_state.setdefault(_key(iid, fid), v)

    def _show_feedback(result: dict[str, Any]) -> None:
        for r in result["fields"].values():
            if r["state"] == WRONG and r.get("message"):
                st.warning(r["message"])
            for rr in (r.get("rows") or {}).values():
                if rr["state"] == WRONG and rr.get("message"):
                    st.warning(rr["message"])
        for msg in result["messages"]:
            st.warning(msg)
        if not result["passed"] and not any(r["state"] == WRONG for r in result["fields"].values()) and any(r["state"] == MISSING for r in result["fields"].values()):
            st.info("Some items are still unanswered.")

    def render_gate(gate_id: str, iid: str, context: Callable[[dict], None] | None = None, after_pass: Callable[[dict], None] | None = None, custom_fields: tuple = ()) -> None:
        """Show gate `gate_id` for instance `iid`. `context(jr)` draws any figure above the fields; `after_pass(jr)` anything shown once validated.
        Fields named in `custom_fields` are drawn by `context` itself (e.g. a slider) under the same `{iid}__{field}` session key; they are still collected and checked."""
        gate = gates.gates[gate_id]
        state.register_instance(iid, gate_id)
        jr = state.get_journal()
        _prepopulate(gate_id, iid, jr, custom_fields)
        st.markdown(f"#### {gate.title}")
        if context is not None:
            context(jr)
        st.markdown(gate.prompt)
        done = state.is_gate_instance_complete(iid)
        editing = bool(st.session_state.get(f"{iid}__editing"))
        fields = gates.fields(gate, jr)
        for f in fields:
            if f.id not in custom_fields:
                _render_field(f, iid, disabled=done and not editing)
        last_key = f"{iid}__last"
        if done and not editing:
            st.success(gate.pass_message, icon="✅")
            if gate_id != finale_gate and st.button("Edit my answers", key=f"{iid}__edit"):
                st.session_state[f"{iid}__editing"] = True
                st.rerun()
            if after_pass:
                after_pass(state.get_journal())
            return
        if st.button("Check my answers", key=f"{iid}__check", type="primary"):
            result = state.commit_gate(iid, gate_id, _collect(fields, iid))
            st.session_state[last_key] = result
            if result["passed"]:
                st.session_state[f"{iid}__editing"] = False
        result = st.session_state.get(last_key)
        if result is None:
            return
        if result["passed"]:
            st.success(gate.pass_message, icon="✅")
            if after_pass:
                after_pass(state.get_journal())
            return
        _show_feedback(result)
        n = state.attempts(iid)
        if n >= 2 and gate.hints:
            st.info(gate.hints[min(n - 2, len(gate.hints) - 1)], icon="💡")
        if n >= 3 and gate.worked:
            if st.toggle("Show the worked path", key=f"{iid}__worked"):
                st.markdown(gate.worked)

    def explored(iid: str, name: str, value, need: int) -> bool:
        """Record that control `name` took `value`; completes the exploration stage once `need` distinct values were seen."""
        if state.observe(iid, name, value) >= need:
            state.mark_done(iid)
        return state.is_explored(iid)

    def done_note(iid: str, hint: str) -> None:
        if state.is_explored(iid):
            st.success("Exploration complete - you can continue.", icon="✅")
        else:
            st.caption(hint)

    def already_passed(gate_id: str) -> bool:
        """True when the stored evidence for this gate re-validates now (a resumed session need not repeat a gated action)."""
        return journal.gate_passed(state.get_journal(), gate_id)

    def check_rows(jr: dict) -> list[dict]:
        return [{"check": k, "status": "✓ passes" if v else "✗ not yet"} for k, v in journal.arc_checks(jr).items()]

    def artifact_panel(iid: str, file_name: str) -> None:
        st.markdown("##### Export / import this arc's labbook")
        st.caption(state.persistence_note())
        st.download_button("Export labbook (JSON)", data=journal.export_json(state.get_journal()), file_name=file_name, mime="application/json", key=_key(iid, "xfer_export"))
        up = st.file_uploader("Import a labbook (JSON, up to 100 KB)", type=["json"], key=_key(iid, "xfer_upload"))
        if up is not None:
            data = up.getvalue()
            sig = (up.name, len(data))
            if st.session_state.get(_key(iid, "xfer_sig")) != sig:
                st.session_state[_key(iid, "xfer_sig")] = sig
                res = state.stage_import(data)
                st.session_state[_key(iid, "xfer_err")] = None if res["ok"] else res["errors"]
            pending = state.pending_import()
            errs = st.session_state.get(_key(iid, "xfer_err"))
            if errs:
                st.error("Import rejected - your saved work was not changed: " + "; ".join(errs))
            elif pending:
                p = pending["preview"]
                st.info(f"Preview: {p['gates_validated']} of {p['gates_total']} gates validated, {p['checks_passed']} of {p['checks_total']} checks pass (all recomputed from the file's "
                        "evidence - a 'validated' flag in a file is ignored). Confirming replaces your current labbook.")
                c = st.columns(2)
                if c[0].button("Confirm import", key=_key(iid, "xfer_confirm")):
                    state.confirm_import()
                    time.sleep(SAVE_FLUSH_SECONDS)                      # let the browser-storage write reach the page before the rerun drops this run's elements
                    st.rerun()
                if c[1].button("Cancel", key=_key(iid, "xfer_cancel")):
                    state.cancel_import()
                    st.rerun()

    def chart(fig, iid: str, name: str) -> None:
        st.plotly_chart(fig, key=_key(iid, name))

    return SimpleNamespace(setup=setup, render_gate=render_gate, explored=explored, done_note=done_note, already_passed=already_passed, check_rows=check_rows,
                           artifact_panel=artifact_panel, chart=chart, table=table, num=num, key=_key)
