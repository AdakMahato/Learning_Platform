"""Arc 10, Mission 10.3 ("Grow a String, One Rule at a Time") -
dispatched by config["mode"].

Sentential forms, one-step derivation (⇒), multi-step derivation (⇒*),
and the explicit refutation that a grammar reads input. Every derivation
step here is a REAL `toc_cfg_engine.apply_step` call against the actual
grammar - never a scripted/hardcoded sequence.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "derivation_workbench"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_G = m.GRAMMAR_ANBN
_S_GROW = next(p for p in _G.productions_for("S") if p.rhs == ("0", "S", "1"))
_S_STOP = next(p for p in _G.productions_for("S") if p.is_epsilon())


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {"choices": []})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "sentential_form_intro")
    dispatch = {
        "sentential_form_intro": _render_sentential_form_intro,
        "sentential_vs_string": _render_sentential_vs_string,
        "one_step_notation": _render_one_step_notation,
        "choose_and_apply": _render_choose_and_apply,
        "explain_why_valid": _render_explain_why_valid,
        "continue_derivation": _render_continue_derivation,
        "reach_completion_and_star_notation": _render_reach_completion,
        "not_a_reading_machine": _render_not_a_reading_machine,
        "nonterminals_never_final": _render_nonterminals_never_final,
        "bounded_search_honesty": _render_bounded_search_honesty,
        "verify_a_trace": _render_verify_a_trace,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown derivation_workbench mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 10")
    renderer(config)


def _render_sentential_form_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 📝 The Sentential Form")
    st.markdown("Every derivation starts here: the sentential form is just the start symbol, `S` - "
                "not yet a string, just a placeholder waiting to be expanded.")
    st.markdown(f"Initial sentential form: `{_G.start}`")
    if st.button("I see - it starts as just the start symbol", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Saw the initial sentential form.")


def _render_sentential_vs_string(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "svs")
    st.markdown("#### 🔍 Sentential Form or Completed String?")
    items = [("0S1", False), ("0011", True), ("S", False), ("00S11", False), ("01", True)]
    idx = config.get("item_index", 0)
    form_text, is_string = items[idx % len(items)]
    choice = st.radio(f"Is `{form_text}` a completed terminal string, or still a sentential form containing a nonterminal?",
                       ["Completed terminal string", "Sentential form (still contains a nonterminal)"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        guessed_string = choice.startswith("Completed")
        if guessed_string == is_string:
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning(f"`{form_text}` {'contains an S, so it is NOT yet complete' if 'S' in form_text else 'contains only terminals, so it IS complete'}.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished a sentential form from a completed string.")


def _render_one_step_notation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "notation")
    st.markdown("#### ➡️ One-Step Derivation: ⇒")
    st.markdown("`S ⇒ 0 S 1` means: applying ONE production transforms the sentential form `S` into `0 S 1`.")
    step = e.apply_step(_G, ("S",), 0, _S_GROW)
    st.code(f"{m.display_string(step.previous_form)} ⇒ {m.display_string(step.new_form)}", language=None)
    if st.button("I understand ⇒ notation", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Introduced to one-step derivation notation.")


def _render_choose_and_apply(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "chooseapply")
    st.markdown("#### 🎛️ Choose a Production, Watch It Apply")
    state = _state(instance_id)
    trace = e.derive_leftmost(_G, state["choices"])
    form = trace.final_form()
    st.markdown(f"**Current sentential form:** `{m.display_string(form)}`")
    idx = e.leftmost_index(_G, form)
    if idx is not None:
        options = _G.productions_for(form[idx])
        choice = st.radio("Choose a production to apply to the leftmost nonterminal:", options,
                           format_func=lambda p: p.text(), key=f"{instance_id}_choice")
        if st.button("Apply", key=f"{instance_id}_apply"):
            state["choices"].append(choice)
            _mark(instance_id)
            st.rerun()
    else:
        st.success(f"Complete: `{m.display_string(form)}`")
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Chose and applied a real production via the engine.")


def _render_explain_why_valid(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whyvalid")
    st.markdown("#### 🧾 Why Was That Step Valid?")
    step = e.apply_step(_G, ("S",), 0, _S_GROW)
    st.code(f"{m.display_string(step.previous_form)} ⇒ {m.display_string(step.new_form)}  (using {step.production.text()})", language=None)
    choice = st.radio(
        "What made this step valid?",
        ["The chosen occurrence was a nonterminal, and the production's LHS matched that exact nonterminal.",
         "Any production can apply to any position, regardless of symbol.",
         "The step is valid because it produced a shorter form."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The chosen occurrence"):
            _mark(instance_id)
            st.success("Correct - a step is valid exactly when the production's LHS matches the symbol at the chosen position, and that symbol is a nonterminal.")
        else:
            st.warning("A step needs a matching nonterminal occurrence and a production whose LHS equals that nonterminal.")
    if is_complete(instance_id):
        st.caption("✓ Explained WHY a derivation step is valid, not just what it produces.")


def _render_continue_derivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "continue")
    st.markdown("#### ▶️ Continue the Derivation")
    state = _state(instance_id)
    if not state["choices"]:
        state["choices"] = [_S_GROW]
    trace = e.derive_leftmost(_G, state["choices"])
    form = trace.final_form()
    st.markdown(f"**Current sentential form:** `{m.display_string(form)}`")
    idx = e.leftmost_index(_G, form)
    if idx is not None:
        options = _G.productions_for(form[idx])
        choice = st.radio("Apply the next production:", options, format_func=lambda p: p.text(), key=f"{instance_id}_choice")
        if st.button("Apply", key=f"{instance_id}_apply"):
            state["choices"].append(choice)
            _mark(instance_id)
            st.rerun()
    else:
        st.success(f"Complete: `{m.display_string(form)}`")
    if is_complete(instance_id):
        st.caption("✓ Continued a derivation across multiple steps.")


def _render_reach_completion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reachcomplete")
    st.markdown("#### 🏁 Reaching Completion: ⇒*")
    state = _state(instance_id)
    trace = e.derive_leftmost(_G, state["choices"])
    form = trace.final_form()
    st.markdown(f"**Current sentential form:** `{m.display_string(form)}`")
    idx = e.leftmost_index(_G, form)
    if idx is not None:
        options = _G.productions_for(form[idx])
        choice = st.radio("Apply a production:", options, format_func=lambda p: p.text(), key=f"{instance_id}_choice")
        if st.button("Apply", key=f"{instance_id}_apply"):
            state["choices"].append(choice)
            st.rerun()
    else:
        st.success(f"Complete. The WHOLE multi-step chain is written `S ⇒* {m.display_string(form)}` - "
                    "the star means 'zero or more steps', collapsing the whole derivation into one relation.")
        if st.button("Mark understood", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Reached a completed derivation and learned ⇒* notation.")


def _render_not_a_reading_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "notreading")
    st.markdown("#### 🔀 Two Very Different Conveyors")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Arc 9 (PDA):**")
        st.code("INPUT → MACHINE → ACCEPT/REJECT", language=None)
    with col2:
        st.markdown("**Arc 10 (grammar):**")
        st.code("RULES → STRUCTURE → STRING", language=None)
    choice = st.radio(
        "Which conveyor consumes an existing input string, symbol by symbol?",
        ["The Arc 9 PDA conveyor.", "The Arc 10 grammar conveyor.", "Both do."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The Arc 9"):
            _mark(instance_id)
            st.success("Correct - the grammar never consumes an input; it starts from RULES and builds outward to a STRING.")
        else:
            st.warning("A PDA reads an input tape; a grammar has no input tape at all - it only generates.")
    if is_complete(instance_id):
        st.caption("✓ Explicitly contrasted the grammar conveyor with the machine-execution conveyor.")


def _render_nonterminals_never_final(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "neverfinal")
    st.markdown("#### 🎯 Nonterminals Never Survive")
    state = _state(instance_id)
    trace = e.derive_leftmost(_G, [_S_GROW, _S_STOP])
    form = trace.final_form()
    st.markdown(f"Completed derivation: `S ⇒* {m.display_string(form)}`")
    choice = st.radio("Does this completed string contain the symbol S anywhere?", ["Yes", "No"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "No":
            _mark(instance_id)
            st.success("Correct - a completed derivation's final form is entirely terminals; no nonterminal ever survives.")
        else:
            st.warning(f"Look at `{m.display_string(form)}` directly - every symbol in it is a terminal.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed nonterminals never appear in a completed string.")


def _render_bounded_search_honesty(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "boundedhonesty")
    st.markdown("#### ⏱️ Searching for a Derivation, Honestly")
    target = tuple("000111")
    if st.button("Search for a derivation of 000111 (bound: depth 2)", key=f"{instance_id}_search"):
        result = e.derive_to_target_bounded(_G, target, max_depth=2, max_states=200)
        st.session_state[f"{_STATE_KEY}_result_{instance_id}"] = result.status.value
    status = st.session_state.get(f"{_STATE_KEY}_result_{instance_id}")
    if status:
        st.code(f"Search status: {status}", language=None)
        choice = st.radio(
            f"The search reports `{status}` at this small bound. Does this PROVE `000111` is not in the language?",
            ["Yes, it proves non-membership.", "No - it only means the search didn't find one within this bound; a larger bound might."],
            key=f"{instance_id}_choice", index=None,
        )
        if st.button("Check", key=f"{instance_id}_check") and choice is not None:
            if choice.startswith("No"):
                _mark(instance_id)
                st.success("Correct - NOT_FOUND_WITHIN_BOUND is never proof of non-membership.")
            else:
                st.warning("A bounded search that fails to find a derivation has NOT proven the string is outside the language.")
    if is_complete(instance_id):
        st.caption("✓ Practiced the evidence-vs-proof distinction for bounded derivation search.")


def _render_verify_a_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verifytrace")
    st.markdown("#### 🔎 Spot-Check a Derivation Step")
    trace = e.derive_leftmost(_G, [_S_GROW, _S_GROW, _S_STOP])
    step_idx = 1
    step = trace.steps[step_idx]
    st.markdown(f"Step {step_idx}: `{m.display_string(step.previous_form)}` at position {step.expanded_index} "
                f"using `{step.production.text()}` → `{m.display_string(step.new_form)}`")
    choice = st.radio(
        "Is this step valid?",
        ["Yes - position matches a nonterminal equal to the production's LHS.",
         "No - the production doesn't apply here."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        symbol_at_position = step.previous_form[step.expanded_index]
        actually_valid = symbol_at_position == step.production.lhs
        guessed_valid = choice.startswith("Yes")
        if guessed_valid == actually_valid:
            _mark(instance_id)
            st.success(f"Correct - position {step.expanded_index} holds `{symbol_at_position}`, "
                       f"matching the production's LHS `{step.production.lhs}`.")
        else:
            st.warning(f"Check position {step.expanded_index} of `{m.display_string(step.previous_form)}` against the production's LHS.")
    if is_complete(instance_id):
        st.caption("✓ Independently verified a derivation step's validity.")
