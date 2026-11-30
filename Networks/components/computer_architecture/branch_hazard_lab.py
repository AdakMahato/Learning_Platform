"""Branch Hazard Lab: the Arc 6 engine for Experience 6.6.

    flush_demo         - a real BEQ, run both not-taken and taken, so the
                        learner watches wrong-path instructions enter the
                        pipeline and then get discarded - before "control
                        hazard" or "flush" are named.
    branch_penalty_calc - branch frequency x taken rate x penalty, fully
                        guided, folded into CPI_effective.
    structural_hazard   - a shared-memory conflict between IF and a
                        LOAD/STORE's MEM access, toggle shared vs.
                        separate memories and watch the real stall appear
                        or disappear.

TECHNOLOGY NOTE: reuses pipeline_model.render_timeline_html throughout -
see its own docstring for the technology evaluation.

    Arc 6 experience 6.6
          v
    components.computer_architecture.pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import (
    simulate_pipeline, render_timeline_html, branch_contribution, effective_cpi,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "flush_demo")
    renderer = {
        "flush_demo": _render_flush,
        "branch_penalty_calc": _render_penalty,
        "structural_hazard": _render_structural,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown branch_hazard_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "branchhazard")


def _render_flush(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚧 What Happens When the Next Instruction Is Wrong?")
    key = f"branchhazard_{instance_id}_flush"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "I1: CMP, I2: BEQ TARGET. By the time BEQ's own EX stage finally resolves whether the branch is taken, the pipeline has already "
            "fetched TWO more instructions after it, assuming it would just fall through. Predict what happens to those two if the branch turns "
            "out to actually be taken.",
            why="This pipeline doesn't try to guess branches - it just keeps fetching sequentially and hopes for the best, until the branch resolves.",
        )
    st.session_state[key] = True

    program = {100: "CMP R1, R2", 101: "BEQ #98", 102: "ADD R2, R2, R2", 103: "SUB R3, R3, R3", 200: "AND R4, R4, R4"}
    st.code("100 CMP R1, R2\n101 BEQ #98      (targets address 200)\n102 ADD R2, R2, R2\n103 SUB R3, R3, R3\n...\n200 AND R4, R4, R4", language=None)

    prediction = st.radio(
        "If R1 equals R2 (branch IS taken), what happens to the ADD and SUB instructions at 102/103 that were already fetched?",
        ["They complete normally - they were already in the pipeline", "They are discarded (flushed) before they can change any real state, and PC redirects to address 200"],
        key=f"{key}_predict", index=None,
    )

    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "branchhazard")
        taken_schedule = simulate_pipeline(program, 100, forwarding=True, registers={1: 5, 2: 5})
        not_taken_schedule = simulate_pipeline(program, 100, forwarding=True, registers={1: 5, 2: 9})
        st.markdown("**Branch TAKEN (R1 == R2)**")
        st.markdown(render_timeline_html(taken_schedule), unsafe_allow_html=True)
        st.markdown("**Branch NOT TAKEN (R1 != R2), same program**")
        st.markdown(render_timeline_html(not_taken_schedule), unsafe_allow_html=True)

        if prediction.startswith("They are discarded"):
            guidance_panel.render_success(
                "Correct. Look at the TAKEN trace: ADD and SUB really did enter IF and ID - real hardware time was spent on them - but the moment "
                "BEQ resolves, both are marked FLUSH and never reach MEM or WB. They never change a single register."
            )
        else:
            guidance_panel.render_think_again(
                "Look at the TAKEN trace above - ADD and SUB are marked FLUSH. They entered the pipeline, but the instant the branch resolves as "
                "taken, they're discarded before either one can write anything."
            )
        st.markdown("**Naming it**")
        st.markdown(
            "- The uncertainty itself - not knowing which instruction should really come next until BEQ resolves - is a **control hazard**. "
            "It's not an arithmetic failure; the ALU works perfectly. The problem is purely about WHICH instruction is even correct to run next.\n"
            "- ADD and SUB, once fetched down the wrong path, are **wrong-path instructions**.\n"
            "- Discarding them and redirecting fetch to the real target is a **flush**."
        )
        st.info(
            "STALL vs. FLUSH, side by side: a **stall** holds correct-path work that ISN'T READY YET (freeze + bubble, nothing is thrown away). "
            "A **flush** discards work that SHOULD NEVER HAVE HAPPENED (real fetched instructions, deliberately thrown away) and redirects fetch. "
            "They solve opposite problems and must not be treated as the same mechanism."
        )


def _render_penalty(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📉 The Branch Penalty, Folded into CPI")
    key = f"branchhazard_{instance_id}_penalty"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "20% of instructions are branches. 60% of those are actually taken. Each taken branch costs a fixed 2-cycle penalty (from the flush "
            "you just watched). Work out the average extra cost per instruction.",
            why="This is the exact same branch_contribution formula CAX-6.3 introduced, now with real numbers.",
        )
    st.session_state[key] = True

    freq = config.get("branch_frequency", 0.20)
    taken = config.get("taken_rate", 0.60)
    penalty = config.get("penalty_cycles", 2)
    base_cpi = config.get("base_cpi", 1.0)

    guess = st.number_input("Predict: branch contribution to CPI (cycles per instruction)", min_value=0.0, value=0.0, step=0.01, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, "branchhazard")
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        contrib = branch_contribution(freq, taken, penalty)
        st.markdown("**`branch contribution = branch frequency × taken rate × penalty`**")
        st.code(f"{freq} × {taken} × {penalty} = {contrib:.2f} cycles/instruction", language=None)
        if abs(guess - contrib) < 0.01:
            guidance_panel.render_success(f"Correct: {contrib:.2f} cycles/instruction.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; the real contribution is {contrib:.2f} cycles/instruction.")
        eff = effective_cpi(base_cpi, contrib)
        st.markdown("**Folded into CPI_effective**")
        st.code(f"CPI_effective = base CPI + branch contribution = {base_cpi} + {contrib:.2f} = {eff:.2f}", language=None)
        st.caption(
            "Notice: this contribution is an AVERAGE over many instructions, most of which aren't even branches at all - it isn't the cost paid "
            "by every single instruction, it's the branches' cost, smeared evenly across the whole program for CPI accounting purposes."
        )


def _render_structural(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧱 What If Two Instructions Need the Same Resource?")
    key = f"branchhazard_{instance_id}_structural"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This program has a LOAD. Toggle between a shared instruction/data memory and separate memories, and watch what happens when the "
            "LOAD's MEM access and another instruction's IF would need the SAME memory port at the same time.",
            why="This is a genuinely different problem from a data hazard - it's not about dependency, it's about two instructions both needing the SAME physical resource.",
        )
    st.session_state[key] = True

    program = {100: "LOAD R1, [20]", 101: "ADD R2, R2, R2", 102: "SUB R3, R3, R3"}
    shared = st.toggle("Shared instruction/data memory (one port for both)", value=False, key=f"{key}_shared",
                        on_change=interaction_tracking.make_touch_callback(f"{key}_shared"))
    schedule = simulate_pipeline(program, 100, forwarding=True, shared_memory=shared)
    st.markdown(render_timeline_html(schedule), unsafe_allow_html=True)
    st.metric("Structural stall cycles", schedule["counters"]["stall_cycles_structural"])

    if interaction_tracking.was_touched(f"{key}_shared"):
        interaction_tracking.mark_interacted(instance_id, "branchhazard")
        if shared:
            guidance_panel.render_observation(
                "With ONE shared memory port, the LOAD's real data access and another instruction's fetch genuinely collide - the fetch loses "
                "and is delayed a cycle. This is a **structural hazard**: not a dependency between values, but a conflict over one physical resource."
            )
        else:
            guidance_panel.render_observation(
                "With separate instruction and data memories (a Harvard-style split), IF and a LOAD/STORE's MEM access can never collide - "
                "this exact structural hazard simply cannot occur, at the cost of building two memory ports instead of one."
            )
    st.divider()
    st.markdown("**The real architectural tradeoff**")
    st.code(
        "Option A: separate instruction/data memories - eliminates this conflict entirely, but needs two independent memory ports (more hardware).\n"
        "Option B: shared memory, one port - simpler/cheaper hardware, but pays a real stall cycle whenever fetch and a memory access collide.",
        language=None,
    )
