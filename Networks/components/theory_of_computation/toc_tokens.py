"""Theory of Computation - shared low-level string-token rendering helpers.

Every Arc 1 component that displays a string as individual symbol tokens
(Specimen Tray, String Anatomy, Sigma-star Explorer, Concatenation View)
renders it through these two functions, so the visual vocabulary for "this
is a string, one symbol at a time" stays identical everywhere it appears.

Deliberately plain Streamlit primitives (st.code / st.columns / st.button) -
no raw unsafe_allow_html anywhere in this module, both because it isn't
needed for a bracket-token look and because hidden HTML is an explicit
answer-leakage risk this course must avoid.
"""

from __future__ import annotations

import streamlit as st

from components.theory_of_computation import toc_model as m


def token_strip_text(w: str) -> str:
    """The "[1] [0] [1] [1]" bracket-token rendering of a string. Returns a
    clearly-labeled empty-sequence marker for epsilon, never a blank
    string that could be mistaken for missing content."""
    if w == m.EPSILON:
        return "( no symbols - the empty sequence )"
    return " ".join(f"[{ch}]" for ch in w)


def render_token_strip(w: str, *, caption: bool = True) -> None:
    """Render a string as a bracket-token strip, with the raw string shown
    as a secondary caption underneath (per Arc 1 spec S8)."""
    st.code(token_strip_text(w), language=None)
    if caption:
        raw_label = "ε (raw form)" if w == m.EPSILON else f'"{w}" (raw form)'
        st.caption(raw_label)


def render_anatomy_strip(w: str, key_prefix: str) -> int | None:
    """An interactive token strip where clicking a symbol reveals its
    position. Returns the 1-indexed position of the most recently clicked
    token this render (persisted across reruns via session_state under
    `key_prefix`), or None if nothing has been clicked yet.

    Renders nothing clickable for epsilon - callers handle that case
    separately, since there is nothing to click.
    """
    state_key = f"{key_prefix}_anatomy_clicked_position"
    symbols = m.tokenize(w)
    if not symbols:
        return None

    cols = st.columns(len(symbols))
    for i, (col, ch) in enumerate(zip(cols, symbols), start=1):
        with col:
            if st.button(f"[{ch}]", key=f"{key_prefix}_anatomy_pos_{i}", use_container_width=True):
                st.session_state[state_key] = i
            st.caption(f"pos {i}")

    return st.session_state.get(state_key)
