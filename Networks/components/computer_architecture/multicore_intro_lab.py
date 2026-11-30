"""Multicore Intro Lab: the Arc 12 engine for Experience 12.1.

    workload_prediction     - what could a second execution engine
                            actually change, before "core" is named.
    core_concept            - define core; show Core 0 + Core 1.
    shared_memory_intro     - both cores reach the same logical memory.
    concurrency_vs_parallelism - one core (sequential) vs two cores
                            (concurrent/parallel), same tiny workload.
    ideal_speedup_numerical - 100M ops split over 2 cores -> 2x ideal,
                            explicitly framed as an upper-bound case.

    Arc 12 experience 12.1
          v
    components.computer_architecture.multicore_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.multicore_model import (
    split_work, compute_parallel_time, compute_speedup,
)

_NAMESPACE = "multicoreintro"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "workload_prediction")
    renderer = {
        "workload_prediction": _render_workload_prediction,
        "core_concept": _render_core_concept,
        "shared_memory_intro": _render_shared_memory,
        "concurrency_vs_parallelism": _render_concurrency_vs_parallelism,
        "ideal_speedup_numerical": _render_ideal_speedup,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown multicore_intro_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_workload_prediction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 What Could a Second Execution Engine Change?")
    key = f"{_NAMESPACE}_{instance_id}_predict"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The machine you've built so far has one CPU. Task A, Task B, Task C, and Task D all wait for it, one "
            "after another. Predict what actually changes if we add a second, independent execution engine.",
            why="Every mechanism you've studied so far assumed a single CPU. This is the first genuine departure from that.",
        )
    st.session_state[key] = True

    st.code("CPU 0\n  |\nMemory\n\nTask A -> Task B -> Task C -> Task D", language=None)
    guess = st.radio(
        "What could a second execution engine actually change?",
        ["Memory itself becomes twice as fast", "One task becomes exactly twice as fast", "Independent tasks can make progress at the same time", "Nothing changes - one CPU is one CPU"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("Independent tasks"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("A second execution engine doesn't speed up memory or any single task by itself - what it enables is independent tasks making progress at the same time.")
        guidance_panel.render_explanation(
            "A single task doesn't get faster just because a second engine exists. What changes is that INDEPENDENT "
            "tasks - ones that don't depend on each other - can now genuinely make progress simultaneously."
        )


def _render_core_concept(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🖥️🖥️ Introducing the Core")
    key = f"{_NAMESPACE}_{instance_id}_core"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.markdown("**Core** - an instruction-executing processing unit capable of making progress independently of another core.")
    st.code("Core 0\nCore 1", language=None)
    guidance_panel.render_explanation(
        "A multicore processor packages multiple cores into one chip; a multiprocessor system connects multiple "
        "such processing units more broadly. Both give you more than one independent execution stream."
    )


def _render_shared_memory(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔗 Both Cores, One Memory")
    key = f"{_NAMESPACE}_{instance_id}_shared"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.code("Core 0 --.\n         |-- shared memory\nCore 1 --'", language=None)
    st.markdown("**Shared-memory multiprocessor** - multiple cores that can each access the same logical memory space.")
    guidance_panel.render_explanation(
        "This single fact - both cores reaching the SAME memory - is what the rest of this arc is built on. It's "
        "also exactly what will let two cores interfere with each other, starting in the next experience."
    )


def _render_concurrency_vs_parallelism(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏩ Concurrency vs. Parallelism")
    key = f"{_NAMESPACE}_{instance_id}_cvp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "One core running A then B: A -> B. Two cores, one running A and the other running B at the same time. "
            "Predict what's genuinely different about the second case.",
            why="These two words get used interchangeably in casual speech, but they name different things.",
        )
    st.session_state[key] = True

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**One core**")
        st.code("A -> B", language=None)
    with c2:
        st.markdown("**Two cores**")
        st.code("Core 0: A\nCore 1: B", language=None)

    guess = st.radio(
        "What's genuinely different about the two-core case?",
        ["Nothing - both eventually finish A and B", "A and B can now actually execute at the same physical moment, on separate processing resources"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("A and B can now"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("With two separate cores, A and B can genuinely execute simultaneously - not merely be interleaved on one engine.")
        st.markdown(
            "**Concurrency** - multiple execution streams can make progress, with some ordering or interleaving "
            "(possibly on a single core, taking turns).\n\n"
            "**Parallelism** - multiple execution streams actually execute simultaneously, on multiple processing resources."
        )
        guidance_panel.render_explanation(
            "Concurrency is about structure (multiple streams of progress); parallelism is about genuinely "
            "simultaneous execution. Two cores make real parallelism possible - but as you'll see starting next "
            "experience, it's not automatic and it's not free of new problems."
        )


def _render_ideal_speedup(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 The Ideal Case: Splitting the Work in Half")
    key = f"{_NAMESPACE}_{instance_id}_speedup"
    total_ops = config.get("total_ops", 100_000_000)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{total_ops:,} operations, perfectly divisible, split evenly across 2 cores. Predict the ideal speedup "
            "over running them all on one core, BEFORE calculating.",
            why="This is the best case the hardware can offer - worth pinning down precisely before anything complicates it.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the ideal speedup (e.g. 2 for 2x):", min_value=0.0, step=0.5, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        per_core = split_work(total_ops, 2)
        serial_time = total_ops
        parallel_time = compute_parallel_time(per_core)
        speedup = compute_speedup(serial_time, parallel_time)
        st.code(
            f"Single core: {total_ops:,} units\n"
            f"Two cores, perfect split: {per_core[0]:,.0f} units each -> completion time = {parallel_time:,.0f} units\n"
            f"speedup = {serial_time:,.0f} / {parallel_time:,.0f} = {speedup:.1f}x",
            language=None,
        )
        if abs(guess - speedup) < 0.1:
            guidance_panel.render_success(f"Correct: {speedup:.1f}x.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}x; the ideal case gives {speedup:.1f}x.")
        guidance_panel.render_explanation(
            "You already learned in Arc 9 that changing the hardware does not guarantee proportional performance. "
            "This 2x is an IDEAL, upper-bound-like teaching case - not a promise about real workloads. Finding out "
            "why real workloads fall short of this is exactly where this arc is headed."
        )
        st.caption("If both cores can reach the same memory, how do they actually communicate with one another?")
