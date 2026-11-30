"""Shared Streamlit helpers for the Arc 4 components: styling, the synthetic-data banner, the intro block, and the generic
data-driven gate renderer. The renderer displays a gate and calls the pure checker; it never knows an answer."""

from __future__ import annotations

from typing import Any, Callable

import pandas as pd
import streamlit as st

from components.cognitive_computing import cc4_journal as card_mod
from components.cognitive_computing import cc4_gates as gates
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import cc4_state as state
from components.cognitive_computing.aster_gates import MISSING, WRONG

NOTE = S.UNIVERSAL_NOTE

_CSS = """<style>
.cc4-banner{border:1px dashed rgba(128,128,128,.55);border-radius:8px;padding:.4rem .7rem;font-size:.82rem;opacity:.9;margin-bottom:.5rem}
.cc4-formula{border-left:4px solid #0b7285;padding:.35rem .8rem;background:rgba(11,114,133,.08);border-radius:4px;margin:.4rem 0}
.cc4-chip{display:inline-block;border:1px solid rgba(128,128,128,.5);border-radius:999px;padding:0 .55rem;font-size:.78rem;margin-right:.3rem}
</style>"""


def setup(config: dict[str, Any], banner: bool = True) -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
    intro = config.get("intro")
    if intro:
        st.markdown(intro)
    if banner:
        st.markdown(f'<div class="cc4-banner">ⓘ {NOTE}</div>', unsafe_allow_html=True)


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


def _prepopulate(gate_id: str, iid: str, card: dict, skip: tuple = ()) -> None:
    flag = f"{iid}__prepopulated"
    if st.session_state.get(flag):
        return
    st.session_state[flag] = True
    if not card_mod.gate_passed(card, gate_id):
        return
    for fid, v in card_mod.gate_answers(card, gate_id).items():
        if fid not in skip:
            st.session_state.setdefault(_key(iid, fid), v)


def _show_feedback(result: dict[str, Any]) -> None:
    for r in result["fields"].values():
        if r["state"] == WRONG and r.get("message"):
            st.warning(r["message"])
    for msg in result["messages"]:
        st.warning(msg)
    if not result["passed"] and not any(r["state"] == WRONG for r in result["fields"].values()) and any(r["state"] == MISSING for r in result["fields"].values()):
        st.info("Some items are still unanswered.")


def render_gate(gate_id: str, iid: str, context: Callable[[dict], None] | None = None, after_pass: Callable[[dict], None] | None = None, custom_fields: tuple = ()) -> None:
    """Show gate `gate_id` for instance `iid`. `context(card)` draws any figure above the fields; `after_pass(card)` anything shown once validated.
    Fields named in `custom_fields` are drawn by `context` itself (e.g. a slider) under the same `{iid}__{field}` session key; they are still collected and checked."""
    gate = gates.GATES[gate_id]
    state.register_instance(iid, gate_id)
    card = state.get_journal()
    _prepopulate(gate_id, iid, card, custom_fields)
    st.markdown(f"#### {gate.title}")
    if context is not None:
        context(card)
    st.markdown(gate.prompt)
    done = state.is_gate_instance_complete(iid)
    editing = bool(st.session_state.get(f"{iid}__editing"))
    fields = gates.gate_fields(gate, card)
    for f in fields:
        if f.id not in custom_fields:
            _render_field(f, iid, disabled=done and not editing)
    last_key = f"{iid}__last"
    if done and not editing:
        st.success(gate.pass_message, icon="✅")
        if gate_id != "m8_commit" and st.button("Edit my answers", key=f"{iid}__edit"):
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


# --- shared view helpers ---------------------------------------------------------------------------------------------------------------------------------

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


# --- shared lab helpers ---------------------------------------------------------------------------------------------------------------------------------------

def sse(model: dict, data: dict, split: str) -> tuple[int, float]:
    """(N, Σe²) for one split: the intermediate values a learner divides to get an MSE."""
    from components.cognitive_computing import cc4_cascade_model as M
    rows = [r for r in M.rows(model, data) if r["split"] == split]
    return len(rows), sum(r["residual"] ** 2 for r in rows)


def sums_table(models: list[tuple[str, dict]], data: dict, splits: tuple[str, ...] = ("train", "val")) -> None:
    rows = []
    for name, m in models:
        for split in splits:
            n, s = sse(m, data, split)
            rows.append({"model": name, "split": "training" if split == "train" else "validation", "N": n, "Σ e²": num(s, 5)})
    table(rows)


def row_table(rows_: list[dict], cols: tuple[str, ...] = ("id", "x", "t", "split", "score", "residual")) -> None:
    table([{c: (num(r[c]) if isinstance(r[c], float) else r[c]) for c in cols} for r in rows_])


def detail_card(r: dict) -> None:
    st.markdown(f"**{r['id']}** · x = {r['x']:+.1f} · target t = {r['t']} · score ŷ = {r['score']:.4f} · residual e = t − ŷ = {r['residual']:+.4f} · split: {r['split']} · snapshot {r['snapshot']} · class (ŷ ≥ 0.5) = {r['class']}")


def fidelity_note() -> None:
    st.caption("ⓘ " + S.FIDELITY)


def already_passed(gate_id: str) -> bool:
    """True when the stored journal evidence for this gate re-validates now (a resumed session need not repeat a gated action)."""
    return card_mod.gate_passed(state.get_journal(), gate_id)
