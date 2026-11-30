"""Register File Lab: the Arc 5 engine for Experiences 5.1-5.2.

    file_structure   - 5.1: the register file as an ADDRESSED, DECODED
                       structure (reusing Arc 2's decoder directly) rather
                       than "8 separate named boxes" - pick a 3-bit
                       address, watch the decoder select exactly one
                       register line.
    dual_ports       - 5.2: the register file's real superpower over
                       ordinary memory - TWO simultaneous reads (Rs1 and
                       Rs2) plus one write (Rd), all in the same cycle -
                       traced against a real R-type instruction from
                       Arc 4's own ISA.

TECHNOLOGY NOTE: both modes use plain st.columns/st.metric/st.code, the
same visual grammar as every prior register visualization in this course
(register_system_lab.py). A register file is a small, FIXED 8-slot
structure with no arrangement ambiguity - it needs no layout engine, so
introducing one (Graphviz/HTML-CSS grid) here would add dependency risk
for zero visual benefit. See Arc 5's final report for the full
technology-evaluation writeup.

    Arc 5 experiences 5.1-5.2
          v
    components.computer_architecture.logic_model (decoder) / isa_model (v2)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import assemble_v2, control_signals_v2, decode_v2
from components.computer_architecture.bits_model import to_binary
from components.computer_architecture.logic_model import decoder_outputs


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "file_structure")
    renderer = {"file_structure": _render_file_structure, "dual_ports": _render_dual_ports}.get(mode)
    if renderer is None:
        st.error(f"Unknown register_file_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "regfile")


_DEFAULT_VALUES = {0: 0, 1: 7, 2: 5, 3: 12, 4: 0, 5: 20, 6: 3, 7: 9}


def _render_file_structure(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗂️ The Register File Is an Addressed Structure")
    key = f"regfile_{instance_id}_struct"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a 3-bit address below and watch the decoder select exactly one register line - the same decoder mechanism from Arc 2, now selecting which register a field like Rs1 or Rd actually names.",
            why="Every Rd, Rs1, and Rs2 field you decoded all through Arc 4 was really just a 3-bit ADDRESS into this same 8-slot structure - not eight independently-named variables the hardware somehow knows by name.",
        )
    st.session_state[key] = True

    values = config.get("values", _DEFAULT_VALUES)
    addr = st.selectbox(
        "Register address (3 bits)", list(range(8)), format_func=lambda i: f"{i:03b} (R{i})",
        key=f"{key}_addr", index=None, placeholder="Pick an address",
        on_change=interaction_tracking.make_touch_callback(f"{key}_addr"),
    )

    st.markdown("**The decoder's output — exactly one select line active**")
    if addr is not None:
        bits = tuple(int(b) for b in to_binary(addr, 3))
        selects = decoder_outputs(bits)["outputs"]
        st.code("\n".join(f"select[R{i}] = {s}" + ("   <- ACTIVE" if s == 1 else "") for i, s in enumerate(selects)), language=None)
        st.metric(f"R{addr} reads as", values.get(addr, 0))
        if addr == 0:
            st.caption("R0's select line activates exactly like any other - it's the register's own hardwired-zero VALUE, not the decoder, that makes R0 always read as 0.")
    else:
        st.caption("Pick an address above to see the decoder select exactly one line.")

    st.divider()
    st.markdown("**All 8 registers right now**")
    cols = st.columns(8)
    for i, col in enumerate(cols):
        with col:
            st.metric(f"R{i}", values.get(i, 0))

    guidance_panel.render_explanation(
        "A memory chip and a register file both use a decoder to turn an address into a selected location - that part is identical. "
        "What makes a register file special hardware, not just 'small memory,' is what Experience 5.2 shows next: how many of those locations can be touched in the SAME cycle."
    )

    if interaction_tracking.was_touched(f"{key}_addr"):
        interaction_tracking.mark_interacted(instance_id, "regfile")


def _render_dual_ports(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 Two Reads, One Write — Every Single Cycle")
    key = f"regfile_{instance_id}_ports"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Below is a real R-type instruction from our teaching ISA. Predict: can the register file supply BOTH Rs1 and Rs2's values in the same cycle, or does it need to read them one at a time?",
            why="If a register file could only serve one read per cycle, every ADD/SUB/AND/CMP would need an extra cycle just to gather its second operand - ordinary memory works exactly that way, one access at a time.",
        )
    st.session_state[key] = True

    instruction = config.get("instruction", "ADD R3, R1, R2")
    values = config.get("values", _DEFAULT_VALUES)
    d = decode_v2(assemble_v2(instruction))

    prediction = st.radio(
        "Can this instruction's Rs1 and Rs2 both be read in the SAME cycle?",
        ["Yes — two simultaneous read ports", "No — one must wait for the other"],
        key=f"{key}_predict", index=None,
    )

    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "regfile")
        rs1, rs2, rd = d.get("rs1"), d.get("rs2"), d.get("rd")
        rs1_val, rs2_val = values.get(rs1, 0), values.get(rs2, 0)
        writes = bool(control_signals_v2(d["opcode"])["RegWrite"])
        st.markdown(f"**Decoded:** Rd=R{rd}, Rs1=R{rs1}, Rs2=R{rs2}")
        op_symbol = {"ADD": "+", "SUB": "-", "AND": "AND", "CMP": "-"}.get(d["opcode"], d["opcode"])
        write_line = (
            f"WRITE PORT:   address=R{rd}  <-  result   (happens LATER this same instruction, after the ALU finishes)"
            if writes else
            f"WRITE PORT:   not used this cycle   ({d['opcode']} sets a flag from the ALU's result - it never asserts RegWrite, so no register is written)"
        )
        st.code(
            f"READ PORT A:  address=R{rs1}  ->  value={rs1_val}\n"
            f"READ PORT B:  address=R{rs2}  ->  value={rs2_val}\n"
            f"  (both ports resolve in the SAME cycle - neither waits for the other)\n\n"
            f"...ALU computes R{rs1}({rs1_val}) {op_symbol} R{rs2}({rs2_val})...\n\n"
            f"{write_line}",
            language=None,
        )
        if prediction.startswith("Yes"):
            guidance_panel.render_success(
                "Correct. A register file is deliberately built with two independent read ports plus one write port - reading Rs1 and Rs2 never competes for the same hardware."
            )
        else:
            guidance_panel.render_think_again(
                "Actually, both reads happen in the same cycle - that's precisely what makes a register file different from ordinary single-port memory, and precisely why R-type instructions in this course only ever needed one ALU cycle, never two just to fetch operands."
            )
        if writes:
            guidance_panel.render_explanation(
                "The write port is genuinely separate from both read ports, and fires only after the ALU has a result - reading and writing are not in conflict here because they don't touch the same wires."
            )
        else:
            guidance_panel.render_explanation(
                f"{d['opcode']} is proof that the two read ports are genuinely independent of the write port, not just of each other: it uses BOTH read ports every cycle it runs, "
                "and the write port simply never fires - RegWrite is 0 for this opcode. The register file doesn't need a value to write in order to read two operands."
            )

    if config.get("show_contrast", True):
        st.divider()
        st.markdown("**Contrast: what if the register file only had ONE read port?**")
        st.code(
            "Cycle 1: read Rs1's value\nCycle 2: read Rs2's value (Rs1's port now free)\nCycle 3: ALU computes\nCycle 4: write Rd",
            language=None,
        )
        st.caption("A single-port design would cost every R-type/CMP instruction at least one extra cycle, purely to serialize two operand reads that the real design performs at once.")
