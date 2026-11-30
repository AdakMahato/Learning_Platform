"""Theory of Computation - Arc 14 shared tape-rendering helpers.

Every Arc 14 component that displays a tape/head/configuration renders it
through these functions, so the visual vocabulary for "this is a tape,
here is the head, here is what just happened" stays identical everywhere
it appears - mirroring `toc_tokens.py`'s own role for Arc 1's string
tokens. Every value shown here comes directly from a real
`toc_tm_model.Configuration` (spec S58: no decorative mock transitions,
no hard-coded visual states) and always includes a plain-text status line
so nothing depends on color alone (spec S57).
"""

from __future__ import annotations

import streamlit as st

from components.theory_of_computation import toc_tm_model as tm


def render_tape(config: tm.Configuration, *, margin: int = 2) -> None:
    """A bracket-token tape strip with a '^' head marker aligned beneath
    the current cell, plus an always-present plain-text status line."""
    lo, hi = tm.tape_window(config, margin=margin)
    positions = list(range(lo, hi + 1))
    tokens = [f"[{config.tape.read(p)}]" for p in positions]
    line = " ".join(tokens)
    head_index = positions.index(config.head)
    offset = sum(len(t) + 1 for t in tokens[:head_index])
    marker = " " * offset + "^"
    st.code(line, language=None)
    st.code(marker, language=None)
    st.caption(
        f"STATE: {config.state}  ·  HEAD POSITION: {config.head}  ·  "
        f"READ SYMBOL: {config.read_symbol()!r}  ·  STEP: {config.step}"
    )


def transition_text(t: tm.TMTransition) -> str:
    direction_word = {tm.LEFT: "LEFT", tm.RIGHT: "RIGHT", tm.STAY: "STAY"}[t.direction]
    return f"({t.from_state}, read {t.read_symbol!r}) -> write {t.write_symbol!r}, move {direction_word}, goto {t.to_state}"


def render_before_after(before: tm.Configuration, transition: tm.TMTransition | None, after: tm.Configuration) -> None:
    """The Debugger's central display (spec S40): BEFORE / RULE USED /
    AFTER, every field read directly from real Configuration/TMTransition
    objects - never fabricated to match a narrative."""
    st.markdown(f"**Step {after.step}**")
    st.markdown("BEFORE:")
    render_tape(before)
    if transition is not None:
        st.markdown(f"RULE USED: `{transition_text(transition)}`")
    st.markdown("AFTER:")
    render_tape(after)


def status_label(status: str) -> str:
    return {
        tm.STATUS_ACCEPTED: "✅ ACCEPTED",
        tm.STATUS_REJECTED: "🚫 REJECTED",
        tm.STATUS_TRUNCATED: "⏳ EXECUTION LIMIT REACHED (not yet halted within this bound)",
        tm.STATUS_AMBIGUOUS: "⚠️ AMBIGUOUS (more than one transition applies - not actually deterministic here)",
        tm.STATUS_INVALID: "❌ INVALID MACHINE",
    }.get(status, status)
