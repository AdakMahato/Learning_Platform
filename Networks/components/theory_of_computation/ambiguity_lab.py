"""Arc 10, Mission 10.6 ("When One String Has Two Structures") -
dispatched by config["mode"].

Ambiguity via `toc_cfg_engine.find_ambiguity` on E -> E+E|E*E|(E)|id for
"id+id*id" - real, engine-discovered distinct trees, never hardcoded
diagrams. Stage `non_ambiguous_control_case` is the required NEGATIVE
control: the SAME "different derivation order" scenario from 10.3/10.4,
explicitly judged NOT ambiguous. Deliberately stops short of "inherently
ambiguous language" or disambiguation algorithms (spec's own scope
boundary) - `scope_boundary` names that limit directly.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation.toc_model import LanguageCase, Rule, RULE_CONTAINS_PATTERN

_NAMESPACE = "ambiguity_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_G = m.GRAMMAR_AMBIGUOUS_ARITHMETIC
_TARGET = tuple(["id", "+", "id", "*", "id"])
_BP = m.GRAMMAR_BALANCED_PARENS
_BP_GROW = next(p for p in _BP.productions_for("S") if p.rhs == ("(", "S", ")", "S"))
_BP_STOP = next(p for p in _BP.productions_for("S") if p.is_epsilon())

# No prior Case File investigation covers arithmetic-expression ambiguity -
# this is a genuinely new case (documented-placeholder pattern, same as
# nfa_capstone.py/arc6_capstone.py: real membership/ambiguity checks go
# through toc_cfg_engine directly, never through m.evaluate_rule).
CASE_ARITHMETIC = LanguageCase(
    id="case_arithmetic_expr", case_number="#015", title="The Ambiguous Expression",
    alphabet=["id", "+", "*", "(", ")"],
    hidden_rule=Rule(RULE_CONTAINS_PATTERN, {"pattern": "arithmetic-expressions (placeholder, see module docstring)"}),
    specimens=["id", "id+id", "id*id", "id+id*id", "(id+id)*id"],
)


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_two_trees_same_string")
    dispatch = {
        "intro_two_trees_same_string": _render_intro_two_trees,
        "compare_structures": _render_compare_structures,
        "define_ambiguous_grammar": _render_define_ambiguous_grammar,
        "non_ambiguous_control_case": _render_non_ambiguous_control_case,
        "find_ambiguity_yourself": _render_find_ambiguity_yourself,
        "interpret_operator_grouping": _render_interpret_operator_grouping,
        "predict_then_verify_new_grammar": _render_predict_then_verify,
        "scope_boundary": _render_scope_boundary,
        "evidence_vs_proof": _render_evidence_vs_proof,
        "misconception_recap": _render_misconception_recap,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown ambiguity_lab mode: '{mode}'")
        return
    case_file.ensure_case(CASE_ARITHMETIC, arc_label="Arc 10")
    renderer(config)


def _find_amb():
    return e.find_ambiguity(_G, _TARGET, max_depth=12, max_states=4000, max_results=30)


def _render_intro_two_trees(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introtrees")
    st.markdown("#### 🌳🌳 Two Trees, One String")
    amb = _find_amb()
    st.markdown(f"Target string: `id+id*id`. The engine found **{len(amb.distinct_trees)}** distinct tree structure(s).")
    cols = st.columns(len(amb.distinct_trees)) if amb.distinct_trees else []
    for col, tree in zip(cols, amb.distinct_trees):
        with col:
            st.plotly_chart(ptg.render_parse_tree_figure(tree, height=300), use_container_width=True,
                             config={"displayModeBar": False}, key=f"{instance_id}_{tree.root.node_id}_{id(tree)}")
            st.caption(f"yield: `{e.parse_tree_yield(tree)}`")
    choice = st.radio("Do both trees actually yield the SAME string?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        yields_match = all(e.parse_tree_yield(t) == "id+id*id" for t in amb.distinct_trees)
        if (choice == "Yes") == yields_match:
            _mark(instance_id)
            st.success("Correct - both trees yield the identical string, but with different internal structure.")
        else:
            st.warning("Check the yield caption under each tree.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed both distinct trees yield the same string.")


def _render_compare_structures(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "comparestruct")
    st.markdown("#### 🔬 Compare the Shapes")
    amb = _find_amb()
    if len(amb.distinct_trees) >= 2:
        keys = [e.canonical_tree_key(t.root) for t in amb.distinct_trees]
        st.markdown(f"Canonical structural keys differ: `{keys[0] != keys[1]}`")
    choice = st.radio("Are the two trees' STRUCTURES identical or different?", ["Identical", "Different"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "Different":
            _mark(instance_id)
            st.success("Correct - structurally distinct, which is exactly what ambiguity requires.")
        else:
            st.warning("Compare which operator sits at the ROOT of each tree.")
    if is_complete(instance_id):
        st.caption("✓ Compared tree structures via canonical keys, not appearance alone.")


def _render_define_ambiguous_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "define")
    st.markdown("#### 📖 Definition: Ambiguous Grammar")
    st.markdown("A grammar is **ambiguous** if SOME string in its language has TWO OR MORE structurally distinct parse trees.")
    choice = st.radio(
        "A string with two DIFFERENT derivation SEQUENCES (but the same tree) is:",
        ["Evidence of ambiguity.", "NOT evidence of ambiguity - the trees must be structurally distinct."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("NOT evidence"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Ambiguity is about TREE STRUCTURE, never about how many derivation sequences exist.")
    if is_complete(instance_id):
        st.caption("✓ Stated the formal definition of an ambiguous grammar.")


def _render_non_ambiguous_control_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "control")
    st.markdown("#### 🧪 Negative Control: This Is NOT Ambiguity")
    st.markdown("Recall from Mission 10.4: `S → (S)S | ε` derived `()` two different ORDERS (left-first vs right-first).")
    order1 = e.derive_at_positions(_BP, [(0, _BP_GROW), (1, _BP_STOP), (2, _BP_STOP)])
    order2 = e.derive_at_positions(_BP, [(0, _BP_GROW), (3, _BP_STOP), (1, _BP_STOP)])
    tree1 = e.build_parse_tree(_BP, order1)
    tree2 = e.build_parse_tree(_BP, order2)
    same = e.trees_structurally_equal(tree1, tree2)
    st.markdown(f"Both orders derive `()`. Structurally identical: `{same}`.")
    choice = st.radio("Is the grammar `S → (S)S | ε` ambiguous on the string `()`, based on this?",
                       ["Yes, ambiguous", "No, not ambiguous (same tree, just different order)"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - two derivation orders reaching the SAME tree is never ambiguity.")
        else:
            st.warning("The two derivations here build the IDENTICAL tree - re-examine what ambiguity actually requires.")
    if is_complete(instance_id):
        st.caption("✓ Correctly judged a same-tree/different-order case as NOT ambiguous.")


def _render_find_ambiguity_yourself(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "findyourself")
    st.markdown("#### 🔎 Run the Search Yourself")
    if st.button("Search for ambiguity in `id+id*id`", key=f"{instance_id}_search"):
        amb = _find_amb()
        st.session_state[f"{_STATE_KEY}_amb_{instance_id}"] = amb
        _mark(instance_id)
    amb = st.session_state.get(f"{_STATE_KEY}_amb_{instance_id}")
    if amb:
        st.markdown(f"Search status: `{amb.search_status.value}`; distinct trees found: **{len(amb.distinct_trees)}**; "
                    f"is_ambiguous: **{amb.is_ambiguous}**")
        for tree in amb.distinct_trees:
            st.plotly_chart(ptg.render_parse_tree_figure(tree, height=280), use_container_width=True,
                             config={"displayModeBar": False}, key=f"{instance_id}_{id(tree)}")
        case_file.set_arc10_ambiguity_evidence(CASE_ARITHMETIC.id, "id+id*id", len(amb.distinct_trees), amb.is_ambiguous)
    if is_complete(instance_id):
        st.caption("✓ Ran the real ambiguity-detection procedure yourself.")


def _render_interpret_operator_grouping(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "grouping")
    st.markdown("#### 🧮 What Each Tree Means")
    amb = _find_amb()
    st.markdown("One tree groups the operators as `(id+id)*id`; the other as `id+(id*id)`.")
    for tree in amb.distinct_trees:
        st.plotly_chart(ptg.render_parse_tree_figure(tree, height=280), use_container_width=True,
                         config={"displayModeBar": False}, key=f"{instance_id}_{id(tree)}")
    choice = st.radio("Which tree has `*` (E → E*E) at the ROOT?",
                       ["The tree whose root production is E → E*E", "The tree whose root production is E → E+E"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        root_prods = {t.root.production_used.text() for t in amb.distinct_trees}
        if "E → E*E" in root_prods and choice.startswith("The tree whose root production is E → E*E"):
            _mark(instance_id)
            st.success("Correct - the ROOT production determines which operator groups the whole expression.")
        else:
            st.warning("Check each tree's ROOT node's production_used.")
    if is_complete(instance_id):
        st.caption("✓ Connected tree structure to real-world operator grouping.")


def _render_predict_then_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "predictverify")
    st.markdown("#### 🎲 Predict, Then Verify")
    small_g = m.GRAMMAR_ANBN
    target = tuple("0011")
    choice = st.radio(f"Is `S → 0S1 | ε` ambiguous on the string `{''.join(target)}`?",
                       ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Verify with the engine", key=f"{instance_id}_verify") and choice is not None:
        amb = e.find_ambiguity(small_g, target, max_depth=10, max_states=1000)
        guessed_amb = choice == "Yes"
        if guessed_amb == amb.is_ambiguous:
            _mark(instance_id)
            st.success(f"Correct prediction - the engine found {len(amb.distinct_trees)} distinct tree(s).")
        else:
            st.warning(f"The engine found {len(amb.distinct_trees)} distinct tree(s) - reconsider your prediction.")
    if is_complete(instance_id):
        st.caption("✓ Predicted ambiguity, then verified with the real engine.")


def _render_scope_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "scope")
    st.markdown("#### 🚧 What We're NOT Covering Here")
    st.markdown("Two things stay OUT of scope for this mission:")
    st.markdown("- Whether a LANGUAGE (not just a grammar) is *inherently* ambiguous (every grammar for it is ambiguous) - a deeper question, later.")
    st.markdown("- Algorithms for *disambiguating* a grammar (rewriting it to remove ambiguity) - not covered here either.")
    if st.button("Understood - noted for later", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Acknowledged this mission's explicit scope boundary.")


def _render_evidence_vs_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "evidence")
    st.markdown("#### ⚖️ Evidence, Not Proof")
    st.markdown("Suppose a bounded ambiguity search on some string finds only 1 distinct tree.")
    choice = st.radio(
        "Does this PROVE the grammar is unambiguous on that string?",
        ["Yes, one tree found means unambiguous, proven.",
         "No - it's evidence within the bound; a larger search might still reveal a second tree."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - finding only 1 tree within a bound is evidence, not a proof of unambiguity.")
        else:
            st.warning("A bounded search can always miss a structure that requires more depth/states to reach.")
    if is_complete(instance_id):
        st.caption("✓ Applied evidence-vs-proof discipline to ambiguity search results.")


def _render_misconception_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recap")
    st.markdown("#### 🔁 Recap: Two Misconceptions, Attacked")
    q1 = st.radio("Different derivation order alone means ambiguity:", ["True", "False"], key=f"{instance_id}_q1", index=None)
    q2 = st.radio("Leftmost and rightmost derivations of the same string can build different trees:",
                  ["True", "False"], key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2:
        if q1 == "False" and q2 == "False":
            _mark(instance_id)
            st.success("Correct on both counts.")
        else:
            st.warning("Both statements are FALSE - order (whether general or leftmost/rightmost specifically) never changes tree structure by itself.")
    if is_complete(instance_id):
        st.caption("✓ Cemented the arc-spanning order-vs-structure distinction.")
