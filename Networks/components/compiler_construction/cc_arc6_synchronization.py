"""Mission 6.4 "Find a Safe Place to Resume": synchronization and panic
mode, using the real FOLLOW-derived synchronization policy - explicitly
teaching FOLLOW as a SOURCE of candidates, never the recovery algorithm
itself (Part 22's critical distinction).

Modes via config["mode"]:
    "why_just_continue"    - 6.4.1
    "cascade_explosion"    - 6.4.2
    "what_is_sync_token"   - 6.4.3
    "follow_returns"       - 6.4.4
    "build_sync_set"       - 6.4.5
    "watch_token_runway"   - 6.4.6
    "stop_at_boundary"     - 6.4.7
    "resume"               - 6.4.8
    "did_we_lose_valid_input" - 6.4.9
    "sync_tradeoff"        - 6.4.10
    "safe_not_perfect"     - 6.4.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm
from components.compiler_construction import cc_arc6_panic_recovery_model as pr
from components.compiler_construction import cc_arc6_incident_visuals as viz

_NAMESPACE = "cc_arc6_synchronization"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "why_just_continue": _render_why_just_continue,
        "cascade_explosion": _render_cascade_explosion,
        "what_is_sync_token": _render_what_is_sync,
        "follow_returns": _render_follow_returns,
        "build_sync_set": _render_build_sync_set,
        "watch_token_runway": _render_watch_runway,
        "stop_at_boundary": _render_stop_at_boundary,
        "resume": _render_resume,
        "did_we_lose_valid_input": _render_did_we_lose,
        "sync_tradeoff": _render_tradeoff,
        "safe_not_perfect": _render_safe_not_perfect,
        "sync_workshop_sandbox": _render_sync_workshop_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_synchronization mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _failure_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# --- 6.4.1: Why Just Continue? --------------------------------------------------


def _render_why_just_continue(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ▶️ Why Just Continue?")
    picked = st.radio("After a failure, can the parser just resume at the very next token, unconditionally?",
                       ["Yes, always safe", "No - resuming at an arbitrary point can immediately fail again or produce nonsense"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - resumption needs a principled synchronization point.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Resuming blindly can immediately fail again.")
    if is_complete(instance_id):
        st.caption("✓ Recognized that resumption needs a principled synchronization point.")


# --- 6.4.2: The Cascade Explosion ------------------------------------------------


def _render_cascade_explosion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💣 The Cascade Explosion")
    st.caption("Without synchronization, one real error can trigger many misleading downstream failures.")
    if st.button("I understand why cascades happen without synchronization", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized the cascade-explosion problem synchronization solves.")


# --- 6.4.3: What Is a Synchronization Token? --------------------------------------


def _render_what_is_sync(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 What Is a Synchronization Token?")
    st.markdown("A synchronization token is one that, once reached, allows the parser to LEGITIMATELY resume its current context.")
    if st.button("I understand what a synchronization token is", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Understood the definition of a synchronization token.")


# --- 6.4.4: FOLLOW Returns --------------------------------------------------------


def _render_follow_returns(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔙 FOLLOW Returns")
    nt = "statement_list"
    sync = pr.synchronization_set(sx.FOLLOW, nt)
    st.markdown(f"FOLLOW({nt}) = {sorted(sync.follow_set)}")
    picked = st.radio("Is FOLLOW itself the complete recovery algorithm?",
                       ["Yes, FOLLOW IS the recovery algorithm", "No - FOLLOW only provides candidate synchronization information; POLICY decides what to do"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - this is the critical distinction Arc 6 requires.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("FOLLOW is only a SOURCE of candidates - not the recovery algorithm itself.")
    if is_complete(instance_id):
        st.caption("✓ Correctly distinguished FOLLOW (a source) from recovery policy (a decision).")


# --- 6.4.5: Build a Synchronization Set --------------------------------------------


def _render_build_sync_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Build a Synchronization Set")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    real_sync = pr.synchronization_set(sx.FOLLOW, nt)
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in real_sync.sync_set][:2]
    guess = st.multiselect("Select Sync(nt) = FOLLOW(nt) ∪ {EOF}:", sorted(real_sync.sync_set) + decoys, key=f"{instance_id}_guess_{nt}")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(guess) == real_sync.sync_set:
            st.success(f"Correct - {sorted(real_sync.sync_set)}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real Sync({nt}) = {sorted(real_sync.sync_set)}")
    if is_complete(instance_id):
        st.caption("✓ Built a real synchronization set from FOLLOW plus EOF.")


# --- 6.4.6: Watch the Token Runway --------------------------------------------------


def _render_watch_runway(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛣️ Watch the Token Runway")
    fail, terms, tokens = _failure_for("int x = 3\nprint(x);")
    result = pr.run_panic_recovery(_G, sx.TABLE, sx.FOLLOW, terms, tokens, fail)
    discarded_idx = frozenset(t.original_index for t in result.discarded_tokens)
    viz.render_token_runway(terms, fail, discarded_idx)
    if st.button("I watched real tokens get discarded on the runway", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched real panic-mode discarding on the token runway.")


# --- 6.4.7: Stop at the Boundary --------------------------------------------------


def _render_stop_at_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛑 Stop at the Boundary")
    fail, terms, tokens = _failure_for("int x = 3\nprint(x);")
    result = pr.run_panic_recovery(_G, sx.TABLE, sx.FOLLOW, terms, tokens, fail)
    st.markdown(f"Real recovery discarded {len(result.discarded_tokens)} token(s) before reaching a synchronization boundary.")
    for t in result.discarded_tokens:
        st.caption(f"discarded: {t.terminal} (index {t.original_index})")
    if st.button("I identified the real synchronization boundary", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identified a real synchronization boundary from actual recovery evidence.")


# --- 6.4.8: Resume -----------------------------------------------------------------


def _render_resume(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ▶️ Resume")
    fail, terms, tokens = _failure_for("print(2;")
    result = pr.run_panic_recovery(_G, sx.TABLE, sx.FOLLOW, terms, tokens, fail)
    st.markdown(f"Resumed stack: `{' '.join(result.resumed_stack)}`, input index {result.resumed_input_index}")
    if result.continuation:
        st.markdown(f"Continuation status: {result.continuation.status}, accepted: {result.continuation.accepted}")
    if st.button("I confirmed the real parser resumed through the SAME normal semantics", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed resumption continues through the same real Arc 5 parser semantics.")


# --- 6.4.9: Did We Lose Valid Input? --------------------------------------------------


def _render_did_we_lose(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗑️ Did We Lose Valid Input?")
    fail, terms, tokens = _failure_for("int x = 3\nprint(x);")
    result = pr.run_panic_recovery(_G, sx.TABLE, sx.FOLLOW, terms, tokens, fail)
    discarded_terms = [t.terminal for t in result.discarded_tokens]
    st.markdown(f"Discarded real tokens: {discarded_terms}")
    picked = st.radio("Were any of the discarded tokens part of otherwise-meaningful code (e.g. 'print(x);')?",
                       ["No, only garbage was discarded", "Yes - real, potentially meaningful tokens were discarded"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        meaningful_discarded = any(t in ("PRINT", "LPAREN", "IDENTIFIER") for t in discarded_terms)
        if picked.startswith("Yes") == meaningful_discarded:
            st.success("Correct - real panic-mode recovery CAN discard meaningful input, not just garbage.")
            if meaningful_discarded:
                from components.compiler_construction import cc_forge_state as forge
                forge.record_incident(
                    "029", "Over-Skipping Recovery",
                    initial_assumption="Skipping more tokens is always the safer way to resynchronize.",
                    observed_evidence=f"Real panic-mode recovery discarded {discarded_terms}, including tokens of a meaningful print statement.",
                    diagnosis="Panic mode guarantees termination and a definite resume point, not preservation of valid later code.",
                    learning_takeaway="Safe does not mean perfect: inspect exactly which tokens were discarded before trusting a recovery.",
                )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real discarded tokens: {discarded_terms}")
    if is_complete(instance_id):
        st.caption("✓ Confirmed panic-mode recovery can discard meaningful, not just garbage, input.")


# --- 6.4.10: Synchronization Tradeoff --------------------------------------------------


def _render_tradeoff(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Synchronization Tradeoff")
    picked = st.radio("Panic-mode recovery is:",
                       ["Always perfectly safe with no downsides", "Safe-ish - it avoids infinite failure loops, but may discard meaningful input"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Safe-ish"):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Panic mode has a real tradeoff - it is not without cost.")
    if is_complete(instance_id):
        st.caption("✓ Understood panic mode's real safety/cost tradeoff.")


# --- 6.4.11: Safe Does Not Mean Perfect --------------------------------------------------


def _render_safe_not_perfect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎭 Safe Does Not Mean Perfect")
    st.markdown("Panic-mode recovery GUARANTEES termination and a definite resumed state - it does NOT guarantee the best possible interpretation.")
    if st.button("I understand 'safe' and 'perfect' are different claims", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished a bounded, safe recovery guarantee from a claim of optimal recovery.")


# --- Sandbox 2: Synchronization Set Workshop ------------------------------------


def _render_sync_workshop_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Synchronization Set Workshop")
    st.caption("Choose a nonterminal to see its real FOLLOW-derived synchronization set, then run a real malformed example through actual panic-mode recovery.")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    sync = pr.synchronization_set(sx.FOLLOW, nt)
    st.markdown(f"FOLLOW({nt}) = {sorted(sync.follow_set)}")
    st.markdown(f"Sync({nt}) = FOLLOW({nt}) ∪ {{EOF}} = {sorted(sync.sync_set)}")

    src = st.selectbox("Malformed program", ["print(2;", "int x = 3", "print(2));", "int x = 3\nprint(x);"], key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    result = pr.run_panic_recovery(_G, sx.TABLE, sx.FOLLOW, terms, tokens, fail)
    discarded_idx = frozenset(t.original_index for t in result.discarded_tokens)
    viz.render_token_runway(terms, fail, discarded_idx)
    st.markdown(f"Recovery status: **{result.status}**  |  discarded: {[t.terminal for t in result.discarded_tokens]}")
    if result.continuation:
        st.markdown(f"Continuation status: {result.continuation.status}")
    if st.button("I explored real synchronization behavior for this program", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
