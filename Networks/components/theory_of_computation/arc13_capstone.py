"""Arc 13, Mission 13.8 ("Case Files: Crossing the CFL Boundary") -
dispatched by config["mode"]. The arc's final synthesis capstone.

CAPSTONE LANGUAGE CHOICE (master prompt S19's own explicit instruction:
"inspect its proof suitability before final implementation... do not
blindly force this example"): the master prompt's suggested
aⁱbʲcⁱdʲ was tested against this arc's own exhaustive
check_non_cfl_proof BEFORE being adopted, at p=2,3,4 - and it FAILED to
produce a clean universal proof (many decompositions survive every
tested pumping value, a well-documented genuine difficulty of
cross-serial-dependency languages, whose standard proofs typically go
through closure/reduction arguments rather than direct pumping). Rather
than force a mathematically fragile example into the flagship capstone,
L = { aⁿbⁿcⁿdⁿ : n ≥ 0 } was chosen instead and VERIFIED (all_broken=True
at every tested p) to work cleanly with the exact same exhaustive method
Mission 13.5 already taught - genuinely unfamiliar (never used earlier in
this arc) while remaining provably tractable.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_tokens
from components.theory_of_computation import toc_cfl_pumping_model as cpm
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc13_capstone"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_P = 3
_Z = "a" * _P + "b" * _P + "c" * _P + "d" * _P


def is_anbncndn(w: str) -> bool:
    n = len(w)
    if n % 4 != 0:
        return False
    q = n // 4
    return w == "a" * q + "b" * q + "c" * q + "d" * q


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_state", {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "diagnose_memory_requirements")
    dispatch = {
        "diagnose_memory_requirements": _render_diagnose,
        "attempt_construction": _render_attempt_construction,
        "identify_construction_pressure": _render_identify_pressure,
        "choose_proof_strategy": _render_choose_strategy,
        "produce_witness": _render_produce_witness,
        "discharge_cases_or_closure": _render_discharge,
        "defend_against_false_strategy": _render_defend,
        "record_final_conclusion": _render_record_final,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc13_capstone mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_diagnose(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Diagnose Memory Requirements")
    st.markdown("A new, unfamiliar specimen: **L = { aⁿbⁿcⁿdⁿ : n ≥ 0 }** - four equal-length blocks.")
    for w in ["", "abcd", "aabbccdd", "aabbcd", "aaabbbcccddd"]:
        toc_tokens.render_token_strip(w if w else "ε")
        st.markdown(f"Membership: **{is_anbncndn(w)}**")
    choice = st.multiselect(
        "What must a machine coordinate simultaneously?",
        ["count(a) = count(b)", "count(b) = count(c)", "count(c) = count(d)", "all four blocks appear in strict a-b-c-d order"],
        key=f"{instance_id}_picks",
    )
    if st.button("Check", key=f"{instance_id}_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = {"count(a) = count(b)", "count(b) = count(c)", "count(c) = count(d)", "all four blocks appear in strict a-b-c-d order"}
        if set(choice) == correct:
            st.success("Correct - every one of these is required.")
        else:
            st.warning("Reconsider - all four conditions are required simultaneously.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed the full memory requirement for the new language.")


def _render_attempt_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Attempt a Construction")
    st.markdown(
        "**Proposed strategy (test it before trusting it):** \"aⁿbᵐcⁿ only needed ONE relationship and "
        "was context-free - aⁿbⁿcⁿdⁿ is just the same idea with one more letter, so it should be fine too.\""
    )
    w = st.selectbox("Test this belief against a real string", ["aabbccdd", "aabbcd", "aabbccddd"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    st.markdown(f"Real membership: **{is_anbncndn(w)}**")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.session_state[f"{instance_id}_tested"] = True
    if is_complete(instance_id):
        st.caption("✓ Tested the tempting 'just one more letter' belief against real strings.")


def _render_identify_pressure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Identify the Construction Pressure")
    st.markdown(
        "aⁿbᵐcⁿ worked with one stack because `m` was FREE - only ONE equality (count(a)=count(c)) was "
        "ever checked, and b's could be safely ignored by the stack entirely.\n\n"
        "aⁿbⁿcⁿdⁿ has NO free block - THREE equalities are all required at once "
        "(a=b, b=c, c=d), exactly the same shape of pressure that broke 0ⁿ1ⁿ2ⁿ, now with one more."
    )
    choice = st.radio("Is this the same KIND of pressure as 0ⁿ1ⁿ2ⁿ, or something new?",
                       ["Something entirely new", "The same underlying pressure - multiple simultaneous equalities with no free block"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "same underlying" in choice:
            st.success("Correct - recognizing the FAMILY of a problem, not just the specific letters, is real transfer.")
        else:
            st.warning("Compare the requirement list from the diagnosis stage to 0ⁿ1ⁿ2ⁿ's own requirements.")
    if is_complete(instance_id):
        st.caption("✓ Identified the same underlying memory-coordination pressure in a new surface form.")


def _render_choose_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Choose a Proof Strategy")
    state = _state(instance_id)
    choice = st.radio("Which proof strategy fits this case best?",
                       ["Direct CFL Pumping Lemma (a clean single block-structured witness is available)",
                        "Closure-based argument (build two related CFLs and intersect them)"],
                       key=f"{instance_id}_strategy", index=None)
    if st.button("Confirm strategy", key=f"{instance_id}_confirm") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        state["strategy"] = "pumping" if choice.startswith("Direct") else "closure"
        st.success(f"Strategy recorded: {choice}")
        st.caption("Either strategy can be made to work here - direct pumping is demonstrated in the next stages "
                   "since the witness is clean and block-structured.")
    if is_complete(instance_id):
        st.caption(f"✓ Chose a proof strategy: {state.get('strategy', 'pumping')}.")


def _render_produce_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✍️ Produce a Witness")
    st.markdown(f"Choose p, then build z = aᵖbᵖcᵖdᵖ.")
    p = st.number_input("p", min_value=1, max_value=5, value=_P, key=f"{instance_id}_p")
    z = "a" * p + "b" * p + "c" * p + "d" * p
    toc_tokens.render_token_strip(z)
    check = cpm.check_witness(z, p, is_anbncndn)
    st.markdown(f"In language: **{check.in_language}**  ·  |z| ≥ p: **{check.long_enough}**  ·  "
                f"Usable witness: **{check.usable}**")
    if check.usable and st.button("Confirm this witness", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        _state(instance_id)["p"] = int(p)
    if is_complete(instance_id):
        st.caption("✓ Produced and validated a usable witness.")


def _render_discharge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚔️ Discharge Every Case")
    p = _state(instance_id).get("p", _P)
    z = "a" * p + "b" * p + "c" * p + "d" * p
    proof = cpm.check_non_cfl_proof(z, p, is_anbncndn)
    st.code(f"z = {z}, p = {p}\nTotal decompositions: {proof.total_decompositions}\n"
            f"All broken: {proof.all_broken}\nUnbroken: {len(proof.unbroken)}", language=None)
    if proof.all_broken:
        st.success(f"Status: `{cpm.STATUS_PROOF_OBLIGATION_COMPLETE}`")
        if st.button("Continue", key=f"{instance_id}_mark"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        st.error("Some decomposition remains unbroken - try a different (larger) p.")
    if is_complete(instance_id):
        st.caption("✓ Exhaustively discharged every valid decomposition for the chosen witness.")


def _render_defend(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛡️ Defend Against the False Strategy")
    st.markdown("Return to the earlier claim: \"aⁿbⁿcⁿdⁿ is just aⁿbᵐcⁿ with one more letter, so it's fine.\"")
    choice = st.radio("What specifically is wrong with this claim?",
                       ["Nothing - it's basically correct",
                        "aⁿbᵐcⁿ has a FREE block (m); aⁿbⁿcⁿdⁿ has NO free block - every count is constrained, which is exactly what makes it non-context-free"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "FREE block" in choice:
            st.success("Correct - you've defended your conclusion with the actual structural reason, not just a citation.")
        else:
            st.warning("Revisit the 'identify construction pressure' stage - the free block is exactly what's missing here.")
    if is_complete(instance_id):
        st.caption("✓ Explicitly defeated the plausible false strategy with a structural reason.")


def _render_record_final(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Record the Final Conclusion")
    if st.button("Record final Case File conclusion", key=f"{instance_id}_record"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc13_boundary_classification(_CASE_PRESSURE.id, "aⁿbⁿcⁿdⁿ", "non-context-free")
        case_file.set_arc13_proof_defense(_CASE_PRESSURE.id, "Defeated the 'one more letter' false strategy: no free block remains, unlike aⁿbᵐcⁿ.")
        case_file.set_arc13_final_conclusion(
            _CASE_PRESSURE.id,
            "aⁿbⁿcⁿdⁿ is not context-free (CFL Pumping Lemma, all decomposition cases discharged for a real witness).",
        )
        st.success("Recorded. Investigation complete.")
    st.info(
        "You have now: diagnosed memory requirements, tested and defeated a plausible false strategy, "
        "chosen a proof strategy, produced a real witness, exhaustively discharged every case, and "
        "defended your conclusion structurally - the complete arc, applied to a language you had never seen before."
    )
    if is_complete(instance_id):
        st.caption("✓ Arc 13 capstone complete.")
    case_file.render_summary(_CASE_PRESSURE.id)
