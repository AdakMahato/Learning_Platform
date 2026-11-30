"""Arc 8, Mission 8.2 ("Who Chooses What?") - dispatched by config["mode"].

The Quantifier Tracker: first the Pumping Lemma's OWN quantifier order
(theorem-side - nobody but the theorem controls p, the theorem guarantees
the decomposition), then the adversarial role-reversal of USING the lemma
to disprove regularity (disprover-side - the disprover controls w and i,
but must survive EVERY valid decomposition, not choose one). Every
ordering/role check is validated structurally against
toc_pumping_model.PUMPING_LEMMA_QUANTIFIERS / NON_REGULARITY_GAME_STEPS -
never free-text grading.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_finite_memory_model as fm
from components.theory_of_computation import toc_pumping_model as pm

_NAMESPACE = "quantifier_tracker"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_CASE = fm.CASE_ZERO_N_ONE_N
_PRED = fm.zero_n_one_n
_P = 4
_WITNESS = "0000" * 1 + "1111"  # 0^4 1^4, |w| = 8 >= p = 4


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "order_the_theorem")
    dispatch = {
        "order_the_theorem": _render_order_the_theorem,
        "who_controls_theorem": _render_who_controls_theorem,
        "role_reversal_intro": _render_role_reversal_intro,
        "order_the_game": _render_order_the_game,
        "who_controls_game": _render_who_controls_game,
        "choose_p_misconception": _render_choose_p_misconception,
        "choose_w_practice": _render_choose_w_practice,
        "handle_all_decompositions": _render_handle_all_decompositions,
        "why_not_pick_one": _render_why_not_pick_one,
        "choose_i_for_each": _render_choose_i_for_each,
        "contradiction_statement": _render_contradiction_statement,
        "first_claim_record": _render_first_claim_record,
        "reflect_transfer": _render_reflect_transfer,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown quantifier_tracker mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 8")
    renderer(config)


# --- 8.2.1: order the theorem's own quantifiers ------------------------------


def _render_order_the_theorem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "ordertheorem")
    st.markdown("#### 🧩 Order the Theorem")
    st.markdown("Arrange the Pumping Lemma's own quantifier structure in the correct logical order.")
    options = [q.description for q in pm.PUMPING_LEMMA_QUANTIFIERS]
    picks = [st.selectbox(f"Step {i + 1}:", options, key=f"{instance_id}_s{i}", index=None) for i in range(len(options))]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == options:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the exact quantifier structure of the Pumping Lemma.")
        else:
            st.warning("Reconsider the order - each quantifier's scope depends on the ones stated before it.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the theorem's own quantifier order.")


# --- 8.2.2: who controls each choice (theorem side) --------------------------


def _render_who_controls_theorem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "controltheorem")
    st.markdown("#### 🎯 Who Controls Each Choice? (Theorem Side)")
    st.markdown("In the theorem's OWN statement, who determines the value of each quantity?")
    q_p = st.radio("p (the pumping length):",
                    ["We get to choose p to be whatever is convenient.",
                     "The theorem guarantees SOME p exists, but we don't control its value."],
                    key=f"{instance_id}_p", index=None)
    q_w = st.radio("w (the string):",
                    ["ANY string in L with |w| >= p must work - we don't get to restrict which one.",
                     "We pick one specific favorite string w."],
                    key=f"{instance_id}_w", index=None)
    q_xyz = st.radio("x, y, z (the decomposition):",
                      ["The theorem guarantees SOME decomposition exists satisfying the constraints.",
                       "We construct x, y, z by hand however we like."],
                      key=f"{instance_id}_xyz", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        correct = (
            q_p == "The theorem guarantees SOME p exists, but we don't control its value."
            and q_w == "ANY string in L with |w| >= p must work - we don't get to restrict which one."
            and q_xyz == "The theorem guarantees SOME decomposition exists satisfying the constraints."
        )
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - in the theorem's own statement, we control nothing; the theorem asserts existence for us.")
        else:
            st.warning("Reconsider - in the FORWARD statement of the theorem, every quantity is guaranteed by the theorem, not chosen by us.")

    if is_complete(instance_id):
        st.caption("✓ Identified who controls each quantity in the theorem's own statement.")


# --- 8.2.3: role reversal intro ----------------------------------------------


def _render_role_reversal_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reversal")
    st.markdown("#### 🔄 Flipping the Lemma Around")
    st.markdown(
        "The Pumping Lemma is a statement that is TRUE of every regular language. "
        "So if we can find a language where the statement FAILS - no matter how p, w, or the decomposition "
        "are chosen - that language cannot be regular. This flips who is 'in control': "
        "we (the disprover) now get to choose w and i strategically, but p and the decomposition become "
        "adversarial - we must survive ANY value the theorem could have handed us."
    )
    ack = st.checkbox("I understand: disproving regularity means surviving every possible p, decomposition, "
                       "not just one convenient case.", key=f"{instance_id}_ack")
    if ack:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Understood the role reversal.")


# --- 8.2.4: order the disprover's game ---------------------------------------


def _render_order_the_game(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "ordergame")
    st.markdown("#### 🧩 Order the Disproof")
    options = [q.description for q in pm.NON_REGULARITY_GAME_STEPS]
    picks = [st.selectbox(f"Step {i + 1}:", options, key=f"{instance_id}_s{i}", index=None) for i in range(len(options))]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == options:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the structure every Pumping-Lemma non-regularity proof follows.")
        else:
            st.warning("Reconsider the order - you must assume regularity before anything else, and reach the contradiction last.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the disproof's own step order.")


# --- 8.2.5: who controls each choice (game side) -----------------------------


def _render_who_controls_game(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "controlgame")
    st.markdown("#### 🎯 Who Controls Each Choice? (Disproof Side)")
    q_p = st.radio("p:", ["Given to us - arbitrary, not ours to pick.", "We pick p to be convenient."],
                    key=f"{instance_id}_p", index=None)
    q_w = st.radio("w:", ["We choose w strategically, once p is known to exist.", "w is handed to us."],
                    key=f"{instance_id}_w", index=None)
    q_xyz = st.radio("x, y, z:", ["We must handle EVERY valid decomposition - it is effectively adversarial.",
                                    "We pick our favorite decomposition."],
                      key=f"{instance_id}_xyz", index=None)
    q_i = st.radio("i:", ["We choose i strategically to break membership.", "i is handed to us."],
                    key=f"{instance_id}_i", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        correct = (
            q_p == "Given to us - arbitrary, not ours to pick."
            and q_w == "We choose w strategically, once p is known to exist."
            and q_xyz == "We must handle EVERY valid decomposition - it is effectively adversarial."
            and q_i == "We choose i strategically to break membership."
        )
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - exactly this control pattern is what makes a Pumping-Lemma disproof valid.")
        else:
            st.warning("Reconsider each row - p and the decomposition are NOT ours to choose; w and i ARE.")

    if is_complete(instance_id):
        st.caption("✓ Identified who controls each quantity in the disproof.")


# --- 8.2.6: misconception - can we pick p? -----------------------------------


def _render_choose_p_misconception(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "misconceptionp")
    st.markdown("#### ⚠️ Misconception Check")
    choice = st.radio(
        "Can the disprover pick p to be a specific convenient number, like p = 3?",
        ["Yes, we choose whatever p makes the proof easiest.",
         "No - p is guaranteed to exist by the theorem, but its actual value is arbitrary and out of our control; "
         "the proof must work no matter what p turns out to be."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - a valid proof reasons about an arbitrary p, often via a witness w whose length depends on p (e.g. w = 0^p 1^p).")
        else:
            st.warning("Reconsider - if we could pick p, the proof would only work for one specific machine size, not every regular-language claim.")

    if is_complete(instance_id):
        st.caption("✓ Correctly rejected 'we can choose p' as a misconception.")


# --- 8.2.7: choose w in practice ----------------------------------------------


def _render_choose_w_practice(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "choosew")
    st.markdown("#### ✍️ Choose a Witness")
    st.markdown(f"Target language: {_CASE.title} (0^n1^n). Since p is arbitrary, w must be defined "
                "IN TERMS OF p, and must satisfy w ∈ L and |w| >= p.")
    choice = st.radio(
        "Which choice of w correctly works for an ARBITRARY p?",
        ["w = \"01\" (fixed, does not depend on p)",
         "w = 0^p 1^p (length 2p, always in L, always at least p long)",
         "w = 0^p (not even in the language, since it has no 1s)"],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("w = 0^p 1^p"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - w = 0^p 1^p is in the language and its length (2p) always exceeds p, for every p.")
        else:
            st.warning("Reconsider - w must depend on p and must actually belong to the language.")

    if is_complete(instance_id):
        st.caption("✓ Chose a witness that genuinely works for an arbitrary p.")


# --- 8.2.8: handle all decompositions (concrete p=4) -------------------------


def _render_handle_all_decompositions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "alldecomp")
    st.markdown("#### 🔬 Handle Every Valid Decomposition")
    st.markdown(f"Concretely, with p = {_P}: w = `{_WITNESS}`.")
    decomps = pm.all_valid_decompositions(_WITNESS, _P)
    st.markdown(f"There are **{len(decomps)}** valid decompositions satisfying |xy| <= {_P} and |y| > 0:")
    for d in decomps:
        st.code(d.label(), language=None)
    choice = st.radio(
        "What do ALL of these decompositions have in common?",
        ["Every one of them places y entirely inside the block of 0s (since |xy| <= p = the length of the 0-block).",
         "Nothing - they are all completely different from each other.",
         "Some of them place y inside the 1-block instead."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Every one of them places y entirely"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is exactly why this witness works: the |xy|<=p constraint FORCES y to consist only of 0s.")
        else:
            st.warning("Look again at every listed decomposition's y value.")

    if is_complete(instance_id):
        st.caption("✓ Recognized the shared structure forced across every valid decomposition.")


# --- 8.2.9: why not pick just one --------------------------------------------


def _render_why_not_pick_one(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whynotone")
    st.markdown("#### ⚠️ Misconception Check")
    choice = st.radio(
        "You found ONE decomposition that breaks under pumping. Is the non-regularity proof already done?",
        ["Yes, one broken decomposition is enough.",
         "No - a valid proof must show EVERY valid decomposition breaks, since the theorem only promises "
         "the EXISTENCE of some decomposition; a single failure doesn't rule out a different one working."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the single most common Pumping Lemma proof error, and you just avoided it.")
        else:
            st.warning("Reconsider: the theorem says SOME decomposition satisfies the properties - "
                       "disproving regularity means ruling out ALL of them.")

    if is_complete(instance_id):
        st.caption("✓ Rejected the 'one broken decomposition is enough' misconception.")


# --- 8.2.10: choose i for each decomposition ---------------------------------


def _render_choose_i_for_each(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "chooseidecomp")
    st.markdown("#### 🔢 Choose i to Break Each Decomposition")
    decomps = pm.all_valid_decompositions(_WITNESS, _P)[:3]
    st.markdown("For each decomposition below, choose an i that pumps it OUT of the language (0^n1^n).")
    picks = []
    for idx, d in enumerate(decomps):
        st.markdown(f"**{d.label()}**")
        i = st.selectbox(f"i for decomposition {idx + 1}:", [0, 1, 2, 3], key=f"{instance_id}_i{idx}", index=None)
        picks.append(i)
    if st.button("Check all", key=f"{instance_id}_check"):
        if None in picks:
            st.warning("Choose an i for every decomposition.")
        else:
            results = [not _PRED(d.pump(i)) for d, i in zip(decomps, picks)]
            if all(results):
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.success("All chosen values of i successfully break membership - every decomposition falls.")
            else:
                st.warning("At least one chosen i still leaves the pumped string in the language - try i=0 or i=2.")
                for d, i, ok in zip(decomps, picks, results):
                    if not ok:
                        st.caption(f"{d.label()}, i={i}: `{d.pump(i)}` is still in the language.")

    if is_complete(instance_id):
        st.caption("✓ Found a breaking i for every tested decomposition.")


# --- 8.2.11: construct the contradiction sentence ----------------------------


def _render_contradiction_statement(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "contradiction")
    st.markdown("#### 🧱 State the Contradiction")
    templates = [
        "xy^i z is in L for every i, by the Pumping Lemma.",
        "xy^i z is NOT in L for our chosen i, by direct computation.",
        "These two facts contradict each other.",
        "Therefore, the assumption that L is regular must be false.",
    ]
    picks = [st.selectbox(f"Sentence {i + 1}:", templates, key=f"{instance_id}_s{i}", index=None) for i in range(len(templates))]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == templates:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the contradiction that closes every Pumping Lemma disproof.")
        else:
            st.warning("Reconsider the order - state what the theorem guarantees before stating what you found, then conclude.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the closing contradiction correctly.")


# --- 8.2.12: record the first claim ------------------------------------------


def _render_first_claim_record(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recordclaim")
    st.markdown("#### 🗂️ Case File: Record the Claim")
    if st.button("Record claim: 0^n1^n is not regular", key=f"{instance_id}_record"):
        case_file.record_arc8_claim(_CASE.id, "0^n1^n is not regular (Pumping Lemma).")
        case_file.set_arc8_proof_strategy(_CASE.id, "Pumping Lemma", theorem_used="Pumping Lemma for Regular Languages")
        case_file.record_arc8_quantifier_plan(_CASE.id, [q.id for q in pm.NON_REGULARITY_GAME_STEPS])
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")

    if is_complete(instance_id):
        st.caption("✓ Case File updated with the claim and quantifier plan.")
    case_file.render_summary(_CASE.id)


# --- 8.2.13: reflect and transfer --------------------------------------------


def _render_reflect_transfer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reflect")
    st.markdown("#### 🔁 Reflect and Transfer")
    st.text_area(
        "For a DIFFERENT non-regular language, what would need to change in this argument, and what would stay the same?",
        key=f"{instance_id}_reflection", height=100,
    )
    if st.button("Save reflection", key=f"{instance_id}_save"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Saved. Next: build this argument yourself with the Proof Builder, on a language you haven't seen proven.")

    if is_complete(instance_id):
        st.caption("✓ Reflected on transferring this argument structure.")
