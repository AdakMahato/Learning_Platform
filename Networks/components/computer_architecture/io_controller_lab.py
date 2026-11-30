"""I/O Controller Lab: the Arc 11 engine for Experiences 11.1 and 11.2
(and the "I/O Controller Lab" Sandbox tool).

    cpu_device_mismatch - 11.1: predict how the CPU can talk to a device
                          whose timing has nothing to do with the CPU's
                          own clock, before the controller is named.
    register_semantics  - 11.1: DATA/STATUS/CONTROL bit-count numerical,
                          plus "should the CPU treat BUSY as ordinary
                          data?"
    mmio_intro          - 11.2: a LOAD from a suspicious address;
                          predict what happens before MMIO is named.
    device_programming  - 11.2: a REAL interactive controller (issue
                          START, inspect STATUS, read DATA) - genuine
                          state transitions via io_model.
    polling_cost_preview - 11.2: a neutral numerical preview (800 status
                          reads = 800 cycles) with no judgment yet -
                          10.3/11.3 makes the judgment.
    free_explore         - Sandbox mode.

    Arc 11 experiences 11.1-11.2 (+ Sandbox "I/O Controller Lab")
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
    new_controller, issue_command, device_step, complete_transfer, read_status, read_data, write_data,
)

_NAMESPACE = "iocontroller"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "device_programming")
    renderer = {
        "cpu_device_mismatch": _render_mismatch,
        "register_semantics": _render_register_semantics,
        "mmio_intro": _render_mmio_intro,
        "device_programming": _render_device_programming,
        "polling_cost_preview": _render_polling_preview,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown io_controller_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_mismatch(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔌 The CPU Can't Just Plug In")
    key = f"{_NAMESPACE}_{instance_id}_mismatch"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The CPU understands instructions, registers, and memory addresses. A physical device (a disk, a "
            "network link, a sensor) doesn't. Predict what the CPU actually talks to when the other side is a real "
            "device, before anything is named.",
            why="Arc 10 opened a black box (backing storage); this arc opens the ACTUAL transfer mechanism.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What does the CPU actually talk to when the 'other side' is a physical device?",
        ["The device directly - the CPU can issue instructions straight to physical hardware",
         "A dedicated interface/controller that presents a small, well-defined set of CPU-visible registers - the CPU never touches the physical device directly",
         "Nothing special is needed - devices behave exactly like memory"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        correct = "A dedicated interface/controller"
        if guess.startswith("A dedicated interface"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("The CPU never touches the physical device directly - it always goes through a dedicated interface/controller.")
        st.code("CPU\n  |\n  | system interconnect\n  v\nI/O Controller\n  |\n  v\nDevice", language=None)
        guidance_panel.render_explanation(
            "The **controller** (or interface) is the architectural boundary the CPU actually interacts with - a "
            "small set of registers. It is NOT the same physical organization on every real system, but the "
            "principle (CPU -> controller -> device, never CPU -> device directly) holds generally."
        )
        st.caption("Callback: these are still registers, like the ones you built in Arc 3 - but their values represent an external device's state and commands, not arithmetic operands.")


def _render_register_semantics(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗂️ Three Registers, Three Different Jobs")
    key = f"{_NAMESPACE}_{instance_id}_regs"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A controller exposes three registers: DATA, STATUS, CONTROL. Predict how many total bits of CPU-visible "
            "interface storage this represents, before calculating.",
            why="Distinguishing DATA (the payload) from STATUS (what the device reports) from CONTROL (what the CPU commands) is the single most important controller distinction in this arc.",
        )
    st.session_state[key] = True

    st.markdown("**Given:** DATA = 8 bits, STATUS = 8 bits, CONTROL = 8 bits")
    guess = st.number_input("Predict the total CPU-visible interface bits:", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        st.code("total = 8 + 8 + 8 = 24 bits", language=None)
        if int(guess) == 24:
            guidance_panel.render_success("Correct: 24 bits.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; it's 24 bits.")
        guidance_panel.render_explanation(
            "This is the interface's own register storage - NOT the size or complexity of the physical device behind "
            "it. A controller for a multi-terabyte disk can still expose a tiny handful of registers."
        )
        st.divider()
        q = st.radio(
            "STATUS currently reads BUSY. Should the CPU treat this the way it treats an ordinary data value (like a loaded integer)?",
            ["Yes - BUSY is just a number like any other", "No - STATUS reports real device/controller STATE; the CPU must interpret it semantically (as a condition to act on), not merely as arbitrary data"],
            index=None, key=f"{key}_semantics",
        )
        if q is not None:
            if q.startswith("No"):
                guidance_panel.render_success("Correct.")
            else:
                guidance_panel.render_think_again("STATUS reports real device state - the CPU must interpret its meaning (BUSY, READY, DONE, ERROR), not treat it as an arbitrary number.")


def _render_mmio_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📍 What If This Address Isn't RAM?")
    key = f"{_NAMESPACE}_{instance_id}_mmio"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "`LOAD R1, [0xFFFF1000]` - an ordinary-looking load instruction. Predict what happens if this address "
            "does not refer to ordinary RAM, before anything is named.",
            why="The CPU needs SOME defined way to reach a controller's registers using the instructions it already has.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What happens if 0xFFFF1000 doesn't refer to RAM at all?",
        ["The instruction fails - LOAD can only ever address real memory", "Certain address ranges can be defined to correspond to controller registers instead of memory - the SAME load/store instructions can read/write device state",
         "The CPU automatically redirects it to the nearest free memory location"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("Certain address ranges"):
            guidance_panel.render_success("Correct - this is Memory-Mapped I/O.")
        else:
            guidance_panel.render_think_again("Certain address ranges are defined to correspond to controller registers - ordinary load/store instructions become the mechanism for reading/writing device state.")
        st.markdown("**Memory-Mapped I/O (MMIO)** - certain address ranges correspond to device/controller registers rather than ordinary memory.")
        st.code("CPU load/store\n     |\n address decode\n   /        \\\n RAM      I/O registers", language=None)
        guidance_panel.render_explanation(
            "Some architectures instead provide a separate I/O address space or dedicated I/O instructions "
            "(port-mapped I/O). The core architectural requirement is only that the CPU have SOME defined way to "
            "reach controller state - MMIO is this course's chosen teaching model, not the only real approach."
        )


def _render_device_programming(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎛️ Program a Real Controller")
    key = f"{_NAMESPACE}_{instance_id}_program"
    ticks_required = config.get("ticks_required", 3)
    if f"{key}_ctrl" not in st.session_state:
        st.session_state[f"{key}_ctrl"] = new_controller()
    ctrl = st.session_state[f"{key}_ctrl"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Issue a real command, inspect real status, read real data - the controller's state genuinely changes as you act.",
            why="I/O registers are not ordinary RAM: reading/writing them can observe or CAUSE hardware state transitions.",
        )
    st.session_state[key] = True

    st.markdown(f"**Current controller state:** STATUS = `{ctrl['status']}` · CONTROL = `{ctrl['control']}` · DATA = `{ctrl['data']}`")

    c1, c2, c3 = st.columns(3)
    if c1.button("Issue START", key=f"{key}_start", disabled=(ctrl["status"] != "IDLE")):
        issue_command(ctrl, "START", ticks_required=ticks_required)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if c2.button("Step device", key=f"{key}_step", disabled=(ctrl["status"] != "BUSY")):
        device_step(ctrl)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if c3.button("Complete transfer", key=f"{key}_complete", disabled=(ctrl["status"] != "READY")):
        complete_transfer(ctrl)
        write_data(ctrl, 0x7A)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if ctrl["status"] == "DONE":
        st.success(f"✅ DONE - DATA register now reads {read_data(ctrl):#x}.")
        if st.button("Reset controller", key=f"{key}_reset"):
            issue_command(ctrl, "RESET")
            st.rerun()

    st.caption("Sequence: IDLE → (START) → BUSY → (step × N) → READY → (complete) → DONE.")
    guidance_panel.render_explanation(
        "Notice: you never touched a 'device' object directly - every action here went through the controller's own "
        "registers, exactly the CPU/controller/device boundary from 11.1."
    )


def _render_polling_preview(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 What Does Checking Status Repeatedly Cost?")
    key = f"{_NAMESPACE}_{instance_id}_preview"
    reads = config.get("status_reads", 800)
    cost = config.get("cycles_per_read", 1)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Reading STATUS costs {cost} CPU cycle(s). Suppose the CPU reads STATUS {reads} times in a row. Predict "
            "the total cycles spent on those reads alone - no judgment yet on whether that's good or bad.",
            why="This number becomes the centerpiece of the NEXT experience's tradeoff - for now, just compute it.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict total cycles spent on status reads:", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        total = reads * cost
        st.code(f"{reads} reads x {cost} cycle(s) = {total} cycles", language=None)
        if int(guess) == total:
            guidance_panel.render_success(f"Correct: {total} cycles.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; it's {total} cycles.")
        guidance_panel.render_explanation(
            "This is a real, computed cost - not yet a verdict. Whether repeatedly checking status is a reasonable "
            "strategy for THIS device is exactly what the next investigation examines."
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎛️ I/O Controller Lab")
    ticks = st.slider("Device busy duration (ticks)", 0, 10, config.get("ticks_required", 3), key=f"{instance_id}_ticks")
    if f"{instance_id}_ctrl" not in st.session_state:
        st.session_state[f"{instance_id}_ctrl"] = new_controller()
    ctrl = st.session_state[f"{instance_id}_ctrl"]
    st.markdown(f"**STATUS** = `{ctrl['status']}` · **CONTROL** = `{ctrl['control']}` · **DATA** = `{ctrl['data']}` · **IRQ** = `{ctrl['irq_pending']}`")
    c1, c2, c3, c4, c5 = st.columns(5)
    if c1.button("START", key=f"{instance_id}_s"):
        issue_command(ctrl, "START", ticks_required=ticks); interaction_tracking.mark_interacted(instance_id, _NAMESPACE); st.rerun()
    if c2.button("STOP", key=f"{instance_id}_p"):
        issue_command(ctrl, "STOP"); st.rerun()
    if c3.button("Step", key=f"{instance_id}_st", disabled=(ctrl["status"] != "BUSY")):
        device_step(ctrl); st.rerun()
    if c4.button("Complete", key=f"{instance_id}_c", disabled=(ctrl["status"] != "READY")):
        complete_transfer(ctrl); st.rerun()
    if c5.button("ENABLE IRQ", key=f"{instance_id}_e"):
        issue_command(ctrl, "ENABLE"); st.rerun()
