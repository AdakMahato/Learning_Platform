"""Polling Lab: the Arc 11 engine for Experience 11.3.

    busy_wait_demo    - a repeated check/not-ready timeline; predict
                        what the CPU is actually doing while it waits,
                        before "busy-waiting" is named.
    polling_state_machine - a REAL polling loop, stepped one check at a
                        time against a real controller.
    polling_numerical - 500 checks x 2 cycles x 2 GHz, fully derived.
    tradeoff_transfer - 5 checks vs. 5000 checks; predict which workload
                        benefits more from avoiding polling - the
                        tradeoff, not an absolute rule.

    Arc 11 experience 11.3
          v
    components.computer_architecture.io_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.io_model import (
    new_controller, issue_command, device_step, simulate_polling, polling_cpu_cost,
)

_NAMESPACE = "polling"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "polling_state_machine")
    renderer = {
        "busy_wait_demo": _render_busy_wait,
        "polling_state_machine": _render_state_machine,
        "polling_numerical": _render_numerical,
        "tradeoff_transfer": _render_tradeoff,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown polling_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_busy_wait(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔄 Check. Not Ready. Check. Not Ready. Check.")
    key = f"{_NAMESPACE}_{instance_id}_busywait"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "check status -> not ready -> check status -> not ready -> check status -> ... Predict what the CPU is "
            "actually doing during all of this, before any term is attached to it.",
            why="This repeated behavior has a real name and a real cost - both about to become precise.",
        )
    st.session_state[key] = True

    st.code("check status\n  -> not ready\ncheck status\n  -> not ready\ncheck status\n  -> not ready\n...", language=None)
    guess = st.radio(
        "What is the CPU doing during this repeated checking?",
        ["Nothing - the CPU is completely idle, consuming no resources", "It is actively executing instructions (status checks) over and over - this occupies real CPU cycles, even though no useful data is being produced yet"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("It is actively"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("Each status check is a real instruction the CPU executes - this is genuinely occupying CPU cycles, not idling for free.")
        st.markdown("**Polling** - the CPU repeatedly checks device state until a desired condition occurs.")
        st.markdown("**Busy-waiting** - CPU execution is occupied waiting rather than doing other useful work while the condition remains false.")
        guidance_panel.render_explanation(
            "This doesn't mean every polling implementation wastes 100% of the CPU forever - but the repeated status "
            "checks themselves are real, executed instructions with a real cost, which the next steps make precise."
        )


def _render_state_machine(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔂 Run a Real Polling Loop")
    key = f"{_NAMESPACE}_{instance_id}_sm"
    ticks_required = config.get("ticks_required", 4)
    if f"{key}_ctrl" not in st.session_state:
        ctrl = new_controller()
        issue_command(ctrl, "START", ticks_required=ticks_required)
        st.session_state[f"{key}_ctrl"] = ctrl
        st.session_state[f"{key}_checks"] = 0
    ctrl = st.session_state[f"{key}_ctrl"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through a real polling loop one check at a time - the device's real status, not a scripted animation.",
            why="Each 'Check status' click is a real status read against real controller state.",
        )
    st.session_state[key] = True

    st.code("START\n  |\nREAD STATUS\n  |\nREADY? --no--> (loop back)\n  | yes\n  v\nTRANSFER", language=None)
    st.markdown(f"**Checks so far:** {st.session_state[f'{key}_checks']} · **Current status:** `{ctrl['status']}`")

    if ctrl["status"] != "READY":
        if st.button("Check status", key=f"{key}_check"):
            st.session_state[f"{key}_checks"] += 1
            device_step(ctrl)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        st.success(f"✅ READY after {st.session_state[f'{key}_checks']} checks - transfer can proceed.")
        if st.button("Restart", key=f"{key}_restart"):
            ctrl2 = new_controller()
            issue_command(ctrl2, "START", ticks_required=ticks_required)
            st.session_state[f"{key}_ctrl"] = ctrl2
            st.session_state[f"{key}_checks"] = 0
            st.rerun()


def _render_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 What Does Polling Actually Cost?")
    key = f"{_NAMESPACE}_{instance_id}_num"
    checks = config.get("checks", 500)
    cycles_per_check = config.get("cycles_per_check", 2)
    clock_ghz = config.get("clock_ghz", 2.0)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Status-check cost = {cycles_per_check} cycles. Device becomes ready after {checks} checks. CPU = {clock_ghz} GHz. "
            "Predict the total polling CPU TIME before calculating.",
            why="Cycles and real time are different quantities - both need deriving.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict polling CPU time (ns):", min_value=0.0, step=10.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        cycles = polling_cpu_cost(checks, cycles_per_check)
        cycle_time_ns = 1 / clock_ghz  # ghz -> ns period directly (1/GHz = ns)
        time_ns = cycles * cycle_time_ns
        st.code(
            f"CPU polling cycles = {checks} x {cycles_per_check} = {cycles:.0f} cycles\n"
            f"cycle time = 1 / {clock_ghz} GHz = {cycle_time_ns:.2f} ns\n"
            f"polling CPU time = {cycles:.0f} x {cycle_time_ns:.2f} ns = {time_ns:.1f} ns",
            language=None,
        )
        if abs(guess - time_ns) < 5:
            guidance_panel.render_success(f"Correct: {time_ns:.1f} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's {time_ns:.1f} ns.")
        guidance_panel.render_explanation(
            "The architecture is simple, and this isn't automatically a bad outcome - but those cycles really were "
            "spent checking, not doing other useful work. Whether that matters depends on the workload, which the "
            "next task makes concrete."
        )


def _render_tradeoff(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Which Workload Actually Suffers From Polling?")
    key = f"{_NAMESPACE}_{instance_id}_tradeoff"
    cycles_per_check = config.get("cycles_per_check", 2)
    short_checks = config.get("short_checks", 5)
    long_checks = config.get("long_checks", 5000)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Workload A needs {short_checks} checks to become ready. Workload B needs {long_checks} checks. Predict "
            "which one benefits MORE from avoiding polling, before calculating both.",
            why="Polling isn't universally good or bad - its cost scales directly with how long the wait actually is.",
        )
    st.session_state[key] = True

    guess = st.radio("Which workload benefits more from avoiding polling?", [f"Workload A ({short_checks} checks)", f"Workload B ({long_checks} checks)", "Equally"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Compare both", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        cost_a = polling_cpu_cost(short_checks, cycles_per_check)
        cost_b = polling_cpu_cost(long_checks, cycles_per_check)
        st.code(f"Workload A: {short_checks} x {cycles_per_check} = {cost_a:.0f} cycles\nWorkload B: {long_checks} x {cycles_per_check} = {cost_b:.0f} cycles", language=None)
        actual = f"Workload B ({long_checks} checks)"
        if guess == actual:
            guidance_panel.render_success(f"Correct - Workload B pays {cost_b:.0f} cycles vs. A's {cost_a:.0f}.")
        else:
            guidance_panel.render_think_again(f"Workload B actually benefits more ({cost_b:.0f} vs {cost_a:.0f} cycles).")
        guidance_panel.render_explanation(
            "For a very short wait (Workload A), polling's cost is tiny - simple, predictable hardware, cheap "
            "checking overhead can make polling the SENSIBLE choice. For a long, unpredictable wait (Workload B), "
            "the same strategy becomes expensive. This is the same bottleneck reasoning Arc 9 built: cost scales "
            "with how often (or how long) the event actually happens - never an absolute 'polling is bad' rule."
        )


