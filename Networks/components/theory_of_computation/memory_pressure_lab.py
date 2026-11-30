"""Arc 13, Mission 13.2 ("The Memory Pressure Test") - dispatched by
config["mode"]. ALSO the "toc_memory_pressure_lab" Sandbox signature
system (mode "sandbox_explore").

Makes stack memory pressure experimentally visible using REAL,
hand-built PDA strategy ATTEMPTS for 0ⁿ1ⁿ2ⁿ, executed through this
course's own PDA engine (never a second execution model) - each attempt
is a genuine machine that a learner could have proposed, tested against
real strings, and shown to fail on a real counterexample. Nothing here
ever claims impossibility (master prompt S9): this is exploratory
evidence, motivating - never substituting for - the Pumping Lemma proof
built in Mission 13.4/13.5.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, pda_graph, toc_tokens
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_cfl_memory_pressure_model as mpm

_NAMESPACE = "memory_pressure_lab"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_state", {}).setdefault(instance_id, {"tried": []})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Two real, hand-built, genuinely FLAWED strategy attempts ---------------
# Both are honest, buildable PDAs a learner might plausibly propose - never
# straw men. Each is wrong for a mathematically identifiable reason.

def _strategy_shared_pop() -> pm.PDA:
    """Push one A per 0; pop one A per 1 OR per 2 (whichever comes first) -
    accepts whenever count(0) == count(1) + count(2), which is a strictly
    WEAKER condition than the real language (e.g. it wrongly accepts
    '0012': n0=2, n1=1, n2=1)."""
    return pm.PDA(
        states=["push", "pop"], input_alphabet=["0", "1", "2"], stack_alphabet=["Z0", "A"],
        start="push", accept=set(),
        transitions=[
            pm.PDATransition("push", "0", "Z0", "push", ("Z0", "A")),
            pm.PDATransition("push", "0", "A", "push", ("A", "A")),
            pm.PDATransition("push", "1", "A", "pop", ()),
            pm.PDATransition("push", "2", "A", "pop", ()),
            pm.PDATransition("pop", "1", "A", "pop", ()),
            pm.PDATransition("pop", "2", "A", "pop", ()),
        ],
        meanings={"push": "Pushing one A per 0.", "pop": "Popping one A per 1 OR per 2, whichever arrives."},
    )


def _strategy_two_symbols_shared_stack() -> pm.PDA:
    """Push A per 0 AND B per 1 onto the SAME stack (interleaved, in
    input order); pop one symbol per 2, whatever happens to be on top -
    accepts whenever count(0) + count(1) == count(2), which is also
    strictly WEAKER than the real language (e.g. it wrongly accepts
    '0122': n0=1, n1=1, n2=2)."""
    return pm.PDA(
        states=["build", "consume"], input_alphabet=["0", "1", "2"], stack_alphabet=["Z0", "A", "B"],
        start="build", accept=set(),
        transitions=[
            pm.PDATransition("build", "0", "Z0", "build", ("Z0", "A")),
            pm.PDATransition("build", "0", "A", "build", ("A", "A")),
            pm.PDATransition("build", "0", "B", "build", ("B", "A")),
            pm.PDATransition("build", "1", "Z0", "build", ("Z0", "B")),
            pm.PDATransition("build", "1", "A", "build", ("A", "B")),
            pm.PDATransition("build", "1", "B", "build", ("B", "B")),
            pm.PDATransition("build", "2", "A", "consume", ()),
            pm.PDATransition("build", "2", "B", "consume", ()),
            pm.PDATransition("consume", "2", "A", "consume", ()),
            pm.PDATransition("consume", "2", "B", "consume", ()),
        ],
        meanings={"build": "Pushing A per 0 and B per 1, interleaved on one shared stack.",
                  "consume": "Popping one symbol (A or B, whichever is on top) per 2."},
    )


_STRATEGIES = {
    "shared_pop": ("Push per 0, pop per 1-OR-2", _strategy_shared_pop,
                   "This only ever checks count(0) == count(1) + count(2)."),
    "two_symbols": ("Two push symbols, pop per 2", _strategy_two_symbols_shared_stack,
                     "This only ever checks count(0) + count(1) == count(2)."),
}


def _test_strategy(pda: pm.PDA, w: str) -> bool:
    if pm.is_deterministic(pda):
        return pm.run_deterministic(pda, w, pm.ACCEPT_EMPTY_STACK).status == "accepted"
    return pm.check_acceptance_bounded(pda, w, pm.ACCEPT_EMPTY_STACK, max_nodes=300, max_depth=80).found_accepting_path


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "one_obligation")
    dispatch = {
        "one_obligation": _render_one_obligation,
        "two_reusable_obligations": _render_two_reusable_obligations,
        "shared_encoding": _render_shared_encoding,
        "retrieval_collision": _render_retrieval_collision,
        "strategy_repair": _render_strategy_repair,
        "nondeterminism_temptation": _render_nondeterminism_temptation,
        "branches_no_extra_memory": _render_branches_no_extra_memory,
        "counterstrategy_search": _render_counterstrategy_search,
        "evidence_vs_proof_checkpoint": _render_evidence_vs_proof_checkpoint,
        "why_proof_tool": _render_why_proof_tool,
        "bridge_to_pumping": _render_bridge_to_pumping,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_pressure_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_one_obligation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 1️⃣ One Obligation")
    st.markdown("A single family of obligations (0ⁿ1ⁿ) is comfortable for one stack, as Mission 13.1 showed. "
                "Now we add pressure.")
    w = "0011"
    toc_tokens.render_token_strip(w)
    guess = st.radio(f"For w={w!r}, will the number of obligations CREATED equal the number DISCHARGED?",
                      ["Yes - fully balanced.", "No - some obligations are left over."],
                      key=f"{instance_id}_guess", index=None)
    if st.button("Check against the real timeline", key=f"{instance_id}_run") and guess is not None:
        events = mpm.extract_obligation_timeline(pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"], w, pm.ACCEPT_EMPTY_STACK)
        created = sum(1 for e in events if e.action == 'created')
        discharged = sum(1 for e in events if e.action == 'discharged')
        st.caption(f"Real timeline: {created} obligations created, {discharged} discharged.")
        if (guess.startswith("Yes")) == (created == discharged):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - fully balanced, no pressure.")
        else:
            st.warning("Reconsider - compare the two real counts above.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified the comfortable one-obligation case.")


def _render_two_reusable_obligations(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 2️⃣ Two Reusable Obligations")
    st.markdown("Now 0ⁿ1ⁿ2ⁿ demands checking count(0)=count(1) AND count(1)=count(2) - two relationships "
                "sharing the SAME string. Try the first candidate strategy.")
    name, factory, flaw = _STRATEGIES["shared_pop"]
    pda = factory()
    st.markdown(f"**Candidate strategy:** {name}")
    st.plotly_chart(pda_graph.render_figure(pda), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string", ["012", "0012", "001122", "0011"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Run this strategy on the string", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        accepted = _test_strategy(pda, w)
        should_accept = tpm.zero_n_one_n_two_n(w)
        st.markdown(f"Strategy says: **{'ACCEPT' if accepted else 'REJECT'}**. Real answer: "
                    f"**{'ACCEPT' if should_accept else 'REJECT'}**.")
        if accepted != should_accept:
            st.error(f"Mismatch! {flaw}")
        else:
            st.success("Agrees here - but keep testing; try '0012'.")
    if is_complete(instance_id):
        st.caption("✓ Tested the first candidate strategy against a real string.")


def _render_shared_encoding(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧵 Shared Encoding")
    name, factory, flaw = _STRATEGIES["two_symbols"]
    pda = factory()
    st.markdown(f"**Candidate strategy:** {name} - 0s and 1s push DIFFERENT symbols onto the SAME stack.")
    st.plotly_chart(pda_graph.render_figure(pda), use_container_width=True, key=f"{instance_id}_g")
    w = "0122"
    toc_tokens.render_token_strip(w)
    guess = st.radio(f"When a `2` arrives and pops the top symbol, can it tell whether it popped an A "
                      f"(from a 0) or a B (from a 1)?",
                      ["Yes - the pop operation can distinguish them.",
                       "No - both sit on the same stack region, indistinguishable once on top."],
                      key=f"{instance_id}_guess", index=None)
    if st.button("Inspect the real transcript", key=f"{instance_id}_run") and guess is not None:
        events = mpm.extract_obligation_timeline(pda, w, pm.ACCEPT_EMPTY_STACK)
        for e in events:
            st.caption(f"position {e.position}: `{e.symbol}` {e.action} in state `{e.state}`")
        if guess.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the A (from the 0) and the B (from the 1) sit on the SAME stack, in the SAME "
                       "region - popped by whichever `2` happens to come next, with no way to tell them apart.")
        else:
            st.warning("Reconsider - look at the real transcript above: what does a pop transition actually check?")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified that two obligation kinds sharing one encoding space become indistinguishable.")


def _render_retrieval_collision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💥 Retrieval Collision")
    _, factory, flaw = _STRATEGIES["two_symbols"]
    pda = factory()
    w = "0122"
    accepted = _test_strategy(pda, w)
    should_accept = tpm.zero_n_one_n_two_n(w)
    toc_tokens.render_token_strip(w)
    st.markdown(f"Strategy says: **{'ACCEPT' if accepted else 'REJECT'}**. Real answer: "
                f"**{'ACCEPT' if should_accept else 'REJECT'}**.")
    if accepted != should_accept:
        st.error(f"Genuine counterexample found! {flaw} Here: n0=1, n1=1, n2=2 - not equal, "
                 "but the strategy can't tell A's from B's once popping starts, so it accepts anyway.")
    choice = st.radio("What caused this collision?",
                       ["The stack ran out of space", "The pop operation cannot distinguish WHICH kind of obligation it removed"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "cannot distinguish" in choice:
            st.success("Correct - the stack has unbounded SPACE; the problem is retrieval, not capacity.")
        else:
            st.warning("The stack never ran out of room - re-examine what the pop transitions actually check.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a genuine retrieval collision, not a capacity problem.")


def _render_strategy_repair(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Strategy Repair")
    st.markdown("Could we repair this by using a DIFFERENT stack symbol per phase, so pops know which "
                "phase they're in?")
    st.markdown(
        "Try it mentally: even if every `0` pushes A and every `1` pushes B, a `2` still needs to pop "
        "specifically the B's first (matching count(1)), and only afterward the A's (matching count(0)) - "
        "but by the time all B's are gone, the machine has already consumed some `2`s against them, so it "
        "has no way to separately verify count(0) against a DIFFERENT remaining portion of the `2`s."
    )
    choice = st.radio("Does adding a second push symbol fix the underlying problem?",
                       ["Yes, this fully repairs it", "No - it relabels the collision, it doesn't remove it"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - as the previous stage's counterexample showed directly.")
        else:
            st.warning("Go back to the counterexample from the previous stage - the repair was already tried and it still failed.")
    if is_complete(instance_id):
        st.caption("✓ Attempted a repair and confirmed it does not remove the underlying collision.")


def _render_nondeterminism_temptation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎲 The Nondeterminism Temptation")
    st.markdown("A tempting idea: 'What if the PDA just GUESSES where to switch phases?' "
                "Nondeterminism let Arc 12's machines guess successfully before - could it guess here?")
    choice = st.radio("What does nondeterminism actually add to a PDA?",
                       ["More total memory - each branch gets its own extra stack space",
                        "More freedom to EXPLORE possible paths - each branch still has only ONE stack, the same as before"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "explore" in choice.lower():
            st.success("Correct - nondeterminism is about which PATH is taken, never about how much a single path can remember.")
        else:
            st.warning("Recall Arc 12: nondeterminism means trying multiple paths, existentially - it does not multiply memory.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished nondeterminism (path choice) from memory capacity.")


def _render_branches_no_extra_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌳 Branches Do Not Create More Memory")
    st.markdown(
        "Every single branch of a nondeterministic computation is STILL just one PDA with ONE stack at "
        "that point in that branch. Guessing WHERE to switch from pushing to popping does not give any "
        "one branch a second stack, or a bigger one - it only lets the machine try several single-stack "
        "strategies and see if ANY of them accepts."
    )
    st.markdown("So: could a lucky GUESS about when to switch from counting 0s+1s to matching against 2s "
                "still hit the same shared-encoding collision from before?")
    choice = st.radio("Would guessing the switch point avoid the collision?",
                       ["Yes, a lucky guess sidesteps it", "No - whichever branch is taken still only has one shared stack, so the same collision can occur"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct.")
        else:
            st.warning("Every branch is still a single stack - guessing WHEN to switch doesn't change WHAT the stack can retrieve.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed nondeterminism does not multiply available memory per branch.")


def _render_counterstrategy_search(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Counterstrategy Search")
    st.markdown("Open exploration: test EITHER candidate strategy against several strings yourself. "
                "Can you find one that survives every test you throw at it?")
    state = _state(instance_id)
    strat_key = st.selectbox("Strategy", list(_STRATEGIES), format_func=lambda k: _STRATEGIES[k][0], key=f"{instance_id}_strat")
    pda = _STRATEGIES[strat_key][1]()
    w = st.text_input("Test string (over {0,1,2})", value="0012", key=f"{instance_id}_w")
    if st.button("Test", key=f"{instance_id}_test") and all(c in "012" for c in w):
        accepted = _test_strategy(pda, w)
        should = tpm.zero_n_one_n_two_n(w)
        state["tried"].append((strat_key, w, accepted == should))
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if accepted == should:
            st.success(f"Agrees on {w!r} (strategy: {'ACCEPT' if accepted else 'REJECT'}).")
        else:
            st.error(f"Disagrees on {w!r}! Strategy says {'ACCEPT' if accepted else 'REJECT'}, "
                     f"real answer is {'ACCEPT' if should else 'REJECT'}.")
    if state["tried"]:
        st.caption(f"Tests so far: {len(state['tried'])}, "
                   f"{sum(1 for _, _, ok in state['tried'] if not ok)} counterexample(s) found.")
    if is_complete(instance_id):
        st.caption("✓ Independently searched for a counterexample against a candidate strategy.")


def _render_evidence_vs_proof_checkpoint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Evidence vs. Proof Checkpoint")
    choice = st.radio(
        "We have now broken every strategy we tried for 0ⁿ1ⁿ2ⁿ. Does this PROVE no PDA can ever recognize it?",
        ["Yes - we tried the natural strategies and all failed, so it's proven",
         "No - this is strong evidence, but a proof must rule out EVERY possible strategy, not just the ones we thought of"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - exactly the evidence-vs-proof distinction from Arc 1 and Arc 8.")
        else:
            st.warning("Failing to find a working strategy is never the same as proving none exists.")
    if is_complete(instance_id):
        st.caption("✓ Reaffirmed that repeated engineering failure is evidence, not proof.")


def _render_why_proof_tool(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛠️ Why We Need a Proof Tool")
    st.info(
        "We need a theorem that constrains **every possible** context-free description at once - every "
        "grammar, every PDA, no matter how cleverly built - not just the specific machines we happened to try."
    )
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized the need for a universal proof method.")


def _render_bridge_to_pumping(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Bridge to the Pumping Lemma")
    st.markdown(
        "Arc 8 built exactly this kind of universal tool for REGULAR languages: the Pumping Lemma. "
        "Context-free languages have their own version - stronger in one way (it pumps TWO regions at "
        "once, since a CFG's recursion can nest in two independent places) but built on the same idea: "
        "**any sufficiently long string in the language must contain a piece that can be repeated "
        "without leaving the language.**"
    )
    if st.button("Continue to the CFL Pumping Lemma", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Bridged from exploratory pressure-testing to the need for the CFL Pumping Lemma.")


# --- Sandbox: open-ended exploration -----------------------------------------


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Memory Pressure Lab")
    st.caption("Pick a candidate strategy and any string over {0,1,2}; test it freely against the real 0ⁿ1ⁿ2ⁿ language.")
    strat_key = st.selectbox("Candidate strategy", list(_STRATEGIES), format_func=lambda k: _STRATEGIES[k][0], key=f"{instance_id}_strat")
    label, factory, flaw = _STRATEGIES[strat_key]
    pda = factory()
    st.plotly_chart(pda_graph.render_figure(pda), use_container_width=True, key=f"{instance_id}_g")
    w = st.text_input("Test string (over {0,1,2})", value="0012", key=f"{instance_id}_w")
    if not all(c in "012" for c in w):
        st.error("Use only symbols 0, 1, 2.")
        return
    toc_tokens.render_token_strip(w)
    if st.button("Run", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        accepted = _test_strategy(pda, w)
        should = tpm.zero_n_one_n_two_n(w)
        st.markdown(f"Strategy verdict: **{'ACCEPT' if accepted else 'REJECT'}**  ·  "
                    f"Real verdict: **{'ACCEPT' if should else 'REJECT'}**")
        if accepted != should:
            st.error(f"Counterexample! {flaw}")
        else:
            st.success("Agrees on this string.")
        events = mpm.extract_obligation_timeline(pda, w, pm.ACCEPT_EMPTY_STACK)
        if events:
            st.markdown("**Obligation timeline:**")
            for e in events:
                st.caption(f"position {e.position}: `{e.symbol}` {e.action} in state `{e.state}`")
    if is_complete(instance_id):
        st.caption("✓ Explored a candidate strategy's memory pressure freely.")
