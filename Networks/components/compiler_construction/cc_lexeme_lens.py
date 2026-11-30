"""Mission 1.3 "What Counts as a Word?": lexeme vs. token-category
distinction, and the Lexeme/Token Lens (Part 20 visual system). Also
reused by the Sandbox "Lexeme / Token Explorer".

Modes via config["mode"]:
    "raw_source"          - Stage 1.3.1.
    "boundary_marker"     - Stage 1.3.2.
    "introduce_lexeme"    - Stage 1.3.3.
    "introduce_token_category" - Stage 1.3.4.
    "lexeme_token_lens"   - Stage 1.3.5: RAW/BOUNDARIES/LEXEMES/CATEGORIES.
    "token_detective"     - Stage 1.3.6.
    "keyword_vs_identifier" - Stage 1.3.7.
    "word_factory"        - Stage 1.3.8.
    "lexer_preview"       - Stage 1.3.9.
    "construction_assessment" - Stage 1.3.10.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_lexeme_lens"

_LINE = "int total = price + 25;"
_LEXEMES = ("int", "total", "=", "price", "+", "25", ";")


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "raw_source": _render_raw_source,
        "boundary_marker": _render_boundary_marker,
        "introduce_lexeme": _render_introduce_lexeme,
        "introduce_token_category": _render_introduce_token_category,
        "lexeme_token_lens": _render_lexeme_token_lens,
        "token_detective": _render_token_detective,
        "keyword_vs_identifier": _render_keyword_vs_identifier,
        "word_factory": _render_word_factory,
        "lexer_preview": _render_lexer_preview,
        "construction_assessment": _render_construction_assessment,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_lexeme_lens mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 1.3.1: Raw Source Stream ------------------------------------------


def _render_raw_source(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Raw Source Stream")
    st.markdown("Right now, this is only characters - no structure has been identified yet:")
    st.code(" ".join(_LINE), language=None)
    if st.button("I see just characters so far", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Started from raw characters.")


# --- Stage 1.3.2: Boundary Marker --------------------------------------------


def _render_boundary_marker(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Boundary Marker")
    st.code(_LINE, language=None)
    marks = st.multiselect("Mark boundaries (before these character positions)",
                            list(range(1, len(_LINE))), key=f"{instance_id}_marks")
    reasoning = st.text_area("Why did you put boundaries there?", key=f"{instance_id}_why")
    if marks and reasoning.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        pieces = []
        prev = 0
        for pos in sorted(marks) + [len(_LINE)]:
            piece = _LINE[prev:pos]
            if piece.strip():
                pieces.append(piece.strip())
            prev = pos
        st.code(" | ".join(pieces), language=None)
    if is_complete(instance_id):
        st.caption("✓ Marked boundaries and explained the reasoning.")


# --- Stage 1.3.3: Introduce Lexeme -------------------------------------------


def _render_introduce_lexeme(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Introducing: Lexeme")
    st.markdown(
        "**Lexeme** — the actual sequence of source characters corresponding to a lexical unit. "
        "A lexeme is concrete source text."
    )
    st.code(" | ".join(_LEXEMES), language=None)
    quiz = st.radio("Is 'total' (as it literally appears in the source) a lexeme?",
                     ["Yes - it's exactly the source text", "No - it's a category"], key=f"{instance_id}_q", index=None)
    if quiz is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct - a lexeme is the literal text.") if quiz.startswith("Yes") else st.warning("A lexeme IS the literal source text - categories come next.")
    if is_complete(instance_id):
        st.caption("✓ Lexeme defined.")


# --- Stage 1.3.4: Introduce Token Category -----------------------------------


def _render_introduce_token_category(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏷️ Introducing: Token Category")
    st.markdown(
        "**Token category (token class)** — the ROLE/KIND of lexical thing a lexeme is, not the "
        "characters themselves."
    )
    st.warning("Common misconception: 'token = lexeme'. They are NOT the same thing.")
    c1, c2 = st.columns(2)
    c1.markdown("**LEXEME**\n\nWhat exact characters appeared?")
    c2.markdown("**TOKEN CATEGORY**\n\nWhat KIND of lexical thing is this?")
    for lex in _LEXEMES:
        cat = m.classify_lexeme(lex)
        st.markdown(f"`{lex}` → lexeme = `{lex}`, category = **{cat}**")
    if st.button("I understand lexeme ≠ token category", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Token category defined, distinct from lexeme.")


# --- Stage 1.3.5: Lexeme/Token Lens (4-view synchronized visualization) ------


def _lens_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_lens_instances", {}).setdefault(instance_id, {"selected": None})


def _render_lexeme_token_lens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _lens_state(instance_id)
    st.markdown("#### 🔍 Lexeme/Token Lens")
    view = st.radio("View", ["RAW", "BOUNDARIES", "LEXEMES", "TOKEN CATEGORIES"], key=f"{instance_id}_view", horizontal=True)
    selected = st.selectbox("Select a lexical unit (synchronizes across every view)",
                             ["(none)"] + list(_LEXEMES), key=f"{instance_id}_select")
    state["selected"] = None if selected == "(none)" else selected
    if state["selected"]:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if view == "RAW":
        rendered = _LINE
        if state["selected"]:
            rendered = _LINE.replace(state["selected"], f"[{state['selected']}]", 1)
        st.code(rendered, language=None)
    elif view == "BOUNDARIES":
        st.code(" | ".join(f"«{lex}»" if lex == state["selected"] else lex for lex in _LEXEMES), language=None)
    elif view == "LEXEMES":
        for lex in _LEXEMES:
            marker = "👉 " if lex == state["selected"] else ""
            st.markdown(f"{marker}lexeme: `{lex}`")
    else:  # TOKEN CATEGORIES
        for lex in _LEXEMES:
            marker = "👉 " if lex == state["selected"] else ""
            st.markdown(f"{marker}`{lex}` → **{m.classify_lexeme(lex)}**")

    if state["selected"]:
        st.info(f"Selected: source region highlights `{state['selected']}` → lexeme `{state['selected']}` → category **{m.classify_lexeme(state['selected'])}**")
    if is_complete(instance_id):
        st.caption("✓ Explored the synchronized Lexeme/Token Lens.")


# --- Stage 1.3.6: Token Detective ---------------------------------------------


_DETECTIVE_LINES: tuple[str, ...] = ("int result = 3 + 4 * 2;", "print(total);")


def _render_token_detective(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_detective_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🕵️ Token Detective")
    categories = ("KEYWORD", "IDENTIFIER", "INTEGER_LITERAL", "OPERATOR", "DELIMITER", "COMMENT_START", "INVALID")
    correct_count = 0
    total_count = 0
    for line in _DETECTIVE_LINES:
        st.code(line, language=None)
        pieces = [p for p in line.replace("(", " ( ").replace(")", " ) ").replace(";", " ; ").replace("+", " + ").replace("*", " * ").split() if p]
        for i, piece in enumerate(pieces):
            key = f"{instance_id}_{line}_{i}"
            choice = st.selectbox(f"Classify `{piece}`", ["— choose —"] + list(categories), key=key)
            total_count += 1
            if choice != "— choose —":
                state[key] = choice
                if choice == m.classify_lexeme(piece):
                    correct_count += 1
    if len(state) == total_count:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info(f"Classified {correct_count}/{total_count} correctly.")
    if is_complete(instance_id):
        st.caption("✓ Played Token Detective.")


# --- Stage 1.3.7: Keyword vs Identifier ---------------------------------------


_KW_ID_EXAMPLES = ("int", "integer", "int2", "print", "printer", "Print")


def _render_keyword_vs_identifier(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_kwid_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🆚 Keyword vs Identifier")
    for w in _KW_ID_EXAMPLES:
        key = f"{instance_id}_{w}"
        choice = st.radio(f"`{w}`", ["KEYWORD", "IDENTIFIER"], key=key, index=None)
        if choice is not None:
            state[w] = choice
            actual = m.classify_lexeme(w)
            correct = choice == actual
            if correct:
                st.success(f"Correct — `{w}` is {actual}.")
            else:
                st.warning(f"Actually `{w}` is {actual} (ForgeLang is case-sensitive; keyword identity requires an exact, complete match).")
    if len(state) == len(_KW_ID_EXAMPLES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished keywords from identifiers, including the case-sensitivity trap.")


# --- Stage 1.3.8: Word Factory Game -------------------------------------------


_FACTORY_PIECES = ("print", "counter2", "25", "+", ";", "x", "(", ")")


def _render_word_factory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_factory_instances", {}).setdefault(instance_id, {"fragment": []})
    st.markdown("#### 🏭 Word Factory Game")
    st.caption("Classify each piece, then use them to build a valid ForgeLang source fragment.")
    for p in _FACTORY_PIECES:
        st.markdown(f"`{p}` → **{m.classify_lexeme(p)}**")
    st.markdown("**Now build a fragment:**")
    cols = st.columns(len(_FACTORY_PIECES))
    for col, p in zip(cols, _FACTORY_PIECES):
        if col.button(p, key=f"{instance_id}_add_{p}"):
            state["fragment"].append(p)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    if st.button("Clear", key=f"{instance_id}_clear"):
        state["fragment"] = []
        st.rerun()
    built = " ".join(state["fragment"])
    st.code(built or "(empty)", language=None)
    if is_complete(instance_id):
        st.caption("✓ Classified pieces and built a fragment in the Word Factory.")


# --- Stage 1.3.9: What a Lexer Will Eventually Do -----------------------------


def _render_lexer_preview(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 What a Lexer Will Eventually Do")
    st.markdown("characters → lexemes → token stream")
    st.info(
        "We have not yet learned HOW a lexer recognizes these categories automatically - that is the "
        "next compiler problem, tackled formally in a later arc. For now, you can identify lexemes and "
        "categories yourself, using the language specification."
    )
    if st.button("I understand this preview does not teach lexer mechanics yet", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Previewed the lexer's future role without its mechanics.")


# --- Stage 1.3.10: Construction Assessment ------------------------------------


def _render_construction_assessment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_assess_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🏗️ Construction Assessment")
    st.code(_LINE, language=None)
    st.caption("Construct the lexeme | token category mapping for the full line.")
    categories = ("KEYWORD", "IDENTIFIER", "INTEGER_LITERAL", "OPERATOR", "DELIMITER", "COMMENT_START", "INVALID")
    correct_count = 0
    for lex in _LEXEMES:
        key = f"{instance_id}_{lex}"
        choice = st.selectbox(f"`{lex}` →", ["— choose —"] + list(categories), key=key)
        if choice != "— choose —":
            state[lex] = choice
            if choice == m.classify_lexeme(lex):
                correct_count += 1
    if len(state) == len(_LEXEMES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_checkpoint("lexeme_token_distinction", f"Constructed the full lexeme/token-category mapping ({correct_count}/{len(_LEXEMES)} correct).")
        st.info(f"{correct_count}/{len(_LEXEMES)} correct.")
    if is_complete(instance_id):
        st.caption("✓ Completed the lexeme/category construction assessment.")
