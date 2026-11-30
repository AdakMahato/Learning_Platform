"""Arc 13, Mission 13.1 ("What Can One Stack Coordinate?") - dispatched
by config["mode"].

Purpose (master prompt S8): rebuild the learner's mental model of PDA
memory BEFORE any pumping lemma or impossibility proof. Retrieves Arc 9's
own configuration model and Arc 12's grammar/machine correspondence.
Every claim here is grounded in a REAL PDA execution
(toc_pda_model.run_deterministic) or a REAL grammar
(toc_cfg_model/toc_cfg_engine) - never a decorative diagram.

No Pumping Lemma yet. No formal impossibility proof yet - the mission
ends on an open question, not a theorem (master prompt S8's own explicit
instruction).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, pda_graph, toc_tokens
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_finite_memory_model as fm
from components.theory_of_computation import toc_cfg_model as cm
from components.theory_of_computation import toc_cfg_engine as ce
from components.theory_of_computation import toc_cfl_memory_pressure_model as mpm

_NAMESPACE = "stack_capability_lab"

_PDA_ANBN = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
_PDA_PALINDROME = pm.ALL_REFERENCE_PDAS["palindrome_wwr"]
_CASE_ANBN = fm.CASE_ZERO_N_ONE_N
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_state", {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "retrieve_machine")
    dispatch = {
        "retrieve_machine": _render_retrieve_machine,
        "obligation_lifecycle": _render_obligation_lifecycle,
        "one_outstanding_family": _render_one_outstanding_family,
        "two_kinds_of_information": _render_two_kinds_of_information,
        "obligation_timeline": _render_obligation_timeline,
        "stack_order_attack": _render_stack_order_attack,
        "grammar_attempt": _render_grammar_attempt,
        "multiple_coordination_pressure": _render_multiple_coordination_pressure,
        "candidate_strategies": _render_candidate_strategies,
        "formal_conclusion": _render_formal_conclusion,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown stack_capability_lab mode: '{mode}'")
        return
    renderer(config)


# --- 13.1.1: retrieve the machine -------------------------------------------


def _render_retrieve_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case_file.ensure_case(_CASE_ANBN, arc_label="Arc 13")
    st.markdown("#### 🔁 Retrieve the Machine")
    st.markdown(
        "From Arc 9 and Arc 12: a PDA's full situation at any moment is a **configuration** "
        "(q, remaining input, stack) - never just the current state alone."
    )
    w = "0011"
    result = pm.run_deterministic(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    st.plotly_chart(pda_graph.render_figure(_PDA_ANBN), use_container_width=True, key=f"{instance_id}_g")
    toc_tokens.render_token_strip(w)
    step_idx = st.slider("Configuration step", 0, len(result.configurations) - 1, 0, key=f"{instance_id}_step")
    cfg = result.configurations[step_idx]
    st.code(f"state = {cfg.state}\nremaining input = {cfg.remaining_input!r}\nstack (bottom -> top) = {list(cfg.stack.symbols)}", language=None)
    st.caption("Every symbol on the stack above the bottom marker is an **unresolved obligation** - "
               "something the machine has promised to account for later.")

    choice = st.radio("What does the stack currently represent?",
                       ["The complete input read so far, symbol for symbol",
                        "A collection of unresolved obligations still waiting to be matched"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "unresolved obligations" in choice:
            st.success("Correct - the stack is not a recording of the input; it is a to-do list of what still needs matching.")
        else:
            st.warning("Not quite - step through the slider above and notice the stack never grows to the full input length pattern; it only tracks what is still unmatched.")

    if is_complete(instance_id):
        st.caption("✓ Reconstructed a real PDA configuration and identified the stack as unresolved obligations.")


# --- 13.1.2: obligation lifecycle --------------------------------------------


def _render_obligation_lifecycle(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Obligation Lifecycle")
    st.markdown("Every stack symbol lives through the same lifecycle: **created → stacked → retrieved → discharged**.")
    w = "000111"
    events = mpm.extract_obligation_timeline(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    toc_tokens.render_token_strip(w)
    for e in events:
        icon = "📥" if e.action == "created" else "📤"
        verb = "created (pushed)" if e.action == "created" else "discharged (popped)"
        st.markdown(f"{icon} position {e.position}: symbol `{e.symbol}` **{verb}** in state `{e.state}`")

    order_guess = st.multiselect(
        "Which obligations get discharged FIRST once matching begins - the ones created first, or the ones created last?",
        ["Created first (FIFO)", "Created last (LIFO)"], key=f"{instance_id}_order",
    )
    if st.button("Check", key=f"{instance_id}_check") and order_guess:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if order_guess == ["Created last (LIFO)"]:
            st.success("Correct - a stack always discharges its MOST RECENTLY created obligation first.")
        else:
            st.warning("Look at the event list above: the last `0` pushed is the first one popped when `1`s arrive.")

    if is_complete(instance_id):
        st.caption("✓ Traced a real obligation through its full created → discharged lifecycle.")


# --- 13.1.3: one outstanding family ------------------------------------------


def _render_one_outstanding_family(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👪 One Outstanding Family")
    st.markdown("For 0ⁿ1ⁿ, the stack holds exactly ONE family of obligations: unmatched `0`s.")
    w = st.selectbox("Choose a string to inspect", ["", "01", "0011", "000111"], index=2, key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    events = mpm.extract_obligation_timeline(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    peak = mpm.concurrent_pressure(events)
    st.code(f"Peak simultaneous unmatched 0-obligations: {peak.get('A', 0)}", language=None)
    st.caption(f"This always equals n for 0ⁿ1ⁿ - the stack's maximum depth scales exactly with how many 0s must still be matched.")
    if st.button("Mark inspected", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed the single obligation family 0ⁿ1ⁿ requires.")


# --- 13.1.4: two kinds of information -----------------------------------------


def _render_two_kinds_of_information(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧬 Two Kinds of Information, One Stack")
    st.markdown(
        "The palindrome machine for w#wᴿ must coordinate TWO kinds of information at once: "
        "**which phase** it is in (still pushing, or now popping to match), and **which symbols**, in order, "
        "must be matched. A single stack, together with finite control for the phase, handles both."
    )
    w = "0110#0110"
    st.plotly_chart(pda_graph.render_figure(_PDA_PALINDROME), use_container_width=True, key=f"{instance_id}_g")
    toc_tokens.render_token_strip(w)
    result = pm.check_acceptance_bounded(_PDA_PALINDROME, w, pm.ACCEPT_EMPTY_STACK, max_nodes=300, max_depth=80)
    st.markdown(f"Accepts: **{result.found_accepting_path}** (bounded search explored {result.nodes_explored} nodes).")
    choice = st.radio("This is evidence that a single stack can:",
                       ["Only ever track one kind of fact at a time",
                        "Track a genuine sequence of symbols WHILE finite control separately tracks phase"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "finite control separately" in choice:
            st.success("Correct - this is NOT yet a limitation. One stack plus finite control is already quite powerful.")
        else:
            st.warning("The # separator plus finite states already give the machine a notion of 'phase' independent of the stack's own contents.")
    if is_complete(instance_id):
        st.caption("✓ Saw a single stack coordinate two kinds of information at once (not yet a limitation).")


# --- 13.1.5: memory obligation timeline --------------------------------------


def _render_memory_obligation_timeline(config: dict[str, Any]) -> None:
    _render_obligation_timeline(config)


def _render_obligation_timeline(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📅 Memory Obligation Timeline")
    st.markdown("WHEN is an obligation created, and WHEN must it later be consulted? A timeline makes the gap visible.")
    w = "00001111"
    events = mpm.extract_obligation_timeline(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    spans = mpm.obligation_spans(events)
    toc_tokens.render_token_strip(w)
    for s in sorted(spans, key=lambda s: s.created_at):
        gap = (s.discharged_at - s.created_at) if s.discharged_at is not None else None
        st.markdown(f"`{s.symbol}` created at position **{s.created_at}**, discharged at position "
                    f"**{s.discharged_at}** - held open for **{gap}** input symbols.")
    longest = max((s.discharged_at - s.created_at for s in spans if s.discharged_at is not None), default=0)
    st.caption(f"The longest-held obligation stayed open for {longest} symbols of input - "
               "the stack had to remember it that whole time, using only LIFO access.")
    if st.button("Mark inspected", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected when obligations are created versus when they are consulted.")


# --- 13.1.6: stack order attack -----------------------------------------------


def _render_stack_order_attack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ Stack Order Attack")
    st.markdown(
        "A stack only ever exposes its **top**. Suppose a hypothetical machine needed to check the "
        "*oldest* unmatched obligation first, instead of the most recent one."
    )
    st.code("Stack (bottom -> top): Z0 A A A   <- only the rightmost A is directly accessible", language=None)
    choice = st.radio(
        "Could a PDA directly inspect or remove the BOTTOM-most 'A' without first removing everything above it?",
        ["Yes, top-of-stack access has no real restriction", "No - only the top symbol is ever directly accessible"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - this LIFO restriction is real and will matter a great deal later in this arc.")
        else:
            st.warning("A stack's defining restriction is top-only access - every earlier arc's model has enforced this.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the stack's top-only access restriction is real, not incidental.")


# --- 13.1.7: grammar attempt ---------------------------------------------------


def _render_grammar_attempt(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Compare to a Grammar")
    grammar = cm.GRAMMAR_ANBN
    st.markdown("Arc 10/12's own grammar for this language:")
    for p in grammar.productions:
        st.code(p.text(), language=None)
    st.markdown(
        "Notice the recursive production `S → 0 S 1` nests one obligation inside another, exactly the way "
        "the PDA pushes one `0` at a time and must pop them off in reverse order."
    )
    target = "0011"
    result = ce.derive_to_target_bounded(grammar, tuple(target))
    if result.status == ce.SearchStatus.FOUND:
        for step in result.trace.steps:
            st.caption(f"{cm.display_string(step.previous_form)}  ⇒  {cm.display_string(step.new_form)}  "
                       f"(via {step.production.text()})")
    choice = st.radio("The grammar's nested recursion and the PDA's nested stack obligations are:",
                       ["Unrelated coincidences", "Two views of the exact same nested structure"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "same nested structure" in choice:
            st.success("Correct - this is Arc 12's CFG↔NPDA equivalence showing up again.")
        else:
            st.warning("Compare the derivation steps above to the PDA's push/pop trace from earlier stages - the nesting matches exactly.")
    if is_complete(instance_id):
        st.caption("✓ Connected the grammar's recursive structure to the PDA's nested stack obligations.")


# --- 13.1.8: multiple coordination pressure -----------------------------------


def _render_multiple_coordination_pressure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    st.markdown("#### 🧭 Multiple Coordination Pressure")
    st.markdown("Now extend the family: **0ⁿ1ⁿ2ⁿ** - the same idea, one block further.")
    w = st.selectbox("Inspect a candidate string", ["012", "001122", "000111222"], index=1, key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    from components.theory_of_computation import toc_pumping_model as _tpm
    st.markdown(f"In the language: **{_tpm.zero_n_one_n_two_n(w)}**")
    st.markdown(
        "For 0ⁿ1ⁿ2ⁿ, what must stay coordinated? Not just 'the 0-count equals the 1-count' - the "
        "**2-count must also match both**, simultaneously."
    )
    picked = st.multiselect(
        "Which relationships must ALL hold at once for a string to belong?",
        ["count(0) = count(1)", "count(1) = count(2)", "count(0) = count(2)", "the symbols appear in 0-then-1-then-2 block order"],
        key=f"{instance_id}_picks",
    )
    if st.button("Check", key=f"{instance_id}_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = {"count(0) = count(1)", "count(1) = count(2)", "count(0) = count(2)",
                   "the symbols appear in 0-then-1-then-2 block order"}
        if set(picked) == correct:
            st.success("Correct - ALL of these must hold simultaneously.")
        else:
            st.warning("Reconsider: every one of these four conditions is required, not just some of them.")
    if is_complete(instance_id):
        st.caption("✓ Identified every coordination requirement 0ⁿ1ⁿ2ⁿ imposes.")


# --- 13.1.9: candidate strategies ----------------------------------------------


def _render_candidate_strategies(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Candidate Strategies")
    st.markdown("Before we formally prove anything, let's honestly inspect a few plausible-sounding strategies for 0ⁿ1ⁿ2ⁿ.")
    strategies = [
        ("Push every 0, then pop one per 1 AND one per 2 simultaneously somehow",
         "A single pop only removes ONE symbol per input symbol consumed - it cannot be 'spent twice', once against the 1s and again against the 2s."),
        ("Push every 0, pop one per 1 (checking count(0)=count(1)), then separately verify count(2) some other way",
         "By the time the 2s arrive, the stack that held the 0-count has already been emptied by the 1s - there is nothing left to compare the 2s against."),
        ("Use more states to remember the difference between counts",
         "Finite control (states) is bounded and fixed in advance - it cannot count an UNBOUNDED difference for arbitrarily large n."),
    ]
    for label, explanation in strategies:
        with st.container(border=True):
            st.markdown(f"**Strategy:** {label}")
            show = st.checkbox("Why doesn't this work?", key=f"{instance_id}_{hash(label) % 10_000}")
            if show:
                st.caption(explanation)
    if st.button("I've considered these strategies", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Considered several plausible strategies and why each one runs into the same wall.")


# --- 13.1.10: formal conclusion -------------------------------------------------


def _render_formal_conclusion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Where This Leaves Us")
    st.info(
        "A stack is powerful but structurally constrained: it can hold an UNBOUNDED amount of information "
        "(so 'a PDA cannot count' is false), but it only ever exposes its TOP, and once a symbol is "
        "consumed matching one obligation, it is gone - it cannot ALSO be spent matching a second, "
        "independent obligation.\n\n"
        "Before we can prove that some language lies beyond the CFL boundary, we first needed to "
        "understand exactly what one stack can and cannot keep available. That understanding is what "
        "the rest of this arc will turn into a real proof."
    )
    st.markdown("**Open question carried forward:** is there a strategy clever enough to make one stack track "
                "0ⁿ1ⁿ2ⁿ's THREE simultaneous relationships - or is this a genuine wall?")
    if st.button("Carry this question forward", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Closed Mission 13.1 with an open question, not a premature theorem.")
