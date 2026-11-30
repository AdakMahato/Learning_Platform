"""Mission 1.5 "The Rule Conflict Lab": the Rule Conflict Analyzer (Part
22 visual system) plus specification-repair debugging.

Modes via config["mode"]:
    "foundry_complaint"    - Stage 1.5.1: the print2 keyword-boundary case.
    "keyword_boundary"     - Stage 1.5.2.
    "identifier_trap"      - Stage 1.5.3.
    "operator_collision"   - Stage 1.5.4.
    "comment_collision"    - Stage 1.5.5.
    "whitespace_experiment" - Stage 1.5.6.
    "repair_game"          - Stage 1.5.7.
    "spec_debugger"        - Stage 1.5.8.
    "self_review"          - Stage 1.5.9.
    "transfer_case"        - Stage 1.5.10.
    "incident_log"         - Stage 1.5.11.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_rule_conflict"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "foundry_complaint": _render_foundry_complaint,
        "keyword_boundary": _render_keyword_boundary,
        "identifier_trap": _render_identifier_trap,
        "operator_collision": _render_operator_collision,
        "comment_collision": _render_comment_collision,
        "whitespace_experiment": _render_whitespace_experiment,
        "repair_game": _render_repair_game,
        "spec_debugger": _render_spec_debugger,
        "self_review": _render_self_review,
        "transfer_case": _render_transfer_case,
        "incident_log": _render_incident_log,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_rule_conflict mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _analyzer_widget(instance_id: str, fragment: str) -> None:
    analysis = m.analyze_fragment(fragment)
    st.code(fragment, language=None)
    st.markdown(f"**Final classification:** {analysis.final_classification}" + (" ⚠️ hypothetical, not part of V0" if analysis.is_hypothetical_extension else ""))
    for note in analysis.candidate_notes:
        st.caption(f"• {note}")


# --- Stage 1.5.1: Foundry Complaint -------------------------------------------


def _render_foundry_complaint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📢 Foundry Complaint")
    st.markdown("\"Different engineers are interpreting the same language specification differently.\"")
    st.code("print2", language=None)
    guess = st.radio("Under the current specification, is `print2` the keyword `print` followed by `2`, or one identifier `print2`?",
                      ["keyword print + integer 2", "one identifier: print2"], key=f"{instance_id}_guess", index=None)
    if guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("one identifier"):
            st.success("Correct — `print2` is a single identifier. Keyword identity requires an exact match on the whole lexeme.")
        else:
            st.warning("Actually `print2` is one identifier — investigate with the analyzer below.")
        _analyzer_widget(instance_id, "print2")
    if is_complete(instance_id):
        st.caption("✓ Investigated the Foundry complaint.")


# --- Stage 1.5.2: Keyword Boundary Investigation ------------------------------


def _render_keyword_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔑 Keyword Boundary Investigation")
    for frag in ("print", "printer", "print2"):
        _analyzer_widget(instance_id, frag)
    st.info("Keyword identity does NOT automatically extend to longer strings that merely start with a keyword.")
    if st.button("I understand keyword boundaries", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Keyword boundary investigated.")


# --- Stage 1.5.3: Identifier Trap ----------------------------------------------


def _render_identifier_trap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪤 Identifier Trap")
    _analyzer_widget(instance_id, "2x")
    st.caption("`2x` fails the identifier convention because it starts with a digit - we are not yet discussing HOW a recognizer would detect this algorithmically.")
    if st.button("Understood", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identifier trap investigated.")


# --- Stage 1.5.4: Operator Collision -------------------------------------------


def _render_operator_collision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚡ Operator Collision")
    st.markdown("Hypothetical future language extension: adding `==` for equality.")
    _analyzer_widget(instance_id, "=")
    _analyzer_widget(instance_id, "==")
    question = st.text_area("What new recognition problem would arise if `==` were added alongside `=`?", key=f"{instance_id}_answer")
    if question.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("The source would contain overlapping operator prefixes ('=' is a prefix of '=='), so recognition rules need to be precise about how much to consume - a problem for a later arc's longest-match algorithm, not solved here.")
    if is_complete(instance_id):
        st.caption("✓ Identified the operator-prefix-overlap design problem.")


# --- Stage 1.5.5: Comment Collision ---------------------------------------------


def _render_comment_collision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💬 Comment Collision")
    _analyzer_widget(instance_id, "/")
    _analyzer_widget(instance_id, "//")
    question = st.text_area("How should the language distinguish division from comment initiation?", key=f"{instance_id}_answer")
    if question.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("A single '/' is the division operator; a second consecutive '/' instead starts a comment - identifying this design problem is the point here, not implementing the later lexical algorithm.")
    if is_complete(instance_id):
        st.caption("✓ Identified the division/comment design problem.")


# --- Stage 1.5.6: Whitespace Experiment -----------------------------------------


def _render_whitespace_experiment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌬️ Whitespace Experiment")
    variants = ("int x = 4;", "int     x = 4;", "int\nx\n=\n4\n;")
    for v in variants:
        st.code(v, language="c")
    choice = st.radio("Do these three variants differ in LEXICAL meaning under ForgeLang V0?",
                       ["Yes, they're lexically different programs", "No - only formatting differs; whitespace just separates tokens"],
                       key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct.") if choice.startswith("No") else st.warning("These are formatting differences only - whitespace separates lexical units without carrying meaning itself in V0.")
    if is_complete(instance_id):
        st.caption("✓ Ran the whitespace experiment.")


# --- Stage 1.5.7: Specification Repair Game -------------------------------------


_FLAWED_RULES: tuple[dict[str, Any], ...] = (
    {"id": "letters_and_numbers", "flawed": "An identifier is letters and numbers.",
     "problem": "Is 25 an identifier?", "repair_contains": ("letter", "digit")},
    {"id": "keywords_special", "flawed": "Keywords are identifiers with special meaning.",
     "problem": "How does the specification distinguish reserved words?", "repair_contains": ("reserved", "exact")},
    {"id": "spaces_ignored", "flawed": "Spaces are ignored.",
     "problem": "What about comments/newlines/separation?", "repair_contains": ("whitespace", "separat")},
)


def _render_repair_game(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_repair_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🛠️ Specification Repair Game")
    for rule in _FLAWED_RULES:
        with st.container(border=True):
            st.markdown(f"**Flawed rule:** \"{rule['flawed']}\"")
            st.caption(f"Problem: {rule['problem']}")
            repair = st.text_area("Your repair", key=f"{instance_id}_{rule['id']}")
            if repair.strip():
                state[rule["id"]] = repair.strip()
                hit = any(word.lower() in repair.lower() for word in rule["repair_contains"])
                st.success("Good - your repair addresses the core issue.") if hit else st.info("Keep refining - make sure your repair explicitly resolves the stated problem.")
    if len(state) == len(_FLAWED_RULES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Repaired all three flawed specification rules.")


# --- Stage 1.5.8: Specification Debugger ----------------------------------------


_DEBUG_CASES: tuple[dict[str, Any], ...] = (
    {"spec": "An identifier is any sequence of letters.", "example": "counter2",
     "conflict": "counter2 contains a digit, which this rule doesn't allow.",
     "missing_rule": "digits must be permitted after the first character"},
    {"spec": "print is the only keyword.", "example": "int x = 4;",
     "conflict": "'int' is used as a keyword here but isn't declared as one.",
     "missing_rule": "int must also be declared a reserved keyword"},
)


def _render_spec_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_debugger_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🐞 Specification Debugger")
    for i, case in enumerate(_DEBUG_CASES):
        with st.container(border=True):
            st.markdown(f"**Specification:** \"{case['spec']}\"")
            st.markdown(f"**Example:** `{case['example']}`")
            st.markdown(f"**Observed conflict:** {case['conflict']}")
            answer = st.text_input("What rule is missing/ambiguous?", key=f"{instance_id}_{i}")
            if answer.strip():
                state[i] = answer.strip()
                if st.button(f"Reveal cause and repair", key=f"{instance_id}_{i}_reveal"):
                    st.info(f"Missing rule: {case['missing_rule']}")
    if len(state) == len(_DEBUG_CASES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Debugged every flawed specification case.")


# --- Stage 1.5.9: Self Review ----------------------------------------------------


_CHECKLIST_ITEMS: tuple[str, ...] = (
    "identifiers defined", "keywords defined", "literal defined", "operators defined",
    "delimiters defined", "comments defined", "whitespace behavior defined",
    "case sensitivity defined", "examples exist", "boundary cases exist",
    "no obvious conflicting specification rules",
)


def _render_self_review(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_selfreview_instances", {}).setdefault(instance_id, set())
    st.markdown("#### ✅ Self Review Checklist")
    for item in _CHECKLIST_ITEMS:
        checked = st.checkbox(item, key=f"{instance_id}_{item}", value=item in state)
        if checked:
            state.add(item)
        else:
            state.discard(item)
    st.progress(len(state) / len(_CHECKLIST_ITEMS))
    if len(state) == len(_CHECKLIST_ITEMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Self-review complete - ForgeLang V0 covers every checklist item.")
    if is_complete(instance_id):
        st.caption("✓ Completed the specification self-review.")


# --- Stage 1.5.10: Transfer Case -------------------------------------------------


def _render_transfer_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_transfer_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🌉 Transfer Case: An Unfamiliar Language")
    st.markdown(
        "A tiny unfamiliar language has this rule: **\"A label starts with a capital letter.\"** "
        "Example programs use labels like `Start`, `Loop2`, and `A`."
    )
    underspecified = st.text_area("1. Find one underspecified part of this rule", key=f"{instance_id}_gap")
    repair = st.text_area("2. Propose a repair", key=f"{instance_id}_repair")
    boundary = st.text_input("3. Give one boundary example your repair should handle", key=f"{instance_id}_boundary")
    if underspecified.strip() and repair.strip() and boundary.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Transfer case complete - this is exactly the kind of specification gap-finding real language engineers do.")
    if is_complete(instance_id):
        st.caption("✓ Completed the transfer case on an unfamiliar language.")


# --- Stage 1.5.11: Incident Log --------------------------------------------------


def _render_incident_log(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Incident Log Update")
    with st.form(key=f"{instance_id}_form_002"):
        st.markdown("**Incident #002 — The Underspecified Language**")
        problem_002 = st.text_input("Observed problem", value="An identifier rule stated only 'letters and numbers' with no anchor for the first character.")
        evidence_002 = st.text_input("Evidence", value="'25' would satisfy 'letters and numbers' yet should not be a valid identifier.")
        diagnosis_002 = st.text_input("Diagnosis", value="The rule failed to anchor what may start an identifier.")
        repair_002 = st.text_input("Repair", value="An identifier begins with a letter or underscore, then continues with letters, digits, or underscores.")
        takeaway_002 = st.text_input("Lesson", value="A specification rule must be precise enough to reject every intended-invalid case, not merely accept the intended-valid ones.")
        submit_002 = st.form_submit_button("File Incident #002")
    with st.form(key=f"{instance_id}_form_003"):
        st.markdown("**Incident #003 — The Keyword Trap**")
        problem_003 = st.text_input("Observed problem", value="Engineers disagreed whether 'print2' should be parsed as keyword print + literal 2.")
        evidence_003 = st.text_input("Evidence", value="'print2' satisfies the identifier convention as one complete lexeme.")
        diagnosis_003 = st.text_input("Diagnosis", value="Keyword identity was assumed to extend to any string starting with a keyword.")
        repair_003 = st.text_input("Repaired rule", value="A keyword must match the ENTIRE lexeme exactly - a longer string is a distinct identifier.")
        takeaway_003 = st.text_input("Lesson", value="Reserved-word status never applies to a string that merely shares a keyword's prefix.")
        submit_003 = st.form_submit_button("File Incident #003")

    if submit_002:
        forge.record_incident("incident_002", "The Underspecified Language", problem_002, evidence_002, diagnosis_002, takeaway_002)
        st.success("Incident #002 filed.")
    if submit_003:
        forge.record_incident("incident_003", "The Keyword Trap", problem_003, evidence_003, diagnosis_003, takeaway_003)
        st.success("Incident #003 filed.")
    if forge.has_incident("incident_002") and forge.has_incident("incident_003"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Incidents #002 and #003 filed in the Compiler Incident Log.")
