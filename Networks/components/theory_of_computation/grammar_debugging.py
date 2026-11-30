"""Arc 10, Mission 10.8 ("Grammar Debugging / Case File") - dispatched
by config["mode"].

Intentionally flawed grammars; the learner diagnoses UNDERGENERATION,
OVERGENERATION, or CORRECT-FOR-TEST-SET (a grammar that passes every
given test string yet is still flawed - the evidence-vs-proof trap).
Ends with a genuine, traceable Case File entry: language spec -> grammar
-> derivation -> parse tree -> generated string -> tests -> conclusion,
all built from real engine calls.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "grammar_debugging"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N

_UNDERGEN_GRAMMAR, _ = m.build_grammar(
    nonterminals=["S"], terminals=["0", "1"], raw_productions=[("S", ["0", "1"])], start="S",
)  # only ever generates "01" - misses 0011, 000111, ...

_OVERGEN_GRAMMAR, _ = m.build_grammar(
    nonterminals=["S"], terminals=["0", "1"],
    raw_productions=[("S", ["0", "S", "1"]), ("S", ["0", "0", "1"]), ("S", ["ε"])], start="S",
)  # S -> 001 sneaks in an unmatched string

_TRAP_GRAMMAR, _ = m.build_grammar(
    nonterminals=["S"], terminals=["0", "1"],
    raw_productions=[("S", ["0", "S", "1"]), ("S", ["0", "1"]), ("S", ["1", "1"])], start="S",
)  # passes small positive tests but "11" breaks the 0^n1^n pattern entirely


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {"productions": []})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "diagnose_undergeneration")
    dispatch = {
        "diagnose_undergeneration": _render_diagnose_undergeneration,
        "diagnose_overgeneration": _render_diagnose_overgeneration,
        "evidence_vs_proof_trap": _render_evidence_vs_proof_trap,
        "repair_the_grammar": _render_repair_the_grammar,
        "build_full_case_trace": _render_build_full_case_trace,
        "case_file_entry": _render_case_file_entry,
        "bridge_to_arc11": _render_bridge_to_arc11,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_debugging mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 10")
    renderer(config)


def _render_diagnose_undergeneration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "undergen")
    st.markdown("#### 🩺 Case 1: A Grammar That Misses Strings")
    st.markdown(f"Grammar: {', '.join(p.text() for p in _UNDERGEN_GRAMMAR.productions)}. "
                "Target language: 0ⁿ1ⁿ.")
    evidence = e.evaluate_examples(_UNDERGEN_GRAMMAR, [("0", "1"), ("0", "0", "1", "1")], [("1", "0")],
                                    max_depth=10, max_states=500)
    st.markdown(f"Testing `01` and `0011` as positive examples: undergeneration = "
                f"{', '.join(f'`{s}`' for s in evidence.undergeneration) or '(none)'}")
    choice = st.radio(
        "What's wrong with this grammar?",
        ["UNDERGENERATION - it misses valid strings the language should include.",
         "OVERGENERATION - it accepts invalid strings.",
         "Nothing - it's correct."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("UNDERGENERATION"):
            _mark(instance_id)
            case_file.record_arc10_debugging_evidence(_CASE.id, "Diagnosed undergeneration: grammar only produced 01, missed 0011.")
            st.success("Correct - this grammar has no recursive rule, so it can never grow past a fixed size.")
        else:
            st.warning("Check the evidence above: which example string couldn't the grammar produce?")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed an undergenerating grammar using real test evidence.")


def _render_diagnose_overgeneration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "overgen")
    st.markdown("#### 🩺 Case 2: A Grammar That Accepts Too Much")
    st.markdown(f"Grammar: {', '.join(p.text() for p in _OVERGEN_GRAMMAR.productions)}. Target language: 0ⁿ1ⁿ.")
    evidence = e.evaluate_examples(_OVERGEN_GRAMMAR, [("0", "1")], [("0", "0", "1")], max_depth=10, max_states=500)
    st.markdown(f"Testing `001` as a negative example: overgeneration = "
                f"{', '.join(f'`{s}`' for s in evidence.overgeneration) or '(none)'}")
    choice = st.radio(
        "What's wrong with this grammar?",
        ["UNDERGENERATION - it misses valid strings.", "OVERGENERATION - it accepts strings outside the target language."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("OVERGENERATION"):
            _mark(instance_id)
            case_file.record_arc10_debugging_evidence(_CASE.id, "Diagnosed overgeneration: grammar wrongly accepted 001.")
            st.success("Correct - the extra production `S → 001` breaks the required 0ⁿ1ⁿ balance.")
        else:
            st.warning("Look at the evidence: `001` is NOT a valid 0ⁿ1ⁿ string, yet the grammar generates it.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed an overgenerating grammar using real test evidence.")


def _render_evidence_vs_proof_trap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "trap")
    st.markdown("#### ⚠️ Case 3: Passes Every Given Test - But Is It Correct?")
    st.markdown(f"Grammar: {', '.join(p.text() for p in _TRAP_GRAMMAR.productions)}.")
    small_positive = [("0", "1"), ("0", "0", "1", "1")]
    evidence = e.evaluate_examples(_TRAP_GRAMMAR, small_positive, [], max_depth=10, max_states=500)
    st.markdown(f"Testing only `01` and `0011`: undergeneration = {evidence.undergeneration or '(none)'}, "
                "overgeneration = (not tested against any negative example yet)")
    choice = st.radio(
        "Based ONLY on these two positive tests passing, is the grammar definitely correct?",
        ["Yes - it passed every test given, so it's proven correct.",
         "No - passing a finite test set is evidence, not proof; a held-out string could still reveal a flaw."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            reveal = e.generates_string(_TRAP_GRAMMAR, tuple("11"), max_depth=6, max_states=200)
            st.info(f"Held-out check on `11` (should NOT be in 0ⁿ1ⁿ): search status `{reveal.status.value}` - "
                    f"{'the grammar WRONGLY generates it!' if reveal.status.name == 'FOUND' else 'not found within bound.'}")
            _mark(instance_id)
            case_file.record_arc10_debugging_evidence(_CASE.id, "Passing a small positive test set did not prove correctness - '11' revealed a flaw.")
            st.success("Correct - this is exactly the evidence-vs-proof trap.")
        else:
            st.warning("A finite passing test set never proves a grammar is fully correct - try checking a held-out case.")
    if is_complete(instance_id):
        st.caption("✓ Experienced the evidence-vs-proof trap directly, with a real held-out counterexample.")


def _render_repair_the_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "repair")
    st.markdown("#### 🔧 Repair the Overgenerating Grammar")
    state = _state(instance_id)
    st.markdown("Original flawed productions: " + ", ".join(p.text() for p in _OVERGEN_GRAMMAR.productions))
    st.markdown("Remove the production causing overgeneration, then confirm the repaired grammar.")
    keep = {}
    for i, p in enumerate(_OVERGEN_GRAMMAR.productions):
        keep[i] = st.checkbox(f"Keep `{p.text()}`", value=True, key=f"{instance_id}_keep_{i}")
    if st.button("Test repaired grammar", key=f"{instance_id}_test"):
        kept_raw = [(p.lhs, list(p.rhs) or ["ε"]) for i, p in enumerate(_OVERGEN_GRAMMAR.productions) if keep[i]]
        repaired, errors = m.build_grammar(["S"], ["0", "1"], kept_raw, "S")
        if errors:
            st.error("Structurally invalid: " + "; ".join(errors))
        else:
            evidence = e.evaluate_examples(repaired, [("0", "1"), ("0", "0", "1", "1")], [("0", "0", "1")],
                                            max_depth=10, max_states=500)
            if not evidence.undergeneration and not evidence.overgeneration:
                _mark(instance_id)
                st.success("Repaired - the grammar now correctly handles both the positive and negative examples.")
            else:
                st.warning(f"Still flawed - undergeneration: {evidence.undergeneration}, overgeneration: {evidence.overgeneration}")
    if is_complete(instance_id):
        st.caption("✓ Repaired a flawed grammar and re-verified it against real tests.")


def _render_build_full_case_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "fulltrace")
    st.markdown("#### 🗂️ Build a Complete Traceable Case")
    grammar = m.GRAMMAR_ANBN
    S_grow = next(p for p in grammar.productions_for("S") if p.rhs == ("0", "S", "1"))
    S_stop = next(p for p in grammar.productions_for("S") if p.is_epsilon())
    trace = e.derive_leftmost(grammar, [S_grow, S_grow, S_stop])
    tree = e.build_parse_tree(grammar, trace)
    final_string = m.display_string(trace.final_form())
    st.markdown(f"**Language spec:** 0ⁿ1ⁿ  →  **Grammar:** `{grammar.start} → 0{grammar.start}1 | ε`  →  "
                f"**Derivation:** `S ⇒* {final_string}`")
    st.plotly_chart(ptg.render_parse_tree_figure(tree), use_container_width=True,
                     config={"displayModeBar": False}, key=f"{instance_id}_tree")
    evidence = e.evaluate_examples(grammar, [tuple(final_string)], [("1", "0")], max_depth=10, max_states=500)
    passed = not evidence.undergeneration and not evidence.overgeneration
    st.markdown(f"**Tests:** {'passed' if passed else 'FAILED'}  →  **Conclusion:** grammar correctly generates `{final_string}`.")
    if st.button("Record this full trace in the Case File", key=f"{instance_id}_record"):
        case_file.record_arc10_derivation_step(_CASE.id, 0, "S", "start")
        for i, step in enumerate(trace.steps, start=1):
            case_file.record_arc10_derivation_step(_CASE.id, i, m.display_string(step.new_form), step.production.text())
        case_file.set_arc10_parse_tree_summary(_CASE.id, e.parse_tree_yield(tree), e.count_nodes(tree), e.tree_depth(tree))
        case_file.record_arc10_generated_example(_CASE.id, final_string)
        _mark(instance_id)
        st.success("Full trace recorded.")
    if is_complete(instance_id):
        st.caption("✓ Built and recorded a complete, traceable case: spec → grammar → derivation → tree → tests → conclusion.")


def _render_case_file_entry(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "casefileentry")
    st.markdown("#### 📁 Final Case File Entry")
    conclusion = st.text_area(
        "Write your final conclusion for this investigation: what did you establish about 0ⁿ1ⁿ using a grammar, "
        "and what's still evidence rather than proof?",
        key=f"{instance_id}_conclusion",
    )
    if st.button("Save conclusion", key=f"{instance_id}_save") and conclusion.strip():
        case_file.set_arc10_final_conclusion(_CASE.id, conclusion.strip())
        _mark(instance_id)
        st.success("Saved to the Case File.")
    if is_complete(instance_id):
        st.caption("✓ Recorded a final Case File conclusion for this investigation.")


def _render_bridge_to_arc11(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "bridge")
    st.markdown("#### 🌉 Looking Ahead")
    st.markdown("You can now build grammars and derive strings by hand. But for a computer to CHECK membership "
                "systematically (not just search bounded derivations), the grammar itself often needs to be "
                "rewritten into a more restricted, computable form first.")
    choice = st.radio(
        "What question does this raise for the next arc?",
        ["Can we transform any grammar into a standard form that makes membership-checking a reliable algorithm?",
         "Nothing - grammars can already be checked instantly with no further work."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Can we transform"):
            _mark(instance_id)
            st.success("Correct - that question is exactly where the next arc picks up.")
        else:
            st.warning("Bounded search isn't the same as a reliable, general algorithm - what would make membership-checking systematic?")
    if is_complete(instance_id):
        st.caption("✓ Set up the bridge question toward making grammars computable, without stealing next arc's content.")
