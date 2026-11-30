"""Arc 11, Mission 11.2 ("Clean Up the Grammar") - dispatched by
config["mode"].

Discovery before formalization, exactly like Arc 10's own missions:
nullable symbols, epsilon-elimination, unit productions, productive
symbols, and reachable symbols each get a concrete example FIRST, using
`toc_cfg_transform`'s real fixed-point algorithms - never a one-pass
shortcut presented as if it were the whole story.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "grammar_cleanup_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N

_G_NULLABLE = m.build_grammar(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("A", ["ε"]), ("B", ["b"])], "S")[0]
_G_UNIT = m.build_grammar(["A", "B", "C"], ["a"], [("A", ["B"]), ("B", ["C"]), ("C", ["a"])], "A")[0]
_G_PRODUCTIVE = m.build_grammar(["A", "B", "C", "D"], ["a", "b"], [("A", ["a"]), ("B", ["B", "C"]), ("C", ["D"]), ("D", ["b"])], "A")[0]
_G_REACHABLE = m.build_grammar(["S", "A", "U"], ["a", "b"], [("S", ["A"]), ("A", ["a"]), ("U", ["b"])], "S")[0]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "nullable_discover")
    dispatch = {
        "nullable_discover": _render_nullable_discover,
        "nullable_formalize": _render_nullable_formalize,
        "epsilon_elim_single": _render_epsilon_elim_single,
        "epsilon_elim_multi": _render_epsilon_elim_multi,
        "unit_discover": _render_unit_discover,
        "unit_removal": _render_unit_removal,
        "productive_discover": _render_productive_discover,
        "productive_verify": _render_productive_verify,
        "reachable_discover": _render_reachable_discover,
        "distinguish_reachable_productive": _render_distinguish,
        "useless_symbol_definition": _render_useless_definition,
        "cleanup_recap": _render_cleanup_recap,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_cleanup_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_nullable_discover(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nulldiscover")
    st.markdown("#### 🕳️ A Symbol That Can Vanish")
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in _G_NULLABLE.productions))
    st.markdown("Watch: `A ⇒ ε`. Since A can derive the empty string, any place A appears could simply disappear.")
    choice = st.radio("Which nonterminal here can derive ε directly?", ["S", "A", "B"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "A":
            _mark(instance_id)
            st.success("Correct - A → ε means A can vanish entirely.")
        else:
            st.warning("Look for the production whose right-hand side is exactly ε.")
    if is_complete(instance_id):
        st.caption("✓ Observed a nonterminal that can vanish via a direct epsilon production.")


def _render_nullable_formalize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nullformalize")
    st.markdown("#### 📖 Formal Definition: Nullable")
    st.markdown("**A nonterminal is nullable if it can derive ε** (directly, or transitively through other nullable symbols).")
    g = m.build_grammar(["A", "B", "C"], [], [("A", ["B"]), ("B", ["C"]), ("C", ["ε"])], "A")[0]
    st.markdown("New example: " + " · ".join(f"`{p.text()}`" for p in g.productions))
    selected = st.multiselect("Select every nullable symbol:", ["A", "B", "C"], key=f"{instance_id}_select")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = t.compute_nullable(g)
        if set(selected) == set(actual):
            _mark(instance_id)
            st.success(f"Correct - {sorted(actual)} are ALL nullable, even though only C has a direct epsilon production.")
        else:
            st.warning("Trace the chain: if C is nullable and B → C, is B nullable too? What about A?")
    if is_complete(instance_id):
        st.caption("✓ Identified nullable symbols transitively, not just directly.")


def _render_epsilon_elim_single(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epssingle")
    st.markdown("#### 🔧 Removing One Nullable Variable")
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in _G_NULLABLE.productions))
    st.markdown("`A` is nullable. What should `S → AB` become after epsilon-elimination?")
    choice = st.multiselect("Select every production that should appear (in addition to A → a and B → b):",
                             ["S → AB", "S → B", "S → A", "S → ε"], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check"):
        result = t.eliminate_epsilon(_G_NULLABLE)
        expected = {p.text() for p in result.productions if p.lhs == "S"}
        if set(choice) == expected:
            _mark(instance_id)
            st.success(f"Correct - {sorted(expected)}.")
        else:
            st.warning("Since only A is nullable (not B, not S), you should get exactly S→AB (unchanged) and S→B (A dropped).")
    if is_complete(instance_id):
        st.caption("✓ Correctly eliminated one nullable variable's occurrence.")


def _render_epsilon_elim_multi(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsmulti")
    st.markdown("#### 🔧 Two Nullable Variables at Once")
    g = m.build_grammar(["S", "A", "B", "C"], ["a", "b", "c"],
                         [("S", ["A", "B", "C"]), ("A", ["a"]), ("A", ["ε"]), ("B", ["b"]), ("B", ["ε"]), ("C", ["c"])], "S")[0]
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in g.productions))
    st.markdown("A AND B are both nullable. How many distinct productions for S should epsilon-elimination produce?")
    guess = st.number_input("Number of S-productions after elimination:", min_value=1, max_value=10, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        result = t.eliminate_epsilon(g)
        actual_count = sum(1 for p in result.productions if p.lhs == "S")
        if guess == actual_count:
            _mark(instance_id)
            st.success(f"Correct - {actual_count}: S→ABC, S→BC, S→AC, S→C (all 4 combinations of dropping A and/or B).")
        else:
            st.warning("With 2 independently-nullable positions, there are 2×2=4 combinations - but the all-dropped one only counts if it's not already empty.")
    if is_complete(instance_id):
        st.caption("✓ Handled multiple simultaneous nullable variables correctly.")


def _render_unit_discover(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "unitdiscover")
    st.markdown("#### 🔗 Rules That Carry No Terminal Structure")
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in _G_UNIT.productions))
    st.markdown("`A → B` and `B → C` each just rename a nonterminal - they add no terminal structure of their own.")
    choice = st.multiselect("Select every UNIT production (exactly one nonterminal on the right-hand side):",
                             [p.text() for p in _G_UNIT.productions], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check"):
        expected = {p.text() for p in _G_UNIT.productions if t.is_unit_production(_G_UNIT, p)}
        if set(choice) == expected:
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("A unit production has EXACTLY one nonterminal on the right - nothing else.")
    if is_complete(instance_id):
        st.caption("✓ Identified unit productions by their exact shape.")


def _render_unit_removal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "unitremoval")
    st.markdown("#### 🧹 Removing Unit Productions")
    if st.button("Run unit-elimination", key=f"{instance_id}_run"):
        result = t.eliminate_unit_productions(_G_UNIT)
        st.session_state[f"{_STATE_KEY}_result_{instance_id}"] = [p.text() for p in result.productions]
        _mark(instance_id)
    result = st.session_state.get(f"{_STATE_KEY}_result_{instance_id}")
    if result:
        st.markdown("Result: " + " · ".join(f"`{p}`" for p in result))
        st.info("A, B, and C all now have their own direct non-unit production - C's `C → a` propagated all the way up to A and B.")
    if is_complete(instance_id):
        st.caption("✓ Ran real unit-production elimination and inspected the result.")


def _render_productive_discover(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "proddiscover")
    st.markdown("#### 🌱 Which Symbols Can Actually Produce a String?")
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in _G_PRODUCTIVE.productions))
    st.markdown("`B → BC` needs B to already be productive to prove B productive - a circular requirement.")
    choice = st.multiselect("Select every symbol you believe is PRODUCTIVE (can derive some terminal string):",
                             ["A", "B", "C", "D"], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = t.compute_productive(_G_PRODUCTIVE)
        if set(choice) == set(actual):
            _mark(instance_id)
            st.success(f"Correct - {sorted(actual)}. B is NEVER productive - B → BC always needs B itself, so it can never bottom out.")
        else:
            st.warning("Check: does B ever reach a terminal-only production, even indirectly?")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified productive symbols via the fixed point, including a non-productive recursive trap.")


def _render_productive_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "prodverify")
    st.markdown("#### ⚠️ Is Every Recursive Symbol Productive?")
    choice = st.radio("A nonterminal that appears recursively in its own production (like B → BC) is automatically productive:",
                       ["True", "False"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "False":
            _mark(instance_id)
            st.success("Correct - recursion alone proves nothing; B → BC never becomes productive without an independent terminal escape.")
        else:
            st.warning("Recall the previous stage: B → BC was never marked productive by the fixed point, despite being recursive.")
    if is_complete(instance_id):
        st.caption("✓ Refuted 'a recursive symbol is automatically productive.'")


def _render_reachable_discover(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reachdiscover")
    st.markdown("#### 🧭 What Can We Actually Reach From S?")
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in _G_REACHABLE.productions))
    choice = st.multiselect("Select every symbol reachable from S:", ["S", "A", "U", "a", "b"], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = t.compute_reachable(_G_REACHABLE)
        if set(choice) == set(actual):
            _mark(instance_id)
            st.success(f"Correct - {sorted(actual)}. U is never reached from S, even though U itself is perfectly productive.")
        else:
            st.warning("Start from S and follow only the productions' right-hand sides.")
    if is_complete(instance_id):
        st.caption("✓ Computed reachability by following production references from the start symbol.")


def _render_distinguish(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "distinguish")
    st.markdown("#### ⚖️ Reachable vs Productive - Not the Same Thing")
    st.markdown("In the previous grammar, `U → b` is productive (it derives `b`) but is it reachable from S?")
    choice = st.radio("Is U both reachable AND productive?", ["Yes, both.", "No - productive but NOT reachable."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - reachable and productive are genuinely independent properties.")
        else:
            st.warning("Trace from S again: does any production reference U?")
    if is_complete(instance_id):
        st.caption("✓ Distinguished reachability from productivity with a concrete counterexample.")


def _render_useless_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "uselessdef")
    st.markdown("#### 📖 Formal Definition: Useless Symbol")
    st.markdown("**A symbol is useless if it is NOT both reachable AND productive.**")
    useless = t.useless_nonterminals(_G_REACHABLE)
    st.markdown(f"In our reachability example, the useless nonterminal(s): {{{', '.join(sorted(useless))}}}")
    choice = st.radio("Is U useless in that grammar?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if (choice == "Yes") == ("U" in useless):
            _mark(instance_id)
            st.success("Correct - U fails the reachability half of the requirement, so it's useless despite being productive.")
        else:
            st.warning("Useless means failing EITHER half of reachable-AND-productive.")
    if is_complete(instance_id):
        st.caption("✓ Formalized 'useless symbol' precisely.")


def _render_cleanup_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recap")
    st.markdown("#### 🔁 Cleanup Recap")
    q1 = st.radio("Nullable means a symbol can derive ε, directly or transitively:", ["True", "False"], key=f"{instance_id}_q1", index=None)
    q2 = st.radio("A unit production has exactly one nonterminal on its right-hand side:", ["True", "False"], key=f"{instance_id}_q2", index=None)
    q3 = st.radio("Reachable and productive are the same property:", ["True", "False"], key=f"{instance_id}_q3", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2 and q3:
        if q1 == "True" and q2 == "True" and q3 == "False":
            _mark(instance_id)
            case_file.set_arc11_nullable_set(_CASE.id, sorted(t.compute_nullable(_G_NULLABLE)))
            st.success("Correct on all three.")
        else:
            st.warning("Revisit the formal definitions from the earlier stages.")
    if is_complete(instance_id):
        st.caption("✓ Recapped nullable, unit production, and reachable-vs-productive.")
