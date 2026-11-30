"""Mission 1.4 "Design ForgeLang": the Language Design Board and Language
Test Bench (Part 21, 24 visual systems). Also reused by the Sandbox
"ForgeLang Language Designer".

Modes via config["mode"]:
    "design_brief"          - Stage 1.4.1.
    "vocabulary_builder"    - Stage 1.4.2: the Language Design Board.
    "identifier_workshop"   - Stage 1.4.3: compare policies A/B/C.
    "keyword_design"        - Stage 1.4.4.
    "operator_design"       - Stage 1.4.5.
    "delimiter_design"      - Stage 1.4.6.
    "comments_whitespace"   - Stage 1.4.7.
    "case_trap"             - Stage 1.4.8.
    "build_language_card"   - Stage 1.4.9.
    "specification_testing" - Stage 1.4.10: the Language Test Bench.
    "artifact_update"       - Stage 1.4.11.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_language_design"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "design_brief": _render_design_brief,
        "vocabulary_builder": _render_vocabulary_builder,
        "identifier_workshop": _render_identifier_workshop,
        "keyword_design": _render_keyword_design,
        "operator_design": _render_operator_design,
        "delimiter_design": _render_delimiter_design,
        "comments_whitespace": _render_comments_whitespace,
        "case_trap": _render_case_trap,
        "build_language_card": _render_build_language_card,
        "specification_testing": _render_specification_testing,
        "artifact_update": _render_artifact_update,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_language_design mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 1.4.1: Design Brief ------------------------------------------------


def _render_design_brief(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Design Brief")
    st.markdown(
        "The Foundry needs a language precise enough that **two engineers implementing recognition "
        "rules independently would reach the same interpretation.** You are now the Language Designer."
    )
    if st.button("Accept the design brief", key=f"{instance_id}_accept"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Accepted the design brief.")


# --- Stage 1.4.2: Vocabulary Builder (Language Design Board) -----------------


def _render_vocabulary_builder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ Language Design Board")
    st.caption("FROZEN (required) elements are shown read-only; everything here is ForgeLang V0's actual specification.")
    rows = [
        ("Keywords", ", ".join(m.KEYWORDS), True),
        ("Identifiers", "letter/_ start; letter/digit/_ continuation", True),
        ("Integer literals", "decimal digits", True),
        ("Operators", " ".join(m.OPERATORS), True),
        ("Delimiters", " ".join(m.DELIMITERS), True),
        ("Comments", f"{m.COMMENT_START} to end of line", True),
        ("Whitespace", "space / tab / newline", True),
        ("Case sensitivity", "case-sensitive" if m.CASE_SENSITIVE else "case-insensitive", True),
    ]
    for label, value, frozen in rows:
        with st.container(border=True):
            badge = "🔒 FROZEN" if frozen else "✏️ editable"
            st.markdown(f"**{label}** — {badge}")
            st.code(value, language=None)
    if st.button("I've reviewed the full vocabulary board", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.update_language_contract(keywords=list(m.KEYWORDS), operators=list(m.OPERATORS), delimiters=list(m.DELIMITERS))
    if is_complete(instance_id):
        st.caption("✓ Reviewed the Language Design Board.")


# --- Stage 1.4.3: Identifier Design Workshop ---------------------------------


_ID_POLICIES = {
    "A": ("letters only", lambda s: s.isalpha()),
    "B": ("letter/_ first, then letter/digit/_ (ForgeLang V0's frozen policy)", m.is_valid_identifier),
    "C": ("digits allowed first", lambda s: len(s) > 0 and all(ch.isalnum() or ch == "_" for ch in s)),
}


def _render_identifier_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_idpolicy_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧪 Identifier Design Workshop")
    test_words = ("x", "counter2", "_temp", "2value", "int")
    for policy_id, (desc, fn) in _ID_POLICIES.items():
        st.markdown(f"**Policy {policy_id}:** {desc}")
        results = {w: fn(w) for w in test_words}
        st.code(", ".join(f"{w}={'✓' if ok else '✗'}" for w, ok in results.items()), language=None)
    choice = st.radio("Which policy does ForgeLang V0 freeze?", ["Policy A", "Policy B", "Policy C"], key=f"{instance_id}_choice", index=None)
    if choice is not None:
        state["answered"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "Policy B":
            st.success("Correct — ForgeLang V0 freezes Policy B: letter/_ first, then letter/digit/_.")
        else:
            st.warning("ForgeLang V0 actually freezes Policy B - Policy A would reject '_temp'/'counter2', and Policy C would wrongly accept '2value'.")
    if is_complete(instance_id):
        st.caption("✓ Compared identifier policies and identified ForgeLang V0's frozen choice.")


# --- Stage 1.4.4: Keyword Design ----------------------------------------------


def _render_keyword_design(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_kwdesign_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔑 Keyword Design")
    for w in ("int", "integer", "int2", "print", "printer", "Print"):
        key = f"{instance_id}_{w}"
        choice = st.radio(f"`{w}`", ["KEYWORD", "IDENTIFIER"], key=key, index=None)
        if choice is not None:
            state[w] = choice
            actual = m.classify_lexeme(w)
            st.success(f"Correct.") if choice == actual else st.warning(f"Actually {actual} — ForgeLang is case-sensitive and reserves only the exact words 'int' and 'print'.")
    if len(state) == 6:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed keyword reservation and case sensitivity.")


# --- Stage 1.4.5: Operator Design ---------------------------------------------


def _render_operator_design(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➕ Operator Design")
    st.code(" ".join(m.OPERATORS), language=None)
    fragment = st.text_input("Build a sample fragment using operators (e.g. 'x + y')", value="x + y", key=f"{instance_id}_frag")
    if fragment.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.warning("Operator PRECEDENCE and associativity (e.g. whether `*` binds tighter than `+`) are NOT decided here - that belongs to a later syntax/grammar arc.")
    if is_complete(instance_id):
        st.caption("✓ Explored operator design without precedence.")


# --- Stage 1.4.6: Delimiter Design ---------------------------------------------


def _render_delimiter_design(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧱 Delimiter Design")
    st.code(" ".join(m.DELIMITERS), language=None)
    st.code(m.PRIMARY_EXAMPLE_1, language="c")
    st.caption("Delimiters help mark boundaries and structure. Detailed grammar rules (what must come between them) belong to a later arc.")
    if st.button("I understand delimiters mark boundaries, not full grammar", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Delimiter design reviewed.")


# --- Stage 1.4.7: Comments and Whitespace --------------------------------------


def _render_comments_whitespace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💬 Comments and Whitespace")
    variants = (
        "int x = 4;\n// comment\nprint(x);",
        "int   x    =   4;\nprint(x);",
    )
    for v in variants:
        st.code(v, language="c")
    st.markdown(
        "Comments are real source text, but they are **not executable program semantics** in the language "
        "model. Whitespace **separates** source units and is **not itself an executable token** in V0."
    )
    choice = st.radio("Does adding extra spaces between tokens change the program's meaning in V0?",
                       ["Yes", "No - whitespace only separates, it isn't meaningful itself"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct.") if choice.startswith("No") else st.warning("Extra whitespace does not change meaning in V0 - it only separates lexical units.")
    if is_complete(instance_id):
        st.caption("✓ Reviewed comment and whitespace conventions.")


# --- Stage 1.4.8: Case Sensitivity Trap ----------------------------------------


def _render_case_trap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_casetrap_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🪤 Case Sensitivity Trap")
    for w in ("print", "Print", "PRINT"):
        key = f"{instance_id}_{w}"
        choice = st.radio(f"`{w}` →", ["KEYWORD", "IDENTIFIER"], key=key, index=None)
        if choice is not None:
            state[w] = choice
            actual = m.classify_lexeme(w)
            st.success("Correct.") if choice == actual else st.warning(f"Actually {actual}.")
    if len(state) == 3:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.set_case_sensitivity(True)
    if is_complete(instance_id):
        st.caption("✓ Case-sensitivity design decision confirmed and recorded.")


# --- Stage 1.4.9: Build the ForgeLang Language Card ----------------------------


def _render_build_language_card(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪪 Build the ForgeLang Language Card")
    st.caption("Required/frozen values below are read-only; this card is your own constructed artifact, not just a display.")
    card = {
        "keywords": list(m.KEYWORDS),
        "identifiers": "letter/_ start, then letter/digit/_",
        "literals": "decimal digits",
        "operators": list(m.OPERATORS),
        "delimiters": list(m.DELIMITERS),
        "comments": f"{m.COMMENT_START}...",
        "whitespace": "space/tab/newline",
        "case_sensitivity": "case-sensitive",
        "examples": [m.PRIMARY_EXAMPLE_1, m.PRIMARY_EXAMPLE_3],
    }
    st.json(card)
    if st.button("Build this language card", key=f"{instance_id}_build"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.update_language_contract(
            identifier_rule="letter/_ start, then letter/digit/_",
            literal_rules=["decimal digits"],
            comment_rule=f"{m.COMMENT_START} to end of line",
            whitespace_rule="space/tab/newline separates source units; not itself executable",
        )
        forge.set_case_sensitivity(True)
    if is_complete(instance_id):
        st.caption("✓ ForgeLang V0 language card built and saved.")


# --- Stage 1.4.10: Specification Testing (Language Test Bench) ---------------


_TEST_FRAGMENTS = ("x", "counter2", "2counter", "print", "Print", "25", "25abc", "+", "=", ";", "//")


def _render_specification_testing(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_bench_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧪 Language Test Bench")
    st.warning("This is a LANGUAGE SPECIFICATION test bench, not a real lexer - it checks a fragment against ForgeLang V0's rules directly.")
    categories = ("KEYWORD", "IDENTIFIER", "INTEGER_LITERAL", "OPERATOR", "DELIMITER", "COMMENT_START", "INVALID")
    for frag in _TEST_FRAGMENTS:
        key = f"{instance_id}_{frag}"
        guess = st.selectbox(f"Predict the category of `{frag}`", ["— predict —"] + list(categories), key=key)
        if guess != "— predict —":
            state[frag] = guess
            analysis = m.analyze_fragment(frag)
            correct = guess == analysis.final_classification
            verdict = "✅ Correct" if correct else f"❌ Actually {analysis.final_classification}"
            st.caption(f"{verdict} — {'; '.join(analysis.candidate_notes)}")
    if len(state) == len(_TEST_FRAGMENTS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        for frag in _TEST_FRAGMENTS:
            analysis = m.analyze_fragment(frag)
            kind = "invalid" if analysis.final_classification == m.TOKEN_CATEGORY_INVALID else "valid"
            forge.add_example(kind, frag)
    if is_complete(instance_id):
        st.caption("✓ Tested the full fragment set against the language contract.")


# --- Stage 1.4.11: Artifact Update ---------------------------------------------


def _render_artifact_update(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Project — ForgeLang V0 Design Saved")
    forge.update_language_contract(status="draft")
    forge.record_checkpoint("forgelang_v0_designed", "Designed the full ForgeLang V0 vocabulary: keywords, identifiers, literals, operators, delimiters, comments, whitespace, case sensitivity.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    project = forge.ensure_project()
    st.success("ForgeLang V0 design configuration saved to your Compiler Forge Project.")
    st.json(project["language_contract"])
    if is_complete(instance_id):
        st.caption("✓ ForgeLang V0 design persisted (status: draft).")
