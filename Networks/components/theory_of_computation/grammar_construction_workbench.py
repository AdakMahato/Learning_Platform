"""Arc 10, Mission 10.7 ("Build the Grammar") - dispatched by
config["mode"].

A genuine Grammar Construction Workbench: structured controls (select
LHS, select RHS symbols, add production) build a real
`toc_cfg_model.Grammar` via `toc_cfg_model.build_grammar`, never a
free-text-only mechanism. Four challenge families, per spec: A) 0^n1^n,
B) balanced parens, C) mirror-with-separator, D) ambiguous arithmetic.
Assessment (`toc_cfg_engine.evaluate_examples`) checks BEHAVIOR - positive
generation, negative rejection, absence of obvious overgeneration -
never exact production wording or order.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import ambiguity_lab
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "grammar_construction_workbench"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_CHALLENGE_CASE = {
    "A": fm.CASE_ZERO_N_ONE_N, "B": fm.CASE_BALANCED_PARENS,
    "C": fm.CASE_MIRROR, "D": ambiguity_lab.CASE_ARITHMETIC,
}

_CHALLENGES = {
    "A": {
        "title": "0ⁿ1ⁿ", "nonterminals": ["S"], "terminals": ["0", "1"],
        "positive": [(), ("0", "1"), ("0", "0", "1", "1"), ("0", "0", "0", "1", "1", "1")],
        "negative": [("0", "1", "1"), ("1", "0"), ("0", "0", "1")],
        "start": "S",
    },
    "B": {
        "title": "Balanced Parentheses", "nonterminals": ["S"], "terminals": ["(", ")"],
        "positive": [(), ("(", ")"), ("(", "(", ")", ")"), ("(", ")", "(", ")")],
        "negative": [("(",), (")",), ("(", "(", ")"), (")", "(")],
        "start": "S",
    },
    "C": {
        "title": "Mirror With Separator", "nonterminals": ["S"], "terminals": ["0", "1", "#"],
        "positive": [("#",), ("0", "#", "0"), ("0", "1", "#", "1", "0"), ("1", "1", "#", "1", "1")],
        "negative": [("0", "#", "1"), ("0", "1", "#", "0", "1"), ("#", "#")],
        "start": "S",
    },
    "D": {
        "title": "Ambiguous Arithmetic", "nonterminals": ["E"], "terminals": ["+", "*", "(", ")", "id"],
        "positive": [("id",), ("id", "+", "id"), ("id", "*", "id"), ("(", "id", ")",)],
        "negative": [("+", "id"), ("id", "id"), ("(", "id")],
        "start": "E",
    },
}


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(
        instance_id, {"productions": [], "created": False, "nonterminals": [], "terminals": [], "start": ""}
    )


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "workbench_intro")
    dispatch = {
        "workbench_intro": _render_workbench_intro,
        "build_anbn": lambda c: _render_build(c, "A"),
        "test_anbn": lambda c: _render_test(c, "A"),
        "build_balanced_parens": lambda c: _render_build(c, "B"),
        "test_balanced_parens": lambda c: _render_test(c, "B"),
        "build_mirror_separator": lambda c: _render_build(c, "C"),
        "test_mirror_separator": lambda c: _render_test(c, "C"),
        "build_arithmetic": lambda c: _render_build(c, "D"),
        "test_arithmetic": lambda c: _render_test(c, "D"),
        "check_arithmetic_ambiguity": _render_check_arithmetic_ambiguity,
        "repair_overgeneration": _render_repair_overgeneration,
        "reflect_on_construction": _render_reflect_on_construction,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_construction_workbench mode: '{mode}'")
        return
    for case in _CHALLENGE_CASE.values():
        case_file.ensure_case(case, arc_label="Arc 10")
    renderer(config)


def _render_workbench_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🏗️ Grammar Construction Workbench")
    st.markdown("Build real grammars using structured controls: choose a nonterminal, choose the RHS symbols, "
                "add the production. No guessing at free-text syntax - every production is validated as you build it.")
    if st.button("I'm ready to build", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Introduced to the Grammar Construction Workbench.")


def _shared_state_key(challenge: str) -> str:
    """The grammar a learner builds for a challenge is shared between that
    challenge's build stage and its test stage, keyed by the challenge
    letter alone - deliberately independent of either stage's own
    `instance_id`, since a mission YAML assigns build_X and test_X
    different instance ids for their own widget/completion tracking."""
    return f"challenge_{challenge}"


def _render_build(config: dict[str, Any], challenge: str) -> None:
    spec = _CHALLENGES[challenge]
    instance_id = config.get("instance_id", f"build_{challenge}")
    state = _state(_shared_state_key(challenge))
    st.markdown(f"#### 🏗️ Challenge {challenge}: {spec['title']}")
    st.markdown(f"Nonterminals: {spec['nonterminals']} · Terminals: {spec['terminals']} · Start: `{spec['start']}`")

    col1, col2, col3 = st.columns(3)
    lhs = col1.selectbox("LHS:", spec["nonterminals"], key=f"{instance_id}_lhs")
    rhs_len = col2.selectbox("RHS length:", [0, 1, 2, 3, 4], key=f"{instance_id}_rhslen")
    all_symbols = ["ε"] + spec["nonterminals"] + spec["terminals"]
    rhs_tokens: list[str] = []
    if rhs_len == 0:
        st.caption("RHS length 0 means ε (epsilon).")
    else:
        cols = st.columns(rhs_len)
        for i in range(rhs_len):
            tok = cols[i].selectbox(f"symbol {i+1}:", spec["nonterminals"] + spec["terminals"], key=f"{instance_id}_tok_{i}")
            rhs_tokens.append(tok)
    if st.button("Add production", key=f"{instance_id}_add"):
        state["productions"].append((lhs, rhs_tokens if rhs_len > 0 else ["ε"]))
        st.rerun()

    if state["productions"]:
        st.markdown("**Your productions:**")
        for i, (plhs, prhs) in enumerate(state["productions"]):
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"`{plhs} → {''.join(prhs) if prhs != ['ε'] else 'ε'}`")
            if c2.button("✕", key=f"{instance_id}_rm_{i}"):
                state["productions"].pop(i)
                st.rerun()

    grammar, errors = m.build_grammar(spec["nonterminals"], spec["terminals"], state["productions"], spec["start"])
    if errors:
        for err in errors:
            st.error(err)
    elif grammar is not None and state["productions"]:
        st.success("Every production is structurally valid.")
        gen = e.generate_bounded(grammar, max_depth=10, max_states=3000, max_results=15)
        st.markdown(f"**Bounded sample:** {', '.join(f'`{s}`' for s in gen.strings) or '(none yet)'}"
                    f"{' (truncated)' if gen.truncated else ''}")
        state["_grammar_snapshot"] = grammar
        if st.button("Save this grammar", key=f"{instance_id}_save"):
            case_id = _CHALLENGE_CASE[challenge].id
            case_file.set_arc10_grammar_definition(
                case_id, terminals=list(grammar.terminals), nonterminals=list(grammar.nonterminals),
                start=grammar.start, production_count=len(grammar.productions),
            )
            case_file.set_arc10_productions(case_id, [p.text() for p in grammar.productions])
            _mark(instance_id)
    else:
        st.info("Add at least one production to test your grammar.")
    if is_complete(instance_id):
        st.caption(f"✓ Built a real grammar for Challenge {challenge} using structured controls.")


def _render_test(config: dict[str, Any], challenge: str) -> None:
    spec = _CHALLENGES[challenge]
    instance_id = config.get("instance_id", f"test_{challenge}")
    state = _state(_shared_state_key(challenge))
    st.markdown(f"#### 🧪 Test Challenge {challenge}: {spec['title']}")
    if not state["productions"]:
        st.warning("Build a grammar in the previous stage first.")
        return
    grammar = state.get("_grammar_snapshot")
    if grammar is None:
        grammar, _errors = m.build_grammar(spec["nonterminals"], spec["terminals"], state["productions"], spec["start"])
    if grammar is None:
        st.warning("Your grammar from the previous stage has structural errors - go back and fix them first.")
        return
    if st.button("Run tests against positive/negative examples", key=f"{instance_id}_run"):
        evidence = e.evaluate_examples(grammar, spec["positive"], spec["negative"], max_depth=14, max_states=4000)
        st.session_state[f"{_STATE_KEY}_evidence_{instance_id}"] = evidence
    evidence = st.session_state.get(f"{_STATE_KEY}_evidence_{instance_id}")
    if evidence:
        if evidence.undergeneration:
            st.error(f"Undergeneration - missed valid strings: {', '.join(f'`{s}`' for s in evidence.undergeneration)}")
        if evidence.overgeneration:
            st.error(f"Overgeneration - wrongly accepted: {', '.join(f'`{s}`' for s in evidence.overgeneration)}")
        if not evidence.undergeneration and not evidence.overgeneration:
            st.success("This grammar correctly handles every positive and negative example tested (evidence, not proof of full equivalence).")
            for ex in spec["positive"]:
                case_file.record_arc10_generated_example(_CHALLENGE_CASE[challenge].id, "".join(ex))
            _mark(instance_id)
        else:
            st.info("Go back and repair your grammar, then re-run the test.")
    if is_complete(instance_id):
        st.caption(f"✓ Tested Challenge {challenge}'s grammar against positive and negative examples.")


def _render_check_arithmetic_ambiguity(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "ambcheck")
    state = _state(_shared_state_key("D"))
    st.markdown("#### 🔍 Is Your Arithmetic Grammar Ambiguous?")
    grammar = state.get("_grammar_snapshot")
    if grammar is None:
        st.warning("Build the arithmetic grammar (Challenge D) first.")
        return
    if st.button("Check ambiguity on id+id*id", key=f"{instance_id}_check"):
        amb = e.find_ambiguity(grammar, tuple(["id", "+", "id", "*", "id"]), max_depth=12, max_states=4000, max_results=30)
        st.markdown(f"Distinct trees found: **{len(amb.distinct_trees)}** - is_ambiguous: **{amb.is_ambiguous}**")
        if amb.is_ambiguous:
            st.info("Like the reference grammar from Mission 10.6, this natural formulation is ambiguous too - "
                    "that's expected, and not something you need to fix here.")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Connected your own constructed grammar back to Mission 10.6's ambiguity investigation.")


def _render_repair_overgeneration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "repair")
    st.markdown("#### 🔧 Repair an Overgenerating Grammar")
    flawed, _ = m.build_grammar(
        nonterminals=["S"], terminals=["0", "1"],
        raw_productions=[("S", ["0", "S", "1"]), ("S", ["0", "1"]), ("S", ["0", "0", "1"])], start="S",
    )
    evidence = e.evaluate_examples(flawed, [("0", "1")], [("0", "0", "1")], max_depth=10, max_states=1000)
    st.markdown(f"Flawed grammar productions: {', '.join(p.text() for p in flawed.productions)}")
    st.markdown(f"Overgeneration found: {', '.join(f'`{s}`' for s in evidence.overgeneration) or '(none)'}")
    choice = st.radio(
        "Which production is responsible for the overgeneration?",
        [p.text() for p in flawed.productions],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "S → 001":
            _mark(instance_id)
            st.success("Correct - `S → 001` generates an unmatched string that breaks the 0ⁿ1ⁿ pattern.")
        else:
            st.warning(f"The overgenerated string was `{evidence.overgeneration[0]}` - which production could have produced it directly?")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed which specific production caused overgeneration.")


def _render_reflect_on_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reflect")
    st.markdown("#### 💭 What Made These Grammars Work?")
    reflection = st.text_area(
        "In your own words: what property did a correct production set need to have, to match each "
        "language's own recursive structure?",
        key=f"{instance_id}_reflection",
    )
    if st.button("Save reflection", key=f"{instance_id}_save") and reflection.strip():
        _mark(instance_id)
        st.success("Saved.")
    if is_complete(instance_id):
        st.caption("✓ Reflected on what makes a constructed grammar correct.")
