"""Arc 12, Mission 12.4 ("From Stack Runs Back to Rules") - dispatched by
config["mode"]. The PDA-to-CFG Explorer: reconstructs an actual grammar
from Arc 9's OWN zero_n_one_n_empty_stack PDA (toc_pda_transform.py) -
the SAME machine, deliberately, so this mission reads as "go the other
way on something you already know" rather than a brand-new example.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pda_transform as pt
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import pda_graph
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "pda_to_cfg_explorer"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_PDA = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
_MODE = pm.ACCEPTANCE_MODE_OF_REFERENCE["zero_n_one_n_empty_stack"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _construction() -> pt.PDAToCFGConstruction:
    return pt.construct_cfg_from_pda(_PDA, _MODE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "inspect_normalized_pda")
    dispatch = {
        "inspect_normalized_pda": _render_inspect_normalized,
        "identify_stack_obligations": _render_identify_obligations,
        "inspect_computation_segment": _render_inspect_segment,
        "complete_obligation_removal": _render_complete_removal,
        "introduce_summary_variable": _render_introduce_variable,
        "interpret_summary_variable": _render_interpret_variable,
        "construct_simple_production": _render_construct_simple,
        "handle_nested_and_split_computation": _render_nested_and_split,
        "handle_alternatives": _render_alternatives,
        "build_small_grammar": _render_build_grammar,
        "generate_with_grammar": _render_generate,
        "run_source_pda": _render_run_source,
        "compare_pda_and_grammar": _render_compare,
        "formalize_relationship": _render_formalize,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown pda_to_cfg_explorer mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_inspect_normalized(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspectnorm")
    st.markdown("#### 🔍 The Same Machine, Going the Other Way")
    st.plotly_chart(pda_graph.render_figure(_PDA), use_container_width=True, key=f"{instance_id}_g")
    c = _construction()
    st.markdown(f"This machine is already in the required 'primitive push/pop' shape - "
                f"{c.logs[1].description}")
    if st.button("I recognize this machine", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recognized Arc 9's own machine, now viewed for reverse construction.")


def _render_identify_obligations(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "identifyobl")
    st.markdown("#### 📦 What Does Each Push Represent?")
    choice = st.radio("Every push of A onto the stack (reading a 0) represents:",
                       ["A random marker with no meaning.", "One stack obligation that must eventually be popped by a matching 1."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("One stack obligation"):
            _mark(instance_id)
            st.success("Correct - this is exactly the obligation the grammar variable will summarize.")
        else:
            st.warning("Reconsider - what must eventually happen to every pushed A?")
    if is_complete(instance_id):
        st.caption("✓ Identified what a stack push represents.")


def _render_inspect_segment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspectsegment")
    st.markdown("#### 🧩 One Computation Segment")
    run = pm.run_deterministic(_PDA, "01", _MODE, max_steps=10)
    for i, c in enumerate(run.configurations):
        st.markdown(f"C{i}: state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, stack=`{''.join(c.stack.display_top_to_bottom())}`")
    st.markdown("This whole run - from pushing A to popping that SAME A - is one complete, balanced segment.")
    if st.button("I see the balanced segment", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected one complete, balanced computation segment.")


def _render_complete_removal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "completeremoval")
    st.markdown("#### ✅ Complete Obligation Removal")
    st.markdown("At the end of the segment above, the pushed A has been popped - the stack is back to "
                "EXACTLY where it started (just Z0). Nothing above it was disturbed.")
    choice = st.radio("Why does this matter for building a grammar?",
                       ["It doesn't - the states along the way matter more.",
                        "A 'fully discharged' segment is exactly what one grammar VARIABLE can summarize as a single unit."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A 'fully discharged'"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - what makes a segment safely 'summarizable'?")
    if is_complete(instance_id):
        st.caption("✓ Connected complete obligation removal to grammar summarization.")


def _render_introduce_variable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introvar")
    st.markdown("#### 🔤 Introducing A[p,q]")
    st.markdown("Define a grammar variable **A[p,q]** for every pair of states p, q.")
    if st.button("I see the notation", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Introduced the A[p,q] summary-variable notation.")


def _render_interpret_variable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "interpretvar")
    st.markdown("#### 📖 What A[p,q] Actually Means")
    st.markdown(
        "**A[p,q] generates exactly the strings that can take the machine from state p (with some symbol "
        "about to be pushed) to state q (with that SAME symbol popped again), never dipping below that "
        "symbol's own level in between.**"
    )
    choice = st.radio("Is A[p,q] about the STATES only, or about a full balanced STACK computation?",
                       ["States only - the stack doesn't matter.", "A full balanced stack computation between p and q."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A full balanced"):
            _mark(instance_id)
            st.success("Correct - this is precisely why the construction is sound.")
        else:
            st.warning("Reconsider - re-read the definition above.")
    if is_complete(instance_id):
        st.caption("✓ Correctly interpreted what A[p,q] represents.")


def _render_construct_simple(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "constructsimple")
    st.markdown("#### 🔨 Construct One Real Production")
    c = _construction()
    pair_prods = [(pr, prov) for pr, prov in zip(c.grammar.productions, c.provenance) if prov.kind == "push_pop_pair"]
    labels = [pr.text() for pr, _ in pair_prods]
    choice = st.selectbox("Which of these REAL constructed productions comes from a push('0')/pop('1') pair?",
                           [""] + labels, key=f"{instance_id}_choice")
    if choice:
        prov = next(prov for pr, prov in pair_prods if pr.text() == choice)
        st.info(prov.explanation)
        if st.button("I understand where this production comes from", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Traced a real production back to its push/pop pair.")


def _render_nested_and_split(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nestedsplit")
    st.markdown("#### 🪆 Nested and Split Computations")
    st.markdown(
        "Two kinds of composition build every A[p,q]: **nested** (A[p,q] -> a A[r,s] b - a push/pop pair "
        "with a balanced computation INSIDE it) and **split** (A[p,q] -> A[p,r] A[r,q] - two balanced "
        "computations placed one after the other)."
    )
    choice = st.radio("A[q_push,q_push] -> A[q_push,q_pop] A[q_pop,q_push] is which kind?",
                       ["Nested", "Split"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "Split":
            _mark(instance_id)
            st.success("Correct - two balanced runs placed consecutively.")
        else:
            st.warning("Reconsider - is there a terminal wrapping this production, or two variables side by side?")
    if is_complete(instance_id):
        st.caption("✓ Distinguished nested from split compositions.")


def _render_alternatives(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "alternatives")
    st.markdown("#### 🔀 Handling Alternatives")
    c = _construction()
    same_lhs = {}
    for pr in c.grammar.productions:
        same_lhs.setdefault(pr.lhs, []).append(pr)
    multi = {lhs: prs for lhs, prs in same_lhs.items() if len(prs) > 1}
    st.markdown(f"The real constructed grammar has {len(multi)} variable(s) with more than one production - "
                f"exactly like a grammar variable having multiple alternatives.")
    if st.button("I see how alternatives arise here too", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recognized how multiple productions arise in the constructed grammar.")


def _render_build_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildgrammar")
    st.markdown("#### 📜 The Complete Constructed Grammar")
    c = _construction()
    st.markdown(f"**{len(c.grammar.productions)} real productions**, start symbol `{c.grammar.start}`. "
                f"A sample:")
    for pr in c.grammar.productions[:8]:
        st.code(pr.text(), language=None)
    if st.button("I've inspected the real constructed grammar", key=f"{instance_id}_ack"):
        _mark(instance_id)
        case_file.set_arc12_npda_to_cfg_construction(_CASE.id, len(c.grammar.productions))
    if is_complete(instance_id):
        st.caption("✓ Inspected the complete, real, constructed grammar.")


def _render_generate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "generate")
    st.markdown("#### 🌱 Generate With the Constructed Grammar")
    c = _construction()
    result = e.generate_bounded(c.grammar, max_depth=10, max_states=8000, max_results=10)
    st.markdown(f"Strings generated (bounded): {sorted(result.strings, key=len)}")
    if st.button("I've generated real strings from this grammar", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Generated real strings from the constructed grammar.")


def _render_run_source(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "runsource")
    st.markdown("#### ⚙️ Run the Original Source Machine")
    w = st.selectbox("Test string:", ["", "01", "0011", "010"], key=f"{instance_id}_w", index=None)
    if w is not None:
        run = pm.run_deterministic(_PDA, w, _MODE, max_steps=30)
        st.markdown(f"PDA result: **{run.status}**")
        if st.button("I ran the original machine", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Ran the original source machine directly.")


def _render_compare(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compare")
    st.markdown("#### 🔍 Compare: PDA vs Its Constructed Grammar")
    c = _construction()
    tests = ["", "01", "0011", "010", "0110"]
    if st.button("Run comparison", key=f"{instance_id}_run"):
        for w in tests:
            pda_says = pm.run_deterministic(_PDA, w, _MODE, max_steps=30).status == "accepted"
            grammar_says = e.generates_string(c.grammar, tuple(w), max_depth=16, max_states=8000).status == e.SearchStatus.FOUND
            st.markdown(f"`{w or 'ε'}`: PDA={pda_says}, grammar={grammar_says} - {'✓ agree' if pda_says == grammar_says else '✗ DISAGREE'}")
            case_file.record_arc12_equivalence_evidence(_CASE.id, w, grammar_says, pda_says)
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Compared the original PDA against its own constructed grammar.")


def _render_formalize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalize")
    st.markdown("#### 📜 Formalizing: PDA -> CFG")
    st.markdown(
        "**The construction, stated formally:** normalize acceptance to empty-stack, decompose every "
        "transition into single push/pop steps, then build A[p,q] via identity (A[p,p]->ε), split "
        "(A[p,q]->A[p,r]A[r,q]), and push/pop pairing (A[p,s]->a A[r,t] b). Start symbol S -> A[q0,q] for "
        "every state q."
    )
    if st.button("I understand the formal construction", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Formalized the PDA -> CFG construction.")
    case_file.render_summary(_CASE.id)
