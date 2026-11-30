"""Shared Streamlit helpers for the Arc 7 components, bound to this arc's gates, labbook and state (see `cclab_ui`)."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import cc7_gates as gates
from components.cognitive_computing import cc7_journal as card_mod
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import cc7_state as state
from components.cognitive_computing.cclab_ui import make_ui, num, table                    # noqa: F401  (re-exported for the labs)

NOTE = S.UNIVERSAL_NOTE
_U = make_ui(gates.G, card_mod, state, NOTE, "m8_commit")

setup, render_gate, explored, done_note, already_passed, check_rows, artifact_panel, chart, key = (_U.setup, _U.render_gate, _U.explored, _U.done_note, _U.already_passed, _U.check_rows,
                                                                                                    _U.artifact_panel, _U.chart, _U.key)


def fidelity_note() -> None:
    st.caption("ⓘ " + S.FIDELITY)
