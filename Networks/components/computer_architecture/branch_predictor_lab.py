"""Branch Predictor Lab: the Arc 9 engine for Experience 9.4 (and the
"Branch Predictor Lab" Sandbox tool).

    static_predictor_demo - always-taken / always-not-taken /
                             backward-taken-forward-not-taken against a
                             real outcome sequence; accuracy computed, not
                             asserted.
    two_bit_lab            - the flagship interaction: step one branch at
                              a time. The learner sees the CURRENT
                              predictor state, predicts what it will
                              output, THEN the real outcome is revealed,
                              THEN the state update is shown - never all
                              at once.
    branch_equation         - the branch CPI contribution formula, a real
                              numerical example, and a direct confrontation
                              of "95% accuracy = 5% perf loss" using two
                              predictors with different penalties.
    debug                   - a genuinely faulty two-bit trace (the state
                              update rule is broken); find the FIRST
                              divergent state, evidence-first.

    Arc 9 experience 9.4 (+ Sandbox "Branch Predictor Lab")
          v
    components.computer_architecture.performance_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.performance_model import (
    simulate_branch_predictor, predict_two_bit, update_two_bit, STATE_NAMES,
    compute_branch_cpi_contribution,
)

_NAMESPACE = "branchpred"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "two_bit_lab")
    renderer = {
        "static_predictor_demo": _render_static,
        "two_bit_lab": _render_two_bit,
        "branch_equation": _render_equation,
        "debug": _render_debug,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown branch_predictor_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_static(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎯 Static Prediction: Guess Without Ever Looking at History")
    key = f"{_NAMESPACE}_{instance_id}_static"
    outcomes = config.get("outcomes", [True, True, True, False, True, True, False, True, True, True])
    directions = config.get("directions", [True, True, True, False, True, True, False, True, True, True])

    predictor = st.selectbox("Predictor strategy", ["always_taken", "always_not_taken", "backward_taken_forward_not_taken"],
                              key=f"{key}_pred", format_func=lambda p: p.replace("_", " ").title())
    st.caption(f"Real outcome sequence: {' '.join('T' if o else 'N' for o in outcomes)} (T=taken, N=not taken)")
    if predictor != config.get("mode_default_predictor", "always_taken"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    result = simulate_branch_predictor(outcomes, predictor, directions=directions if predictor == "backward_taken_forward_not_taken" else None)
    st.metric("Accuracy", f"{result['accuracy']:.0%}", f"{result['mispredictions']} mispredictions / {len(outcomes)} branches")
    st.code(" ".join(("✓" if e["correct"] else "✗") for e in result["trace"]), language=None)
    guidance_panel.render_explanation(
        "A static predictor never looks at what actually happened before - it always predicts the same way for every "
        "branch of its kind, correct only by coincidence with this particular sequence's own bias."
    )


def _render_two_bit(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔮 Predict the Predictor, One Branch at a Time")
    key = f"{_NAMESPACE}_{instance_id}_twobit"
    outcomes = config.get("outcomes", [True, True, True, False, True, True, True, False, False, False])
    initial_state = config.get("initial_state", 1)

    idx = st.session_state.get(f"{key}_idx", 0)
    state = st.session_state.get(f"{key}_state", initial_state)

    if idx >= len(outcomes):
        st.success(f"✅ All {len(outcomes)} branches stepped through. Final state: {STATE_NAMES[state]} ({state}).")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if st.button("Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_idx"] = 0
            st.session_state[f"{key}_state"] = initial_state
            st.rerun()
        return

    st.progress(idx / len(outcomes), text=f"Branch {idx + 1} of {len(outcomes)}")
    st.markdown(f"**Current predictor state: `{state}` ({STATE_NAMES[state]})**")

    predicted_key = f"{key}_{idx}_predicted"
    guess = st.radio("What will THIS predictor output for the next branch?", ["Taken", "Not Taken"], index=None, key=f"{key}_{idx}_guess")
    if guess is not None and st.button("Reveal real outcome", key=f"{key}_{idx}_reveal"):
        st.session_state[predicted_key] = guess
        st.rerun()

    if st.session_state.get(predicted_key):
        real_prediction = predict_two_bit(state)
        real_prediction_label = "Taken" if real_prediction else "Not Taken"
        if st.session_state[predicted_key] == real_prediction_label:
            guidance_panel.render_success(f"Correct - state {state} ({STATE_NAMES[state]}) predicts {real_prediction_label}.")
        else:
            guidance_panel.render_think_again(f"State {state} ({STATE_NAMES[state]}) actually predicts {real_prediction_label}, not {st.session_state[predicted_key]}.")

        actual = outcomes[idx]
        st.markdown(f"**Real outcome: branch was {'TAKEN' if actual else 'NOT TAKEN'}**")
        mispredicted = real_prediction != actual
        if mispredicted:
            st.error("❌ Misprediction - the predicted path was wrong; the pipeline must flush and recover.")
        else:
            st.success("✅ Correctly predicted - no flush needed.")

        new_state = update_two_bit(state, actual)
        st.code(f"State update: {state} ({STATE_NAMES[state]}) -> {new_state} ({STATE_NAMES[new_state]}), one step toward the real outcome", language=None)

        prediction_still_same = mispredicted and predict_two_bit(state) == predict_two_bit(new_state)
        if prediction_still_same:
            guidance_panel.render_observation(
                f"Notice what just happened: this ONE unusual outcome moved the state ({state} → {new_state}), but the "
                f"PREDICTION itself didn't flip - it's still {real_prediction_label}. A one-bit predictor (which only "
                "ever remembers 'taken' or 'not-taken', with no notion of how confident it is) would have flipped its "
                "prediction immediately on this single miss. This predictor's second bit gives it a level of "
                "confidence to lose first - one anomaly weakens it, but doesn't reverse it outright."
            )
            why_key = f"{key}_hysteresis_why"
            if not st.session_state.get(f"{why_key}_answered"):
                why = st.radio(
                    "Why didn't this one unusual outcome immediately reverse the prediction?",
                    ["Because the predictor has two levels of confidence in each direction, not just one",
                     "Because this particular branch outcome was ignored",
                     "Because branches are always predicted not-taken by default"],
                    index=None, key=why_key,
                )
                if why is not None:
                    st.session_state[f"{why_key}_answered"] = True
                    if why.startswith("Because the predictor has two"):
                        guidance_panel.render_success("Correct - two bits means two levels of confidence (Strongly/Weakly) on each side, so a single miss only ever moves you from Strongly to Weakly, never straight across to the other prediction.")
                    else:
                        guidance_panel.render_think_again("The outcome was genuinely used (the state moved) and this predictor's default has nothing to do with it - the reason is that two bits encode two levels of confidence, so one miss only costs one level, not a full reversal.")

        if st.button("Next branch", key=f"{key}_{idx}_next"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{key}_idx"] = idx + 1
            st.session_state[f"{key}_state"] = new_state
            st.rerun()


def _render_equation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 What Does a Misprediction Actually Cost the CPU?")
    key = f"{_NAMESPACE}_{instance_id}_eq"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Branch frequency 20%, misprediction rate 10%, penalty 6 cycles. Predict the branch CPI contribution before revealing.",
            why="Prediction accuracy alone can't tell you the cost - the penalty (how many cycles a flush wastes) has to be multiplied in too.",
        )
    st.session_state[key] = True

    freq = config.get("branch_frequency", 0.20)
    mispred = config.get("misprediction_rate", 0.10)
    penalty = config.get("misprediction_penalty", 6)
    st.markdown(f"**Givens:** branch frequency = {freq:.0%}, misprediction rate = {mispred:.0%}, penalty = {penalty} cycles")

    guess = st.number_input("Predict the branch CPI contribution (cycles/instruction)", min_value=0.0, value=0.0, step=0.01, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        contrib = compute_branch_cpi_contribution(freq, mispred, penalty)
        st.markdown("**Branch CPI contribution = branch frequency × misprediction rate × misprediction penalty**")
        st.code(f"{freq} × {mispred} × {penalty} = {contrib:.3f} cycles/instruction", language=None)
        if abs(guess - contrib) < 0.005:
            guidance_panel.render_success(f"Correct: {contrib:.3f} cycles/instruction.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; the real contribution is {contrib:.3f} cycles/instruction.")

        st.divider()
        st.markdown("**The required misconception check: does 95% accuracy always beat 90% accuracy?**")
        pred_a = {"accuracy": 0.95, "penalty": 20}
        pred_b = {"accuracy": 0.90, "penalty": 2}
        contrib_a = compute_branch_cpi_contribution(freq, 1 - pred_a["accuracy"], pred_a["penalty"])
        contrib_b = compute_branch_cpi_contribution(freq, 1 - pred_b["accuracy"], pred_b["penalty"])
        which = st.radio("Predictor A: 95% accurate, 20-cycle penalty. Predictor B: 90% accurate, 2-cycle penalty. Which costs MORE per instruction?",
                          ["Predictor A (higher accuracy)", "Predictor B (lower accuracy)"], index=None, key=f"{key}_misconception")
        if which is not None:
            st.code(
                f"A: {freq} × {1-pred_a['accuracy']:.2f} × {pred_a['penalty']} = {contrib_a:.3f} cyc/instr\n"
                f"B: {freq} × {1-pred_b['accuracy']:.2f} × {pred_b['penalty']} = {contrib_b:.3f} cyc/instr",
                language=None,
            )
            worse = "Predictor A (higher accuracy)" if contrib_a > contrib_b else "Predictor B (lower accuracy)"
            if which == worse:
                guidance_panel.render_success(f"Correct - {worse} actually costs more, despite {'having the higher accuracy' if worse.startswith('Predictor A') else 'having lower accuracy'}.")
            else:
                guidance_panel.render_think_again(f"{worse} actually costs more per instruction - accuracy alone did not decide this.")
            guidance_panel.render_explanation(
                "Predictor A's higher accuracy is real, but its far larger penalty (a deeper pipeline typically means a "
                "bigger misprediction penalty) more than cancels it out. Accuracy and penalty must always be multiplied "
                "together - neither number alone determines the actual performance cost."
            )


_FAULT_LABEL = "wrong_direction_update"


def _faulty_two_bit_trace(outcomes: list[bool], initial_state: int) -> list[dict[str, Any]]:
    """A genuinely broken two-bit predictor: the update rule is reversed
    (moves AWAY from the real outcome instead of toward it) starting from
    the 3rd branch onward - built standalone, never inside the real model."""
    state = initial_state
    trace = []
    for idx, actual in enumerate(outcomes):
        prediction = predict_two_bit(state)
        state_before = state
        if idx < 2:
            state = update_two_bit(state, actual)
        else:
            state = update_two_bit(state, not actual)  # the injected fault
        trace.append({"index": idx, "state_before": state_before, "prediction": prediction, "actual": actual, "state_after": state})
    return trace


def _render_debug(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🩺 Diagnose a Broken Predictor")
    key = f"{_NAMESPACE}_{instance_id}_debug"
    outcomes = config.get("outcomes", [True, True, True, False, True, False, True])
    initial_state = config.get("initial_state", 1)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This trace comes from a predictor with a real bug in its update rule. Find the FIRST state transition "
            "that is wrong, using the real update rule as your evidence.",
            why="The two-bit update rule always moves exactly one step TOWARD the real outcome - any transition that moves away from it is the bug.",
        )
    st.session_state[key] = True

    faulty = _faulty_two_bit_trace(outcomes, initial_state)
    correct = simulate_branch_predictor(outcomes, "two_bit", initial_state=initial_state)["trace"]

    st.markdown("**The faulty trace**")
    for e in faulty:
        st.code(f"Branch {e['index']}: state {e['state_before']} ({STATE_NAMES[e['state_before']]}) -> actual={'T' if e['actual'] else 'N'} -> state {e['state_after']} ({STATE_NAMES[e['state_after']]})", language=None)

    guess = st.number_input("Which branch index (0-based) is the FIRST wrong transition?", min_value=0, max_value=len(outcomes) - 1, step=1, key=f"{key}_guess")
    if st.button("Check", key=f"{key}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        first_wrong = next((i for i in range(len(outcomes)) if faulty[i]["state_after"] != correct[i]["state_after"]), None)
        if guess == first_wrong:
            guidance_panel.render_success(
                f"Correct - branch {first_wrong}: actual was {'taken' if outcomes[first_wrong] else 'not taken'}, but the "
                f"state moved to {faulty[first_wrong]['state_after']} instead of the correct {correct[first_wrong]['state_after']} "
                "- the update moved AWAY from the outcome instead of toward it."
            )
        else:
            guidance_panel.render_think_again(f"The first genuinely wrong transition is at branch {first_wrong}, not {int(guess)}.")
