"""Pipeline Motivation Lab: the Arc 6 engine for Experience 6.1.

    stage_usage         - one instruction traced through IF/ID/EX/MEM/WB
                          (reusing Arc 4's own instruction cycle), with
                          the OTHER four stages' hardware shown idle at
                          every point - discovering the unused-capacity
                          problem before pipelining is ever named.
    sequential_vs_overlap - three real instructions run one-at-a-time
                          (today's model) side by side with what overlap
                          COULD look like if the next instruction were
                          allowed to start using idle hardware - a
                          prediction task, not yet called "a pipeline."

TECHNOLOGY NOTE: both modes use plain st.columns/st.metric/st.code -
five fixed named stages and three instructions is a small, deterministic
shape a layout engine adds nothing to.

    Arc 6 experience 6.1
          v
    components.computer_architecture.isa_model (v2) / pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import assemble_v2, control_signals_v2, decode_v2

_STAGES = ("IF", "ID", "EX", "MEM", "WB")
_STAGE_USES = {
    "IF": "Instruction memory (fetches the instruction word)",
    "ID": "Register file (reads operands) + decode logic",
    "EX": "ALU (computes the result / effective address)",
    "MEM": "Data memory (only touched by LOAD/STORE)",
    "WB": "Register-file write port",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "stage_usage")
    renderer = {"stage_usage": _render_stage_usage, "sequential_vs_overlap": _render_sequential_vs_overlap}.get(mode)
    if renderer is None:
        st.error(f"Unknown pipeline_motivation_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "pipemotive")


def _render_stage_usage(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔍 While One Instruction Runs, What Is Everything Else Doing?")
    key = f"pipemotive_{instance_id}_usage"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "ADD R1, R2, R3 is about to run on your Arc 4/5 machine. Step through its five familiar stages one at a time, "
            "and at each step, look at every OTHER piece of hardware the machine has.",
            why="You already know this instruction cycle completely - the new question is what's NOT being used while it runs.",
        )
    st.session_state[key] = True

    instr_text = config.get("instruction", "ADD R1, R2, R3")
    control = control_signals_v2(decode_v2(assemble_v2(instr_text))["opcode"])
    step = st.session_state.get(f"{key}_step", 0)

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ Advance one stage", key=f"{key}_next", disabled=step >= len(_STAGES)):
            st.session_state[f"{key}_step"] = step + 1
            interaction_tracking.mark_interacted(instance_id, "pipemotive")
            st.rerun()
    with b2:
        if st.button("↺ Restart", key=f"{key}_reset"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    st.markdown(f"**Instruction:** `{instr_text}`  (control signals: {', '.join(k for k, v in control.items() if v not in (0, '-', 'none'))})")

    cols = st.columns(5)
    for i, (stage, col) in enumerate(zip(_STAGES, cols)):
        active = i < step
        currently = i == step - 1
        with col:
            if currently:
                st.success(f"**{stage}**\n\nACTIVE now")
            elif active:
                st.info(f"{stage}\n\ndone")
            else:
                st.markdown(f"<div style='opacity:0.4; border:1px dashed #999; border-radius:6px; padding:8px; text-align:center;'>{stage}<br><small>idle</small></div>", unsafe_allow_html=True)

    if step > 0:
        st.divider()
        st.markdown("**What every piece of hardware is doing RIGHT NOW**")
        rows = []
        for i, stage in enumerate(_STAGES):
            state = "**ACTIVE**" if i == step - 1 else ("idle (already finished)" if i < step - 1 else "idle (not reached yet)")
            rows.append(f"{stage} - {_STAGE_USES[stage]}: {state}")
        st.code("\n".join(rows), language=None)
        idle_now = sum(1 for i in range(5) if i != step - 1)
        st.metric("Stages doing real work this instant", f"1 of 5")
        st.caption(f"{idle_now} of 5 major hardware structures are sitting completely idle while this one instruction occupies just one of them.")

    if step >= len(_STAGES):
        guidance_panel.render_observation(
            "At every single moment, four out of five major structures (instruction memory, register file, ALU, data memory, write port) "
            "were idle - only one was doing this instruction's work. That idle capacity is real hardware, built and paid for, doing nothing."
        )


def _render_sequential_vs_overlap(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🤔 Could Another Instruction Use What's Sitting Idle?")
    key = f"pipemotive_{instance_id}_overlap"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Three real instructions, I1/I2/I3, need to run. Today's machine runs each one COMPLETELY before starting the next. "
            "Predict: while I1 is in its EX stage (using only the ALU), could I2 already be in ITS IF stage (using only instruction memory)?",
            why="IF and EX use completely different hardware - there's no physical reason they couldn't happen at the same time.",
        )
    st.session_state[key] = True

    prediction = st.radio(
        "While I1 occupies EX (the ALU), could I2 simultaneously occupy IF (instruction memory) without any conflict?",
        ["No - only one instruction can be 'in the machine' at a time", "Yes - IF and EX use completely different hardware, so nothing stops this"],
        key=f"{key}_predict", index=None,
    )

    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "pipemotive")
        st.divider()
        st.markdown("**Today's model: fully sequential**")
        st.code(
            "I1: IF ID EX MEM WB\n"
            "                    I2: IF ID EX MEM WB\n"
            "                                        I3: IF ID EX MEM WB\n"
            "Total: 15 stage-slots used, in 15 time-slots. I3 doesn't even START until I1 and I2 are both completely done.",
            language=None,
        )
        st.markdown("**What overlap COULD look like, if allowed**")
        st.code(
            "I1: IF ID EX MEM WB\n"
            "I2:    IF ID EX MEM WB\n"
            "I3:       IF ID EX MEM WB\n"
            "Same 15 stage-slots of real work - but I3's WB now finishes at time-slot 7, not 15.",
            language=None,
        )
        if prediction.startswith("Yes"):
            guidance_panel.render_success(
                "Correct. Nothing about the hardware itself prevents this - IF, ID, EX, MEM, and WB are five separate physical structures. "
                "The only reason today's machine doesn't overlap them is that nothing has been built yet to MANAGE several instructions moving "
                "through different stages at once, safely."
            )
        else:
            guidance_panel.render_think_again(
                "Look again at what each stage actually uses: IF only touches instruction memory, EX only touches the ALU. Two completely "
                "separate pieces of hardware, sitting in two completely separate places on the chip - there is no physical reason they can't run "
                "at the same time for two different instructions."
            )
        guidance_panel.render_explanation(
            "Making this overlap real - safely, with correct results - is exactly what the next investigation builds. "
            "Not yet named 'a pipeline' on purpose: first see that the opportunity exists, then meet the mechanism that captures it."
        )
