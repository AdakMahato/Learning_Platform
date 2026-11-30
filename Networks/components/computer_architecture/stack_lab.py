"""Stack Lab: the Arc 5 engine for Experiences 5.3-5.4.

    discover_lifo  - 5.3: bare Last-In-First-Out discipline, with no SP or
                      memory framing yet - push/pop plain values and
                      predict pop order before the mechanism is named.
    stack_machine  - 5.4: the real thing - SP as dedicated CPU state,
                      PUSH/POP wired straight into isa_model_v2, with
                      underflow (pop past sp_initial) and exhaustion
                      (push past stack_limit) demonstrated live, not just
                      described.

TECHNOLOGY NOTE: the stack is rendered as a plain monospace st.code block,
SP-highest-at-top, one line per occupied slot - a vertical LIFO has
exactly one natural layout (top to bottom, in address order), so a
layout-computing library (Graphviz/NetworkX) would add dependency risk
for a shape that needs no layout decision at all. See Arc 5's final
report for the full technology-evaluation writeup.

    Arc 5 experiences 5.3-5.4
          v
    components.computer_architecture.isa_model (v2 PUSH/POP/CPU state)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import assemble_v2, decode_v2, execute_decoded_v2, initial_state_v2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "discover_lifo")
    renderer = {"discover_lifo": _render_discover_lifo, "stack_machine": _render_stack_machine}.get(mode)
    if renderer is None:
        st.error(f"Unknown stack_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "stacklab")


# --- Experience 5.3: bare LIFO discovery ---------------------------------


def _render_discover_lifo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🥞 Last In, First Out")
    key = f"stacklab_{instance_id}_lifo"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Push a few numbers on, one at a time. Before each pop, predict which value will come off.",
            why="This ordering rule - the LAST thing you added is the FIRST thing that comes back off - turns out to be exactly the mechanism a machine needs to remember 'come back here' addresses, before we ever name it that.",
        )
    st.session_state[key] = True

    stack = st.session_state.get(f"{key}_stack", [])

    st.markdown("**Push a value**")
    c1, c2 = st.columns([3, 1])
    with c1:
        val = st.number_input("Value", value=0, step=1, key=f"{key}_val")
    with c2:
        if st.button("PUSH ⬇", key=f"{key}_push"):
            stack.append(int(val))
            st.session_state[f"{key}_stack"] = stack
            interaction_tracking.mark_interacted(instance_id, "stacklab")
            st.rerun()

    st.markdown("**Current stack (top is what a pop would remove next)**")
    if stack:
        lines = [f"{'TOP -> ' if i == len(stack) - 1 else '       '}{v}" for i, v in reversed(list(enumerate(stack)))]
        st.code("\n".join(lines), language=None)
    else:
        st.code("(empty)", language=None)

    if stack:
        predicted = st.selectbox("Predict: what will POP remove next?", sorted(set(stack), reverse=True), key=f"{key}_predicted", index=None, placeholder="Pick a value")
        if st.button("POP ⬆", key=f"{key}_pop", disabled=not stack):
            actual = stack.pop()
            st.session_state[f"{key}_stack"] = stack
            st.session_state[f"{key}_last_pop"] = {"actual": actual, "predicted": predicted}
            interaction_tracking.mark_interacted(instance_id, "stacklab")
            st.rerun()

    last = st.session_state.get(f"{key}_last_pop")
    if last:
        if last["predicted"] is not None and int(last["predicted"]) == last["actual"]:
            guidance_panel.render_success(f"Correct - {last['actual']} was the most recently pushed value still on the stack, so it came off first.")
        else:
            guidance_panel.render_think_again(f"POP removed {last['actual']} - whichever value was pushed MOST RECENTLY always comes off first, regardless of push order overall.")

    guidance_panel.render_explanation(
        "Notice you can only ever see or remove the TOP value - not the third one down, not by index. That restriction is the entire definition of a stack: "
        "add to one end, remove from that SAME end, and the order that creates is always Last-In-First-Out."
    )


# --- Experience 5.4: the real stack machine -------------------------------


def _render_stack(sp: int, sp_initial: int, memory: dict[int, int]) -> str:
    lines = []
    top = max(sp_initial, sp + 6)
    for addr in range(top, sp - 1, -1):
        marker = "SP -> " if addr == sp else "       "
        if addr >= sp_initial:
            lines.append(f"{marker}[{addr}]  (never pushed)")
        else:
            lines.append(f"{marker}[{addr}]  {memory.get(addr, 0)}")
    return "\n".join(lines)


def _render_stack_machine(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📚 The Real Stack: SP, Memory, and Two New Instructions")
    key = f"stacklab_{instance_id}_machine"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "PUSH and POP a register's value for real - watch SP move and Memory change together, then deliberately drive it into underflow and exhaustion.",
            why="A 'stack' in a real machine isn't a separate gadget - it's a small, deliberate convention (SP + ordinary memory + two instructions) layered on hardware you already fully understand.",
        )
    st.session_state[key] = True

    sp_initial = config.get("sp", 999)
    stack_limit = config.get("stack_limit", 996)
    registers = config.get("registers", {1: 7, 2: 5, 3: 12})

    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = initial_state_v2({}, registers, pc=100, sp=sp_initial, stack_limit=stack_limit)
        st.session_state[f"{key}_history"] = []
    state = st.session_state[f"{key}_state"]

    c1, c2, c3 = st.columns(3)
    c1.metric("SP", state["sp"])
    c2.metric("sp_initial (empty)", state["sp_initial"])
    c3.metric("stack_limit", stack_limit)
    st.markdown("**Stack (and the memory just below it)**")
    st.code(_render_stack(state["sp"], state["sp_initial"], state["memory"]), language=None)
    st.code("Registers: " + ", ".join(f"R{i}={v}" for i, v in state["registers"].items()), language=None)

    st.markdown("**Issue an instruction**")
    col1, col2, col3 = st.columns(3)
    with col1:
        push_reg = st.selectbox("PUSH register", list(range(1, 8)), key=f"{key}_pushreg")
        if st.button(f"PUSH R{push_reg}", key=f"{key}_pushbtn"):
            _run_one(key, state, f"PUSH R{push_reg}")
    with col2:
        pop_reg = st.selectbox("POP into register", list(range(1, 8)), key=f"{key}_popreg")
        if st.button(f"POP R{pop_reg}", key=f"{key}_popbtn"):
            _run_one(key, state, f"POP R{pop_reg}")
    with col3:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_state"] = initial_state_v2({}, registers, pc=100, sp=sp_initial, stack_limit=stack_limit)
            st.session_state[f"{key}_history"] = []
            st.rerun()

    history = st.session_state.get(f"{key}_history", [])
    if history:
        interaction_tracking.mark_interacted(instance_id, "stacklab")
        st.divider()
        st.markdown("**Instruction history**")
        for h in history:
            flag = ""
            if h.get("underflow"):
                flag = "  ⚠️ UNDERFLOW - popped with nothing pushed"
            if h.get("exhausted"):
                flag = "  ⚠️ EXHAUSTION - pushed past stack_limit"
            st.code(f"{h['instr']}{flag}\n  " + "\n  ".join(h["microops"]), language=None)

        if any(h.get("underflow") for h in history):
            guidance_panel.render_observation(
                "This machine did not stop you from popping an empty stack - it read whatever stale value happened to sit at that address and kept going. Underflow is a real, silent failure mode, not an automatic error message."
            )
        if any(h.get("exhausted") for h in history):
            guidance_panel.render_observation(
                "Exhaustion is equally silent: PUSH just kept writing downward past stack_limit, into memory that belongs to something else. Nothing in this hardware refuses the write on its own."
            )

    if config.get("show_direction_note", True):
        st.divider()
        st.caption("Convention check: this stack grows DOWNWARD - PUSH decrements SP before writing; POP reads before incrementing SP. SP always names the most-recently-pushed, not-yet-popped slot.")


def _run_one(key: str, state: dict[str, Any], instr: str) -> None:
    decoded = decode_v2(assemble_v2(instr))
    new_state, trace = execute_decoded_v2(state, decoded)
    st.session_state[f"{key}_state"] = new_state
    hist = st.session_state.setdefault(f"{key}_history", [])
    hist.append({
        "instr": instr,
        "microops": [m["action"] for m in trace["microops"]],
        "underflow": trace.get("underflow", False),
        "exhausted": trace.get("exhausted", False),
    })
    st.rerun()
