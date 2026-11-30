"""Datapath Lab: the Arc 3 engine for Experience 3.10 and its mini-capstone.

    follow_value    - one cycle, traced explicitly: source -> bus -> ALU ->
                       bus -> destination, with every intermediate value shown.
    build_sequence  - the learner selects source(s)/operation/destination
                       each cycle, executes it, and works toward a stated
                       target value across multiple cycles (the mini-
                       capstone, "Build the Calculator").
    fault_diagnosis - a pre-built, deliberately broken single cycle. The
                       learner sees only the SAME raw control-signal and
                       register evidence a real engineer would have -
                       intended RTL, the control signals actually
                       executed, and before/after register state (or
                       driver-enable state for a bus fault) - and must
                       diagnose the cause themselves. Nothing here ever
                       names the fault in prose before the learner
                       identifies it; the explanation is revealed only
                       after a diagnosis is submitted.

    TECHNOLOGY NOTE (datapath diagram): rendered as inline HTML/CSS
    (`st.markdown(..., unsafe_allow_html=True)`), matching the exact
    technique `living_computer.py` already established and justified
    for Arc 4 (hand-authored, deterministic box positions instead of a
    Graphviz/NetworkX auto-layout, which risks an unstable "spiderweb"
    diagram across reruns). This introduces zero new dependency. The
    diagram is driven entirely by the real per-cycle state each mode
    already computes (which register(s) were read, whether the ALU/bus
    actually participated this cycle, which register was written) -
    never a static picture - and the existing `st.code` state readouts
    are kept alongside it, since they carry exact numeric values the
    spatial diagram intentionally does not restate.

    Arc 3 experience 3.10 (+ mini-capstone)
          v
    components.computer_architecture.datapath_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import to_binary
from components.computer_architecture.datapath_model import apply_cycle, bus_resolve

_OPS_NEEDING_B = {"ADD", "SUB", "AND", "OR", "XOR"}

_DP_CSS = """
<style>
.dp-wrap { font-family: monospace; font-size: 0.85em; margin: 10px 0; }
.dp-regs { display: flex; gap: 8px; margin-bottom: 6px; }
.dp-box { border: 2px solid #888; border-radius: 6px; padding: 8px 10px; text-align: center;
          background: #f5f5f5; color: #222; flex: 1; }
.dp-box.active { border-color: #d97706; background: #fef3c7; color: #222; font-weight: bold; }
.dp-box.written { border-color: #15803d; background: #dcfce7; color: #222; font-weight: bold; }
.dp-label { font-size: 0.72em; opacity: 0.7; }
.dp-bus { border: 2px dashed #888; border-radius: 6px; padding: 6px 10px; text-align: center;
          background: #f5f5f5; color: #222; margin-bottom: 6px; }
.dp-bus.active { border-color: #2563eb; background: #dbeafe; color: #222; font-weight: bold; }
.dp-bus.contention { border-color: #dc2626; background: #fee2e2; color: #222; font-weight: bold; border-style: solid; }
.dp-bottom { display: flex; gap: 8px; align-items: stretch; }
.dp-alu { border: 2px solid #888; border-radius: 6px; padding: 8px 10px; text-align: center;
          background: #f5f5f5; color: #222; flex: 1; }
.dp-alu.active { border-color: #d97706; background: #fef3c7; color: #222; font-weight: bold; }
.dp-alu.skipped { opacity: 0.45; }
</style>
"""


def _reg_box(name: str, value: str, *, active: bool, written: bool) -> str:
    cls = "dp-box"
    if written:
        cls += " written"
    elif active:
        cls += " active"
    return f'<div class="{cls}"><div class="dp-label">{name}</div>{int(value, 2)}</div>'


def _render_datapath_diagram(
    registers: dict[str, str],
    *,
    src_names: list[str] | None = None,
    dest_name: str | None = None,
    bus_value: str | None = None,
    bus_state: str = "idle",
    op_label: str | None = None,
    alu_active: bool = False,
) -> str:
    """Real, state-driven spatial diagram: registers -> shared bus -> ALU ->
    destination register. `src_names`/`dest_name`/`bus_state`/`op_label` are
    always derived from the actual cycle just computed by the caller, never
    invented for display purposes."""
    src_names = src_names or []
    html = _DP_CSS + '<div class="dp-wrap">'
    html += '<div class="dp-regs">'
    for name, val in registers.items():
        html += _reg_box(name, val, active=(name in src_names), written=(name == dest_name))
    html += "</div>"

    bus_cls = "dp-bus"
    if bus_state == "contention":
        bus_cls += " contention"
        bus_text = "BUS: CONTENTION"
    elif bus_state == "active" and bus_value is not None:
        bus_cls += " active"
        bus_text = f"BUS: {int(bus_value, 2)}"
    else:
        bus_text = "BUS: idle"
    html += f'<div class="{bus_cls}">{bus_text}</div>'

    html += '<div class="dp-bottom">'
    alu_cls = "dp-alu active" if alu_active else "dp-alu skipped"
    html += f'<div class="{alu_cls}"><div class="dp-label">ALU</div>{op_label or "-"}</div>'
    dest_val = registers.get(dest_name) if dest_name else None
    dest_text = f"{dest_name} ← {int(dest_val, 2)}" if dest_name and dest_val is not None else "-"
    html += f'<div class="dp-alu {"active" if dest_name else "skipped"}"><div class="dp-label">WRITE-BACK</div>{dest_text}</div>'
    html += "</div></div>"
    return html


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "build_sequence")
    renderer = {
        "follow_value": _render_follow_value,
        "build_sequence": _render_build_sequence,
        "fault_diagnosis": _render_fault_diagnosis,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown datapath_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "datapath")


def _fmt_regs(regs: dict[str, str]) -> str:
    return ", ".join(f"{n}={int(v, 2)}" for n, v in regs.items())


# --- follow_value ------------------------------------------------------


def _render_follow_value(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 🔦 Follow the Value")
    key = f"datapath_{instance_id}_follow"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a source, an operation, and a destination. The trace below highlights exactly where the value comes from, where it travels, where it changes, and where it lands.",
            why="A datapath is a system, not a pile of separate boxes - seeing one value's complete journey is how that becomes real instead of abstract.",
        )
    st.session_state[key] = True

    initial = config.get("initial", {"R1": 13, "R2": 5, "R3": 0})
    registers = st.session_state.get(f"{key}_regs")
    if registers is None:
        registers = {n: to_binary(v, width) for n, v in initial.items()}
        st.session_state[f"{key}_regs"] = registers

    st.markdown("**Register state**")
    st.code(_fmt_regs(registers), language=None)

    names = list(registers.keys())
    c1, c2, c3 = st.columns(3)
    src_a = c1.selectbox("Source A", names, key=f"{key}_srca")
    op = c2.selectbox("Operation", ["TRANSFER", "ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR"], key=f"{key}_op")
    dest = c3.selectbox("Destination", names, key=f"{key}_dest")
    src_b = None
    if op in _OPS_NEEDING_B:
        src_b = st.selectbox("Source B", [n for n in names if n != src_a], key=f"{key}_srcb")

    if st.button("▶ Execute this cycle", key=f"{key}_go"):
        result = apply_cycle(registers, dest, op, src_a, src_b)
        st.session_state[f"{key}_regs"] = result["registers"]
        st.session_state[f"{key}_trace"] = result
        st.rerun()

    trace = st.session_state.get(f"{key}_trace")
    if trace:
        # Executing at least one cycle is the required interaction - the
        # starting register state rendering is not.
        interaction_tracking.mark_interacted(instance_id, "datapath")

        st.divider()
        st.markdown("**The datapath, spatially - this cycle's real active path**")
        src_names = [trace["src_a"]] + ([trace["src_b"]] if trace["src_b"] else [])
        st.markdown(
            _render_datapath_diagram(
                trace["registers"],
                src_names=src_names,
                dest_name=trace["dest"],
                bus_value=trace["detail"]["result_bits"],
                bus_state="active",
                op_label=trace["op"],
                alu_active=(trace["op"] != "TRANSFER"),
            ),
            unsafe_allow_html=True,
        )
        st.caption("Amber = read this cycle. Green = written this cycle. This is the same information as the trace below, shown spatially instead of as a list.")

        st.markdown("**Traced path**")
        path_line = f"{trace['src_a']} ({'source'})"
        if trace["src_b"]:
            path_line += f" + {trace['src_b']}"
        st.code(
            f"1. SOURCE:        {path_line}, read onto the bus\n"
            f"2. TRANSFORM:     {trace['op']} computed by the ALU/shifter\n"
            f"3. RESULT ON BUS: {trace['detail']['result_bits']} = {int(trace['detail']['result_bits'], 2)}\n"
            f"4. DESTINATION:   {trace['dest']} loads this value at the next clock edge",
            language=None,
        )
        st.success(f"**{trace['dest']} = {int(trace['detail']['result_bits'], 2)}**")
        st.markdown("**Register state after**")
        st.code(_fmt_regs(trace["registers"]), language=None)


# --- build_sequence (mini-capstone) -----------------------------------


def _render_build_sequence(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 🏗️ Build the Calculator")
    key = f"datapath_{instance_id}_build"
    target_reg = config.get("target_reg", "R4")
    target_value = config.get("target_value", 7)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Starting registers are shown below. Construct a sequence of cycles so that {target_reg} ends up holding {target_value}. "
            "Each cycle: pick source(s), an operation, and a destination, then execute.",
            why="This is the arc's synthesis: registers, the bus, microoperations, and the ALU, combined into one real, goal-directed sequence you design yourself.",
        )
    st.session_state[key] = True

    initial = config.get("initial", {"R1": 7, "R2": 5, "R3": 0, "R4": 0})
    registers = st.session_state.get(f"{key}_regs")
    if registers is None:
        registers = {n: to_binary(v, width) for n, v in initial.items()}
        st.session_state[f"{key}_regs"] = registers
        st.session_state[f"{key}_history"] = []

    st.info(f"**Goal:** make {target_reg} = {target_value}")
    st.markdown("**Register state**")
    st.code(_fmt_regs(registers), language=None)

    names = list(registers.keys())
    c1, c2, c3 = st.columns(3)
    src_a = c1.selectbox("Source A", names, key=f"{key}_srca")
    op = c2.selectbox("Operation", ["TRANSFER", "ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR"], key=f"{key}_op")
    dest = c3.selectbox("Destination", names, key=f"{key}_dest")
    src_b = None
    if op in _OPS_NEEDING_B:
        src_b = st.selectbox("Source B", [n for n in names if n != src_a], key=f"{key}_srcb")

    bcol1, bcol2 = st.columns(2)
    with bcol1:
        if st.button("▶ Execute cycle", key=f"{key}_go"):
            before = dict(registers)
            result = apply_cycle(registers, dest, op, src_a, src_b)
            history = st.session_state.setdefault(f"{key}_history", [])
            history.append({"cycle": len(history) + 1, "rtl": f"{dest} ← {src_a}" + (f" {op} {src_b}" if src_b else (" " + op if op != "TRANSFER" else "")),
                             "before": before, "after": result["registers"]})
            st.session_state[f"{key}_regs"] = result["registers"]
            st.rerun()
    with bcol2:
        if st.button("↺ Reset sequence", key=f"{key}_reset"):
            st.session_state[f"{key}_regs"] = {n: to_binary(v, width) for n, v in initial.items()}
            st.session_state[f"{key}_history"] = []
            st.rerun()

    history = st.session_state.get(f"{key}_history", [])
    if history:
        st.divider()
        st.markdown("**Cycle history**")
        lines = [f"Cycle {h['cycle']}: {h['rtl']}  →  " + _fmt_regs(h["after"]) for h in history]
        st.code("\n".join(lines), language=None)

    current_target = int(registers[target_reg], 2)
    if current_target == target_value:
        st.success(f"✅ Goal reached: {target_reg} = {target_value} in {len(history)} cycle(s).")
        st.markdown("**Verify your sequence explains itself**")
        st.caption("Re-read the cycle history above: each line is valid RTL, and every intermediate state was real, computed hardware behavior - not scripted.")
    elif history:
        st.warning(f"{target_reg} is currently {current_target}, not yet {target_value}. Keep going, or Reset to try a different sequence.")

    # Executing at least one cycle is the required interaction here.
    if history:
        interaction_tracking.mark_interacted(instance_id, "datapath")


# --- fault_diagnosis -----------------------------------------------------
#
# Every fault is presented purely as evidence a real engineer would have:
# the intended RTL line, the control signals actually executed this
# cycle, and the resulting register (or bus-driver) state. Nothing here
# ever states in prose which control decision was wrong - that would
# turn diagnosis into caption-matching. The diagnosis choice's own
# explanation is the first place the cause is named, and only after a
# diagnosis has been submitted.

_FAULT_LABELS: dict[str, str] = {
    "wrong_destination": "The result was written into the wrong destination register",
    "wrong_operation": "The wrong ALU operation was selected for this cycle",
    "bus_contention": "Two registers were left enabled onto the shared bus at once",
    "correct": "Nothing is wrong - the cycle matches the specification",
}


def _executed_cycle(fault: str, registers: dict[str, str]) -> dict[str, Any]:
    """The actual control signals this cycle executed, per fault type -
    every field here is a raw fact (which source(s), which op, which
    destination were actually used), never a verdict."""
    if fault == "wrong_destination":
        return {"src_a": "R1", "src_b": "R2", "op": "ADD", "dest": "R2"}
    if fault == "wrong_operation":
        return {"src_a": "R1", "src_b": "R2", "op": "AND", "dest": "R3"}
    if fault == "bus_contention":
        return {"src_a": "R1", "src_b": "R2", "op": "ADD", "dest": "R3", "bus_conflict": True}
    return {"src_a": "R1", "src_b": "R2", "op": "ADD", "dest": "R3"}


def _render_fault_diagnosis(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 🩺 Diagnose the Broken Datapath")
    key = f"datapath_{instance_id}_fault"
    fault = config.get("fault", "wrong_operation")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A colleague's cycle was supposed to compute the intended RTL line below. Below it are the actual control signals that executed and the resulting register state - "
            "compare them yourself and diagnose what's wrong before revealing the explanation.",
            why="A working datapath depends on every control decision (which source, which operation, which destination, which driver is enabled) being correct - "
                "diagnosing which one is wrong from raw evidence, rather than being told, is the actual transferable skill.",
        )
    st.session_state[key] = True

    initial = config.get("initial", {"R1": 13, "R2": 5, "R3": 0})
    registers = {n: to_binary(v, width) for n, v in initial.items()}
    intended_rtl = config.get("intended_rtl", "R3 ← R1 + R2")
    executed = _executed_cycle(fault, registers)

    st.markdown(f"**Intended:** `{intended_rtl}`")
    st.markdown("**Starting register state**")
    st.code(_fmt_regs(registers), language=None)

    st.markdown("**Control signals actually executed this cycle**")
    if executed.get("bus_conflict"):
        st.code(
            f"R1 bus-enable: ON\nR2 bus-enable: ON\nOperation selected: {executed['op']}\nDestination: {executed['dest']}",
            language=None,
        )
    else:
        st.code(
            f"Source A: {executed['src_a']}\nSource B: {executed['src_b']}\nOperation selected: {executed['op']}\nDestination: {executed['dest']}",
            language=None,
        )

    st.markdown("**Resulting state**")
    if executed.get("bus_conflict"):
        bus_result = bus_resolve([(True, registers["R1"]), (True, registers["R2"])])
        st.code(f"Bus status: {bus_result['status'].upper()}\nRegister state: unchanged - {_fmt_regs(registers)}", language=None)
        st.markdown(
            _render_datapath_diagram(
                registers,
                src_names=[executed["src_a"], executed["src_b"]],
                dest_name=None,
                bus_state="contention",
                op_label=executed["op"],
                alu_active=False,
            ),
            unsafe_allow_html=True,
        )
    else:
        actual = apply_cycle(registers, executed["dest"], executed["op"], executed["src_a"], executed["src_b"])
        st.code(f"Register state after: {_fmt_regs(actual['registers'])}", language=None)
        st.markdown(
            _render_datapath_diagram(
                actual["registers"],
                src_names=[executed["src_a"]] + ([executed["src_b"]] if executed.get("src_b") else []),
                dest_name=executed["dest"],
                bus_value=actual["registers"][executed["dest"]],
                bus_state="active",
                op_label=executed["op"],
                alu_active=(executed["op"] != "TRANSFER"),
            ),
            unsafe_allow_html=True,
        )
    st.caption("This is the exact same evidence as above, shown spatially: which register(s) were read, whether the bus reached a valid state, and which register was written this cycle.")

    diagnosis_options = ["wrong_destination", "wrong_operation", "bus_contention", "correct"]
    diagnosis = st.selectbox(
        "Based on the evidence above, what actually went wrong?",
        diagnosis_options, format_func=lambda k: _FAULT_LABELS[k],
        key=f"{key}_diag", index=None, placeholder="Pick a diagnosis",
    )
    if diagnosis is not None:
        if diagnosis == fault:
            st.success(f"Correct diagnosis: {_FAULT_LABELS[fault]}.")
            st.session_state[f"{key}_diagnosed"] = True
        else:
            st.error("Not quite - compare the executed control signals (source, operation, destination, bus-enable) against the intended RTL line, one field at a time.")

    if st.session_state.get(f"{key}_diagnosed"):
        st.divider()
        st.markdown("**Why, now that it's diagnosed**")
        if fault == "wrong_destination":
            st.caption("Source and operation both matched the intended RTL - only the destination (R2 instead of R3) differed, which is exactly what wrote the correct computed value into the wrong place.")
        elif fault == "wrong_operation":
            st.caption("Source and destination both matched the intended RTL - only the operation (AND instead of ADD) differed, which is exactly what produced a value that isn't R1+R2.")
        elif fault == "bus_contention":
            st.caption("Both R1 and R2 had their bus-enable set to ON at once - with two drivers active, no valid single value could reach the ALU, so nothing in the register file was safely updated.")
        st.markdown("**Repaired cycle**")
        correct = apply_cycle(registers, "R3", "ADD", "R1", "R2")
        st.code(f"{intended_rtl}  →  R3 = {int(correct['registers']['R3'], 2)}", language=None)
        st.success("✅ Repaired: the intended RTL line now produces the correct result.")

    # Submitting a diagnosis is the required interaction here - the raw
    # evidence rendering on its own is not.
    if st.session_state.get(f"{key}_diag") is not None:
        interaction_tracking.mark_interacted(instance_id, "datapath")
