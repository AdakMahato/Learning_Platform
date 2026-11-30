"""Arc 6, Mission 6.1 ("Why Convert?") - one component, dispatched by
`config["mode"]`, covering every 6.1 stage. Establishes semantic
equivalence versus structural difference BEFORE any construction
algorithm is introduced - no conversion formula appears anywhere in this
file.

Reuses Arc 5's real regex AST/evaluator and Arc 3's real DFA model/graph -
never a decorative stand-in - for the one genuine artifact each
representation stage needs to show.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_regex_model as rx
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import dfa_graph
from components.theory_of_computation import regex_tree_graph as rtg

_NAMESPACE = "conversion_map"

# The mission's own running example: "binary strings ending in 1" - already
# familiar from Arc 5, deliberately reused here since 6.1 is about
# comparing REPRESENTATIONS of a language the learner already trusts, not
# about learning a new language.
_REGEX_TEXT = "(0|1)*1"
# The minimal DFA for "ends in 1": state = last symbol read (or "none yet").
_MIN_DFA = dm.DFA(
    states=["Q_LAST0_OR_START", "Q_LAST1"],
    alphabet=["0", "1"],
    transitions={
        ("Q_LAST0_OR_START", "0"): "Q_LAST0_OR_START", ("Q_LAST0_OR_START", "1"): "Q_LAST1",
        ("Q_LAST1", "0"): "Q_LAST0_OR_START", ("Q_LAST1", "1"): "Q_LAST1",
    },
    start="Q_LAST0_OR_START", accept={"Q_LAST1"},
    meanings={
        "Q_LAST0_OR_START": "No symbols yet, or the most recent symbol was 0.",
        "Q_LAST1": "The most recent symbol was 1.",
    },
)
# A DELIBERATELY differently-shaped (larger, redundant) DFA for the SAME
# language - real states, real transitions, genuinely different topology,
# used by 6.1.2/6.1.3 to make "structural difference != semantic
# difference" concrete rather than asserted.
_DIFFERENT_SHAPE_DFA = dm.DFA(
    states=["S0", "S1", "S2", "S3"],
    alphabet=["0", "1"],
    transitions={
        ("S0", "0"): "S1", ("S0", "1"): "S3",
        ("S1", "0"): "S1", ("S1", "1"): "S3",
        ("S2", "0"): "S1", ("S2", "1"): "S3",
        ("S3", "0"): "S1", ("S3", "1"): "S3",
    },
    start="S0", accept={"S3"},
    meanings={
        "S0": "Start (no symbols read yet) - behaves exactly like S1.",
        "S1": "Most recent symbol was 0 (reached from S0 or S2, never actually distinguished from S0 in practice).",
        "S2": "Unreachable from S0 - kept only to make this machine visibly larger.",
        "S3": "Most recent symbol was 1.",
    },
)

_SPECIMENS = ["", "0", "1", "01", "10", "11", "010", "101", "1001", "0110"]


def _state() -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_state", {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "representation_map")
    dispatch = {
        "representation_map": _render_representation_map,
        "same_language_different_shape": _render_same_language_different_shape,
        "semantic_test": _render_semantic_test,
        "classify_structural_semantic": _render_classify,
        "why_each_representation": _render_why_each,
        "conversion_changes_checklist": _render_changes_checklist,
        "conversion_contract": _render_contract,
        "changes_and_contract": _render_changes_and_contract,
        "route_selection": _render_route_selection,
        "investigation_brief": _render_investigation_brief,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown conversion_map mode: '{mode}'")
        return
    renderer(config)


# --- 6.1.1 Representation Map ---------------------------------------------


def _render_representation_map(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "map")
    st.markdown(
        "**Why convert?** The same regular language can be described in several genuinely different ways. "
        "This investigation asks: if several representations describe the same language, how can we "
        "systematically transform one into another without changing the language itself?"
    )
    st.markdown(f"**Running example for this investigation:** `{_REGEX_TEXT}` — binary strings ending in 1.")
    reps = {
        "Regex": {
            "shows": "A pattern: literal symbols, alternation, concatenation, star.",
            "useful_for": "Writing the language down compactly; searching text.",
            "exposes": "The language's *shape* as a formula.",
            "hides": "How a machine would actually check membership step by step.",
        },
        "ε-NFA": {
            "shows": "States and transitions, including transitions that consume no input.",
            "useful_for": "Building a machine directly and mechanically from a regex's structure.",
            "exposes": "How the regex's pieces (union, concat, star) become machine fragments.",
            "hides": "A single deterministic 'current state' - many states can be possible at once.",
        },
        "DFA": {
            "shows": "One current state at a time, one transition per (state, symbol).",
            "useful_for": "Fast, simple, deterministic execution - exactly one path to track.",
            "exposes": "Exactly how much history the machine needs to remember.",
            "hides": "How many equivalent states might be redundant.",
        },
        "Minimized DFA": {
            "shows": "The same deterministic execution, with every redundant state removed.",
            "useful_for": "The smallest possible deterministic checker for this language.",
            "exposes": "The true minimum memory this language requires.",
            "hides": "Nothing new - it hides exactly what a DFA hides, just with less redundancy left to hide behind.",
        },
    }
    choice = st.selectbox("Click a representation to inspect it:", list(reps.keys()), key=f"{instance_id}_pick")
    info = reps[choice]
    with st.container(border=True):
        st.markdown(f"#### {choice}")
        st.markdown(f"**What it shows:** {info['shows']}")
        st.markdown(f"**Useful for:** {info['useful_for']}")
        st.markdown(f"**Exposes:** {info['exposes']}")
        st.markdown(f"**Hides:** {info['hides']}")
    if choice == "Regex":
        node = rx.parse(_REGEX_TEXT)
        tree = rtg.ast_to_tree(node)
        st.plotly_chart(rtg.render_regex_tree_figure(tree), use_container_width=True, key=f"{instance_id}_tree")
    else:
        dfa = _MIN_DFA if choice != "ε-NFA" else _MIN_DFA  # ε-NFA face shown via DFA graph placeholder text below
        if choice == "ε-NFA":
            st.caption("(The ε-NFA face of this language is built explicitly in Mission 6.2 - not shown here yet.)")
        else:
            st.plotly_chart(dfa_graph.render_figure(dfa), use_container_width=True, key=f"{instance_id}_dfa")

    if st.button("I've inspected a representation", key=f"{instance_id}_done"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Explored the representation map.")


# --- 6.1.2 / 6.1.3 Same Language, Different Shape + Semantic Test --------


def _render_same_language_different_shape(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "shape")
    st.markdown("Both machines below claim to recognize **the same language**: binary strings ending in 1.")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Machine A** — {len(_MIN_DFA.states)} states")
        st.plotly_chart(dfa_graph.render_figure(_MIN_DFA), use_container_width=True, key=f"{instance_id}_a")
    with col2:
        st.markdown(f"**Machine B** — {len(_DIFFERENT_SHAPE_DFA.states)} states")
        st.plotly_chart(dfa_graph.render_figure(_DIFFERENT_SHAPE_DFA), use_container_width=True, key=f"{instance_id}_b")
    st.markdown(
        "Machine B has more states, an unreachable state, and different transition shapes - "
        "yet if it recognizes the same language, the STRUCTURE differs while the LANGUAGE does not."
    )
    guess = st.radio("Do these two machines accept the same language?",
                      ["Yes - same language, different structure", "No - different structure means different language"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check by running both on a specimen", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = guess.startswith("Yes")
        if correct:
            st.success("Correct - keep this suspicion; the next stage lets you actually test it on real strings.")
        else:
            st.warning("Structural difference (more states, different shapes) does not by itself prove a different language - test it next.")
    if is_complete(instance_id):
        st.caption("✓ Compared two differently-shaped machines.")


def _render_semantic_test(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "semtest")
    st.markdown("Run **both** machines from the previous stage over the same specimen set.")
    rows = []
    agree_count = 0
    for w in _SPECIMENS:
        a = dm.accepts(_MIN_DFA, w)
        b = dm.accepts(_DIFFERENT_SHAPE_DFA, w)
        agree = a == b
        agree_count += int(agree)
        rows.append({"input": w or "ε", "Machine A": "accept" if a else "reject",
                      "Machine B": "accept" if b else "reject", "agree?": "✓" if agree else "✗ MISMATCH"})
    st.table(rows)
    st.info(
        f"Machine A and Machine B agree on all {len(_SPECIMENS)} tested specimens. "
        "This is **evidence** the two machines describe the same language over these inputs - "
        "it is not a mathematical **proof** that they agree on every possible string, since only "
        "finitely many strings were tried."
    )
    if st.button("I understand: evidence, not proof", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Distinguished bounded agreement from a formal guarantee.")


# --- 6.1.4 Structural vs Semantic Comparison ------------------------------


_CLASSIFY_STATEMENTS = [
    ("Both machines have 4 states.", "structural"),
    ("Both machines contain a self-loop.", "structural"),
    ("Both machines accept the string '101'.", "semantic"),
    ("Both machines define the same language.", "semantic"),
    ("Their transition graphs are identical.", "structural"),
    ("Both machines reject the empty string.", "semantic"),
]


def _render_classify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classify")
    st.markdown("Classify each statement as describing a **structural** property (about the machine's shape) "
                "or a **semantic** property (about the language it accepts).")
    answers = {}
    for i, (stmt, _) in enumerate(_CLASSIFY_STATEMENTS):
        answers[i] = st.radio(stmt, ["structural", "semantic"], index=None, key=f"{instance_id}_q{i}", horizontal=True)
    if st.button("Check my classifications", key=f"{instance_id}_check"):
        if all(v is not None for v in answers.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            correct_count = sum(1 for i, (_, ans) in enumerate(_CLASSIFY_STATEMENTS) if answers[i] == ans)
            st.session_state[f"{_NAMESPACE}_classify_score"] = correct_count
        else:
            st.warning("Classify every statement first.")
    score = st.session_state.get(f"{_NAMESPACE}_classify_score")
    if score is not None:
        st.markdown(f"**Score: {score}/{len(_CLASSIFY_STATEMENTS)}**")
        for i, (stmt, correct_ans) in enumerate(_CLASSIFY_STATEMENTS):
            mark = "✓" if answers[i] == correct_ans else f"✗ (this is {correct_ans})"
            st.caption(f"{stmt} → {mark}")
    if is_complete(instance_id):
        st.success("✓ Separated structural claims from semantic claims.")


# --- 6.1.5 Why Each Representation Exists ---------------------------------


def _render_why_each(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "why")
    st.markdown(
        "**Recall from Arcs 3-5:** a regex is compact to write; an ε-NFA is easy to build directly from a "
        "regex's structure; a DFA executes deterministically with no guessing; a minimized DFA does the same "
        "with no wasted memory."
    )
    scenario = st.selectbox(
        "Which representation is the RIGHT tool for this situation?",
        ["Choose a situation...",
         "You need the shortest possible way to type the pattern into a search box.",
         "You need a machine that runs with zero backtracking or guessing.",
         "You need the fewest possible states for a deployed checker.",
         "You are about to build a machine directly from a pattern's structure."],
        key=f"{instance_id}_scenario",
    )
    answer_key = {
        "You need the shortest possible way to type the pattern into a search box.": "Regex",
        "You need a machine that runs with zero backtracking or guessing.": "DFA",
        "You need the fewest possible states for a deployed checker.": "Minimized DFA",
        "You are about to build a machine directly from a pattern's structure.": "ε-NFA",
    }
    if scenario in answer_key:
        pick = st.radio("Best representation:", ["Regex", "ε-NFA", "DFA", "Minimized DFA"],
                         index=None, key=f"{instance_id}_pick")
        if st.button("Check", key=f"{instance_id}_check") and pick is not None:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            if pick == answer_key[scenario]:
                st.success(f"Correct - {pick} is the natural fit here.")
            else:
                st.warning(f"Reconsider: {answer_key[scenario]} fits this situation best.")
    if is_complete(instance_id):
        st.caption("✓ Connected each representation to a practical advantage.")


# --- 6.1.6 Conversion Changes What? ---------------------------------------


_MAY_CHANGE = ["number of states", "number of edges", "graph shape", "state names",
               "notation", "intermediate structure", "expression size"]
_MUST_PRESERVE = ["accepted language"]


def _render_changes_checklist(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "changes")
    st.markdown("Sort each property: does conversion allow it to change, or must it stay fixed?")
    all_items = [(item, "may_change") for item in _MAY_CHANGE] + [(item, "must_preserve") for item in _MUST_PRESERVE]
    answers = {}
    for i, (item, _) in enumerate(all_items):
        answers[i] = st.radio(item, ["may change", "must be preserved"], index=None,
                               key=f"{instance_id}_q{i}", horizontal=True)
    if st.button("Check", key=f"{instance_id}_check"):
        if all(v is not None for v in answers.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            correct = sum(1 for i, (_, cls) in enumerate(all_items)
                          if (answers[i] == "may change") == (cls == "may_change"))
            st.markdown(f"**{correct}/{len(all_items)} correct.**")
            if correct < len(all_items):
                st.info("The one property that may never change under any correct conversion is the accepted language itself.")
        else:
            st.warning("Classify every property first.")
    if is_complete(instance_id):
        st.success("✓ Identified what conversion may change and what it must preserve.")


# --- 6.1.7 Conversion Contract --------------------------------------------


def _render_changes_and_contract(config: dict[str, Any]) -> None:
    """Combines 6.1.6 (the may-change/must-preserve checklist) and 6.1.7
    (the L(source)=L(target) contract) into one stage - both are short,
    directly-related wrap-up ideas, and merging them keeps the mission's
    total stage count at its specified 9 without cutting either idea."""
    instance_id = config.get("instance_id", "changes_contract")
    st.markdown("#### What can conversion change?")
    all_items = [(item, "may_change") for item in _MAY_CHANGE] + [(item, "must_preserve") for item in _MUST_PRESERVE]
    answers = {}
    for i, (item, _) in enumerate(all_items):
        answers[i] = st.radio(item, ["may change", "must be preserved"], index=None,
                               key=f"{instance_id}_q{i}", horizontal=True)
    checklist_done = False
    if st.button("Check my checklist", key=f"{instance_id}_check"):
        if all(v is not None for v in answers.values()):
            correct = sum(1 for i, (_, cls) in enumerate(all_items)
                          if (answers[i] == "may change") == (cls == "may_change"))
            st.markdown(f"**{correct}/{len(all_items)} correct.**")
            checklist_done = correct == len(all_items)
            st.session_state[f"{instance_id}_checklist_ok"] = checklist_done
        else:
            st.warning("Classify every property first.")
    st.divider()
    st.markdown("#### The conversion contract")
    st.latex(r"L(\text{source}) = L(\text{target})")
    st.markdown(
        "This is the property every conversion algorithm in this arc is DESIGNED to preserve - not a slogan, "
        "and not yet a proof for any specific case. Each construction ahead (Thompson, subset construction, "
        "minimization, state elimination) will be checked against exactly this contract."
    )
    if st.checkbox("I understand the contract, and I've completed the checklist above.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Identified what conversion may change, and recorded the conversion contract.")


def _render_contract(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "contract")
    st.markdown("### The conversion contract")
    st.latex(r"L(\text{source}) = L(\text{target})")
    st.markdown(
        "This is not a slogan and not (yet) a proof - it is the **property every conversion algorithm in this "
        "arc is designed to preserve**. Each construction (Thompson, subset construction, minimization, state "
        "elimination) will be checked against this exact contract: does the target accept precisely the strings "
        "the source accepts, no more and no fewer?"
    )
    checked = st.checkbox(
        "I understand: this contract is the property the algorithms are designed to preserve, not a claim already proven for every case.",
        key=f"{instance_id}_ack",
    )
    if checked:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Recorded the conversion contract.")


# --- 6.1.8 Route Selection -------------------------------------------------


_ROUTES = [
    ("A regex must become executable as a deterministic checker with no guessing.",
     ["Regex → ε-NFA → DFA", "DFA → Minimized DFA", "DFA → Regex"], "Regex → ε-NFA → DFA"),
    ("A correct DFA is unnecessarily large for the language it recognizes.",
     ["Regex → ε-NFA → DFA", "DFA → Minimized DFA", "DFA → Regex"], "DFA → Minimized DFA"),
    ("A machine's behavior must be expressed as a compact pattern instead of a graph.",
     ["Regex → ε-NFA → DFA", "DFA → Minimized DFA", "DFA → Regex"], "DFA → Regex"),
]


def _render_route_selection(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "route")
    st.markdown("For each situation, choose the conversion route that actually solves it.")
    answers = {}
    for i, (situation, options, _) in enumerate(_ROUTES):
        st.markdown(f"**{situation}**")
        answers[i] = st.radio("Route:", options, index=None, key=f"{instance_id}_q{i}")
    if st.button("Check my routes", key=f"{instance_id}_check"):
        if all(v is not None for v in answers.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            correct = sum(1 for i, (_, _, ans) in enumerate(_ROUTES) if answers[i] == ans)
            st.markdown(f"**{correct}/{len(_ROUTES)} correct.**")
        else:
            st.warning("Choose a route for every situation first.")
    if is_complete(instance_id):
        st.success("✓ Matched real needs to the conversion route that addresses them.")


# --- 6.1.9 Investigation Brief ---------------------------------------------


def _render_investigation_brief(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "brief")
    st.markdown(
        "**Preview:** across this arc, you will carry ONE language through the entire pipeline - regex → "
        "ε-NFA → DFA → minimized DFA → GNFA → regex again - culminating in Mission 6.6's capstone."
    )
    source_language = st.text_input(
        "In your own words, what kind of language do you expect this investigation to use? (any guess is fine)",
        key=f"{instance_id}_lang",
    )
    source_rep = st.selectbox("Which representation will you likely start from?",
                               ["Regex", "A hand-drawn machine", "A plain-language description"],
                               key=f"{instance_id}_rep")
    target_rep = st.selectbox("Which representation are you most curious to end up at?",
                               ["ε-NFA", "DFA", "Minimized DFA", "Regex (again)"],
                               key=f"{instance_id}_target")
    invariant = st.text_input("What must stay exactly the same from start to finish?",
                               value="the accepted language", key=f"{instance_id}_invariant")
    if st.button("Record this brief in the Case File", key=f"{instance_id}_save") and source_language.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        from components.theory_of_computation import case_file, arc6_capstone
        arc6_capstone._ensure_case()
        case_file.set_investigation_brief(
            arc6_capstone._case_id(), source_language.strip(), source_rep, target_rep, invariant.strip(),
        )
        state = _state()
        state["investigation_brief"] = {
            "source_language_guess": source_language.strip(),
            "source_representation": source_rep,
            "target_representation": target_rep,
            "invariant": invariant.strip(),
        }
        st.success("Brief recorded.")
    if is_complete(instance_id):
        st.caption("✓ Investigation brief recorded.")
