"""Mission 2.6 "Longest Match Wins": the Match Arbitration Panel (Part 17
visual system #10), the signature Arc 2 experience teaching maximal
munch and priority tie-breaking through real failure cases. Also reused
by the Sandbox "Rule Arbitration Studio".

Modes via config["mode"]:
    "naive_scanner"       - 2.6.1: first-match failure on '//'.
    "match_length_table"  - 2.6.2.
    "longest_match"       - 2.6.3: formalize L*(i), worked example.
    "keyword_trap"        - 2.6.4: 'print' length tie.
    "print2_case"         - 2.6.5.
    "int_vs_int2"         - 2.6.6.
    "prefix_conflict_generalization" - 2.6.7: hypothetical '==', NOT V0.
    "first_vs_longest_simulator" - 2.6.8.
    "repair_priority_table" - 2.6.9.
    "arbitration_contract" - 2.6.10: full algorithm, executed live.
    "arbitration_studio"  - Sandbox mode.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc2_lexer_model as lx

_NAMESPACE = "cc_arc2_arbitration"

_RULES = lx.build_forgelang_rules()
_COMPILED = lx.compile_rules(_RULES)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "naive_scanner": _render_naive_scanner,
        "match_length_table": _render_match_length_table,
        "longest_match": _render_longest_match,
        "keyword_trap": _render_keyword_trap,
        "print2_case": _render_print2_case,
        "int_vs_int2": _render_int_vs_int2,
        "prefix_conflict_generalization": _render_prefix_conflict_generalization,
        "first_vs_longest_simulator": _render_first_vs_longest_simulator,
        "repair_priority_table": _render_repair_priority_table,
        "arbitration_contract": _render_arbitration_contract,
        "arbitration_studio": _render_arbitration_studio,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_arbitration mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _candidates_for(src: str, pos: int = 0):
    return sorted([c for c in lx.candidate_matches(_COMPILED, src, pos) if c.length > 0], key=lambda c: -c.length)


# --- 2.6.1: The Naive Scanner ---------------------------------------------------


def _render_naive_scanner(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🙈 The Naive Scanner")
    st.markdown("**Naive strategy: take the first matching rule.** Try it on:")
    st.code("// hello", language=None)
    choice = st.radio("What would 'first matching rule' incorrectly produce?",
                       ["SLASH('/'), SLASH('/'), IDENTIFIER-ish leftovers", "COMMENT('// hello')"],
                       key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("SLASH"):
            st.success("Correct — if SLASH happens to be checked first and 'wins' just by being first, the comment never gets recognized as one unit.")
        else:
            st.warning("That's the CORRECT behavior, but the naive 'first rule wins' strategy can't guarantee it - it depends on rule order, not evidence.")
    if is_complete(instance_id):
        st.caption("✓ Saw why 'first matching rule' is unreliable.")


# --- 2.6.2: Match-Length Table --------------------------------------------------


def _render_match_length_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📊 Match-Length Table")
    src = st.selectbox("Source fragment", ("//x", "print2", "int2"), key=f"{instance_id}_src")
    for c in _candidates_for(src):
        st.markdown(f"- {c.rule_name}: length **{c.length}**")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real match-length tables for multiple fragments.")


# --- 2.6.3: Longest Match --------------------------------------------------------


def _render_longest_match(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Longest Match")
    st.markdown(
        "**Formalization:** for source S and position i, let rule j produce a maximum matched "
        "prefix length L_j(i). Then **L\\*(i) = max_j L_j(i)**. The winner must have L_j(i) = L\\*(i) "
        "before priority is even consulted."
    )
    src = "print2"
    candidates = _candidates_for(src)
    st.markdown(f"**Worked example on `{src}`:**")
    for c in candidates:
        st.markdown(f"- L_{c.rule_name}(0) = {c.length}")
    l_star = max(c.length for c in candidates)
    st.markdown(f"**L\\*(0) = {l_star}**")
    winners = [c for c in candidates if c.length == l_star]
    st.markdown(f"Rules achieving L*(0): {', '.join(c.rule_name for c in winners)}")
    if st.button("I connected the formula to this executed case", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Formalized longest match and connected it to a real executed example.")


# --- 2.6.4: Keyword Trap ---------------------------------------------------------


def _render_keyword_trap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪤 Keyword Trap")
    src = "print"
    candidates = _candidates_for(src)
    for c in candidates:
        st.markdown(f"- {c.rule_name} → length {c.length}")
    choice = st.radio("Both candidates tie at length 5. What resolves the tie?", ["Priority", "Alphabetical order", "Whichever appeared first in source"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct — length ties are broken by PRIORITY, and the keyword rule has the higher priority.") if choice == "Priority" else st.warning("Actually priority - length alone cannot resolve this exact tie.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed priority resolves length ties.")


# --- 2.6.5: print2 --------------------------------------------------------------


def _render_print2_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 print2")
    src = "print2"
    candidates = _candidates_for(src)
    for c in candidates:
        st.markdown(f"- {c.rule_name} → length {c.length}")
    choice = st.radio("Winner?", ["KEYWORD(print)", "IDENTIFIER(print2)"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        winner = lx.arbitrate(lx.candidate_matches(_COMPILED, src, 0))
        correct = f"IDENTIFIER({src})"
        st.success(f"Correct — {winner.category}('{src}') wins because length 6 beats length 5, no tie exists.") if choice.startswith("IDENTIFIER") else st.error(f"Actually {correct} - no length tie exists here, so priority never even applies.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed IDENTIFIER wins on print2 (no tie, longest wins outright).")


# --- 2.6.6: int vs int2 -----------------------------------------------------------


def _render_int_vs_int2(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_intvsint2_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔁 int vs int2")
    for src in ("int", "int2"):
        candidates = _candidates_for(src)
        st.markdown(f"**`{src}`:**")
        for c in candidates:
            st.markdown(f"- {c.rule_name} → length {c.length}")
        key = f"{instance_id}_{src}"
        choice = st.radio(f"Winner for `{src}`?", ["KEYWORD", "IDENTIFIER"], key=key, index=None)
        if choice is not None:
            state[src] = choice
            winner = lx.arbitrate(lx.candidate_matches(_COMPILED, src, 0))
            st.success("Correct.") if choice == winner.category else st.warning(f"Actually {winner.category}.")
    if len(state) == 2:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed int (tie→priority→KEYWORD) vs int2 (no tie→IDENTIFIER).")


# --- 2.6.7: Prefix Conflict Generalization ----------------------------------------


def _render_prefix_conflict_generalization(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Prefix Conflict Generalization")
    st.warning("**`==` is NOT part of ForgeLang V0.** This hypothetical example exists ONLY to show how lexer rule design generalizes - it does not modify ForgeLang V0 in any way.")
    st.code("=\n==  (hypothetical only)", language=None)
    st.markdown(
        "If a future language version added `==` for equality, `=` would be a PREFIX of `==` - the same "
        "kind of overlapping-prefix problem you already saw with `/` vs `//`. Longest match would still resolve it."
    )
    if st.button("I understand this is a generalization, not a V0 change", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Generalized the prefix-conflict pattern without altering ForgeLang V0.")


# --- 2.6.8: First-Match vs Longest-Match Simulator --------------------------------


def _render_first_vs_longest_simulator(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚔️ First-Match vs Longest-Match Simulator")
    src = st.selectbox("Source", ("//", "print2", "int2", "x", "42", ";"), key=f"{instance_id}_src")
    candidates = lx.candidate_matches(_COMPILED, src, 0)
    real = [c for c in candidates if c.length > 0]
    first_match = real[0] if real else None  # rule declaration order = "first match" simulation
    longest_match = lx.arbitrate(candidates)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    c1, c2 = st.columns(2)
    c1.markdown(f"**First-match scanner:** {first_match.category if first_match else 'no match'} (`{src[:first_match.length] if first_match else ''}`)")
    c2.markdown(f"**Longest-match scanner:** {longest_match.category if longest_match else 'no match'} (`{src[:longest_match.length] if longest_match else ''}`)")
    if first_match and longest_match and first_match.rule_name != longest_match.rule_name:
        st.warning("These two strategies DISAGREE on this input - real evidence that rule order alone is not a safe design.")
    else:
        st.info("These two strategies agree here - but that's not guaranteed in general, which is exactly why ForgeLang's real scanner uses longest match.")
    if is_complete(instance_id):
        st.caption("✓ Ran both strategies side by side on real inputs.")


# --- 2.6.9: Repair the Priority Table ----------------------------------------------


def _render_repair_priority_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Repair the Priority Table")
    st.markdown("A flawed configuration set IDENTIFIER's priority to 0 (same as KEYWORD) and KEYWORD to 1.")
    flawed_kw_priority = 1
    flawed_id_priority = 0
    from dataclasses import replace
    flawed_rules = tuple(
        replace(r, priority=flawed_id_priority) if r.category == "IDENTIFIER" else
        (replace(r, priority=flawed_kw_priority) if r.category == "KEYWORD" else r)
        for r in _RULES
    )
    flawed_compiled = lx.compile_rules(flawed_rules)
    flawed_winner = lx.arbitrate(lx.candidate_matches(flawed_compiled, "print", 0))
    st.error(f"With the flawed priorities, 'print' incorrectly resolves to: {flawed_winner.category}")
    new_kw = st.number_input("Repaired KEYWORD priority", value=0, key=f"{instance_id}_kw")
    new_id = st.number_input("Repaired IDENTIFIER priority", value=1, key=f"{instance_id}_id")
    if st.button("Test repair", key=f"{instance_id}_test"):
        repaired_rules = tuple(
            replace(r, priority=int(new_id)) if r.category == "IDENTIFIER" else
            (replace(r, priority=int(new_kw)) if r.category == "KEYWORD" else r)
            for r in _RULES
        )
        repaired_compiled = lx.compile_rules(repaired_rules)
        repaired_winner = lx.arbitrate(lx.candidate_matches(repaired_compiled, "print", 0))
        if repaired_winner.category == "KEYWORD" and int(new_kw) < int(new_id):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Repaired! 'print' now correctly resolves to KEYWORD.")
        else:
            st.warning(f"Still wrong — 'print' resolves to {repaired_winner.category}. KEYWORD's priority number must be LOWER than IDENTIFIER's.")
    if is_complete(instance_id):
        st.caption("✓ Repaired the flawed priority configuration.")


# --- 2.6.10: Arbitration Contract ---------------------------------------------------


def _render_arbitration_contract(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Arbitration Contract")
    st.markdown(
        "**The complete algorithm, at source position i:**\n\n"
        "1. Evaluate all lexical rules\n"
        "2. Identify the longest recognized prefix\n"
        "3. If no rule matches → lexical error\n"
        "4. Among equal-length winners → choose highest priority\n"
        "5. Emit or skip according to action\n"
        "6. Advance by matched length\n"
        "7. Repeat"
    )
    st.markdown("**Now execute it on a real string:**")
    src = st.text_input("Source", value="int x = 4;", key=f"{instance_id}_src")
    if st.button("Run the algorithm", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        trace = lx.tokenize_trace(src, _COMPILED)
        for i, step in enumerate(trace):
            if step["error"]:
                st.error(f"Position {step['cursor'].index}: {step['error']}")
            else:
                st.markdown(f"Position {step['cursor'].index}: winner={step['winner'].category} action={step['action']} lexeme=`{step['lexeme']}` → next position {step['next_cursor'].index}")
    if is_complete(instance_id):
        st.caption("✓ Executed the full arbitration algorithm on a real source string.")


# --- Sandbox: Rule Arbitration Studio -----------------------------------------------


def _render_arbitration_studio(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Rule Arbitration Studio")
    src = st.selectbox("Source fragment", ("print", "print2", "int", "int2", "/", "//comment"), key=f"{instance_id}_src")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    candidates = lx.candidate_matches(_COMPILED, src, 0)
    real = sorted([c for c in candidates if c.length > 0], key=lambda c: (-c.length, c.priority))
    winner = lx.arbitrate(candidates)
    for c in real:
        marker = " 🏆" if winner and c.rule_name == winner.rule_name else ""
        st.markdown(f"- {c.rule_name} ({c.category}): length {c.length}, priority {c.priority}{marker}")
    if winner:
        st.info(f"Winner: **{winner.category}** — action: {winner.action}")
    if is_complete(instance_id):
        st.caption("✓ Explored rule arbitration freely.")
