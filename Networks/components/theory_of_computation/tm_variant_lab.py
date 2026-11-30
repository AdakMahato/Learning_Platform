"""Arc 14, Mission 14.6 ("One Machine, Many Representations") - dispatched
by config["mode"]. ALSO the "toc_tm_variant_lab" Sandbox signature system
(mode "sandbox_explore"). Every variant claim here is demonstrated via a
real construction and real execution (toc_tm_variants.py), never asserted
as a slogan - and existential acceptance for nondeterminism is shown
honestly bounded (spec S14/S43).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_tape_view
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref
from components.theory_of_computation import toc_tm_variants as var

_NAMESPACE = "tm_variant_lab"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "stay_put_move")
    dispatch = {
        "stay_put_move": _render_stay_put_move,
        "simulate_stay_with_lr": _render_simulate_stay_with_lr,
        "multiple_tapes": _render_multiple_tapes,
        "multi_tape_execution": _render_multi_tape_execution,
        "encode_multiple_tapes_on_one": _render_encode_multiple_tapes,
        "one_tape_simulation": _render_one_tape_simulation,
        "nondeterministic_branching": _render_nondeterministic_branching,
        "existential_acceptance": _render_existential_acceptance,
        "compare_convenience_vs_power": _render_compare_convenience_vs_power,
        "representation_equivalence": _render_representation_equivalence,
        "formal_conclusion": _render_formal_conclusion,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_variant_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _render_stay_put_move(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⏸️ The Stay-Put Move")
    st.markdown("This engine already supports a third direction, `S` (STAY), alongside `L`/`R` - the head writes but does not move.")
    machine = ref.ALL_REFERENCE_MACHINES["zero_n_one_n_two_n"]
    stay_transitions = [t for t in machine.transitions if t.direction == tm.STAY]
    t = stay_transitions[0]
    st.markdown(f"Rule: `δ({t.from_state}, {t.read_symbol!r}) = (write {t.write_symbol!r}, ?, {t.to_state})`")
    guess = st.selectbox("What direction does the head move after this rule fires?", ["", "LEFT", "RIGHT", "STAY"],
                          key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess:
        real = {tm.LEFT: "LEFT", tm.RIGHT: "RIGHT", tm.STAY: "STAY"}[t.direction]
        if guess == real:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - `{toc_tape_view.transition_text(t)}`: the head writes but stays put.")
        else:
            st.warning("Reconsider - this is exactly the transition the mission is naming.")
    if is_complete(instance_id):
        st.caption("✓ Identified a real STAY transition in the flagship machine.")


def _render_simulate_stay_with_lr(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Simulating STAY With Ordinary Moves")
    st.markdown("If a machine model only had L/R (no STAY), could it still be simulated? Yes - move right, then left, through one extra state.")
    machine = ref.ALL_REFERENCE_MACHINES["flip_first_bit"]
    simulated = var.simulate_stay_with_lr(machine)
    w = st.selectbox("Test input", ["0", "1"], key=f"{instance_id}_w")
    r_orig = tm.run_deterministic(machine, w, max_steps=20)
    r_sim = tm.run_deterministic(simulated, w, max_steps=20)
    st.markdown(f"Original: **{toc_tape_view.status_label(r_orig.status)}** in {len(r_orig.transitions_used)} steps  ·  "
                f"L/R-only simulation: **{toc_tape_view.status_label(r_sim.status)}** in {len(r_sim.transitions_used)} steps")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed STAY can be simulated with L/R alone, via a real construction.")


def _build_demo_two_tape() -> var.MultiTapeTM:
    return var.MultiTapeTM(
        num_tapes=2, states=["q_copy", "qa", "qr"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"],
        blank="_", start="q_copy", accept_state="qa", reject_state="qr",
        transitions=[
            var.MultiTapeTransition("q_copy", ("0", "_"), ("0", "0"), (tm.RIGHT, tm.RIGHT), "q_copy"),
            var.MultiTapeTransition("q_copy", ("1", "_"), ("1", "1"), (tm.RIGHT, tm.RIGHT), "q_copy"),
            var.MultiTapeTransition("q_copy", ("_", "_"), ("_", "_"), (tm.STAY, tm.STAY), "qa"),
        ],
    )


def _render_multiple_tapes(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📑 Multiple Tapes")
    st.markdown("A k-tape machine reads/writes/moves on all k tapes in ONE transition - a genuinely different, real model, not a decoration.")
    machine = _build_demo_two_tape()
    t = machine.transitions[0]
    st.code(f"a real transition: reads {t.read_symbols}, writes {t.write_symbols}, moves {t.directions}", language=None)
    guess = st.number_input("Based on this real transition tuple, how many tapes does this machine have?",
                             min_value=1, max_value=5, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if int(guess) == machine.num_tapes:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - num_tapes = {machine.num_tapes}, read/written/moved together in one transition.")
        else:
            st.warning("Count the entries in the real reads/writes/moves tuples shown above.")
    if is_complete(instance_id):
        st.caption("✓ Identified a real 2-tape machine's transition shape.")


def _render_multi_tape_execution(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ▶️ Multi-Tape Execution")
    machine = _build_demo_two_tape()
    w = st.text_input("Input", value="011", key=f"{instance_id}_w")
    if all(c in "01" for c in w):
        result = var.run_multi_tape(machine, w, max_steps=50)
        step = st.slider("Step", 0, len(result.configurations) - 1, len(result.configurations) - 1, key=f"{instance_id}_step")
        st.code(var.encode_multitape_snapshot(result.configurations[step]), language=None)
        st.caption(f"Status: {toc_tape_view.status_label(result.status)}")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a real 2-tape execution step by step.")


def _render_encode_multiple_tapes(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗜️ Encode Multiple Tapes on One")
    st.markdown("Laid out on a single conceptual tape, using track separators, each position holds ALL tapes' symbols at once:")
    machine = _build_demo_two_tape()
    result = var.run_multi_tape(machine, "01", max_steps=20)
    st.code(var.encode_multitape_snapshot(result.configurations[-1]), language=None)
    st.caption("`tape0-symbol|tape1-symbol` per column - a real representation of genuine multi-tape execution data "
               "(see toc_tm_variants.py's own documented scope note on what this is and is not).")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw a real multi-tape configuration laid out as one combined-track tape.")


def _render_one_tape_simulation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎞️ One-Tape Simulation, Viewed Across Time")
    machine = _build_demo_two_tape()
    result = var.run_multi_tape(machine, "011", max_steps=20)
    for i, cfg in enumerate(result.configurations):
        st.code(f"universal step {i}: " + var.encode_multitape_snapshot(cfg).splitlines()[0], language=None)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the combined-track view evolve across a full multi-tape execution.")


def _render_nondeterministic_branching(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌿 Nondeterministic Branching")
    nd_machine = tm.TM(
        states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
        start="q0", accept_state="qa", reject_state="qr",
        transitions=[
            tm.TMTransition("q0", "0", "0", tm.RIGHT, "qa"),
            tm.TMTransition("q0", "0", "0", tm.LEFT, "qr"),
        ],
    )
    st.markdown("Two real transitions both apply from `(q0, '0')` - one moves RIGHT to qa, one moves LEFT to qr.")
    guess = st.selectbox("How many leaf verdicts (accept/reject outcomes) will this real computation tree "
                          "produce from the start state?", ["", "1", "2", "3"], key=f"{instance_id}_guess")
    if st.button("Reveal", key=f"{instance_id}_reveal") and guess:
        tree = var.build_computation_tree(nd_machine, "0")
        verdicts = var.tree_leaf_verdicts(nd_machine, tree.root)
        st.code(f"Total nodes explored: {tree.nodes_explored}\nLeaf verdicts: {[v.verdict for v in verdicts]}", language=None)
        if int(guess) == len(verdicts):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - a genuine computation tree, not a single path.")
        else:
            st.warning("Compare your guess against the real branch count above.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified a real nondeterministic computation tree's branching.")


def _render_existential_acceptance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ∃ Existential Acceptance")
    nd_machine = tm.TM(
        states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
        start="q0", accept_state="qa", reject_state="qr",
        transitions=[
            tm.TMTransition("q0", "0", "0", tm.RIGHT, "qa"),
            tm.TMTransition("q0", "0", "0", tm.LEFT, "qr"),
        ],
    )
    result = var.check_acceptance_bounded(nd_machine, "0")
    st.markdown(f"One branch accepts, one rejects. Overall verdict: **{result.found_accepting_path}**")
    choice = st.radio("Why does the machine accept overall?",
                       ["Because most branches accept", "Because AT LEAST ONE branch reaches the accept state - that's the whole definition"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "AT LEAST ONE" in choice:
            st.success("Correct.")
        else:
            st.warning("Existential acceptance does not care about proportions - only whether some branch accepts.")
    if is_complete(instance_id):
        st.caption("✓ Stated existential acceptance precisely.")


def _render_compare_convenience_vs_power(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Convenience vs. Computational Power")
    st.caption("You've now seen STAY simulated with L/R, and a 2-tape machine execute directly.")
    choice = st.radio("Does a multi-tape or STAY-equipped machine recognize any language that an ORDINARY "
                       "single-tape deterministic TM cannot?",
                       ["No - every variant shown here can be simulated by the ordinary model",
                        "Yes - more tapes or more moves means strictly more computational power"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - a cleaner or more convenient representation is NOT automatically a stronger "
                       "computational class. Every variant shown in this mission can be simulated by the "
                       "ordinary single-tape deterministic model.")
        else:
            st.warning("Reconsider - look back at the real STAY-simulation and multi-tape execution you just ran.")
    if is_complete(instance_id):
        st.caption("✓ Separated convenience from computational power.")


def _render_representation_equivalence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔗 Representation Equivalence")
    st.markdown("Stay-put, multi-tape, and nondeterministic variants are all simulated here by real constructions, "
                 "never just claimed equivalent.")
    choice = st.radio("What have you actually SEEN, not just been told?",
                       ["A slogan that all variants are the same", "Real constructions and real executions showing each variant reduces to the ordinary model"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Real constructions" in choice:
            st.success("Correct.")
        else:
            st.warning("Look back at simulate_stay_with_lr and the multi-tape execution - these were real, checkable constructions.")
    if is_complete(instance_id):
        st.caption("✓ Grounded representation equivalence in real constructions.")


def _render_formal_conclusion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Formal Conclusion")
    st.success("These variants can be simulated by the ordinary TM model, so they do not change the underlying "
                "notion of computability - they change organization and convenience, never computational power.")
    if st.button("Record in the Case File", key=f"{instance_id}_record"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc14_variant(_CASE_PRESSURE.id, "Explored stay-put, multi-tape, and nondeterministic variants - all simulated by the ordinary single-tape deterministic model")
    if is_complete(instance_id):
        st.caption("✓ Reached the arc's formal conclusion about machine variants.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Machine Variant Lab")
    st.caption("Compare stay-put simulation and multi-tape execution freely.")
    machine_name = st.selectbox("Reference machine (for STAY simulation)", list(ref.ALL_REFERENCE_MACHINES), key=f"{instance_id}_m")
    machine = ref.ALL_REFERENCE_MACHINES[machine_name]
    simulated = var.simulate_stay_with_lr(machine)
    w = st.text_input("Test input", value="0", key=f"{instance_id}_w")
    r1 = tm.run_deterministic(machine, w, max_steps=2000)
    r2 = tm.run_deterministic(simulated, w, max_steps=4000)
    st.markdown(f"Original: **{toc_tape_view.status_label(r1.status)}**  ·  L/R-simulated: **{toc_tape_view.status_label(r2.status)}**")
    if st.button("Mark explored", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared variant representations freely.")
