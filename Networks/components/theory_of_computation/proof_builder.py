"""Arc 8, Mission 8.3 ("Build the Proof Yourself") - dispatched by
config["mode"].

The Proof Builder: the 8 semantic proof-block roles (ASSUMPTION, WITNESS,
CONSTRAINT, UNIVERSAL_DECOMPOSITION, PUMPING_CHOICE, NON_MEMBERSHIP,
CONTRADICTION, CONCLUSION) from toc_pumping_model.PROOF_BLOCK_ROLES, first
as an abstract ordering exercise, then filled concretely for the GUIDED
worked example (0^n1^n, continuing from Arc 8.1/8.2), then assembled
INDEPENDENTLY by the learner for a language they have not seen proven
here: 0^n1^n2^n (toc_pumping_model.zero_n_one_n_two_n) - a genuinely fresh
target, never the same example just relabeled.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_finite_memory_model as fm
from components.theory_of_computation import toc_pumping_model as pm

_NAMESPACE = "proof_builder"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_GUIDED_CASE = fm.CASE_ZERO_N_ONE_N
_GUIDED_PRED = fm.zero_n_one_n
_GUIDED_W, _GUIDED_P, _GUIDED_I = "000111", 3, 0

_FRESH_CASE = pm.ALL_ARC8_CASES["case_0n1n2n"]
_FRESH_PRED = pm.zero_n_one_n_two_n
_FRESH_W, _FRESH_P = "000111222", 3


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_proof_blocks")
    dispatch = {
        "intro_proof_blocks": _render_intro_proof_blocks,
        "order_abstract_roles": _render_order_abstract_roles,
        "guided_fill_assumption_witness": _render_guided_assumption_witness,
        "guided_fill_constraint_universal": _render_guided_constraint_universal,
        "guided_fill_pumping_nonmembership": _render_guided_pumping_nonmembership,
        "guided_fill_contradiction_conclusion": _render_guided_contradiction_conclusion,
        "guided_full_assembly": _render_guided_full_assembly,
        "independent_choose_witness": _render_independent_choose_witness,
        "independent_full_proof": _render_independent_full_proof,
        "case_file_defense": _render_case_file_defense,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown proof_builder mode: '{mode}'")
        return
    case_file.ensure_case(_GUIDED_CASE, arc_label="Arc 8")
    case_file.ensure_case(_FRESH_CASE, arc_label="Arc 8")
    renderer(config)


# --- 8.3.1: introduce the 8 roles --------------------------------------------


def _render_intro_proof_blocks(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introblocks")
    st.markdown("#### 🧱 The Eight Proof Blocks")
    st.markdown("Every Pumping Lemma non-regularity proof is built from exactly these roles, in this order:")
    for role in pm.PROOF_BLOCK_ROLES:
        st.markdown(f"**{role}** — {pm.PROOF_BLOCK_DESCRIPTIONS[role]}")
    if st.button("I've read all 8 roles", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed all 8 proof-block roles.")


# --- 8.3.2: order the abstract roles -----------------------------------------


def _render_order_abstract_roles(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "orderabstract")
    st.markdown("#### 🧩 Order the Roles")
    roles = list(pm.PROOF_BLOCK_ROLES)
    picks = [st.selectbox(f"Block {i + 1}:", roles, key=f"{instance_id}_s{i}", index=None) for i in range(len(roles))]
    if st.button("Check", key=f"{instance_id}_check"):
        if pm.validate_proof_order(picks):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the canonical proof-block order.")
        else:
            for msg in pm.diagnose_proof_order(picks):
                st.caption(msg)
            st.warning("Reconsider the order.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the correct abstract proof-block order.")


# --- 8.3.3: guided - ASSUMPTION + WITNESS ------------------------------------


def _render_guided_assumption_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guidedaw")
    st.markdown("#### ✍️ Guided Proof: ASSUMPTION + WITNESS")
    st.markdown(f"**Target:** {_GUIDED_CASE.title} (0^n1^n).")
    a = st.selectbox("ASSUMPTION:",
                      ["Assume, for contradiction, that 0^n1^n is regular.",
                       "Assume 0^n1^n has exactly 4 states."],
                      key=f"{instance_id}_a", index=None)
    w = st.selectbox("WITNESS (choose w in terms of p):",
                      ["w = 0^p 1^p", "w = 01", "w = 0^p"],
                      key=f"{instance_id}_w", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if a == "Assume, for contradiction, that 0^n1^n is regular." and w == "w = 0^p 1^p":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider both blocks.")

    if is_complete(instance_id):
        st.caption("✓ Filled ASSUMPTION and WITNESS correctly.")


# --- 8.3.4: guided - CONSTRAINT + UNIVERSAL_DECOMPOSITION --------------------


def _render_guided_constraint_universal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guidedcu")
    st.markdown("#### ✍️ Guided Proof: CONSTRAINT + UNIVERSAL DECOMPOSITION")
    decomps = pm.all_valid_decompositions(_GUIDED_W, _GUIDED_P)
    st.markdown(f"With p = {_GUIDED_P}, w = `{_GUIDED_W}`, there are **{len(decomps)}** valid decompositions.")
    c = st.selectbox("CONSTRAINT:", ["|xy| <= p and |y| > 0, by the Pumping Lemma.", "x, y, z can be anything at all."],
                      key=f"{instance_id}_c", index=None)
    u = st.selectbox("UNIVERSAL DECOMPOSITION CONDITION:",
                      [f"Every one of the {len(decomps)} valid decompositions must be shown to break, since we don't control which one the theorem hands us.",
                       "We only need to check one decomposition of our choosing."],
                      key=f"{instance_id}_u", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if c == "|xy| <= p and |y| > 0, by the Pumping Lemma." and u.startswith("Every one"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider both blocks.")

    if is_complete(instance_id):
        st.caption("✓ Filled CONSTRAINT and UNIVERSAL DECOMPOSITION correctly.")


# --- 8.3.5: guided - PUMPING_CHOICE + NON_MEMBERSHIP -------------------------


def _render_guided_pumping_nonmembership(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guidedpn")
    st.markdown("#### ✍️ Guided Proof: PUMPING CHOICE + NON-MEMBERSHIP")
    st.markdown("Since |xy| <= p, y consists only of 0s. Choose i:")
    i = st.selectbox("PUMPING CHOICE (i):", [0, 1, 2, 3], key=f"{instance_id}_i", index=None)
    if i is not None:
        res = pm.check_non_regularity_proof(_GUIDED_W, _GUIDED_P, _GUIDED_PRED, max_i=max(4, i + 1))
        example = res.per_decomposition[0]
        pumped = example.decomposition.pump(i)
        st.markdown(f"For the first decomposition {example.decomposition.label()}: xy^{i}z = `{pumped}`")
        nm = st.selectbox("NON-MEMBERSHIP:",
                           [f"`{pumped}` has an unequal number of 0s and 1s, so it is not in 0^n1^n.",
                            f"`{pumped}` is definitely still in 0^n1^n."],
                           key=f"{instance_id}_nm", index=None)
        if st.button("Check", key=f"{instance_id}_check"):
            actually_broken = not _GUIDED_PRED(pumped)
            if actually_broken and nm.startswith(f"`{pumped}` has an unequal"):
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                case_file.record_arc8_pumping_experiment(_GUIDED_CASE.id, i, pumped, _GUIDED_PRED(pumped))
                st.success("Correct.")
            elif not actually_broken:
                st.info(f"i={i} happens not to break this particular decomposition - try a different i (e.g. 0 or 2).")
            else:
                st.warning("Reconsider the NON-MEMBERSHIP statement.")

    if is_complete(instance_id):
        st.caption("✓ Filled PUMPING CHOICE and NON-MEMBERSHIP correctly.")


# --- 8.3.6: guided - CONTRADICTION + CONCLUSION ------------------------------


def _render_guided_contradiction_conclusion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guidedcc")
    st.markdown("#### ✍️ Guided Proof: CONTRADICTION + CONCLUSION")
    c = st.selectbox("CONTRADICTION:",
                      ["This contradicts the Pumping Lemma's guarantee that xy^i z ∈ L for every i.",
                       "This confirms the Pumping Lemma."],
                      key=f"{instance_id}_c", index=None)
    concl = st.selectbox("CONCLUSION:", ["Therefore, 0^n1^n is not regular.", "Therefore, 0^n1^n is regular."],
                          key=f"{instance_id}_concl", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if c.startswith("This contradicts") and concl.startswith("Therefore, 0^n1^n is not"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the guided proof is complete.")
        else:
            st.warning("Reconsider both blocks.")

    if is_complete(instance_id):
        st.caption("✓ Filled CONTRADICTION and CONCLUSION correctly.")


# --- 8.3.7: assemble the full guided proof, concretely -----------------------

_GUIDED_SENTENCES = [
    "Assume, for contradiction, that 0^n1^n is regular.",
    "Then a pumping length p exists. Choose w = 0^p 1^p, which is in the language and has length >= p.",
    "For any decomposition w = xyz with |xy| <= p and |y| > 0, y consists only of 0s.",
    "This must hold for every such decomposition, not just one.",
    "Choose i = 0: removing y removes some 0s, leaving fewer 0s than 1s.",
    "So xy^0z is not in 0^n1^n.",
    "This contradicts the Pumping Lemma's guarantee that xy^i z ∈ L for every i.",
    "Therefore, 0^n1^n is not regular.",
]


def _render_guided_full_assembly(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guidedfull")
    st.markdown("#### 🧱 Assemble the Full Guided Proof")
    picks = [st.selectbox(f"Sentence {i + 1}:", _GUIDED_SENTENCES, key=f"{instance_id}_s{i}", index=None)
             for i in range(len(_GUIDED_SENTENCES))]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == _GUIDED_SENTENCES:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc8_claim(_GUIDED_CASE.id, "0^n1^n is not regular (Pumping Lemma, full proof assembled).")
            st.success("Correct - the complete guided proof is assembled.")
        else:
            st.warning("Reconsider the order - each sentence depends on the ones before it.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the complete guided proof for 0^n1^n.")


# --- 8.3.8: independent - choose a witness for the fresh language ------------


def _render_independent_choose_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "indepwitness")
    st.markdown("#### 🆕 A Fresh Language: 0^n1^n2^n")
    st.markdown(f"**{_FRESH_CASE.title}**: {pm.ARC8_LANGUAGES['zero_n_one_n_two_n'].description}. "
                f"You have not seen this one proven yet.")
    choice = st.radio(
        "Which witness correctly works for an arbitrary pumping length p?",
        ["w = 0^p 1^p 2^p", "w = 012", "w = 0^p 1^p (no 2s)"],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "w = 0^p 1^p 2^p":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc8_pumping_setup(_FRESH_CASE.id, _FRESH_P, _FRESH_W)
            st.success("Correct - this witness is in the language and scales with p.")
        else:
            st.warning("Reconsider - the witness must actually belong to the language and depend on p.")

    if is_complete(instance_id):
        st.caption("✓ Chose a valid witness for the fresh language.")


# --- 8.3.9: independent - assemble the full proof yourself -------------------


def _render_independent_full_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "indepfull")
    st.markdown("#### 🧱 Assemble Your Own Proof")
    st.markdown(f"w = `{_FRESH_W}`, p = {_FRESH_P}. Verify the full proof structure yourself.")
    sentences = [
        "Assume, for contradiction, that 0^n1^n2^n is regular.",
        f"Then a pumping length p exists. Choose w = 0^p 1^p 2^p = `{_FRESH_W}`, which is in the language and has length >= p.",
        "For any decomposition w = xyz with |xy| <= p and |y| > 0, y consists only of 0s (since |xy| <= p, the length of the 0-block).",
        "This must hold for every such decomposition, not just one.",
        "Choose i = 0: removing y removes some 0s, breaking the required equal counts of 0s, 1s, and 2s.",
        f"So xy^0z is not in 0^n1^n2^n.",
        "This contradicts the Pumping Lemma's guarantee that xy^i z ∈ L for every i.",
        "Therefore, 0^n1^n2^n is not regular.",
    ]
    picks = [st.selectbox(f"Sentence {i + 1}:", sentences, key=f"{instance_id}_s{i}", index=None)
             for i in range(len(sentences))]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == sentences:
            proof_check = pm.check_non_regularity_proof(_FRESH_W, _FRESH_P, _FRESH_PRED, max_i=4)
            if proof_check.all_broken:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                case_file.record_arc8_claim(_FRESH_CASE.id, "0^n1^n2^n is not regular (Pumping Lemma, independently proved).")
                st.success(f"Correct, and independently verified: all {proof_check.total_decompositions} "
                           "valid decompositions genuinely break under pumping.")
            else:
                st.error("The sentence order is right, but the underlying claim doesn't actually check out for this witness - "
                         "this should not happen for this language; please report it.")
        else:
            st.warning("Reconsider the order.")

    if is_complete(instance_id):
        st.caption("✓ Independently assembled and verified a correct non-regularity proof.")


# --- 8.3.10: Case File defense -----------------------------------------------


def _render_case_file_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    st.markdown("#### 🗂️ Case File: Defend Both Proofs")
    text = st.text_area("In your own words, why does the SAME proof strategy work for both 0^n1^n and 0^n1^n2^n?",
                          key=f"{instance_id}_defense", height=100)
    if st.button("Save defense", key=f"{instance_id}_save") and text.strip():
        case_file.record_arc8_claim(_FRESH_CASE.id, f"Transfer defense: {text.strip()}")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Saved.")

    if is_complete(instance_id):
        st.caption("✓ Defended the transferable proof strategy.")
    case_file.render_summary(_GUIDED_CASE.id)
    case_file.render_summary(_FRESH_CASE.id)
