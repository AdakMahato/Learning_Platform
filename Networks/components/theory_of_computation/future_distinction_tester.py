"""TOC-2.4: "Can the Future Tell Them Apart?" - the defining state-
sufficiency experience of Arc 2 (spec S31-S37).

Modes via config["mode"]:
    "tester"          - pick a future continuation for two histories and
                        compare eventual membership; reused for both a
                        pair that CANNOT be separated (evidence only) and
                        a pair that CAN (a genuine distinguishing future).
    "sufficiency"      - conceptual consolidation of state sufficiency.
    "combined_memory"  - discovers that a state can summarize more than
                        one relevant fact (first symbol AND current last
                        symbol) for the starts-with-a/ends-with-b case.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_memory_model as mm, toc_model as m, toc_tokens

_NAMESPACE = "toc_future_tester"
_MIN_CONTINUATIONS_TRIED = 2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "tester": _render_tester,
        "sufficiency": _render_sufficiency,
        "combined_memory": _render_combined_memory,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown future_distinction_tester mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)



# NOTE: deliberately NOT "{_NAMESPACE}_instances" - that exact format is
# components.interaction_tracking's own key (f"{namespace}_instances"),
# and mark_interacted() below is called with this same _NAMESPACE. Reusing
# that format here previously caused mark_interacted's bool write to
# silently clobber this component's own state dict for the same
# instance_id (the identical bug already found and fixed once in Arc 1's
# specimen_tray.py - repeated here by mistake, now fixed the same way).
def _tester_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_local_state", {}).setdefault(instance_id, {"tried": set()})


def _render_tester(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case = mm.ALL_MEMORY_CASES[config.get("case_id", "case_a")]
    history_a = config.get("history_a", "10")
    history_b = config.get("history_b", "110")
    continuations = config.get("continuations", ["", "0", "1", "00", "01", "10", "11"])
    state = _tester_state(instance_id)
    case_file.ensure_case(case)

    st.markdown("#### 🔮 Can the Future Tell Them Apart?")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**History A**")
        toc_tokens.render_token_strip(history_a)
    with col2:
        st.markdown("**History B**")
        toc_tokens.render_token_strip(history_b)

    continuation = st.selectbox(
        "Choose a future continuation to test:", continuations,
        format_func=lambda c: c if c else "ε (end the string here)", key=f"{instance_id}_cont",
    )
    if st.button("Test this continuation", key=f"{instance_id}_test"):
        state["tried"].add(continuation)
        if len(state["tried"]) >= _MIN_CONTINUATIONS_TRIED:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        full_a, full_b = history_a + continuation, history_b + continuation
        result_a = m.evaluate_rule(full_a, case.hidden_rule)
        result_b = m.evaluate_rule(full_b, case.hidden_rule)
        label_a = "BELONGS" if result_a else "DOES NOT BELONG"
        label_b = "BELONGS" if result_b else "DOES NOT BELONG"
        case_file.record_tested_continuation(case.id, history_a, history_b, continuation, result_a != result_b)
        st.markdown(f"`{full_a}` → **{label_a}**")
        st.markdown(f"`{full_b}` → **{label_b}**")
        if result_a != result_b:
            st.error(
                "Does this future make the two histories behave differently? **Yes.** This is a "
                "genuine counterexample: history A and history B cannot share a memory situation, "
                "because this continuation needs a different correct answer for each."
            )
        else:
            st.success(
                "Does this future make the two histories behave differently? **No.** We have not "
                "found a future that separates them. That is evidence, not a proof that no such "
                "future exists."
            )

    st.caption(f"Continuations tried so far: {len(state['tried'])} ({', '.join(sorted(c or 'ε' for c in state['tried'])) or 'none yet'})"
               + (f" - try at least {_MIN_CONTINUATIONS_TRIED} before moving on." if len(state["tried"]) < _MIN_CONTINUATIONS_TRIED else ""))

    if is_complete(instance_id):
        st.caption("✓ Tested at least one future continuation.")


# --- Sufficiency consolidation --------------------------------------------


def _render_sufficiency(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ✅ State Sufficiency")
    st.info(
        "A memory summary is **sufficient** when keeping only that summary gives the machine "
        "everything it needs to make the correct decision for every possible continuation."
    )
    st.markdown(
        "You have now seen all three pieces:\n\n"
        "- **Too little memory** — merging histories that a future input can tell apart leads to a wrong decision.\n"
        "- **Too much memory** — keeping distinctions no future input could ever use wastes memory situations.\n"
        "- **Just enough memory** — every kept distinction matters to at least one possible future; every discarded detail never would have mattered."
    )
    choice = st.radio(
        "If every possible future continuation would behave identically for two histories, then:",
        ["The machine must still keep them in separate memory situations, just in case",
         "The machine does not need to keep these histories separate"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "does not need" in choice:
            st.success("Correct.")
        else:
            st.warning("Not quite - if no future could ever tell them apart, merging them loses nothing.")

    if is_complete(instance_id):
        st.caption("✓ Consolidated state sufficiency.")


# --- Combined memory: starts with a, ends with b --------------------------


def _render_combined_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧬 Combining Two Relevant Facts")
    st.markdown("Target language: strings that start with a and end with b.")
    st.markdown("**What facts can still matter when we eventually reach the end?**")

    options = ["What the first symbol was", "What the current last symbol is",
               "The total length of the string so far", "The number of a's seen so far"]
    picked = st.multiselect("Select every fact you think the machine needs to remember:", options,
                             key=f"{instance_id}_facts")

    if st.button("Check my selection", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.ensure_case(mm.ALL_MEMORY_CASES["case_b"])
        case_file.set_relevant_information("case_b", "the first symbol read, combined with the most recent symbol read")
        case_file.set_memory_size_estimate("case_b", len(mm.MACHINE_STARTS_A_ENDS_B.states) - 1)
        for s in mm.MACHINE_STARTS_A_ENDS_B.states:
            if s.name != "START":
                case_file.set_state_meaning("case_b", s.name, s.meaning)
        correct = {"What the first symbol was", "What the current last symbol is"}
        picked_set = set(picked)
        if picked_set == correct:
            st.success("Exactly right - only these two facts matter.")
        else:
            missing = correct - picked_set
            extra = picked_set - correct
            if missing:
                st.warning(f"Missing: {', '.join(missing)}.")
            if extra:
                st.warning(f"Not actually needed: {', '.join(extra)}. The total length and the "
                           f"number of a's seen never change whether the target condition can "
                           f"still be met.")

        st.markdown("**Combined memory situations** (first symbol × current last symbol):")
        machine = mm.MACHINE_STARTS_A_ENDS_B
        rows = [s for s in machine.states if s.name != "START"]
        for s in rows:
            marker = " — ACCEPT if the string ended here" if s.name in machine.accept else ""
            st.markdown(f"- **{s.name}** — {s.meaning}{marker}")
        st.caption("A state can summarize more than one relevant piece of information at once.")

    if is_complete(instance_id):
        st.caption("✓ Discovered the combined memory representation.")
