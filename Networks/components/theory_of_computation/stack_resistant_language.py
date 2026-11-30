"""Arc 13, Mission 13.3 ("A Language That Resists the Stack") - dispatched
by config["mode"].

Continues the SAME 0ⁿ1ⁿ2ⁿ investigation from Mission 13.2 with two
genuinely NEW strategy attempts (bounded-state counting; a richer
compound stack symbol) rather than repeating 13.2's own two strategies,
then makes the "my strategy failed" vs. "all strategies fail" distinction
explicit before formally previewing the CFL Pumping Lemma's statement
(built for real in Mission 13.4). Deliberately 9 stages, not the
blueprint's rough 11 - master prompt S3/S62 both explicitly permit and
require this: two of the originally-sketched themes (nondeterministic
guessing; evidence-vs-proof) were already taught with full rigor in
Mission 13.2 using the SAME running example, and repeating them here
verbatim would only inflate the stage count without a new learner
capability - so they are retrieved in one line rather than re-taught.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, pda_graph, toc_tokens
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_cfl_pumping_model as cpm

_NAMESPACE = "stack_resistant_language"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_PDA_ANBN = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "replay_easy_pda")
    dispatch = {
        "replay_easy_pda": _render_replay_easy_pda,
        "extend_to_pressure": _render_extend_to_pressure,
        "inspect_stack_transcript": _render_inspect_stack_transcript,
        "try_extra_states": _render_try_extra_states,
        "try_richer_stack_symbols": _render_try_richer_stack_symbols,
        "my_strategy_vs_all_strategies": _render_my_strategy_vs_all,
        "formally_motivate_pumping_lemma": _render_formally_motivate,
        "completion": _render_completion,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown stack_resistant_language mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_replay_easy_pda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ▶️ Replay the Easy Machine")
    st.markdown("This machine correctly recognizes 0ⁿ1ⁿ - a comfortable single-obligation-family language.")
    st.plotly_chart(pda_graph.render_figure(_PDA_ANBN), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string", ["", "01", "0011", "000111", "010"], index=2, key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    accepted = pm.run_deterministic(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK).status == "accepted"
    st.markdown(f"Accepted: **{accepted}**")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Replayed the working 0ⁿ1ⁿ machine as a baseline.")


def _render_extend_to_pressure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➕ Extend to Pressure")
    st.markdown("Feed this SAME machine a string with a third block and see what happens - it was never built for this.")
    w = st.selectbox("Test string", ["012", "0011", "001122"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    result = pm.run_deterministic(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    st.markdown(f"Outcome: **{result.status}**")
    st.caption("This machine was never designed to recognize 0ⁿ1ⁿ2ⁿ - its failure here is expected, not yet informative "
               "about whether ANY PDA could do better.")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed the easy machine, unmodified, cannot handle the extended language.")


def _render_inspect_stack_transcript(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Inspect the Stack Transcript")
    w = "0011"
    result = pm.run_deterministic(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    toc_tokens.render_token_strip(w)
    for i, cfg in enumerate(result.configurations):
        st.code(f"step {i}: state={cfg.state}  remaining={cfg.remaining_input!r}  stack={list(cfg.stack.symbols)}", language=None)
    st.caption("Every step's full stack is visible here - nothing about a PDA's memory is hidden or magical.")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a complete, transparent stack transcript.")


def _build_bounded_counter_pda(bound: int) -> pm.PDA:
    """A genuinely different (third) strategy attempt: use `bound` extra
    FINITE-CONTROL states to count 0-vs-1 difference up to `bound`, then
    fall back to the stack for the rest. Works for n <= bound, fails
    beyond it - a real, honest demonstration that finite control cannot
    be stretched into unbounded memory (misconception #13)."""
    states = [f"diff{i}" for i in range(-bound, bound + 1)] + ["dead"]
    transitions = []
    for i in range(-bound, bound + 1):
        s = f"diff{i}"
        nxt0 = f"diff{i + 1}" if i + 1 <= bound else "dead"
        nxt1 = f"diff{i - 1}" if i - 1 >= -bound else "dead"
        transitions.append(pm.PDATransition(s, "0", "Z0", nxt0, ("Z0",)))
        transitions.append(pm.PDATransition(s, "1", "Z0", nxt1, ("Z0",)))
    transitions.append(pm.PDATransition("dead", "0", "Z0", "dead", ("Z0",)))
    transitions.append(pm.PDATransition("dead", "1", "Z0", "dead", ("Z0",)))
    return pm.PDA(states=states, input_alphabet=["0", "1"], stack_alphabet=["Z0"],
                   start="diff0", accept={"diff0"}, transitions=transitions,
                   meanings={f"diff{i}": f"count(0) - count(1) so far = {i}" for i in range(-bound, bound + 1)} | {"dead": "difference exceeded the fixed bound - permanently lost"})


def _render_try_extra_states(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔢 Try Extra States")
    bound = 3
    st.markdown(f"Third strategy: use {2*bound+1} extra states to count the 0-vs-1 difference directly in finite "
                f"control, up to ±{bound}, checking 0ⁿ1ⁿ WITHOUT the stack at all.")
    pda = _build_bounded_counter_pda(bound)
    w = st.selectbox("Test string", ["0011", "000111", "00001111"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    accepted = pm.run_deterministic(pda, w, pm.ACCEPT_FINAL_STATE).status == "accepted"
    st.markdown(f"Strategy verdict: **{'ACCEPT' if accepted else 'REJECT'}**  ·  Real verdict: "
                f"**{'ACCEPT' if pm.run_deterministic(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK).status == 'accepted' else 'REJECT'}**")
    st.caption(f"With only {bound} states of slack, n={len(w)//2} exceeds the bound as soon as n > {bound} - "
               "the machine falls into a permanent 'dead' state and can never recover, no matter how the rest of the string looks.")
    choice = st.radio("Does adding MORE states (say, 1000 instead of 3) fix this in general?",
                       ["Yes, if we use enough states", "No - any FIXED number of states still has a bound n can exceed"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - finite control is FINITE, fixed in advance, before the input length is known.")
        else:
            st.warning("Any specific number of states is still a FIXED bound - some n will always exceed it.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed finite control cannot be stretched into unbounded memory.")


def _render_try_richer_stack_symbols(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧱 Try a Richer Stack Symbol")
    st.markdown(
        "Fourth strategy: push ONE compound symbol per 0 that somehow 'remembers' it owes both a 1 AND a "
        "2. Sounds promising - but a pop still only removes ONE symbol per input symbol consumed."
    )
    pda = pm.PDA(
        states=["push", "pop1", "pop2"], input_alphabet=["0", "1", "2"], stack_alphabet=["Z0", "PAIR"],
        start="push", accept=set(),
        transitions=[
            pm.PDATransition("push", "0", "Z0", "push", ("Z0", "PAIR")),
            pm.PDATransition("push", "0", "PAIR", "push", ("PAIR", "PAIR")),
            pm.PDATransition("push", "1", "PAIR", "pop1", ()),
            pm.PDATransition("pop1", "1", "PAIR", "pop1", ()),
            pm.PDATransition("pop1", "2", "Z0", "pop2", ("Z0",)),
        ],
        meanings={"push": "pushing one PAIR per 0", "pop1": "popping one PAIR per 1 (discarding the '2' half)", "pop2": "checking 2s separately - against nothing"},
    )
    w = "0122"
    toc_tokens.render_token_strip(w)
    result = pm.check_acceptance_bounded(pda, w, pm.ACCEPT_EMPTY_STACK, max_nodes=200, max_depth=60)
    st.markdown(f"This attempt gets stuck or produces the wrong verdict: found_accepting_path={result.found_accepting_path}.")
    st.caption(
        "The compound PAIR symbol still gets fully consumed by the FIRST matching pass (against the 1s). "
        "By the time the 2s arrive, there is nothing left carrying 'still owes a 2' information - "
        "richer LABELS on stack symbols do not create a SECOND independently-accessible obligation."
    )
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed a richer stack symbol alphabet does not, by itself, add independent retrieval capability.")


def _render_my_strategy_vs_all(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 'My Strategy Failed' vs. 'All Strategies Fail'")
    st.markdown("We have now broken FOUR different strategies (Mission 13.2's two, plus this mission's two). "
                "Every one failed for a related reason: a single LIFO stack cannot keep two independent "
                "counts simultaneously retrievable once popping begins.")
    choice = st.radio(
        "What is the honest status of our claim that no PDA recognizes 0ⁿ1ⁿ2ⁿ, right now?",
        ["PROVEN - four failures is enough", "EXPERIMENTALLY SUPPORTED - strong, consistent evidence, but not yet a proof covering every conceivable PDA"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("EXPERIMENTALLY"):
            st.success(f"Correct - status: `{cpm.STATUS_EXPERIMENTALLY_SUPPORTED}`, not `{cpm.STATUS_PROVED}`.")
        else:
            st.warning("No finite number of failed attempts can rule out EVERY possible PDA - we need a proof method that reasons about all of them at once.")
    if is_complete(instance_id):
        st.caption("✓ Correctly labeled repeated engineering failure as evidence, not proof.")


def _render_formally_motivate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Formally Motivating the CFL Pumping Lemma")
    st.markdown(
        "Every one of our failed strategies broke down the same way: once a string got long enough, some "
        "piece of it had to be a genuinely REPEATABLE unit - and repeating it broke one of the required "
        "counts. That intuition is about to become a formal theorem:"
    )
    st.code(
        "For every context-free language L, there is a pumping length p such that every z ∈ L with "
        "|z| ≥ p can be written z = uvwxy, where |vwx| ≤ p, |vx| ≥ 1, and uvⁱw xⁱy ∈ L for every i ≥ 0.",
        language=None,
    )
    st.caption("Two independently-pumpable regions (v and x) - not one, unlike Arc 8's regular Pumping Lemma. "
               "Mission 13.4 builds this for real.")
    if st.button("Continue to the CFL Pumping Machine", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Previewed the exact CFL Pumping Lemma statement before building it formally.")


def _render_completion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Mission Recap")
    st.success(
        "✓ Replayed a working single-obligation PDA\n\n"
        "✓ Watched it fail on a genuinely harder language\n\n"
        "✓ Tried and broke two further strategies (bounded states; a richer stack symbol)\n\n"
        "✓ Distinguished repeated failure (evidence) from a universal proof\n\n"
        "✓ Previewed the CFL Pumping Lemma's exact statement"
    )
    if st.button("Complete", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Mission 13.3 complete.")
