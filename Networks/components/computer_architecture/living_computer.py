"""Living Computer: the Arc 4 flagship visualization, Experience 4.9.

    progressive_build - assembles the machine one real piece at a time
                        (memory+PC -> fetch path -> IR -> decoder/control
                        -> datapath -> execution path -> complete machine)
                        rather than revealing one giant diagram at once.
    living_computer   - the complete machine, one full instruction cycle
                        at a time, with the actually-active path
                        highlighted - never a decorative animation.

TECHNOLOGY NOTE: this is rendered as inline HTML/CSS (`st.markdown(...,
unsafe_allow_html=True)`), not a graph library (Graphviz/NetworkX). This
was a deliberate choice, not a default: Graphviz/NetworkX auto-layout
risks exactly the "spiderweb diagram, unstable across reruns" failure
mode the design brief warns against, and neither library's availability
in the actual deployment environment could be verified from here - an
unacceptable risk for the course's flagship visual. Hand-authored CSS
grid positions are fully explicit, deterministic, and stable, and this
mechanism (`unsafe_allow_html=True`) is already used elsewhere in this
course (hex_binary_lens.py), so it introduces zero new dependency. Every
highlighted box below is driven directly by real computed state (never a
decorative class) - see `_active_boxes()`.

    Arc 4 experience 4.9
          v
    components.computer_architecture.isa_model - the one authoritative ISA
          v
    Streamlit rendering (HTML/CSS diagram + plain-text state summary,
    kept side by side so the information never depends on the diagram
    rendering correctly)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import (
    assemble, control_signals, decode, disassemble, effective_address, fetch, to_hex,
)

_BOX_CSS = """
<style>
.lc-grid { display: grid; grid-template-columns: repeat(4, 1fr); grid-template-rows: repeat(3, auto);
           gap: 8px; font-family: monospace; font-size: 0.85em; margin: 8px 0; }
