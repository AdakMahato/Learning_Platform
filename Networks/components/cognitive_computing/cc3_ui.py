"""Shared Streamlit helpers for the Arc 3 components: styling, the fictional-model banner, the intro block, and the generic
data-driven gate renderer. The renderer displays a gate and calls the pure checker; it never knows an answer."""

from __future__ import annotations

from typing import Any, Callable

import pandas as pd
import streamlit as st

from components.cognitive_computing import cc3_notebook as card_mod
from components.cognitive_computing import cc3_gates as gates
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_state as state
from components.cognitive_computing.aster_gates import MISSING, WRONG

NOTE = S.UNIVERSAL_NOTE

_CSS = """<style>
.cc3-banner{border:1px dashed rgba(128,128,128,.55);border-radius:8px;padding:.4rem .7rem;font-size:.82rem;opacity:.9;margin-bottom:.5rem}
.cc3-formula{border-left:4px solid #0b7285;padding:.35rem .8rem;background:rgba(11,114,133,.08);border-radius:4px;margin:.4rem 0}
.cc3-chip{display:inline-block;border:1px solid rgba(128,128,128,.5);border-radius:999px;padding:0 .55rem;font-size:.78rem;margin-right:.3rem}
</style>"""


def setup(config: dict[str, Any], banner: bool = True) -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    intro = config.get("intro")
    if intro:
        st.markdown(intro)
    if banner:
        st.markdown(f'<div class="cc3-banner">ⓘ {NOTE}</div>', unsafe_allow_html=True)


def table(rows: list[dict], fmt: dict[str, str] | None = None, hide_index: bool = True) -> None:
    df = pd.DataFrame(rows)
    for c in df.columns:                                   # a column that mixes numbers and text (e.g. "-" for a missing value) is shown as text
        if df[c].map(type).nunique() > 1:
            df[c] = df[c].map(lambda v: v if isinstance(v, str) else num(v) if isinstance(v, float) else str(v))
    st.dataframe(df, hide_index=hide_index)


def num(v: float | None, places: int = 4) -> str:
    if v is None:
        return "-"
    return f"{v:.{places}f}".rstrip("0").rstrip(".") or "0"


# --- gate renderer -------------------------------------------------------------------------------------------------------------------------------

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
        st.number_input(f.label, value=None, step=0.01, format="%.4f", key=k, disabled=disabled, placeholder="Enter a number")


def _collect(fields, iid: str) -> dict[str, Any]:
    return {f.id: st.session_state.get(_key(iid, f.id)) for f in fields}


def _prepopulate(gate_id: str, iid: str, card: dict) -> None:
    flag = f"{iid}__prepopulated"
    if st.session_state.get(flag):
        return
    st.session_state[flag] = True
    if not card_mod.gate_passed(card, gate_id):
        return
    for fid, v in card_mod.gate_answers(card, gate_id).items():
        st.session_state.setdefault(_key(iid, fid), v)


def _show_feedback(result: dict[str, Any]) -> None:
    for r in result["fields"].values():
        if r["state"] == WRONG and r.get("message"):
            st.warning(r["message"])
    for msg in result["messages"]:
        st.warning(msg)
    if not result["passed"] and not any(r["state"] == WRONG for r in result["fields"].values()) and any(r["state"] == MISSING for r in result["fields"].values()):
        st.info("Some items are still unanswered.")


def render_gate(gate_id: str, iid: str, context: Callable[[dict], None] | None = None, after_pass: Callable[[dict], None] | None = None) -> None:
    """Show gate `gate_id` for instance `iid`. `context(card)` draws any figure above the fields; `after_pass(card)` anything shown once validated."""
    gate = gates.GATES[gate_id]
    state.register_instance(iid, gate_id)
    card = state.get_notebook()
    _prepopulate(gate_id, iid, card)
    st.markdown(f"#### {gate.title}")
    if context is not None:
        context(card)
    st.markdown(gate.prompt)
    done = state.is_gate_instance_complete(iid)
    editing = bool(st.session_state.get(f"{iid}__editing"))
    fields = gates.gate_fields(gate, card)
    for f in fields:
        _render_field(f, iid, disabled=done and not editing)
    last_key = f"{iid}__last"
    if done and not editing:
        st.success(gate.pass_message, icon="✅")
        if gate_id not in ("m8_commit",) and st.button("Edit my answers", key=f"{iid}__edit"):
            st.session_state[f"{iid}__editing"] = True
            st.rerun()
        if after_pass:
            after_pass(state.get_notebook())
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
            after_pass(state.get_notebook())
        return
    _show_feedback(result)
    n = state.attempts(iid)
    if n >= 2 and gate.hints:
        st.info(gate.hints[min(n - 2, len(gate.hints) - 1)], icon="💡")
    if n >= 3 and gate.worked:
        if st.toggle("Show the worked path", key=f"{iid}__worked"):
            st.markdown(gate.worked)


# --- shared view helpers ---------------------------------------------------------------------------------------------------------------------------------

def trace_rows(trace: dict) -> list[dict]:
    """A scalar trace as table rows (full precision stays in the engine; display is rounded to 4 places only)."""
    return [{"t": s["t"], "x_t": f"{s['x'][0]:+.0f} ({S.LABEL[int(s['x'][0])]})", "h_(t−1)": s["h_prev"][0], "input term": s["input_term"][0], "recurrent term": s["recurrent_term"][0],
             "bias": s["bias"][0], "z_t": s["z"][0], "h_t": s["h"][0], "o_t": s["o"][0], "y_t": s["y"][0]} for s in trace["steps"]]


def show_trace(trace: dict) -> None:
    table([{k: (num(v) if isinstance(v, float) else v) for k, v in r.items()} for r in trace_rows(trace)])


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
