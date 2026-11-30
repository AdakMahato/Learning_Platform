"""Arc 13, Mission 13.6 ("Closure as a Proof Engine") - dispatched by
config["mode"]. ALSO the "toc_cfl_closure_factory" and
"toc_cfl_intersection_counterexample" Sandbox signature systems (modes
"sandbox_explore" and "sandbox_intersection").

Every closure result here is a REAL construction from
toc_cfl_closure_model.py (master prompt S17/S35/S63) - union, concat,
star and reversal produce genuine new Grammar objects verified by
bounded generation; regular intersection produces a genuine product PDA;
non-closure under intersection is DEMONSTRATED via two real grammars,
never merely asserted.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, pda_graph, toc_tokens
from components.theory_of_computation import toc_cfl_closure_model as clm
from components.theory_of_computation import toc_cfg_model as cm
from components.theory_of_computation import toc_cfg_engine as ce
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "cfl_closure_factory"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_PDA_ANBN = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]

_MOD4_DFA = dm.DFA(
    states=["q0", "q1", "q2", "q3"], alphabet=["0", "1"],
    transitions={(f"q{i}", a): f"q{(i + 1) % 4}" for i in range(4) for a in ("0", "1")},
    start="q0", accept={"q0"}, meanings={f"q{i}": f"length so far ≡ {i} (mod 4)" for i in range(4)},
)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _member(grammar: cm.Grammar, s: str) -> bool:
    target = tuple(s) if s else ()
    return ce.generates_string(grammar, target, max_depth=18, max_states=10000).status == ce.SearchStatus.FOUND


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "union")
    dispatch = {
        "union": _render_union,
        "concatenation": _render_concatenation,
        "star": _render_star,
        "reversal": _render_reversal,
        "regular_intersection": _render_regular_intersection,
        "why_regular_filtering_safe": _render_why_regular_safe,
        "construct_l1": _render_construct_l1,
        "construct_l2": _render_construct_l2,
        "intersect_l1_l2": _render_intersect_l1_l2,
        "obtain_0n1n2n": _render_obtain_0n1n2n,
        "structured_closure_proof": _render_structured_closure_proof,
        "choose_closure_strategically": _render_choose_strategically,
        "sandbox_explore": _render_sandbox_explore,
        "sandbox_intersection": _render_sandbox_intersection,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cfl_closure_factory mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_union(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ∪ Union")
    g = clm.union_grammar(cm.GRAMMAR_ANBN, cm.GRAMMAR_BALANCED_PARENS)
    st.markdown("L(0ⁿ1ⁿ) ∪ L(balanced parens) - a fresh start symbol hands control to either sub-grammar.")
    w = st.selectbox("Test string", ["0011", "()()", "01()"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = _member(g, w)
        expected = fm.zero_n_one_n(w) or fm.balanced_parentheses(w)
        st.markdown(f"Constructed grammar says: **{actual}** (expected: {expected})")
        (st.success if actual == expected else st.error)("Matches independent expectation." if actual == expected else "Mismatch!")
    if is_complete(instance_id):
        st.caption("✓ Built and tested a real union grammar.")


def _render_concatenation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### • Concatenation")
    g = clm.concat_grammar(cm.GRAMMAR_ANBN, cm.GRAMMAR_BALANCED_PARENS)
    st.markdown("L(0ⁿ1ⁿ) · L(balanced parens) - every string is some 0ⁿ1ⁿ IMMEDIATELY followed by some balanced-parens string.")
    w = st.selectbox("Test string", ["0011()", "()0011", "01()()"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = _member(g, w)
        st.markdown(f"Constructed grammar says: **{actual}**")
        st.caption("Order matters here - swapping the two halves generally changes the verdict.")
    if is_complete(instance_id):
        st.caption("✓ Built and tested a real concatenation grammar.")


def _render_star(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### * Kleene Star")
    g = clm.star_grammar(cm.GRAMMAR_ANBN)
    st.markdown("L(0ⁿ1ⁿ)* - zero or more 0ⁿ1ⁿ-blocks concatenated together.")
    w = st.selectbox("Test string", ["", "01", "0101", "010011", "10"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = _member(g, w)
        st.markdown(f"Constructed grammar says: **{actual}**")
    if is_complete(instance_id):
        st.caption("✓ Built and tested a real star-closure grammar.")


def _render_reversal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ᴿ Reversal")
    g = clm.reversal_grammar(cm.GRAMMAR_MIRROR_SEPARATOR)
    st.markdown("Reversing w#wᴿ's own grammar - every production's right-hand side is reversed symbol-by-symbol.")
    st.caption("(This construction assumes single-character terminals - the same convention documented in "
               "toc_pda_model.py since the Arc 1-12 stabilization pass.)")
    w = st.selectbox("Test string", ["010#010", "0110#0110", "1#1"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = _member(g, w)
        expected = fm.mirror_across_separator(w[::-1])
        st.markdown(f"Constructed grammar says: **{actual}** (reverse(w) in original language: {expected})")
        (st.success if actual == expected else st.error)("Matches." if actual == expected else "Mismatch!")
    if is_complete(instance_id):
        st.caption("✓ Built and tested a real reversal grammar.")


def _render_regular_intersection(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ∩ Intersection with a Regular Language")
    st.markdown("A genuine PDA × DFA PRODUCT: 0ⁿ1ⁿ intersected with 'length ≡ 0 (mod 4)'.")
    result = clm.intersect_pda_with_dfa(_PDA_ANBN, _MOD4_DFA)
    st.plotly_chart(pda_graph.render_figure(result.pda, show_formal_labels=False), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test string", ["0011", "01", "00001111", "000111"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        verdict = pm.check_acceptance_bounded(result.pda, w, pm.ACCEPT_FINAL_STATE, max_nodes=400, max_depth=150).found_accepting_path
        expected = fm.zero_n_one_n(w) and len(w) % 4 == 0
        st.markdown(f"Product machine says: **{verdict}** (expected: {expected})")
        (st.success if verdict == expected else st.error)("Matches." if verdict == expected else "Mismatch!")
    if is_complete(instance_id):
        st.caption("✓ Built and tested a real PDA×DFA product for CFL ∩ Regular.")


def _render_why_regular_safe(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛡️ Why Regular Filtering Is Safe")
    st.markdown(
        "A DFA has only FINITELY many states, so pairing each PDA state with a DFA state multiplies the "
        "finite control by a finite factor - the STACK itself is untouched. The product still has exactly "
        "one stack, used exactly as before."
    )
    choice = st.radio("Does intersecting with a regular language ever require a SECOND stack?",
                       ["Yes, one stack per source language", "No - the product still has exactly one stack; only finite control grows"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - this is exactly why CFL ∩ Regular stays context-free.")
        else:
            st.warning("Look at the product construction again - the DFA contributes states, never a stack.")
    if is_complete(instance_id):
        st.caption("✓ Explained why regular intersection preserves context-freeness.")


def _render_construct_l1(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Construct L1 = { 0ⁱ 1ⁱ 2ʲ }")
    for p in clm.GRAMMAR_L1_0i1i2j.productions:
        st.code(p.text(), language=None)
    w = st.selectbox("Test string", ["012", "0022", "0112", "0011222"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = _member(clm.GRAMMAR_L1_0i1i2j, w)
        expected = clm.is_0i_1i_2j(w)
        st.markdown(f"Grammar says: **{actual}** (independent predicate: {expected})")
    if is_complete(instance_id):
        st.caption("✓ Constructed and tested a real grammar for L1.")


def _render_construct_l2(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Construct L2 = { 0ⁱ 1ʲ 2ʲ }")
    for p in clm.GRAMMAR_L2_0i1j2j.productions:
        st.code(p.text(), language=None)
    w = st.selectbox("Test string", ["012", "0012", "0122", "0001122"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test membership", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = _member(clm.GRAMMAR_L2_0i1j2j, w)
        expected = clm.is_0i_1j_2j(w)
        st.markdown(f"Grammar says: **{actual}** (independent predicate: {expected})")
    if is_complete(instance_id):
        st.caption("✓ Constructed and tested a real grammar for L2.")


def _render_intersect_l1_l2(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ∩ Intersect L1 and L2")
    st.markdown("CFGs have no general intersection construction - so we test membership in BOTH directly.")
    samples = ["", "012", "0012", "0122", "001122", "0011222"]
    for s in samples:
        in_l1 = clm.is_0i_1i_2j(s)
        in_l2 = clm.is_0i_1j_2j(s)
        toc_tokens.render_token_strip(s if s else "ε")
        st.markdown(f"L1: **{in_l1}**  ·  L2: **{in_l2}**  ·  Both: **{in_l1 and in_l2}**")
    if st.button("Mark inspected", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Directly tested L1 ∩ L2 membership on real samples.")


def _render_obtain_0n1n2n(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 L1 ∩ L2 = 0ⁿ1ⁿ2ⁿ")
    samples = ["", "0", "01", "012", "0012", "0122", "001122", "0011222", "00011222"]
    demo = clm.demonstrate_non_closure_under_intersection(samples, tpm.zero_n_one_n_two_n)
    for s, both, ref in zip(demo.samples, demo.intersection_matches, demo.reference_matches):
        toc_tokens.render_token_strip(s if s else "ε")
        st.markdown(f"L1∩L2 says: **{both}**  ·  0ⁿ1ⁿ2ⁿ says: **{ref}**  ·  {'✅' if both == ref else '❌'}")
    if demo.agrees_with_reference:
        st.success("L1 ∩ L2 agrees EXACTLY with 0ⁿ1ⁿ2ⁿ on every sample tested.")
    choice = st.radio("Since 0ⁿ1ⁿ2ⁿ is proven non-context-free, and L1∩L2 = 0ⁿ1ⁿ2ⁿ, what follows about CFL closure under intersection?",
                       ["CFL IS closed under intersection", "CFL is NOT closed under intersection - two CFLs' intersection can escape the class"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "NOT closed" in choice:
            st.success("Correct.")
        else:
            st.warning("L1 and L2 are both context-free, but their intersection is 0ⁿ1ⁿ2ⁿ - already proven non-context-free.")
    if is_complete(instance_id):
        st.caption("✓ Established CFL non-closure under intersection via a real, checked construction.")


def _render_structured_closure_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Structured Closure Proof: Complement Non-Closure")
    st.markdown("Assemble the logical chain connecting ALREADY-established facts:")
    labels = {s.id: s.statement for s in clm.COMPLEMENT_NON_CLOSURE_CHAIN}
    order = []
    remaining = list(labels)
    for i in range(len(labels)):
        pick = st.selectbox(f"Step {i + 1}", [""] + [labels[k] for k in remaining], key=f"{instance_id}_step{i}")
        if pick:
            picked_id = next(k for k, v in labels.items() if v == pick)
            order.append(picked_id)
            remaining = [k for k in remaining if k != picked_id]
    if st.button("Check chain", key=f"{instance_id}_check") and len(order) == len(labels):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if clm.validate_complement_chain_order(order):
            st.success("Correct - CFL is NOT closed under complement, derived from facts you already established.")
        else:
            st.warning("Reorder: start from union closure, bridge via De Morgan, cite intersection non-closure, then conclude.")
    if is_complete(instance_id):
        st.caption("✓ Derived complement non-closure from already-established closure facts.")


def _render_choose_strategically(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Choose Your Proof Strategy")
    st.markdown("Not every non-CFL proof is easiest via direct pumping. Match each scenario to its cleanest strategy:")
    scenarios = [
        ("A language that is the intersection of two languages you can already easily prove CFL", "Closure-based argument (build both, intersect, compare)"),
        ("A language with an obvious single block-structured witness and no known related CFLs", "Direct CFL Pumping Lemma"),
    ]
    picks = {}
    for i, (scenario, _) in enumerate(scenarios):
        picks[i] = st.radio(scenario, ["Direct CFL Pumping Lemma", "Closure-based argument (build both, intersect, compare)"], key=f"{instance_id}_s{i}", index=None)
    if st.button("Check", key=f"{instance_id}_check") and all(picks.values()):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = all(picks[i] == scenarios[i][1] for i in range(len(scenarios)))
        if correct:
            st.success("Correct - strategy selection matters as much as executing either one correctly.")
        else:
            st.warning("Reconsider which structural cue points to which method.")
    if is_complete(instance_id):
        st.caption("✓ Practiced choosing between two valid non-CFL proof strategies.")


# --- Sandbox tools ------------------------------------------------------------


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 CFL Closure Factory")
    op = st.selectbox("Operation", ["union", "concatenation", "star", "reversal"], key=f"{instance_id}_op")
    base_options = {"0ⁿ1ⁿ": cm.GRAMMAR_ANBN, "balanced parens": cm.GRAMMAR_BALANCED_PARENS, "w#wᴿ": cm.GRAMMAR_MIRROR_SEPARATOR}
    g1_name = st.selectbox("First language", list(base_options), key=f"{instance_id}_g1")
    g1 = base_options[g1_name]
    if op in ("union", "concatenation"):
        g2_name = st.selectbox("Second language", list(base_options), key=f"{instance_id}_g2")
        g2 = base_options[g2_name]
        constructed = clm.union_grammar(g1, g2) if op == "union" else clm.concat_grammar(g1, g2)
    elif op == "star":
        constructed = clm.star_grammar(g1)
    else:
        constructed = clm.reversal_grammar(g1)
    w = st.text_input("Test string", value="", key=f"{instance_id}_w")
    if st.button("Test", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown(f"Membership: **{_member(constructed, w)}**")
    if is_complete(instance_id):
        st.caption("✓ Explored a closure operation freely.")


def _render_sandbox_intersection(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Intersection Counterexample")
    st.caption("L1 = 0ⁱ1ⁱ2ʲ, L2 = 0ⁱ1ʲ2ʲ - test any string against both, and against the known non-CFL reference.")
    w = st.text_input("Test string (over {0,1,2})", value="001122", key=f"{instance_id}_w")
    if not all(c in "012" for c in w):
        st.error("Use only symbols 0, 1, 2.")
        return
    toc_tokens.render_token_strip(w)
    if st.button("Test", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        in_l1, in_l2 = clm.is_0i_1i_2j(w), clm.is_0i_1j_2j(w)
        ref = tpm.zero_n_one_n_two_n(w)
        st.markdown(f"L1: **{in_l1}**  ·  L2: **{in_l2}**  ·  Both: **{in_l1 and in_l2}**  ·  0ⁿ1ⁿ2ⁿ: **{ref}**")
        if (in_l1 and in_l2) == ref:
            st.success("Consistent with L1 ∩ L2 = 0ⁿ1ⁿ2ⁿ.")
    if is_complete(instance_id):
        st.caption("✓ Explored the intersection counterexample freely.")
