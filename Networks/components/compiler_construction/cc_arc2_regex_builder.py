"""Mission 2.2 "Patterns the Machine Can Read": the Regex Pattern
Builder and Regex Syntax Tree Viewer (Part 17 visual systems #2, #3),
backed entirely by cc_arc2_regex_model's real parser/matcher. Also
reused by the Sandbox "Regex Pattern Workshop".

Modes via config["mode"]:
    "english_to_pattern"   - 2.2.1.
    "literal_characters"   - 2.2.2.
    "character_classes"    - 2.2.3.
    "character_ranges"     - 2.2.4.
    "concatenation"        - 2.2.5.
    "alternation"          - 2.2.6.
    "repetition"           - 2.2.7.
    "grouping_precedence"  - 2.2.8.
    "escaping_negated"     - 2.2.9.
    "pattern_workshop"     - 2.2.10: real engine test bench.
    "pattern_builder"      - Sandbox: free-form build/test/AST/errors.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc2_regex_model as rx
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc2_regex_builder"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "english_to_pattern": _render_english_to_pattern,
        "literal_characters": _render_literal_characters,
        "character_classes": _render_character_classes,
        "character_ranges": _render_character_ranges,
        "concatenation": _render_concatenation,
        "alternation": _render_alternation,
        "repetition": _render_repetition,
        "grouping_precedence": _render_grouping_precedence,
        "escaping_negated": _render_escaping_negated,
        "pattern_workshop": _render_pattern_workshop,
        "pattern_builder": _render_pattern_builder,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_regex_builder mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_ast_tree(node: Any, indent: int = 0) -> None:
    """Genuine structural rendering of the real AST - never a flattened
    string (Part 19's explicit requirement)."""
    pad = "&nbsp;&nbsp;" * indent
    if isinstance(node, rx.Literal):
        st.markdown(f"{pad}└─ LITERAL(`{node.char}`)", unsafe_allow_html=True)
    elif isinstance(node, rx.CharClass):
        st.markdown(f"{pad}└─ CHAR_CLASS(`{node.describe()}`)", unsafe_allow_html=True)
    elif isinstance(node, rx.Concat):
        st.markdown(f"{pad}└─ CONCAT", unsafe_allow_html=True)
        for p in node.parts:
            _render_ast_tree(p, indent + 1)
    elif isinstance(node, rx.Union):
        st.markdown(f"{pad}└─ UNION", unsafe_allow_html=True)
        for p in node.parts:
            _render_ast_tree(p, indent + 1)
    elif isinstance(node, rx.Star):
        st.markdown(f"{pad}└─ STAR", unsafe_allow_html=True)
        _render_ast_tree(node.child, indent + 1)
    elif isinstance(node, rx.Plus):
        st.markdown(f"{pad}└─ PLUS", unsafe_allow_html=True)
        _render_ast_tree(node.child, indent + 1)


def _try_parse(pattern: str) -> tuple[Any, str | None]:
    try:
        return rx.parse(pattern), None
    except rx.RegexParseError as e:
        return None, str(e)


# --- 2.2.1: From English Rule to Pattern -------------------------------------


def _render_english_to_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 From English Rule to Pattern")
    st.markdown("**English rule:** \"one or more digits.\"")
    guess = st.text_input("Predict the pattern for this rule", key=f"{instance_id}_guess", placeholder="e.g. [0-9]+")
    if guess.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        ast, err = _try_parse(guess.strip())
        if err:
            st.warning(f"That's not a valid pattern in our engine yet: {err}")
        elif rx.regex_matches(guess.strip(), "42") and not rx.regex_matches(guess.strip(), ""):
            st.success(f"`{guess.strip()}` correctly matches '42' and rejects the empty string - exactly right!")
        else:
            st.info(f"Your pattern parses, but check it against '42' and '' - the real answer is `[0-9]+`.")
        st.code("[0-9]+", language=None)
    if is_complete(instance_id):
        st.caption("✓ Predicted a pattern from an English rule.")


# --- 2.2.2: Literal Characters ------------------------------------------------


def _render_literal_characters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔡 Literal Characters")
    for pattern in ("int", "print"):
        st.code(pattern, language=None)
        matches_self = rx.regex_matches(pattern, pattern)
        matches_other = rx.regex_matches(pattern, pattern + "x")
        st.markdown(f"Matches `{pattern}`: {'✅' if matches_self else '❌'} · Matches `{pattern}x`: {'✅' if matches_other else '❌'}")
    if st.button("I see: each character is its own literal unit", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Constructed patterns from literal characters.")


# --- 2.2.3: Character Classes -------------------------------------------------


def _render_character_classes(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_cc_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔣 Character Classes")
    st.markdown("**One character from the allowed set** - never multiple characters at once.")
    for pattern, tests in (("[abc]", ("a", "b", "d", "ab")), ("[0-9]", ("5", "x", "12"))):
        st.code(pattern, language=None)
        for t in tests:
            key = f"{instance_id}_{pattern}_{t}"
            choice = st.radio(f"Does `{pattern}` match `{t}`?", ["Yes", "No"], key=key, index=None, horizontal=True)
            if choice is not None:
                state[key] = choice
                actual = rx.regex_matches(pattern, t)
                st.success("Correct.") if (choice == "Yes") == actual else st.warning(f"Actually {'matches' if actual else 'does not match'}.")
    total_qs = 2 * 3 + 2 * 1  # not exact but check by len
    if len(state) >= 5:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Character class semantics confirmed - one character, not a substring.")


# --- 2.2.4: Character Ranges --------------------------------------------------


def _render_character_ranges(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📏 Character Ranges")
    for pattern in ("[a-z]", "[A-Z]", "[0-9]"):
        st.code(pattern, language=None)
    st.caption("A range like `a-z` represents an internal structured interval, not text containing a dash.")
    test = st.text_input("Test a single character against [a-z]", value="m", max_chars=1, key=f"{instance_id}_test")
    if test:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown(f"`[a-z]` matches `{test}`: {'✅' if rx.regex_matches('[a-z]', test) else '❌'}")
    if is_complete(instance_id):
        st.caption("✓ Explored character ranges as structured intervals.")


# --- 2.2.5: Concatenation -----------------------------------------------------


def _render_concatenation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔗 Concatenation")
    for pattern, s in (("abc", "abc"), ("[0-9][0-9]", "42"), ("[A-Z][0-9]", "A5")):
        st.code(f"{pattern}  matches  {s}?", language=None)
        st.markdown(f"→ {'✅ Yes' if rx.regex_matches(pattern, s) else '❌ No'}")
    if st.button("Concatenation matches sequentially, piece by piece", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed sequential concatenation matching.")


# --- 2.2.6: Alternation --------------------------------------------------------


def _render_alternation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Alternation")
    st.code("a|b", language=None)
    _render_ast_tree(rx.parse("int|print"))
    st.caption("A branching syntax-tree structure - two live alternatives, not a single flattened string.")
    if st.button("I see the branching structure", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected alternation's branching syntax tree.")


# --- 2.2.7: Repetition ----------------------------------------------------------


def _render_repetition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_rep_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ➰ Repetition: `*` and `+`")
    st.warning("Misconception check: `*` means ZERO-OR-MORE. `+` means ONE-OR-MORE. Neither is the arithmetic operator.")
    for pattern, s, expected_label in (("[0-9]*", "", "empty string"), ("[0-9]+", "", "empty string")):
        key = f"{instance_id}_{pattern}"
        choice = st.radio(f"Does `{pattern}` match the {expected_label}?", ["Yes", "No"], key=key, index=None)
        if choice is not None:
            state[pattern] = choice
            actual = rx.regex_matches(pattern, s)
            st.success("Correct.") if (choice == "Yes") == actual else st.warning(f"Actually {'matches' if actual else 'does not match'} — {pattern} is {'zero-or-more' if '*' in pattern else 'one-or-more'}.")
    if len(state) == 2:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Tested * and + on the empty string - the defining distinction.")


# --- 2.2.8: Grouping and Precedence --------------------------------------------


_PRECEDENCE_EXAMPLES = ("ab|cd", "a(b|c)", "ab*", "(ab)*")


def _render_grouping_precedence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_prec_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧩 Grouping and Precedence")
    st.caption("Predict what each pattern matches BEFORE seeing its real tree.")
    for pattern in _PRECEDENCE_EXAMPLES:
        st.code(pattern, language=None)
        key = f"{instance_id}_{pattern}"
        if st.button(f"Reveal the real tree for `{pattern}`", key=f"{key}_reveal"):
            state[pattern] = True
        if state.get(pattern):
            _render_ast_tree(rx.parse(pattern))
    if len(state) == len(_PRECEDENCE_EXAMPLES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared precedence and grouping across 4 real trees.")


# --- 2.2.9: Escaping and Negated Classes ---------------------------------------


def _render_escaping_negated(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_esc_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔒 Escaping and Negated Classes")
    st.warning("regex `+` and ForgeLang's literal `+` operator are NOT automatically the same thing - to match the literal character `+`, escape it: `\\+`.")
    for lit, esc in (("+", r"\+"), ("*", r"\*"), ("(", r"\("), (")", r"\)")):
        key = f"{instance_id}_{lit}"
        choice = st.radio(f"Does `{esc}` match the literal character `{lit}`?", ["Yes", "No"], key=key, index=None)
        if choice is not None:
            state[lit] = choice
            actual = rx.regex_matches(esc, lit)
            st.success("Correct.") if (choice == "Yes") == actual else st.warning("Actually yes — escaping turns a metacharacter back into a literal.")
    st.markdown("Now, for comments, we need **any character except newline**:")
    st.code(r"[^\n]", language=None)
    matches_x = rx.regex_matches(r"[^\n]", "x")
    matches_newline = rx.regex_matches(r"[^\n]", "\n")
    st.markdown(f"`[^\\n]` matches `x`: {'✅' if matches_x else '❌'} · matches newline: {'✅' if matches_newline else '❌'}")
    if len(state) == 4:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished regex metacharacters from ForgeLang literals, and built a negated class.")


# --- 2.2.10: ForgeLang Pattern Workshop -----------------------------------------


_WORKSHOP_TARGETS: tuple[dict[str, Any], ...] = (
    {"category": "IDENTIFIER", "valid": ("counter2", "_x2", "print"), "invalid": ("2counter", "@")},
    {"category": "INTEGER", "valid": ("42", "007"), "invalid": ("2abc",)},
    {"category": "COMMENT", "valid": ("// hello",), "invalid": ("/",)},
    {"category": "WHITESPACE", "valid": (" ", "\t", "\n"), "invalid": ("x",)},
)


def _render_pattern_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_workshop_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🛠️ ForgeLang Pattern Workshop")
    st.caption("Build a real pattern for each category. It's checked against genuine boundary examples using the actual engine.")
    all_ok = True
    for target in _WORKSHOP_TARGETS:
        cat = target["category"]
        pattern = st.text_input(f"Pattern for {cat}", key=f"{instance_id}_{cat}", value=state.get(f"{cat}_pattern", ""))
        if pattern.strip():
            state[f"{cat}_pattern"] = pattern.strip()
            ast, err = _try_parse(pattern.strip())
            if err:
                st.error(f"Parse error: {err}")
                all_ok = False
                continue
            failures = []
            for v in target["valid"]:
                if not rx.regex_matches(pattern.strip(), v):
                    failures.append(f"should match `{v!r}` but doesn't")
            for iv in target["invalid"]:
                if rx.regex_matches(pattern.strip(), iv):
                    failures.append(f"should NOT match `{iv!r}` but does")
            if failures:
                st.warning("Issues: " + "; ".join(failures))
                all_ok = False
            else:
                st.success(f"✓ `{pattern.strip()}` correctly handles every valid and boundary example for {cat}.")
        else:
            all_ok = False
    if all_ok and len(state) >= len(_WORKSHOP_TARGETS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_checkpoint("arc2_pattern_workshop", "Built and verified real regex patterns for IDENTIFIER, INTEGER, COMMENT, and WHITESPACE against boundary examples.")
    if is_complete(instance_id):
        st.caption("✓ All ForgeLang patterns built and verified against real boundary cases.")


# --- Sandbox: free-form pattern builder ----------------------------------------


def _render_pattern_builder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Regex Pattern Workshop")
    pattern = st.text_input("Enter a pattern", value=config.get("default_pattern", "[0-9]+"), key=f"{instance_id}_pattern")
    test_str = st.text_input("Test string", value="42", key=f"{instance_id}_test")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    ast, err = _try_parse(pattern)
    if err:
        st.error(f"Parse error: {err}")
        return
    st.markdown("**Syntax tree:**")
    _render_ast_tree(ast)
    result = rx.regex_matches(pattern, test_str)
    st.markdown(f"**Full match of `{test_str!r}`:** {'✅ Yes' if result else '❌ No'}")
    st.caption("Try the empty string, or a boundary case, to see how the engine really behaves.")
    if is_complete(instance_id):
        st.caption("✓ Explored the regex engine freely.")
