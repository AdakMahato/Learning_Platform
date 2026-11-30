"""Arc 13, Mission 13.5 ("Attack Every Decomposition") - dispatched by
config["mode"]. ALSO the "toc_cfl_decomposition_attack" Sandbox signature
system (mode "sandbox_explore").

The flagship mathematical interaction of the arc (master prompt S13-S16):
every structural class shown here is computed by
toc_cfl_pumping_model.structural_classes_for_witness (never a hardcoded
label), and "discharging" a case means EVERY decomposition in that class
is independently confirmed pumpable-out via
toc_cfl_pumping_model.class_fully_discharged - never a single
representative standing in for the whole class silently.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_tokens
from components.theory_of_computation import toc_cfl_pumping_model as cpm
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "cfl_decomposition_attack"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_P = 3
_Z = "0" * _P + "1" * _P + "2" * _P
_REGIONS = [cpm.WitnessRegion("0", 0, _P), cpm.WitnessRegion("1", _P, 2 * _P), cpm.WitnessRegion("2", 2 * _P, 3 * _P)]


def _classes() -> dict[str, list[cpm.CFLDecomposition]]:
    return cpm.structural_classes_for_witness(_Z, _P, _REGIONS)


def _board_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_board", {}).setdefault(instance_id, {"discharged": set()})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "geometric_fact_review")
    dispatch = {
        "geometric_fact_review": _render_geometric_fact,
        "structural_classes_overview": _render_classes_overview,
        "case_within_0": lambda c: _render_case(c, "within the '0' region"),
        "case_within_1": lambda c: _render_case(c, "within the '1' region"),
        "case_within_2": lambda c: _render_case(c, "within the '2' region"),
        "case_crosses_01": lambda c: _render_case(c, "crosses the '0'|'1' boundary"),
        "case_crosses_12": lambda c: _render_case(c, "crosses the '1'|'2' boundary"),
        "case_board_tracker": _render_board_tracker,
        "bad_argument_one_decomposition": _render_bad_argument_one,
        "bad_argument_vague_reason": _render_bad_argument_vague,
        "bad_argument_bounded_search": _render_bad_argument_bounded,
        "full_proof_completion": _render_full_proof,
        "case_file_record": _render_case_file_record,
        "mission_recap": _render_mission_recap,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cfl_decomposition_attack mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_geometric_fact(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 The Geometric Fact")
    toc_tokens.render_token_strip(_Z)
    st.markdown(f"z = `{_Z}` (blocks of {_P}), p = {_P}. Since |vwx| ≤ p and every block has length {_P} ≥ p, "
                "the vwx window can NEVER touch all three blocks at once.")
    max_touch = max(len(cpm.classify_decomposition(d, _REGIONS).regions_touched) for d in cpm.all_valid_decompositions(_Z, _P))
    st.code(f"Maximum regions any valid vwx window touches: {max_touch} (never 3)", language=None)
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed, computationally, that no window touches all three blocks.")


def _render_classes_overview(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ Structural Classes")
    classes = _classes()
    st.markdown(f"Every valid decomposition of z falls into exactly one of **{len(classes)}** structural classes:")
    for name, decomps in classes.items():
        st.markdown(f"- **{name}** ({len(decomps)} decomposition(s))")
    st.caption("A valid non-CFL proof must discharge EVERY class - not just the convenient ones.")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Surveyed every structural class the proof must cover.")


def _render_case(config: dict[str, Any], class_name_fragment: str) -> None:
    instance_id = config.get("instance_id", "default")
    classes = _classes()
    matches = [name for name in classes if class_name_fragment in name]
    if not matches:
        st.error(f"No structural class matching {class_name_fragment!r} was found for this witness.")
        return
    name = matches[0]
    decomps = classes[name]
    st.markdown(f"#### ⚔️ Case: {name}")
    st.markdown(f"This class contains **{len(decomps)}** decomposition(s). Pick one to attack:")
    idx = st.selectbox("Decomposition", range(len(decomps)), format_func=lambda i: decomps[i].label(), key=f"{instance_id}_pick")
    d = decomps[idx]
    i_choice = st.selectbox("Choose i", [0, 2, 3], key=f"{instance_id}_i")
    if st.button("Pump and check", key=f"{instance_id}_pump"):
        pumped = d.pump(i_choice)
        broken = not tpm.zero_n_one_n_two_n(pumped)
        st.code(f"pump({i_choice}) = {pumped}", language=None)
        if broken:
            st.success(f"`{pumped}` is NOT in the language - this decomposition is broken by i={i_choice}.")
        else:
            st.warning(f"`{pumped}` is STILL in the language - try a different i.")
    st.markdown("**Discharge the whole class** (every decomposition in it, not just the one above):")
    if st.button(f"Discharge class '{name}'", key=f"{instance_id}_discharge"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        ok = cpm.class_fully_discharged(decomps, tpm.zero_n_one_n_two_n)
        board = _board_state("shared_board")
        if ok:
            board["discharged"].add(name)
            st.success(f"Every decomposition in '{name}' can be pumped out - class discharged.")
        else:
            st.error("At least one decomposition in this class resists every tested i - investigate further.")
    board = _board_state("shared_board")
    if name in board["discharged"]:
        st.caption(f"✓ Class '{name}' already discharged.")
    if is_complete(instance_id):
        st.caption(f"✓ Attacked the '{name}' structural class.")


def _render_board_tracker(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Case Board")
    classes = _classes()
    board = _board_state("shared_board")
    discharged = board["discharged"] & set(classes)
    st.markdown(f"**{len(discharged)}/{len(classes)} cases discharged**")
    for name in classes:
        marker = "✅" if name in discharged else "⬜"
        st.markdown(f"{marker} {name}")
    if len(discharged) < len(classes):
        st.warning("Go back and discharge every remaining class before the proof can be considered complete.")
    else:
        st.success("Every structural class is discharged.")
        if st.button("Continue", key=f"{instance_id}_mark"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed universal case coverage before proceeding.")


def _render_bad_argument_one(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Bad Argument: \"Choose the decomposition where v = 00\"")
    st.markdown("*\"I picked v='00', pumped it, and it broke. Proof complete.\"*")
    choice = st.radio("Response?", [
        "That is a valid, complete proof.",
        "You selected ONE decomposition. The Pumping Lemma allows ANY valid decomposition - a non-CFL proof must survive every one.",
    ], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "You selected ONE" in choice:
            st.success("Correct.")
        else:
            st.warning("An adversary supplying the decomposition could have picked a DIFFERENT one.")
    if is_complete(instance_id):
        st.caption("✓ Rejected the single-decomposition fallacy.")


def _render_bad_argument_vague(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Bad Argument: \"The Count Changed\"")
    st.markdown("*\"Pumping changes the number of 0s, so the string leaves the language.\"*")
    choice = st.radio("Response?", [
        "That is sufficient - a changed count means it left the language.",
        "Not sufficient - you must identify the SPECIFIC defining condition that becomes false (e.g. count(0) no longer equals count(1)).",
    ], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "SPECIFIC defining condition" in choice:
            st.success("Correct.")
        else:
            st.warning("Merely noting 'a count changed' does not show WHICH required relationship (count(0)=count(1)=count(2)) actually broke.")
    if is_complete(instance_id):
        st.caption("✓ Required a precise, named invariant failure - not a vague 'something changed'.")


def _render_bad_argument_bounded(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Bad Argument: \"No Decomposition Was Found\"")
    st.markdown("*\"I searched and couldn't find a decomposition that survives pumping, so it must be non-CFL.\"*")
    choice = st.radio("Response?", [
        "That is a valid proof by exhaustive search.",
        "Bounded search failure is not a mathematical universal statement - you must show EVERY decomposition breaks, not just that you failed to find a survivor.",
    ], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Bounded search failure" in choice:
            st.success("Correct.")
        else:
            st.warning("This mission's own board tracker computes EVERY decomposition explicitly - that discipline exists precisely to avoid this fallacy.")
    if is_complete(instance_id):
        st.caption("✓ Rejected 'I couldn't find one' as insufficient.")


def _render_full_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 Full Proof Completion")
    proof = cpm.check_non_cfl_proof(_Z, _P, tpm.zero_n_one_n_two_n)
    st.code(f"Total decompositions checked: {proof.total_decompositions}\n"
            f"All broken: {proof.all_broken}\n"
            f"Unbroken decompositions: {len(proof.unbroken)}", language=None)
    if proof.all_broken:
        st.success(f"Status: `{cpm.STATUS_PROOF_OBLIGATION_COMPLETE}` → `{cpm.STATUS_PROVED}`")
        if st.button("Continue", key=f"{instance_id}_mark"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        st.error("Some decomposition remains unbroken - the proof is not yet complete.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the exhaustive, universal proof completes for the real witness.")


def _render_case_file_record(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Case File Record")
    if st.button("Record this proof in the Case File", key=f"{instance_id}_record"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc13_pumping_length(_CASE_PRESSURE.id, _P)
        case_file.set_arc13_witness(_CASE_PRESSURE.id, _Z)
        case_file.set_arc13_decomposition_strategy(_CASE_PRESSURE.id, "CFL Pumping Lemma - universal case coverage")
        case_file.record_arc13_decomposition_class(_CASE_PRESSURE.id, "all structural classes", discharged=True)
        case_file.set_arc13_final_conclusion(_CASE_PRESSURE.id, "0ⁿ1ⁿ2ⁿ is not context-free (Pumping Lemma, all cases discharged).")
        st.success("Recorded.")
    if is_complete(instance_id):
        st.caption("✓ Recorded the completed non-CFL proof in the Case File.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_mission_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Mission Recap")
    st.success(
        "✓ Confirmed the geometric fact behind the whole proof\n\n"
        "✓ Discharged every structural decomposition class\n\n"
        "✓ Defeated three plausible bad arguments\n\n"
        "✓ Completed and recorded a real, universal non-CFL proof"
    )
    if st.button("Complete", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Mission 13.5 complete.")


# --- Sandbox: open exploration ------------------------------------------------


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 CFL Decomposition Attack")
    p = st.number_input("p", min_value=1, max_value=5, value=3, key=f"{instance_id}_p")
    n = st.number_input("n (block length, n >= p)", min_value=int(p), max_value=6, value=int(p), key=f"{instance_id}_n")
    z = "0" * n + "1" * n + "2" * n
    toc_tokens.render_token_strip(z)
    regions = [cpm.WitnessRegion("0", 0, n), cpm.WitnessRegion("1", n, 2 * n), cpm.WitnessRegion("2", 2 * n, 3 * n)]
    classes = cpm.structural_classes_for_witness(z, p, regions)
    st.markdown(f"**{len(classes)} structural classes** for this z, p:")
    for name, decomps in classes.items():
        discharged = cpm.class_fully_discharged(decomps, tpm.zero_n_one_n_two_n)
        st.markdown(f"{'✅' if discharged else '❌'} {name} ({len(decomps)} decompositions)")
    if st.button("Mark explored", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored structural classes for a custom (n, p) pair.")