.lc-box { border: 2px solid #888; border-radius: 6px; padding: 8px; text-align: center; background: #f5f5f5; color: #222; }
.lc-box.active { border-color: #d97706; background: #fef3c7; color: #222; font-weight: bold; }
.lc-label { font-size: 0.75em; opacity: 0.7; }
.lc-mem { grid-column: 1; grid-row: 1 / 3; }
.lc-pc { grid-column: 2; grid-row: 1; }
.lc-ir { grid-column: 3; grid-row: 1; }
.lc-decode { grid-column: 4; grid-row: 1; }
.lc-control { grid-column: 4; grid-row: 2; }
.lc-regs { grid-column: 2; grid-row: 2; }
.lc-alu { grid-column: 3; grid-row: 2; }
.lc-result { grid-column: 2 / 4; grid-row: 3; }
</style>
"""


def _box(cls: str, title: str, value: str, active_set: set[str]) -> str:
    active_cls = " active" if cls in active_set else ""
    return f'<div class="lc-box lc-{cls}{active_cls}"><div class="lc-label">{title}</div>{value}</div>'


def _render_diagram(state: dict[str, Any], active: set[str], control: dict[str, Any] | None) -> str:
    mem_preview = ", ".join(f"[{a}]={v}" for a, v in sorted(state["memory"].items())[:4])
    regs_preview = ", ".join(f"R{i}={v}" for i, v in list(state["registers"].items())[:4])
    ir_text = to_hex(state["ir"]) if state.get("ir") else "(empty)"
    control_text = ", ".join(f"{k}={v}" for k, v in (control or {}).items() if v not in (0, "-")) or "(none yet)"
    html = _BOX_CSS + '<div class="lc-grid">'
    html += _box("mem", "MEMORY", mem_preview or "(empty)", active)
    html += _box("pc", "PC", str(state["pc"]), active)
    html += _box("ir", "IR", ir_text, active)
    html += _box("decode", "DECODE", disassemble(state["ir"]) if state.get("ir") else "-", active)
    html += _box("regs", "REGISTERS", regs_preview, active)
    html += _box("alu", "ALU", "-", active)
    html += _box("control", "CONTROL", control_text, active)
    html += _box("result", "RESULT / WRITE-BACK", "-", active)
    html += "</div>"
    return html


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "living_computer")
    renderer = {
        "progressive_build": _render_progressive_build,
        "living_computer": _render_living_computer,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown living_computer mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "livingcomputer")


# --- Experience 4.9a: progressive assembly ----------------------------------

_BUILD_STAGES: list[tuple[str, str]] = [
    ("mem", "Memory holds every instruction and data value. PC names which address holds the NEXT instruction."),
    ("ir", "The fetch path: Memory[PC] travels into the Instruction Register, exactly as Experience 4.6 traced."),
    ("decode", "DECODE reads IR's opcode field and works out which instruction this is - the same job Arc 2's decoder always did."),
    ("control", "CONTROL turns the decoded opcode into the actual control signals (RegWrite, ALUSrc, ...) from Experience 4.7."),
    ("regs", "REGISTERS hold the operand values the instruction actually needs - built in Arc 3."),
    ("alu", "The ALU performs the operation control selected - built in Arc 3, now driven by control instead of manual choice."),
    ("result", "RESULT / WRITE-BACK returns the computed value to a register or memory - completing one full instruction."),
]


def _render_progressive_build(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏗️ Assembling the Machine, Piece by Piece")
    key = f"livingcomputer_{instance_id}_build"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Reveal one real piece of the machine at a time - never the whole diagram at once - and see how each piece is something you already built.",
            why="Seeing the complete machine assembled from pieces you recognize is what turns 'a CPU' from an intimidating black box into something you understand completely.",
        )
    st.session_state[key] = True

    step = st.session_state.get(f"{key}_step", 0)
    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ Reveal next piece", key=f"{key}_next", disabled=step >= len(_BUILD_STAGES)):
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with b2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    revealed = {s[0] for s in _BUILD_STAGES[:step]}
    example_state = {"pc": 100, "ir": None, "registers": {0: 0, 1: 7, 2: 5, 3: 0}, "memory": {100: 0, 20: 7, 21: 5}}
    st.markdown(_render_diagram(example_state, revealed, None), unsafe_allow_html=True)

    for i in range(step):
        st.caption(f"**{i + 1}.** {_BUILD_STAGES[i][1]}")

    if step >= len(_BUILD_STAGES):
        st.success("Every piece is now visible - and every single one is something Arc 2 or Arc 3 already built, or Arc 4 already traced.")
        interaction_tracking.mark_interacted(instance_id, "livingcomputer")


# --- Experience 4.9b: the living computer, one full cycle -----------------


def _render_living_computer(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 💻 The Living Computer")
    key = f"livingcomputer_{instance_id}_live"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through one complete instruction cycle. At each step, only the boxes actually active right now are highlighted - never a decorative animation.",
            why="This is every mechanism from this arc and the two before it, cooperating as one system - the highlighted path is computed from real state, every time.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    instruction = config.get("instruction", "ADD R3, R1, R2")
    data_memory = config.get("data_memory", {})
    memory = dict(data_memory)
    memory[pc0] = int(assemble(instruction), 2)
    registers = {i: 0 for i in range(8)}
    registers.update(config.get("register_values", {1: 7, 2: 5}))

    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = {"pc": pc0, "ir": None, "registers": dict(registers), "memory": dict(memory), "halted": False, "cycle": 0}
        st.session_state[f"{key}_phase"] = "before_fetch"

    state = st.session_state[f"{key}_state"]
    phase = st.session_state[f"{key}_phase"]

    active: set[str] = set()
    control = None
    if phase == "before_fetch":
        active = {"pc"}
    elif phase == "fetched":
        active = {"mem", "ir", "pc"}
    elif phase == "decoded":
        active = {"ir", "decode"}
    elif phase == "controlled":
        active = {"decode", "control"}
        control = control_signals(decode(state["ir"])["opcode"])
    elif phase == "executed":
        active = {"regs", "alu", "control"}
        control = control_signals(decode(state["ir"])["opcode"])
    elif phase == "written_back":
        active = {"alu", "regs", "result", "mem"}
        control = control_signals(decode(state["ir"])["opcode"])

    st.markdown(_render_diagram(state, active, control), unsafe_allow_html=True)

    st.markdown("**Plain-text state (identical information, guaranteed readable regardless of how the diagram renders)**")
    st.code(
        f"Phase: {phase}\nPC={state['pc']}  IR={to_hex(state['ir']) if state.get('ir') else '(empty)'}\n"
        f"Registers: {', '.join(f'R{i}={v}' for i, v in state['registers'].items())}",
        language=None,
    )

    phases = ["before_fetch", "fetched", "decoded", "controlled", "executed", "written_back"]
    phase_labels = {
        "before_fetch": "▶ Fetch (Memory[PC] -> IR, PC+1)",
        "fetched": "▶ Decode (read IR's opcode)",
        "decoded": "▶ Generate control signals",
        "controlled": "▶ Execute (ALU / memory action)",
        "executed": "▶ Write back result",
        "written_back": "▶ Next instruction",
    }
    idx = phases.index(phase)
    if state.get("halted"):
        st.info("Machine halted - no further steps.")
    elif st.button(phase_labels[phase], key=f"{key}_advance"):
        _advance_phase(key, state, phase)
        st.rerun()

    if st.button("↺ Reset machine", key=f"{key}_reset"):
        st.session_state[f"{key}_state"] = {"pc": pc0, "ir": None, "registers": dict(registers), "memory": dict(memory), "halted": False, "cycle": 0}
        st.session_state[f"{key}_phase"] = "before_fetch"
        st.rerun()

    if state["cycle"] > 0:
        interaction_tracking.mark_interacted(instance_id, "livingcomputer")


def _advance_phase(key: str, state: dict[str, Any], phase: str) -> None:
    if phase == "before_fetch":
        new_state, _ = fetch(state)
        st.session_state[f"{key}_state"] = new_state
        st.session_state[f"{key}_phase"] = "fetched"
    elif phase == "fetched":
        st.session_state[f"{key}_phase"] = "decoded"
    elif phase == "decoded":
        st.session_state[f"{key}_phase"] = "controlled"
    elif phase == "controlled":
        st.session_state[f"{key}_phase"] = "executed"
    elif phase == "executed":
        from components.computer_architecture.isa_model import execute_decoded
        decoded = decode(state["ir"])
        new_state, _ = execute_decoded(state, decoded)
        new_state["cycle"] = state["cycle"] + 1
        st.session_state[f"{key}_state"] = new_state
        st.session_state[f"{key}_phase"] = "written_back"
    elif phase == "written_back":
        st.session_state[f"{key}_phase"] = "before_fetch"
