"""Arc 11, Mission 11.8 ("The Computable Grammar Case File") -
dispatched by config["mode"].

The arc's final integrated investigation: a deliberately awkward grammar
that the learner must inspect, simplify, normalize, verify, run through
CYK, and reconstruct - recording every step in the SAME persistent
Case File Arc 1-10 already used, never a second system. Every step here
calls the real Arc 11 engine; nothing is precomputed or hardcoded.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import cyk_table_graph as ctg
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_cyk_model as cyk
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "computable_grammar_case_file"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_MIRROR

# Deliberately awkward: has a unit production, mixes terminals into a
# longer RHS, and needs real epsilon/unit/useless cleanup before CNF.
_G_AWKWARD = m.build_grammar(
    ["S", "M", "A", "U"], ["0", "1", "#"],
    [("S", ["M"]), ("M", ["0", "M", "0"]), ("M", ["1", "M", "1"]), ("M", ["#"]), ("A", ["ε"]), ("U", ["0"])],
    "S",
)[0]
_TARGET_STRING = "01#10"


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "inspect_awkward_grammar")
    dispatch = {
        "inspect_awkward_grammar": _render_inspect_awkward_grammar,
        "identify_transformation_problems": _render_identify_problems,
        "simplify_it": _render_simplify_it,
        "normalize_it": _render_normalize_it,
        "verify_normal_form": _render_verify_normal_form,
        "run_cyk_and_interpret": _render_run_cyk_and_interpret,
        "reconstruct_and_conclude": _render_reconstruct_and_conclude,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown computable_grammar_case_file mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_inspect_awkward_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspect")
    st.markdown("#### 🗂️ A New Case: An Awkward Grammar")
    st.markdown("Language spec: strings of the form `w # reverse(w)` for w over {0,1} - the Mirror Record, revisited.")
    st.markdown("Grammar as given: " + " · ".join(f"`{p.text()}`" for p in _G_AWKWARD.productions))
    if st.button("I've inspected the grammar", key=f"{instance_id}_ack"):
        _mark(instance_id)
        case_file.set_arc11_original_grammar(_CASE.id, list(_G_AWKWARD.terminals), list(_G_AWKWARD.nonterminals), _G_AWKWARD.start, len(_G_AWKWARD.productions))
    if is_complete(instance_id):
        st.caption("✓ Inspected the case's original grammar.")


def _render_identify_problems(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "identify")
    st.markdown("#### 🔍 What's Wrong With This Grammar?")
    choice = st.multiselect(
        "Select every real problem you can find:",
        ["S → M is a unit production", "A is unreachable from S", "U is unreachable from S", "The grammar is missing a start symbol"],
        key=f"{instance_id}_choice",
    )
    if st.button("Check", key=f"{instance_id}_check"):
        reachable = t.compute_reachable(_G_AWKWARD)
        expected = set()
        if any(t.is_unit_production(_G_AWKWARD, p) for p in _G_AWKWARD.productions if p.lhs == "S"):
            expected.add("S → M is a unit production")
        if "A" not in reachable:
            expected.add("A is unreachable from S")
        if "U" not in reachable:
            expected.add("U is unreachable from S")
        if set(choice) == expected:
            _mark(instance_id)
            st.success(f"Correct - {sorted(expected)}.")
        else:
            st.warning(f"The real problems are: {sorted(expected)}.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed the grammar's real transformation problems.")


def _render_simplify_it(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "simplify")
    st.markdown("#### 🧹 Simplify")
    if st.button("Run the simplification pipeline", key=f"{instance_id}_run"):
        history = t.simplify_grammar(_G_AWKWARD)
        state = _state(instance_id)
        state["history"] = history
        _mark(instance_id)
        final = history.final().grammar
        case_file.set_arc11_useless_symbols(_CASE.id, sorted(set(_G_AWKWARD.nonterminals) - final.nonterminals))
        case_file.set_arc11_simplified_grammar(_CASE.id, len(final.productions))
    state = _state(instance_id)
    if "history" in state:
        final = state["history"].final().grammar
        st.markdown("Simplified grammar: " + " · ".join(f"`{p.text()}`" for p in final.productions))
        st.markdown(f"Removed nonterminals: {sorted(set(_G_AWKWARD.nonterminals) - final.nonterminals)}")
    if is_complete(instance_id):
        st.caption("✓ Ran real simplification (epsilon → unit → useless-symbol removal).")


def _render_normalize_it(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "normalize")
    st.markdown("#### 🧱 Normalize to CNF")
    state = _state(instance_id)
    if st.button("Convert the simplified grammar to CNF", key=f"{instance_id}_convert"):
        simplified = t.simplify_grammar(_G_AWKWARD).final().grammar
        cnf_history = t.convert_to_cnf(simplified)
        state["cnf_history"] = cnf_history
        _mark(instance_id)
        final = cnf_history.final().grammar
        case_file.set_arc11_cnf_grammar(_CASE.id, len(final.productions), len(final.nonterminals))
    if "cnf_history" in state:
        final = state["cnf_history"].final().grammar
        st.markdown("CNF grammar: " + " · ".join(f"`{p.text()}`" for p in final.productions))
    if is_complete(instance_id):
        st.caption("✓ Converted the simplified grammar to CNF via the real pipeline.")


def _render_verify_normal_form(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verify")
    st.markdown("#### ✅ Verify CNF")
    state = _state(instance_id)
    if "cnf_history" not in state:
        simplified = t.simplify_grammar(_G_AWKWARD).final().grammar
        state["cnf_history"] = t.convert_to_cnf(simplified)
    final = state["cnf_history"].final().grammar
    if st.button("Run is_cnf() check", key=f"{instance_id}_check"):
        ok, viol = t.is_cnf(final)
        if ok:
            _mark(instance_id)
            st.success("Confirmed - this grammar is genuinely in CNF.")
        else:
            st.warning("; ".join(viol))
    if is_complete(instance_id):
        st.caption("✓ Verified the target normal form with the real checker.")


def _render_run_cyk_and_interpret(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "runcyk")
    st.markdown("#### 🧮 Run CYK and Interpret the Result")
    state = _state(instance_id)
    if "cnf_history" not in state:
        simplified = t.simplify_grammar(_G_AWKWARD).final().grammar
        state["cnf_history"] = t.convert_to_cnf(simplified)
    final = state["cnf_history"].final().grammar
    target_input = st.text_input("Target string to test:", value=_TARGET_STRING, key=f"{instance_id}_target")
    if st.button("Run CYK", key=f"{instance_id}_run"):
        table, errors = cyk.run_cyk(final, tuple(target_input))
        state["table"] = table
        state["errors"] = errors
        if table is not None:
            _mark(instance_id)
            case_file.set_arc11_cyk_input(_CASE.id, target_input)
            case_file.set_arc11_cyk_table_summary(_CASE.id, table.accepts(), len(table.cells))
    if state.get("errors"):
        st.error("; ".join(state["errors"]))
    elif state.get("table") is not None:
        table = state["table"]
        st.plotly_chart(ctg.render_cyk_table_figure(table), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_table")
        st.markdown(f"**Result: {'ACCEPTED' if table.accepts() else 'REJECTED'}** - decided algorithmically via CYK, not bounded search.")
    if is_complete(instance_id):
        st.caption("✓ Ran real CYK and interpreted its algorithmic accept/reject decision.")


def _render_reconstruct_and_conclude(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "conclude")
    st.markdown("#### 📁 Reconstruct and Conclude")
    state = _state(instance_id)
    if state.get("table") is not None and state["table"].accepts():
        if st.button("Reconstruct parse tree", key=f"{instance_id}_reconstruct"):
            tree = cyk.reconstruct_parse_tree(state["table"])
            state["tree"] = tree
            case_file.set_arc11_parse_tree(_CASE.id, e.parse_tree_yield(tree), e.count_nodes(tree))
        if state.get("tree"):
            st.plotly_chart(ptg.render_parse_tree_figure(state["tree"]), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    else:
        st.info("This target string was rejected - no parse tree to reconstruct. That's a genuine, valid conclusion too.")
    conclusion = st.text_area(
        "Write your final conclusion: what did you establish about this grammar and this string, "
        "tracing spec → grammar → simplification → CNF → CYK → conclusion?",
        key=f"{instance_id}_conclusion",
    )
    if st.button("Save conclusion", key=f"{instance_id}_save") and conclusion.strip():
        _mark(instance_id)
        case_file.set_arc11_final_conclusion(_CASE.id, conclusion.strip())
        st.success("Saved to the Case File.")
    if is_complete(instance_id):
        st.caption("✓ Recorded a complete, traceable Arc 11 investigation in the Case File.")
