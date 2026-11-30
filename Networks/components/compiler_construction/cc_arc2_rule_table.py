"""Mission 2.5 "Teach One Machine About Every Token": connects automata
to real lexical analysis via cc_arc2_lexer_model's real multi-rule
candidate matching (each rule's own compiled NFA, run in parallel -
Part 13's "multiple recognizers progressing simultaneously").

Modes via config["mode"]:
    "one_pattern_problem"        - 2.5.1.
    "rule_board"                 - 2.5.2: real rule table.
    "many_recognizers_one_start" - 2.5.3.
    "rule_labeled_accepting"     - 2.5.4.
    "candidate_match_panel"      - 2.5.5: real candidates for 'int2'.
    "parallel_reading"           - 2.5.6.
    "accepting_not_winning"      - 2.5.7.
    "skip_rules"                 - 2.5.8.
    "build_forgelang_rule_table" - 2.5.9.
    "inspect_combined_scanner"   - 2.5.10.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc2_rule_table"

_RULES = lx.build_forgelang_rules()
_COMPILED = lx.compile_rules(_RULES)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "one_pattern_problem": _render_one_pattern_problem,
        "rule_board": _render_rule_board,
        "many_recognizers_one_start": _render_many_recognizers_one_start,
        "rule_labeled_accepting": _render_rule_labeled_accepting,
        "candidate_match_panel": _render_candidate_match_panel,
        "parallel_reading": _render_parallel_reading,
        "accepting_not_winning": _render_accepting_not_winning,
        "skip_rules": _render_skip_rules,
        "build_forgelang_rule_table": _render_build_forgelang_rule_table,
        "inspect_combined_scanner": _render_inspect_combined_scanner,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_rule_table mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 2.5.1: The One-Pattern Problem -------------------------------------------


def _render_one_pattern_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 The One-Pattern Problem")
    st.markdown(
        "Every recognizer you've built so far handles exactly ONE pattern. But a real lexer must "
        f"handle **{len(_RULES)} different token rules** simultaneously - keywords, identifiers, "
        "literals, operators, delimiters, comments, whitespace."
    )
    if st.button("I see why one recognizer isn't enough", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized the one-pattern limitation.")


# --- 2.5.2: The Rule Board -----------------------------------------------------


def _render_rule_board(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 The Rule Board")
    for r in _RULES:
        with st.container(border=True):
            st.markdown(f"**{r.name}** — category `{r.category}`, action `{r.action}`, priority {r.priority}")
            st.code(r.pattern, language=None)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the real lexical-rule table.")


# --- 2.5.3: Many Recognizers, One Start ---------------------------------------


def _render_many_recognizers_one_start(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌟 Many Recognizers, One Start")
    st.markdown(
        "Conceptually, every rule's recognizer starts watching the SAME source position at once. "
        "None of them is 'the' lexer by itself - together, with arbitration, they form one."
    )
    st.code(" / ".join(r.name for r in _RULES[:6]) + " / ...", language=None)
    if st.button("I understand the combined recognizer model", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced the combined-recognizer model.")


# --- 2.5.4: Rule-Labeled Accepting States -------------------------------------


def _render_rule_labeled_accepting(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_labeled_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🏷️ Rule-Labeled Accepting States")
    st.caption("Every accepting state exposes which rule matched, its category, action, and priority.")
    rule = _RULES[2]  # IDENTIFIER
    key = f"{instance_id}_q"
    choice = st.multiselect("What does IDENTIFIER's accepting state expose?",
                             ["matched rule name", "category", "action", "priority", "the learner's name"],
                             key=key)
    if choice:
        state["answered"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = set(choice) == {"matched rule name", "category", "action", "priority"}
        st.success("Correct.") if correct else st.warning("Exactly 4 real fields: matched rule name, category, action, priority - nothing about the learner.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed what a rule-labeled accepting state exposes.")


# --- 2.5.5: Candidate Match Panel ----------------------------------------------


def _render_candidate_match_panel(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔎 Candidate Match Panel")
    src = "int2"
    st.code(src, language=None)
    candidates = lx.candidate_matches(_COMPILED, src, 0)
    real_candidates = [c for c in candidates if c.length > 0]
    for c in sorted(real_candidates, key=lambda c: -c.length):
        st.markdown(f"- **{c.category}** ({c.rule_name}) → `{src[:c.length]}` → length {c.length}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real candidate matches for 'int2'.")


# --- 2.5.6: Parallel Reading ----------------------------------------------------


def _render_parallel_reading(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_parallel_instances", {}).setdefault(instance_id, {"pos": 0})
    src = "print2"
    pos = state["pos"]
    st.markdown("#### ⚡ Parallel Reading")
    st.code(src, language=None)
    candidates = lx.candidate_matches(_COMPILED, src, 0)
    st.markdown(f"**After consuming {pos} character(s) (`{src[:pos]}`):**")
    for c in sorted(candidates, key=lambda c: -c.length):
        alive = "🟢 still matches this much" if c.length >= pos else "🔴 fell behind"
        st.caption(f"{c.rule_name}: max length {c.length} — {alive if c.length else 'never matched'}")
    if st.button("Advance one character", key=f"{instance_id}_adv", disabled=pos >= len(src)):
        state["pos"] = pos + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Watched multiple recognizers progress in parallel.")


# --- 2.5.7: Accepting Is Not Necessarily Winning ------------------------------


def _render_accepting_not_winning(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Accepting Is Not Necessarily Winning")
    src = "print2"
    candidates = {c.rule_name: c for c in lx.candidate_matches(_COMPILED, src, 0)}
    st.markdown(f"On `{src}`: KEYWORD_PRINT accepts a prefix of length **{candidates['KEYWORD_PRINT'].length}** "
                f"(`{src[:candidates['KEYWORD_PRINT'].length]}`), but IDENTIFIER can continue farther, to length "
                f"**{candidates['IDENTIFIER'].length}** (`{src[:candidates['IDENTIFIER'].length]}`).")
    st.info("A rule accepting early does NOT mean it wins - this is exactly the setup maximal munch (Mission 2.6) resolves.")
    if st.button("I see: accepting ≠ winning", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished 'accepting a prefix' from 'winning the match'.")


# --- 2.5.8: Skip Rules ----------------------------------------------------------


def _render_skip_rules(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_skip_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ⏭️ Skip Rules")
    for r in _RULES:
        if r.action == lx.ACTION_SKIP:
            key = f"{instance_id}_{r.name}"
            choice = st.radio(f"Does `{r.name}` produce an emitted token?", ["Yes", "No"], key=key, index=None)
            if choice is not None:
                state[r.name] = choice
                st.success("Correct — skip rules match real source text but emit nothing.") if choice == "No" else st.warning("Actually no - it's a SKIP rule.")
    if len(state) >= 2:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed which rules skip rather than emit.")


# --- 2.5.9: Build the ForgeLang Rule Table -------------------------------------


def _render_build_forgelang_rule_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Build the ForgeLang Rule Table")
    rules_data = [{"name": r.name, "category": r.category, "pattern": r.pattern, "action": r.action, "priority": r.priority} for r in _RULES]
    st.json(rules_data)
    if st.button("Configure this as the ForgeLang V0 rule table", key=f"{instance_id}_configure"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.set_token_rules(rules_data)
        st.success(f"Configured all {len(rules_data)} ForgeLang V0 token rules.")
    if is_complete(instance_id):
        st.caption("✓ Configured the full ForgeLang rule table.")


# --- 2.5.10: Inspect the Combined Scanner --------------------------------------


def _render_inspect_combined_scanner(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_combined_instances", {}).setdefault(instance_id, {"pos": 0})
    src = "int x = 4;"
    pos = state["pos"]
    st.markdown("#### 🔬 Inspect the Combined Scanner")
    st.code(src, language=None)
    st.markdown(f"**Cursor position:** {pos}")
    candidates = lx.candidate_matches(_COMPILED, src, pos)
    winner = lx.arbitrate(candidates)
    real = sorted([c for c in candidates if c.length > 0], key=lambda c: -c.length)
    for c in real:
        marker = " 🏆 WINNER" if winner and c.rule_name == winner.rule_name else ""
        st.caption(f"{c.rule_name} ({c.category}): length {c.length}{marker}")
    if winner:
        st.markdown(f"**Action:** {winner.action} → `{src[pos:pos+winner.length]}`")
    b1, b2 = st.columns(2)
    if b1.button("Advance", key=f"{instance_id}_adv", disabled=not winner):
        state["pos"] = pos + (winner.length if winner else 1)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["pos"] = 0
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Inspected the real combined scanner model end to end.")
