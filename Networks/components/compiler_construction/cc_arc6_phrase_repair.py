"""Mission 6.5 "Repair One Step": phrase-level recovery - insertion,
deletion, replacement - each independently validated through the real
parser, never assumed correct.

Modes via config["mode"]:
    "damage_is_small"      - 6.5.1
    "delete_one_token"     - 6.5.2
    "insert_one_token"     - 6.5.3
    "replace_one_token"    - 6.5.4
    "compare_candidates"   - 6.5.5
    "repair_preserves_grammar" - 6.5.6
    "repair_evidence"      - 6.5.7
    "dont_pretend_intent"  - 6.5.8
    "repair_vs_recovery"   - 6.5.9
    "local_repair_bench"   - 6.5.10
    "unfamiliar_repair"    - 6.5.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm
from components.compiler_construction import cc_arc6_phrase_recovery_model as phm

_NAMESPACE = "cc_arc6_phrase_repair"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "damage_is_small": _render_damage_small,
        "delete_one_token": _render_delete_one,
        "insert_one_token": _render_insert_one,
        "replace_one_token": _render_replace_one,
        "compare_candidates": _render_compare_candidates,
        "repair_preserves_grammar": _render_preserves_grammar,
        "repair_evidence": _render_repair_evidence,
        "dont_pretend_intent": _render_dont_pretend_intent,
        "repair_vs_recovery": _render_repair_vs_recovery,
        "local_repair_bench": _render_local_repair_bench,
        "unfamiliar_repair": _render_unfamiliar_repair,
        "repair_bench_sandbox": _render_repair_bench_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_phrase_repair mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _failure_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# --- 6.5.1: Sometimes the Damage Is Small --------------------------------------


def _render_damage_small(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🩹 Sometimes the Damage Is Small")
    st.caption("`print(2;` is missing exactly ONE token. A whole-context abandonment (panic mode) may be more than necessary.")
    if st.button("I recognize some failures are small, local, single-token problems", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized small, local damage as a candidate for phrase-level repair.")


# --- 6.5.2: Delete One Token ----------------------------------------------------


def _render_delete_one(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➖ Delete One Token")
    fail, terms, tokens = _failure_for("print(2));")
    cand = phm.delete_candidate(terms, tokens, fail.input_index)
    outcome = phm.test_candidate(_G, sx.TABLE, cand)
    st.markdown(f"Deleting `{cand.deleted_terminal}` at position {fail.input_index} → result: **{outcome.result}**")
    if st.button("I validated a real deletion candidate", key=f"{instance_id}_ack"):
        if outcome.result == phm.RESULT_VALID_CONTINUATION:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("This deletion did not actually validate - inspect the real outcome above.")
    if is_complete(instance_id):
        st.caption("✓ Tested and validated a real DELETE candidate.")


# --- 6.5.3: Insert One Token ----------------------------------------------------


def _render_insert_one(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➕ Insert One Token")
    fail, terms, tokens = _failure_for("print(2;")
    real_expected = sorted(dm.expected_terminals(_G, sx.TABLE, fail))
    picked = st.selectbox("Choose a terminal to insert:", sorted(sx.TABLE.columns), key=f"{instance_id}_pick")
    if st.button("Test this insertion", key=f"{instance_id}_test"):
        cand = phm.insert_candidate(terms, tokens, fail.input_index, picked, "learner-chosen insertion", f"{instance_id}")
        outcome = phm.test_candidate(_G, sx.TABLE, cand)
        st.markdown(f"Result: **{outcome.result}**")
        if outcome.result == phm.RESULT_VALID_CONTINUATION:
            st.success("This insertion produces a valid continuation.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not valid. Real expected set here: {real_expected}")
    if is_complete(instance_id):
        st.caption("✓ Tested a real INSERT candidate through actual parser semantics.")


# --- 6.5.4: Replace One Token ----------------------------------------------------


def _render_replace_one(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Replace One Token")
    st.caption("`int 3 = 4;` - a wrong-typed token occupies a slot where a DIFFERENT terminal was required (unlike insert/delete, the token COUNT here is already correct).")
    fail, terms, tokens = _failure_for("int 3 = 4;")
    picked = st.selectbox("Replace the failing lookahead with:", sorted(sx.TABLE.columns), key=f"{instance_id}_pick")
    if st.button("Test this replacement", key=f"{instance_id}_test"):
        cand = phm.replace_candidate(terms, tokens, fail.input_index, picked, "learner-chosen replacement", f"{instance_id}")
        outcome = phm.test_candidate(_G, sx.TABLE, cand)
        st.markdown(f"Result: **{outcome.result}**")
        if outcome.result == phm.RESULT_VALID_CONTINUATION:
            st.success("This replacement produces a valid continuation.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Not valid - try a different replacement.")
    if is_complete(instance_id):
        st.caption("✓ Tested a real REPLACE candidate through actual parser semantics.")


# --- 6.5.5: Compare Candidate Repairs --------------------------------------------


def _render_compare_candidates(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Compare Candidate Repairs")
    fail, terms, tokens = _failure_for("print(2));")
    del_cand = phm.delete_candidate(terms, tokens, fail.input_index)
    del_outcome = phm.test_candidate(_G, sx.TABLE, del_cand)
    ins_cand = phm.insert_candidate(terms, tokens, fail.input_index, "SEMICOLON", "insert SEMICOLON instead", f"{instance_id}")
    ins_outcome = phm.test_candidate(_G, sx.TABLE, ins_cand)
    st.markdown(f"DELETE extra RPAREN → {del_outcome.result}")
    st.markdown(f"INSERT SEMICOLON (treating '))' as end of one statement) → {ins_outcome.result}")
    if st.button("I compared both real candidates side by side", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared two real, independently-tested repair candidates.")


# --- 6.5.6: Repair Must Preserve Grammar --------------------------------------------


def _render_preserves_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧱 Repair Must Preserve Grammar")
    fail, terms, tokens = _failure_for("print(2;")
    cand = phm.insert_candidate(terms, tokens, fail.input_index, "PLUS", "a grammar-violating repair", f"{instance_id}")
    outcome = phm.test_candidate(_G, sx.TABLE, cand)
    st.markdown(f"Inserting PLUS here → {outcome.result}")
    picked = st.radio("Does ANY insertion count as a valid repair?", ["Yes, any insertion works", "No - only an insertion the real grammar accepts counts"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - repair must be validated against the real grammar, not just plausible-looking.")
            from components.compiler_construction import cc_forge_state as forge
            forge.record_incident(
                "030", "Plausible Repair That Fails",
                initial_assumption="Any inserted token that looks reasonable is a valid repair.",
                observed_evidence=f"Inserting PLUS at the failure point produced {outcome.result}, not VALID_CONTINUATION.",
                diagnosis="A repair is only valid if the real parser accepts the resulting stream.",
                learning_takeaway="Always test a candidate repair through the real parser; never trust how it looks.",
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Inserting PLUS here actually resulted in: {outcome.result}")
    if is_complete(instance_id):
        st.caption("✓ Confirmed repair validity is determined by the real grammar, not appearance.")


# --- 6.5.7: Repair Evidence --------------------------------------------------


def _render_repair_evidence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Repair Evidence")
    fail, terms, tokens = _failure_for("print(2;")
    cand = phm.insert_candidate(terms, tokens, fail.input_index, "RPAREN", "expected RPAREN here", f"{instance_id}")
    st.markdown(f"virtual={cand.virtual_token.virtual}, token_type={cand.virtual_token.token_type}, position={cand.virtual_token.position}, reason={cand.virtual_token.reason!r}")
    if st.button("I inspected the full real virtual-token provenance", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected complete real virtual-token provenance.")


# --- 6.5.8: Don't Pretend to Know Intent --------------------------------------------


def _render_dont_pretend_intent(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Don't Pretend to Know Intent")
    picked = st.radio("A successful repair means:",
                       ["The programmer's exact original intent has been recovered", "A recovery INTERPRETATION allowed continued analysis - nothing more"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("A recovery"):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("A repair is an interpretation that enables continuation - it never claims to know intent.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed a repair is an interpretation, never a claim about intent.")


# --- 6.5.9: Repair vs Recovery --------------------------------------------------


def _render_repair_vs_recovery(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🆚 Repair vs Recovery")
    picked = st.radio("Which definition is correct?",
                       ["RECOVERY = a local token-level change; REPAIR = continuing analysis despite invalid input",
                        "RECOVERY = continuing analysis despite invalid input; REPAIR = a local interpretation/change used to continue"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("RECOVERY = continuing"):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Recovery is the broader continuation; repair is the specific local change.")
    if is_complete(instance_id):
        st.caption("✓ Correctly distinguished recovery (continuation) from repair (local change).")


# --- 6.5.10: Local Repair Bench (mission-embedded) --------------------------------------


def _render_local_repair_bench(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Local Repair Bench")
    src = st.selectbox("Program", ["print(2;", "print(2));", "int x = 3"], key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    op = st.radio("Operation", ["INSERT", "DELETE"], key=f"{instance_id}_op")
    if op == "INSERT":
        term = st.selectbox("Terminal to insert", sorted(sx.TABLE.columns), key=f"{instance_id}_term")
        cand = phm.insert_candidate(terms, tokens, fail.input_index, term, "bench insertion", f"{instance_id}")
    else:
        cand = phm.delete_candidate(terms, tokens, fail.input_index)
    if st.button("Execute", key=f"{instance_id}_exec"):
        outcome = phm.test_candidate(_G, sx.TABLE, cand)
        st.markdown(f"Result: **{outcome.result}**")
        if outcome.result == phm.RESULT_VALID_CONTINUATION:
            st.success("Valid continuation achieved.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Operated the Local Repair Bench to a real valid continuation.")


# --- 6.5.11: Unfamiliar Repair --------------------------------------------------


def _render_unfamiliar_repair(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Unfamiliar Repair")
    unseen = "int y = (4 + 1;"
    st.caption(f"Unfamiliar program: `{unseen}`")
    fail, terms, tokens = _failure_for(unseen)
    real_expected = sorted(dm.expected_terminals(_G, sx.TABLE, fail))
    picked = st.selectbox("Choose the terminal to insert:", sorted(sx.TABLE.columns), key=f"{instance_id}_pick")
    if st.button("Test", key=f"{instance_id}_test"):
        cand = phm.insert_candidate(terms, tokens, fail.input_index, picked, "transfer insertion", f"{instance_id}")
        outcome = phm.test_candidate(_G, sx.TABLE, cand)
        if outcome.result == phm.RESULT_VALID_CONTINUATION:
            st.success(f"Correct - {picked} produces a valid continuation.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not valid. Real expected set: {real_expected}")
    if is_complete(instance_id):
        st.caption("✓ Transferred phrase-repair skill to a genuinely unfamiliar program.")


# --- Sandbox 3: Local Repair Bench -----------------------------------------------


_BENCH_PROGRAMS = ["print(2;", "print(2));", "int x = 3", "int x = 3 + ;", "print(3 *);"]


def _render_repair_bench_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Local Repair Bench")
    st.caption("Pick a real malformed program, choose an operation, and test the candidate through the real parser.")
    src = st.selectbox("Program", _BENCH_PROGRAMS, key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    st.markdown(f"Real failure: `{fail.failure_kind}` at token index {fail.input_index} (lookahead `{fail.lookahead}`)")
    op = st.radio("Operation", ["INSERT", "DELETE", "REPLACE"], key=f"{instance_id}_op")
    if op in ("INSERT", "REPLACE"):
        term = st.selectbox("Terminal", sorted(sx.TABLE.columns), key=f"{instance_id}_term")
    if st.button("Build and test candidate", key=f"{instance_id}_test"):
        if op == "INSERT":
            cand = phm.insert_candidate(terms, tokens, fail.input_index, term, "sandbox insertion", f"{instance_id}")
        elif op == "DELETE":
            cand = phm.delete_candidate(terms, tokens, fail.input_index)
        else:
            cand = phm.replace_candidate(terms, tokens, fail.input_index, term, "sandbox replacement", f"{instance_id}")
        outcome = phm.test_candidate(_G, sx.TABLE, cand)
        st.markdown("**ORIGINAL:** " + " ".join(cand.original_terminals))
        st.markdown("**CANDIDATE:** " + " ".join(cand.candidate_terminals))
        st.markdown(f"**RESULT:** {outcome.result}")
        if outcome.result == phm.RESULT_VALID_CONTINUATION:
            st.success("Valid continuation.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.info(f"Not a full repair ({outcome.result}) - try a different operation or terminal.")
