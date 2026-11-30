"""Forwarding Lab: the Arc 6 engine for Experience 6.5.

    forwarding_toggle - the same RAW pair from 6.4, with a real ON/OFF
                        forwarding switch - toggle it and watch the
                        cycle count and the forwarding path itself
                        change, live.
    forwarding_mux    - the forwarding path redrawn explicitly as a MUX
                        selecting the ALU's operand source, connecting
                        straight back to Arc 2/3's own MUX.
    load_use          - LOAD immediately followed by a dependent
                        instruction: forwarding turned on, hazard still
                        there - the one case forwarding cannot fully
                        remove.

TECHNOLOGY NOTE: reuses pipeline_model.render_timeline_html for the
schedule; the MUX diagram is plain st.code ASCII (three fixed inputs
into one 3-way MUX - a layout engine adds nothing over a clear diagram
already used successfully for the exact same shape in Arc 2/3).

    Arc 6 experience 6.5
          v
    components.computer_architecture.pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import simulate_pipeline, render_timeline_html


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "forwarding_toggle")
    renderer = {
        "forwarding_toggle": _render_toggle,
        "forwarding_mux": _render_mux,
        "load_use": _render_load_use,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown forwarding_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "fwdlab")


def _render_toggle(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏩ Forward the Result Instead of Waiting")
    key = f"fwdlab_{instance_id}_toggle"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "I1's ALU has already computed R1's value, at the END of I1's own EX stage - sitting right there in the EX/MEM register. "
            "Toggle forwarding on and off and watch what changes.",
            why="Why should I2 wait for a slow trip through MEM and WB when the value it needs is already sitting one register away?",
        )
    st.session_state[key] = True

    i1 = config.get("i1", "ADD R1, R2, R3")
    i2 = config.get("i2", "SUB R4, R1, R5")
    forwarding = st.toggle("Forwarding enabled", value=True, key=f"{key}_fwd", on_change=interaction_tracking.make_touch_callback(f"{key}_fwd"))

    program = {100: i1, 101: i2}
    schedule = simulate_pipeline(program, 100, forwarding=forwarding, registers=config.get("registers", {2: 10, 3: 20, 5: 1}))
    st.markdown(render_timeline_html(schedule), unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    c1.metric("Forwarding", "ON" if forwarding else "OFF")
    c2.metric("Cycles", schedule["counters"]["cycles"])
    c3.metric("Stall cycles", schedule["counters"]["stall_cycles_data"])

    if interaction_tracking.was_touched(f"{key}_fwd"):
        interaction_tracking.mark_interacted(instance_id, "fwdlab")
        if forwarding:
            guidance_panel.render_observation(
                "With forwarding ON: zero stall cycles. I1's EX/MEM register feeds I2's ALU input directly, the same cycle I2 needs it - "
                "the result is still correct, and no time was lost."
            )
        else:
            guidance_panel.render_observation(
                "With forwarding OFF: the pipeline stalls instead of risking a wrong answer. Correctness is preserved either way - "
                "forwarding's actual benefit is entirely in CYCLES SAVED, not correctness."
            )


def _render_mux(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 Forwarding Is a MUX, Not Magic")
    key = f"fwdlab_{instance_id}_mux"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The ALU's operand input has to come from SOMEWHERE specific each cycle. Pick which real source should win, for this exact cycle.",
            why="This is the exact multiplexer you met in Arc 2 - several candidate values compete, select bits (here, decided by hazard-detection logic) choose which one actually reaches the ALU.",
        )
    st.session_state[key] = True

    st.code(
        "register file value  ──┐\n"
        "EX/MEM forwarded value ─┼──►  MUX  ──►  ALU operand input\n"
        "MEM/WB forwarded value ─┘\n"
        "                         ▲\n"
        "              forwarding control logic\n"
        "              (decides which input wins, this cycle)",
        language=None,
    )

    scenario = st.selectbox(
        "This cycle, which condition is true?",
        [
            "No hazard - the register file already has the right value",
            "The instruction one cycle ahead (in MEM) just computed this value",
            "The instruction two cycles ahead (in WB) computed this value",
        ],
        index=None, placeholder="Pick the real condition for this cycle", key=f"{key}_scenario",
    )
    if scenario is not None:
        interaction_tracking.mark_interacted(instance_id, "fwdlab")
        answer = {
            "No hazard - the register file already has the right value": "register file value",
            "The instruction one cycle ahead (in MEM) just computed this value": "EX/MEM forwarded value",
            "The instruction two cycles ahead (in WB) computed this value": "MEM/WB forwarded value",
        }[scenario]
        st.success(f"The MUX should select: **{answer}**.")
        guidance_panel.render_explanation(
            "The forwarding control logic's whole job is exactly this: compare the current instruction's source register numbers against the "
            "destination registers of whatever is currently in EX/MEM and MEM/WB, and drive the MUX's select input accordingly - a small decision "
            "table, not a mysterious mechanism. It picks the freshest available value; failing that, it falls back to the ordinary register-file read."
        )
        st.markdown("**The decision table, stated plainly**")
        st.code(
            "IF   EX/MEM.dest == this instruction's source AND EX/MEM writes a register  -> forward EX/MEM\n"
            "ELIF MEM/WB.dest == this instruction's source AND MEM/WB writes a register  -> forward MEM/WB\n"
            "ELSE                                                                         -> use the register file",
            language=None,
        )


def _render_load_use(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🐢 Does Forwarding Solve Every Hazard?")
    key = f"fwdlab_{instance_id}_loaduse"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "LOAD R1, [R2] then ADD R3, R1, R4 - forwarding is ON. Predict: does forwarding remove the stall here too, the same way it did for "
            "two ordinary ALU instructions?",
            why="A LOAD's value isn't computed in EX like an ALU op's is - it only becomes available after MEM actually reads memory.",
        )
    st.session_state[key] = True

    prediction = st.radio(
        "With forwarding ON, does LOAD -> immediately-dependent-ADD avoid a stall completely, the same way ADD -> SUB did?",
        ["Yes - forwarding removes this stall too", "No - forwarding helps, but one stall cycle is still unavoidable here"],
        key=f"{key}_predict", index=None,
    )
    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "fwdlab")
        program = {100: "LOAD R1, [20]", 101: "ADD R3, R1, R4"}
        schedule = simulate_pipeline(program, 100, forwarding=True, registers=config.get("registers", {4: 5}))
        st.markdown(render_timeline_html(schedule), unsafe_allow_html=True)
        stalls = schedule["counters"]["stall_cycles_data"]
        if prediction.startswith("No"):
            guidance_panel.render_success(
                f"Correct - {stalls} stall cycle even with forwarding fully enabled. LOAD's value doesn't exist until the END of its own MEM "
                "stage; the very next instruction needs it one cycle before that, in ITS OWN EX stage - forwarding can only supply a value that "
                "already exists somewhere, and this one genuinely doesn't exist yet at that point."
            )
        else:
            guidance_panel.render_think_again(
                f"The trace shows {stalls} stall cycle. Forwarding moved the value one cycle earlier than waiting for WB would have, but it "
                "still couldn't beat the one cycle LOAD's own MEM access genuinely needs."
            )
        st.markdown("**Naming it**")
        st.markdown(
            "This specific, structural case - a LOAD immediately followed by an instruction that needs its result - is the **load-use hazard**. "
            "It is real, it is unavoidable by forwarding alone in this pipeline, and it costs exactly one **stall** cycle: the pipeline holds PC "
            "and IF/ID for one cycle and inserts a **bubble** (an empty slot with every control signal cleared) into ID/EX in its place."
        )
        st.caption(
            "STALL is the control decision (freeze the earlier stages for a cycle). BUBBLE is the empty pipeline slot that decision creates in the "
            "stage ahead. They are two names for two different (connected) things, not two words for the same thing."
        )
