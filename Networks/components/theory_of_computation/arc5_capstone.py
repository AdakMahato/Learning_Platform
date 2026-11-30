"""Arc 5 capstone (spec S48-50): "binary strings that contain an even
number of 1s and end in 1" - genuine independent construction across
regex, grammar, and finite-state view, then a Moore/Mealy output machine
and a structured defense. Never presents the full answer (spec S48).

Reuses regex_workbench's/grammar_workbench's own "construction" mode
directly (component reuse, not a new one-off builder, CLAUDE.md's
non-negotiable) for Parts A and B.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file as cf
from components.theory_of_computation import dfa_graph
from components.theory_of_computation import grammar_workbench
from components.theory_of_computation import moore_mealy_graph as mmg
from components.theory_of_computation import regex_workbench
from components.theory_of_computation import toc_dfa_model as d
from components.theory_of_computation import toc_language_predicates as lp
from components.theory_of_computation import toc_mealy_model as me
from components.theory_of_computation import toc_model as m
from components.theory_of_computation import toc_moore_model as mo
from components.theory_of_computation import toc_regex_model as r
from components.theory_of_computation import toc_transducer_conversion as conv

_NAMESPACE = "toc_arc5_capstone"
_TARGET_REF = "even_1s_and_ends_in_1"

# Fixed, shared sub-instance ids so Part D/G can find what Part A/B built
# regardless of each capstone part's own (mission-YAML-assigned)
# instance_id - the same "one shared underlying construction" idea
# TOC-4.6's capstone used when reusing nfa_construction_workbench across
# its own build/audit stages via workbench_instance_id.
_REGEX_INSTANCE_ID = "arc5_capstone_regex"
_GRAMMAR_INSTANCE_ID = "arc5_capstone_grammar"
_OUTPUT_INSTANCE_ID = "arc5_capstone_output"

# Same documented-placeholder pattern nfa_capstone.py established: the
# frozen toc_model.Rule vocabulary cannot express a compound AND of two
# independent conditions, so `hidden_rule` is never evaluated here - every
# verdict in this file comes from toc_language_predicates.even_1s_and_ends_in_1.
CAPSTONE_CASE = m.LanguageCase(
    id="case_even1s_end1", case_number="#008", title="Even Number of 1s, Ending in 1",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"}),
    specimens=["11", "101", "1", "10", "0", "1011", "111", "1101011"],
)

# An independently-constructed finite-state view (spec S48 Part C) - the
# learner INSPECTS this rather than algorithmically deriving it from
# their own regex/grammar (spec's explicit "do not require the learner to
# algorithmically convert regex -> NFA/DFA").
CAPSTONE_DFA = d.DFA(
    states=["EVEN_LAST0", "EVEN_LAST1", "ODD_LAST0", "ODD_LAST1"], alphabet=["0", "1"],
    transitions={
        ("EVEN_LAST0", "0"): "EVEN_LAST0", ("EVEN_LAST0", "1"): "ODD_LAST1",
        ("EVEN_LAST1", "0"): "EVEN_LAST0", ("EVEN_LAST1", "1"): "ODD_LAST1",
        ("ODD_LAST0", "0"): "ODD_LAST0", ("ODD_LAST0", "1"): "EVEN_LAST1",
        ("ODD_LAST1", "0"): "ODD_LAST0", ("ODD_LAST1", "1"): "EVEN_LAST1",
    },
    start="EVEN_LAST0", accept={"EVEN_LAST1"},
    meanings={
        "EVEN_LAST0": "even number of 1s so far, last symbol was 0 (or none yet)",
        "EVEN_LAST1": "even number of 1s so far, last symbol was 1",
        "ODD_LAST0": "odd number of 1s so far, last symbol was 0",
        "ODD_LAST1": "odd number of 1s so far, last symbol was 1",
    },
)

_TEST_STRINGS = ["", "1", "11", "101", "10", "0", "1011", "111", "1101011", "1100"]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    part = config.get("part", "a_regex")
    dispatch = {
        "a_regex": _render_part_a, "b_grammar": _render_part_b, "c_finite_state": _render_part_c,
        "d_test": _render_part_d, "e_analysis": _render_part_e, "f_output_machine": _render_part_f,
        "g_defense": _render_part_g,
    }
    fn = dispatch.get(part)
    if fn is None:
        st.error(f"Unknown arc5_capstone part: '{part}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _intro() -> None:
    st.markdown("### 🎓 Capstone: Even Number of 1s, Ending in 1")
    st.markdown("**Target language:** binary strings that contain an even number of 1s AND end in 1.")
    st.caption("Work from this description alone - no answer is given below.")


def _render_part_a(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part A — Regular Expression")
    regex_workbench.render({"mode": "construction", "instance_id": _REGEX_INSTANCE_ID, "alphabet": ["0", "1"]})
    if regex_workbench.is_complete(_REGEX_INSTANCE_ID):
        _mark(instance_id)


def _render_part_b(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part B — Regular Grammar")
    grammar_workbench.render({"mode": "construction", "instance_id": _GRAMMAR_INSTANCE_ID, "target_ref": _TARGET_REF})
    if grammar_workbench.is_complete(_GRAMMAR_INSTANCE_ID):
        _mark(instance_id)


def _render_part_c(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part C — Finite-State View")
    st.markdown("Inspect this independently-built DFA for the same language (you are not asked to derive it from your regex/grammar):")
    st.plotly_chart(dfa_graph.render_figure(CAPSTONE_DFA), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_dfa")
    for s in CAPSTONE_DFA.states:
        st.markdown(f"- **{s}**: {CAPSTONE_DFA.meanings[s]}" + (" (accepting)" if s in CAPSTONE_DFA.accept else ""))
    if st.button("I understand what this machine remembers", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected the finite-state view of the capstone language.")


def _dfa_accepts(dfa: d.DFA, w: str) -> bool:
    state = dfa.start
    for c in w:
        state = dfa.transitions.get((state, c))
        if state is None:
            return False
    return state in dfa.accept


def _render_part_d(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part D — Test")
    construction_state = st.session_state.get("toc_regex_workbench_construction", {}).get(_REGEX_INSTANCE_ID, {})
    regex_text = construction_state.get("text", "")
    node, err = r.try_parse(regex_text) if regex_text.strip() else (None, None)

    rows = []
    for w in _TEST_STRINGS:
        expected = lp.even_1s_and_ends_in_1(w)
        dfa_result = _dfa_accepts(CAPSTONE_DFA, w)
        regex_result = r.matches(node, w) if node is not None else None
        rows.append((w, expected, dfa_result, regex_result))

    st.markdown("| string | expected | DFA | your regex |")
    st.markdown("|---|---|---|---|")
    for w, expected, dfa_result, regex_result in rows:
        regex_cell = "—" if regex_result is None else ("✅" if regex_result == expected else "❌")
        dfa_cell = "✅" if dfa_result == expected else "❌"
        st.markdown(f"| `{w or 'ε'}` | {'ACCEPT' if expected else 'reject'} | {dfa_cell} | {regex_cell} |")

    if node is None:
        st.info("Complete Part A (your regex) to see your own expression tested here too.")
    if st.button("I've reviewed the test results", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Tested representations against the target language, independently checked.")


def _render_part_e(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part E — Representation Analysis")
    a1 = st.text_area("What does your regex make easy to see about this language?", key=f"{instance_id}_a1")
    a2 = st.text_area("What does your grammar make easy to see?", key=f"{instance_id}_a2")
    a3 = st.text_area("What does the DFA make easy to see?", key=f"{instance_id}_a3")
    if st.button("Save analysis", key=f"{instance_id}_save") and a1.strip() and a2.strip() and a3.strip():
        _mark(instance_id)
        st.success("Saved.")
    if is_complete(instance_id):
        st.caption("✓ Analyzed what each representation reveals.")


def _output_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_output", {}).setdefault(instance_id, {"choice": None, "position": 0})


def _render_part_f(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part F — A Related Output Behavior")
    st.markdown("**Behavior:** produce output 1 when the number of 1s seen so far is odd; otherwise produce 0.")
    state = _output_state(_OUTPUT_INSTANCE_ID)
    state["choice"] = st.radio("Build this as a:", ["Moore machine", "Mealy machine"], key=f"{instance_id}_choice", index=None if state["choice"] is None else ["Moore machine", "Mealy machine"].index(state["choice"]))
    if state["choice"] is None:
        return
    input_str = st.selectbox("Input to execute:", ["101", "1010", "1111", "0000"], key=f"{instance_id}_input")
    if state["choice"] == "Moore machine":
        machine = mo.MOORE_PARITY
        trace = mo.run_trace(machine, input_str)
        st.plotly_chart(mmg.render_moore_figure(machine, active_state=trace[-1]["state"]), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
        st.markdown(f"Output sequence: `{mo.output_sequence(trace)}` (includes the initial output at position 0).")
    else:
        machine = conv.MEALY_PARITY
        trace = me.run_trace(machine, input_str)
        st.plotly_chart(mmg.render_mealy_figure(machine, active_state=trace[-1]["state"]), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
        st.markdown(f"Output sequence: `{me.output_sequence(trace)}` (no entry before the first input symbol).")
    timing_note = st.text_area("Explain, in your own words, what happens before the first input symbol is read for the machine kind you chose:", key=f"{instance_id}_timing")
    if st.button("Save my output machine", key=f"{instance_id}_save") and timing_note.strip():
        _mark(instance_id)
        st.success("Saved.")
    if is_complete(instance_id):
        st.caption("✓ Built and executed a Moore or Mealy machine for the related output behavior, with timing explained.")


_DEFENSE_QUESTIONS = [
    ("regex_describe", "What does your regex describe?"),
    ("regex_subexpr", "Explain one nontrivial subexpression of your regex."),
    ("regex_star_eps", "Why does `*` include ε where applicable in your expression?"),
    ("grammar_terminals", "What are your grammar's terminals?"),
    ("grammar_nonterminals", "What are your grammar's nonterminals?"),
    ("grammar_start", "What does your start symbol represent?"),
    ("grammar_derivation", "Explain one derivation your grammar can perform."),
    ("grammar_right_linear", "Why is your grammar right-linear (in the form used in this course)?"),
    ("dfa_memory", "What does the finite-state representation remember?"),
    ("dfa_agreement", "Why do the selected test strings agree across your representations?"),
    ("rep_regex_easy", "What does regex make easy to see, in general?"),
    ("rep_grammar_easy", "What does grammar make easy to see, in general?"),
    ("rep_dfa_easy", "What does DFA make easy to see, in general?"),
    ("mm_why", "Why did you build your output machine as Moore or Mealy?"),
    ("mm_where", "Where is output attached in your chosen machine?"),
    ("mm_before_input", "What happens before the first input symbol is read, in your chosen machine?"),
    ("mm_step", "Explain one output step from your execution trace."),
]


def _defense_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_defense", {}).setdefault(instance_id, {"answers": {}})


def _render_part_g(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    _intro()
    st.markdown("#### Part G — Defense")
    state = _defense_state(instance_id)
    for key, question in _DEFENSE_QUESTIONS:
        state["answers"][key] = st.text_area(question, value=state["answers"].get(key, ""), key=f"{instance_id}_{key}")

    all_answered = all(state["answers"].get(k, "").strip() for k, _ in _DEFENSE_QUESTIONS)
    if st.button("Submit defense", key=f"{instance_id}_submit"):
        if not all_answered:
            st.error("Answer every question before submitting.")
        else:
            st.success("Defense accepted. You constructed and justified representations for an unfamiliar regular language, entirely on your own.")
            _mark(instance_id)
            entry = cf.ensure_case(CAPSTONE_CASE, arc_label="Arc 5")
            case_id = entry["case_id"]
            cf.set_language_description(case_id, "binary strings that contain an even number of 1s and end in 1")
            for w in _TEST_STRINGS:
                cf.record_tested_string(case_id, w, "ACCEPT" if lp.even_1s_and_ends_in_1(w) else "REJECT")

            regex_construction = st.session_state.get("toc_regex_workbench_construction", {}).get(_REGEX_INSTANCE_ID, {})
            regex_text = regex_construction.get("text", "")
            if regex_text.strip():
                cf.set_regex_expression(case_id, regex_text)
                node, _ = r.try_parse(regex_text)
                if node is not None:
                    for w in _TEST_STRINGS:
                        cf.record_regex_test(case_id, w, "MATCH" if r.matches(node, w) else "NO MATCH", r.matches(node, w) == lp.even_1s_and_ends_in_1(w))

            grammar_construction = st.session_state.get("toc_grammar_workbench_construction", {}).get(_GRAMMAR_INSTANCE_ID, {})
            if grammar_construction.get("productions"):
                cf.set_grammar_construction(
                    case_id,
                    nonterminals=[n.strip() for n in grammar_construction.get("nonterminals", "").split(",") if n.strip()],
                    terminals=[t.strip() for t in grammar_construction.get("terminals", "").split(",") if t.strip()],
                    productions=grammar_construction["productions"],
                    start=grammar_construction.get("start"),
                )

            output_choice = _output_state(_OUTPUT_INSTANCE_ID).get("choice")
            if output_choice == "Moore machine":
                cf.set_moore_construction(case_id, mo.MOORE_PARITY.states, mo.MOORE_PARITY.state_output, mo.MOORE_PARITY.transitions)
            elif output_choice == "Mealy machine":
                cf.set_mealy_construction(case_id, conv.MEALY_PARITY.states, conv.MEALY_PARITY.transitions, conv.MEALY_PARITY.transition_output)

            cf.set_representation_notes(case_id, state["answers"].get("rep_dfa_easy", ""))
    if is_complete(instance_id):
        st.caption("✓ Defended every representation built for this capstone.")
