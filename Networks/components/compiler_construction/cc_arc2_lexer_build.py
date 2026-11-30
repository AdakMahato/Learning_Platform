"""Mission 2.7 "Build the ForgeLang Lexer": the first complete practical
character-to-token pipeline, backed entirely by cc_arc2_lexer_model's
real tokenize()/tokenize_trace(). Also reused by the Sandbox "ForgeLang
Lexer Bench".

Modes via config["mode"]:
    "load_the_contract"       - 2.7.1.
    "convert_rules_to_patterns" - 2.7.2.
    "configure_actions"       - 2.7.3.
    "source_scanner"          - 2.7.4.
    "token_trace"             - 2.7.5.
    "whitespace_comment_removal" - 2.7.6.
    "source_position_accounting" - 2.7.7.
    "lexical_error"           - 2.7.8.
    "lexer_test_bench"        - 2.7.9.
    "save_lexer_blueprint"    - 2.7.10.
    "lexer_bench"             - Sandbox mode.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc2_lexer_build"


def _current_rules() -> tuple[lx.LexRule, ...]:
    """Derive the working rule set from Arc 1's persisted language_contract
    (Part 4: 'do not create a second competing language specification').
    Recomputed on every call rather than cached at import time, since the
    contract lives in session state and is only available once a Streamlit
    session exists."""
    contract = forge.ensure_project()["language_contract"]
    return lx.rules_from_contract(contract)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "load_the_contract": _render_load_the_contract,
        "convert_rules_to_patterns": _render_convert_rules_to_patterns,
        "configure_actions": _render_configure_actions,
        "source_scanner": _render_source_scanner,
        "token_trace": _render_token_trace,
        "whitespace_comment_removal": _render_whitespace_comment_removal,
        "source_position_accounting": _render_source_position_accounting,
        "lexical_error": _render_lexical_error,
        "lexer_test_bench": _render_lexer_test_bench,
        "save_lexer_blueprint": _render_save_lexer_blueprint,
        "lexer_bench": _render_lexer_bench,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_lexer_build mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _token_table(tokens) -> None:
    for t in tokens:
        st.markdown(f"`{t.category}(\"{t.lexeme}\")` — start ({t.start.line},{t.start.column}) end ({t.end.line},{t.end.column}), index [{t.start.index},{t.end.index})")


# --- 2.7.1: Load the Contract --------------------------------------------------


def _render_load_the_contract(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📂 Load the Contract")
    project = forge.ensure_project()
    contract = project["language_contract"]
    st.markdown("Reading Arc 1's own frozen `language_contract` - not recreating it:")
    st.json(contract)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Loaded the real frozen Arc 1 contract.")


# --- 2.7.2: Convert Rules to Patterns --------------------------------------------


def _render_convert_rules_to_patterns(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Convert Rules to Patterns")
    for r in _current_rules():
        st.markdown(f"`{r.category}` (contract) → `{r.pattern}` (formal pattern)")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Connected every frozen rule to its formal pattern.")


# --- 2.7.3: Configure Actions --------------------------------------------------


def _render_configure_actions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_actions_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ⚙️ Configure Actions")
    rules = _current_rules()
    for r in rules:
        key = f"{instance_id}_{r.name}"
        choice = st.radio(f"`{r.name}` action?", [lx.ACTION_EMIT, lx.ACTION_SKIP], key=key, index=None, horizontal=True)
        if choice is not None:
            state[r.name] = choice
            st.success("Correct.") if choice == r.action else st.warning(f"Actually {r.action}.")
    if len(state) == len(rules):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Configured emit/skip for every rule.")


# --- 2.7.4: Source Scanner --------------------------------------------------------


def _render_source_scanner(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_scanner_instances", {}).setdefault(instance_id, {"pos": 0})
    src = "int x = 4;"
    pos = state["pos"]
    st.markdown("#### 🔍 Source Scanner")
    st.code(src, language=None)
    st.markdown(f"**Cursor:** {pos} — `{src[:pos]}` consumed so far")
    b1, b2 = st.columns(2)
    if b1.button("Scan next token", key=f"{instance_id}_scan_next", disabled=pos >= len(src)):
        compiled = lx.compile_rules(_current_rules())
        winner = lx.arbitrate(lx.candidate_matches(compiled, src, pos))
        state["pos"] = pos + (winner.length if winner else 1)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["pos"] = 0
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Ran the real character-cursor scanner.")


# --- 2.7.5: Token Trace ------------------------------------------------------------


def _render_token_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Token Trace")
    src = "int x = 4;"
    st.code(src, language=None)
    result = lx.tokenize(src, lx.compile_rules(_current_rules()))
    _token_table(result.tokens)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Produced a full real token trace with spans.")


# --- 2.7.6: Whitespace and Comment Removal -----------------------------------------


def _render_whitespace_comment_removal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧹 Whitespace and Comment Removal")
    src = "int x = 4; // initialize x\nprint(x);"
    st.code(src, language=None)
    result = lx.tokenize(src, lx.compile_rules(_current_rules()))
    st.markdown("**Emitted tokens:**")
    _token_table(result.tokens)
    st.markdown("**Skipped regions:**")
    for start, end, text in result.skipped:
        st.caption(f"`{text!r}` at index [{start.index},{end.index})")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished emitted tokens from skipped regions.")


# --- 2.7.7: Source Position Accounting -----------------------------------------------


def _render_source_position_accounting(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Source Position Accounting")
    src = "int x = 4;\nint y = 7;"
    st.code(src, language=None)
    result = lx.tokenize(src, lx.compile_rules(_current_rules()))
    _token_table(result.tokens)
    st.caption("Token end positions are EXCLUSIVE - end.index is the first character NOT in the token.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Verified full source-position accounting across a multi-line example.")


# --- 2.7.8: Lexical Error --------------------------------------------------------------


def _render_lexical_error(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⛔ Lexical Error")
    src = "int x = 4 @ 3;"
    st.code(src, language=None)
    result = lx.tokenize(src, lx.compile_rules(_current_rules()))
    for e in result.errors:
        st.error(f"Lexical error at index {e.position.index} (line {e.position.line}, col {e.position.column}): {e.message}")
    st.caption("This is a LEXICAL error - 'no rule matches here' - never a parser or semantic-analysis error.")
    _token_table(result.tokens)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Triggered and correctly classified a real lexical error.")


# --- 2.7.9: Lexer Test Bench --------------------------------------------------------------


_TEST_BENCH_CASES: tuple[dict[str, str], ...] = (
    {"label": "valid", "source": "int x = 4;"},
    {"label": "boundary", "source": "007"},
    {"label": "ambiguous (keyword-shaped)", "source": "print2"},
    {"label": "skip", "source": "// just a comment"},
    {"label": "error", "source": "2 @ 3"},
    {"label": "prefix-conflict", "source": "//x"},
)


def _render_lexer_test_bench(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Lexer Test Bench")
    compiled = lx.compile_rules(_current_rules())
    for case in _TEST_BENCH_CASES:
        st.markdown(f"**{case['label']}:** `{case['source']}`")
        result = lx.tokenize(case["source"], compiled)
        st.caption(", ".join(f"{t.category}({t.lexeme!r})" for t in result.tokens) or "(no tokens)")
        if result.errors:
            st.caption(f"⚠️ {len(result.errors)} error(s)")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Ran the full lexer test bench across every case category.")


# --- 2.7.10: Save the Lexer Blueprint --------------------------------------------------------


def _render_save_lexer_blueprint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💾 Save the Lexer Blueprint")
    rules = _current_rules()
    compiled = lx.compile_rules(rules)
    rules_data = [{"name": r.name, "category": r.category, "pattern": r.pattern, "action": r.action, "priority": r.priority} for r in rules]
    if st.button("Save Arc 2 lexical specification to the Compiler Forge Project", key=f"{instance_id}_save"):
        forge.set_token_rules(rules_data)
        forge.set_arbitration_policy("Evaluate all rules; pick the longest matched prefix; break length ties by lowest priority number.")
        forge.set_error_policy("A lexical error occurs when no rule can consume at least one character at the current position.")
        forge.set_source_tracking_policy("Absolute index plus 1-based line/column; token end position is exclusive.")
        for i, case in enumerate(_TEST_BENCH_CASES):
            result = lx.tokenize(case["source"], compiled)
            forge.add_lexer_test(f"bench_{i}", case["source"], [t.category for t in result.tokens], case["label"])
        forge.set_lexical_spec_status("Arc 2 complete")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Lexer blueprint saved to your Compiler Forge Project.")
    project = forge.ensure_project()
    if project["lexical_spec"]["status"] == "Arc 2 complete":
        st.json(project["lexical_spec"])
    if is_complete(instance_id):
        st.caption("✓ Lexer blueprint persisted - canonical rules only, derived structures rebuilt on load.")


# --- Sandbox: ForgeLang Lexer Bench --------------------------------------------------------


def _render_lexer_bench(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧰 ForgeLang Lexer Bench")
    src = st.text_area("Enter ForgeLang source", value="int x = 4;\nprint(x); // done", key=f"{instance_id}_src")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    result = lx.tokenize(src, lx.compile_rules(_current_rules()))
    st.markdown("**Tokens:**")
    _token_table(result.tokens)
    if result.skipped:
        st.markdown("**Skipped:**")
        for start, end, text in result.skipped:
            st.caption(f"`{text!r}` [{start.index},{end.index})")
    if result.errors:
        st.markdown("**Errors:**")
        for e in result.errors:
            st.error(f"index {e.position.index} (line {e.position.line}, col {e.position.column}): {e.message}")
    if is_complete(instance_id):
        st.caption("✓ Ran the ForgeLang Lexer Bench on your own source.")
