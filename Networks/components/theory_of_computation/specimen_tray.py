"""The Specimen Tray: Arc 1's opening interaction (spec S7-S10).

The learner classifies a set of strings as BELONGS / DOES NOT BELONG to an
unrevealed rule, purely on their own judgment, before any ground truth is
shown. Reveal is all-at-once (never per-specimen as the learner goes), so
an overall impression forms before any correction happens.

Ground truth (per-specimen BELONGS/DOES NOT BELONG) is shown on reveal;
the hidden RULE itself is never stated here - only individual verdicts,
exactly like a real investigation.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_model as m, toc_tokens

_NAMESPACE = "toc_specimen_tray"
_OPTIONS = ["— not yet decided —", "BELONGS", "DOES NOT BELONG"]



# NOTE: this key is deliberately NOT "{_NAMESPACE}_instances" - that exact
# format is components.interaction_tracking's own key
# (f"{namespace}_instances"), and this module passes the same _NAMESPACE
# to mark_interacted() below. Reusing that format here previously caused
# mark_interacted's bool write to silently clobber this component's own
# state dict for the same instance_id.
_STATE_KEY = f"{_NAMESPACE}_local_state"


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(
        instance_id, {"classifications": {}, "revealed": False}
    )


def is_complete(instance_id: str) -> bool:
    return st.session_state.get(_STATE_KEY, {}).get(instance_id, {}).get("revealed", False)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    case = m.ALL_CASES[config["case_id"]]
    case_file.ensure_case(case)
    state = _state(instance_id)

    st.markdown("#### 🔬 The Specimen Tray")
    st.caption(
        "A specimen is simply one example string we are investigating. "
        "Some of the specimens below belong together; some do not."
    )

    for w in case.specimens:
        with st.container(border=True):
            toc_tokens.render_token_strip(w)
            key = f"{instance_id}_classify_{w}"
            current = state["classifications"].get(w, _OPTIONS[0])
            choice = st.selectbox(
                "Your classification", _OPTIONS,
                index=_OPTIONS.index(current), key=key, disabled=state["revealed"],
            )
            state["classifications"][w] = choice

    all_decided = (
        len(state["classifications"]) == len(case.specimens)
        and all(v != _OPTIONS[0] for v in state["classifications"].values())
    )

    if not state["revealed"]:
        if st.button("Reveal ground truth", disabled=not all_decided, key=f"{instance_id}_reveal"):
            state["revealed"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            for w in case.specimens:
                is_member = m.evaluate_rule(w, case.hidden_rule)
                case_file.record_example(case.id, w, is_positive=is_member)
                case_file.record_tested_string(case.id, w, m.membership_verdict(w, case.hidden_rule))
            st.rerun()
        if not all_decided:
            st.caption("Classify every specimen before revealing the ground truth.")
    else:
        st.markdown("**Ground truth:**")
        for w in case.specimens:
            is_member = m.evaluate_rule(w, case.hidden_rule)
            actual = "BELONGS" if is_member else "DOES NOT BELONG"
            guess = state["classifications"][w]
            match_note = "matched your guess" if guess == actual else "different from your guess"
            st.markdown(f"`{w}` → **{actual}** ({match_note})")
