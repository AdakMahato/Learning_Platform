"""Register System Lab: the Arc 3 engine for Experiences 3.1-3.4.

    single_register - 3.1: individual bit cells -> one grouped register;
                      decimal/binary/width, reusing Arc 1's value/
                      representation/width/interpretation vocabulary.
    load_hold       - 3.2: register vs. a bare flip-flop - input can change
                      freely, but the stored value only updates on an
                      explicit load-and-clock-edge event.
    transfer        - 3.3: R_dest <- R_src between multiple registers,
                      with an explicit before/after snapshot.
    rtl_trace       - 3.4: the same transfers, now read and written as RTL
                      notation, plus the microoperation concept.

    Arc 3 experiences 3.1-3.4
          v
    components.computer_architecture.datapath_model / bits_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import to_binary, unsigned_range
from components.computer_architecture.datapath_model import register_load, register_width_info, rtl_transfer


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "single_register")
    renderer = {
        "single_register": _render_single_register,
        "load_hold": _render_load_hold,
        "transfer": _render_transfer,
        "rtl_trace": _render_rtl_trace,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown register_system_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "regsys")


def _render_bit_row(bits: str, key: str) -> str:
    cols = st.columns(len(bits))
    new_bits = []
    touch = interaction_tracking.make_touch_callback(f"{key}_row")
    for i, col in enumerate(cols):
        with col:
            on = st.checkbox(f"b{len(bits) - 1 - i}", value=bits[i] == "1", key=f"{key}_bit{i}", on_change=touch)
            new_bits.append("1" if on else "0")
    return "".join(new_bits)


# --- Experience 3.1: One Bit Isn't Enough -----------------------------------


def _render_single_register(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown(f"#### 🗄️ {width} Bit Cells, Operated as One Register")
    key = f"regsys_{instance_id}_single"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Enter a decimal value below and watch it become a binary pattern held across these bit cells - then toggle individual bits directly.",
            why="A register is nothing exotic - it's these same bit cells you already know, operated together as one grouped value.",
        )
    st.session_state[key] = True

    low, high = unsigned_range(width)
    default_decimal = min(37, high)
    decimal = st.number_input(
        f"Decimal value ({low}-{high})", min_value=low, max_value=high, value=default_decimal, key=f"{key}_dec",
        on_change=interaction_tracking.make_touch_callback(f"{key}_dec"),
    )
    stored_bits = st.session_state.get(f"{key}_bits", to_binary(int(decimal), width))
    if len(stored_bits) != width:
        stored_bits = to_binary(int(decimal), width)

    if st.session_state.get(f"{key}_last_dec") != decimal:
        stored_bits = to_binary(int(decimal), width)
        st.session_state[f"{key}_last_dec"] = decimal

    st.markdown("**Toggle individual bits directly, or re-enter a decimal value above**")
    bits = _render_bit_row(stored_bits, key)
    st.session_state[f"{key}_bits"] = bits
    st.session_state[f"{key}_last_dec"] = int(bits, 2)

    st.code(f"Register (width={width}): {bits}\nDecimal interpretation: {int(bits, 2)}", language=None)

    info = register_width_info(width)
    st.divider()
    st.markdown("**Register width, precisely**")
    st.code(f"width = {width} bits -> 2^{width} = {info['n_patterns']} possible patterns\nUnsigned range: 0 to {info['max_unsigned']}", language=None)
    guidance_panel.render_explanation(
        "This is exactly Arc 1's 2^n relationship, reused: n bit cells give 2^n distinct patterns. What's new here is calling that group of cells one thing - "
        "a register - with one shared value, one shared width, and one shared interpretation, instead of n independent switches."
    )

    if config.get("show_width_comparison", True):
        st.divider()
        st.markdown("**The same value at different widths - width, range, and precision are three separate ideas**")
        cols = st.columns(3)
        for col, w in zip(cols, (4, 8, 16)):
            with col:
                r = register_width_info(w)
                st.metric(f"{w}-bit", f"{r['n_patterns']:,} patterns")
                st.caption(f"range 0-{r['max_unsigned']:,}")

    # Toggling a bit, or changing the decimal value away from its
    # starting default, is the required interaction - the register
    # simply rendering at its starting value is not.
    if interaction_tracking.was_touched(f"{key}_row") or interaction_tracking.was_touched(f"{key}_dec"):
        interaction_tracking.mark_interacted(instance_id, "regsys")


# --- Experience 3.2: Pack the Bits Together ---------------------------------


def _render_load_hold(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 🔒 A Register Is Not Just a Wire")
    key = f"regsys_{instance_id}_loadhold"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the DATA INPUT below without pressing Load - watch the STORED value. Then press Load and watch it actually change.",
            why="This is the flip-flop D-vs-Q distinction from Arc 2, now applied to a whole register: the input can wander freely, but nothing is remembered until you say so.",
        )
    st.session_state[key] = True

    stored = st.session_state.get(f"{key}_stored", to_binary(0, width))

    st.markdown("**Data input (this can change freely - it is NOT what's stored)**")
    data_bits = _render_bit_row(st.session_state.get(f"{key}_input", to_binary(0, width)), f"{key}_in")
    st.session_state[f"{key}_input"] = data_bits

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Data input (current)", f"{data_bits} = {int(data_bits, 2)}")
    with col2:
        st.metric("Stored register value", f"{stored} = {int(stored, 2)}")

    if st.button("⬆️ Load (clock edge with load enabled)", key=f"{key}_load"):
        new_stored = register_load(stored, data_bits, load_enable=True)
        history = st.session_state.setdefault(f"{key}_history", [])
        history.append({"event": "load", "input": data_bits, "before": stored, "after": new_stored})
        st.session_state[f"{key}_stored"] = new_stored
        st.rerun()

    history = st.session_state.get(f"{key}_history", [])
    if history:
        st.divider()
        st.markdown("**Event history**")
        lines = [f"{i + 1}. input was {h['input']} -> stored went {h['before']} to {h['after']}" for i, h in enumerate(history)]
        st.code("\n".join(lines), language=None)
        guidance_panel.render_explanation(
            "Notice: changing the data input above, by itself, never appears in this history - only a Load event ever changes what's stored. "
            "A register is not RAM (it isn't addressable memory) and it isn't a single flip-flop (it's several of them, wide enough to hold one whole value) - "
            "it's a group of flip-flops that all load together, on the same clock edge, controlled by the same load signal."
        )

    if config.get("show_no_load_check", True):
        st.divider()
        st.caption("Verify it yourself: flip several data-input bits above without pressing Load. The stored register value must not move at all.")

    # Actually pressing Load at least once is the required interaction -
    # changing the data input alone (the point of the exercise being that
    # this does NOT affect storage) must not count.
    if history:
        interaction_tracking.mark_interacted(instance_id, "regsys")


# --- Experience 3.3: Moving a Value Around ----------------------------------

_DEFAULT_REGS = {"R1": 37, "R2": 12, "R3": 0}


def _render_transfer(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### ➡️ Moving a Value Between Registers")
    key = f"regsys_{instance_id}_transfer"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "R1, R2, and R3 each hold a value. Pick a source and a destination and transfer one register's value into another - then check what actually happened to the source.",
            why="A machine that can only remember one value in one place can't do much - moving values between storage locations is the next necessary step.",
        )
    st.session_state[key] = True

    initial = config.get("initial", _DEFAULT_REGS)
    registers = st.session_state.get(f"{key}_regs")
    if registers is None:
        registers = {name: to_binary(val, width) for name, val in initial.items()}
        st.session_state[f"{key}_regs"] = registers

    st.markdown("**Current register state**")
    cols = st.columns(len(registers))
    for col, (name, bits) in zip(cols, registers.items()):
        with col:
            st.metric(name, f"{int(bits, 2)}", help=f"{bits}")

    names = list(registers.keys())
    col1, col2 = st.columns(2)
    with col1:
        src = st.selectbox("Source", names, key=f"{key}_src")
    with col2:
        dest = st.selectbox("Destination", [n for n in names if n != src], key=f"{key}_dest")

    predicted = st.selectbox(f"Predict: after this transfer, what will {dest} hold?", [str(int(bits, 2)) for bits in registers.values()], key=f"{key}_predicted", index=None, placeholder="Pick a value")

    if st.button(f"Run  {dest} ← {src}", key=f"{key}_run"):
        if predicted is None:
            st.info("Make your prediction above first - that's the point of running it.")
        else:
            before = dict(registers)
            after = rtl_transfer(registers, dest, src)
            st.session_state[f"{key}_regs"] = after
            st.session_state[f"{key}_last"] = {"src": src, "dest": dest, "before": before, "after": after, "predicted": predicted}
            st.rerun()

    last = st.session_state.get(f"{key}_last")
    if last:
        # Running the transfer WITH a committed prediction is the
        # required interaction here.
        interaction_tracking.mark_interacted(instance_id, "regsys")

        st.divider()
        st.markdown(f"**{last['dest']} ← {last['src']}**")
        b1, b2 = st.columns(2)
        with b1:
            st.markdown("**Before**")
            st.code("\n".join(f"{n} = {int(v, 2)}" for n, v in last["before"].items()), language=None)
        with b2:
            st.markdown("**After**")
            st.code("\n".join(f"{n} = {int(v, 2)}" for n, v in last["after"].items()), language=None)

        src_unchanged = last["before"][last["src"]] == last["after"][last["src"]]
        if src_unchanged:
            guidance_panel.render_observation(f"{last['src']} still holds its original value - a transfer COPIES the current contents, it never destroys or empties the source.")
        actual = str(int(last["after"][last["dest"]], 2))
        if last["predicted"] == actual:
            guidance_panel.render_observation("Prediction matched.")
        else:
            guidance_panel.render_think_again(f"You predicted {last['predicted']}, but {last['dest']} actually became {actual} - the value copied is {last['src']}'s CURRENT value, at the moment of transfer.")

    if config.get("show_misconception_check", True):
        st.divider()
        st.markdown("**Common misconception, worth ruling out directly**")
        st.caption(f"{last['src'] if last else 'The source'} is not permanently wired to {last['dest'] if last else 'the destination'} after a transfer - run a completely different transfer next and confirm the first pair doesn't keep moving together.")


# --- Experience 3.4: Teach the Machine Its Own Transfer Language ------------


def _render_rtl_trace(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 📝 Register Transfer Language (RTL)")
    key = f"regsys_{instance_id}_rtl"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through this RTL program one line at a time and watch the register state update exactly as each line says.",
            why="RTL is just a compact, precise way of writing the transfers you already performed by hand - a notation for what registers already do, not a new mechanism.",
        )
    st.session_state[key] = True

    initial = config.get("initial", {"R1": 7, "R2": 5, "R3": 0})
    program = config.get("program", [
        {"rtl": "R3 ← R1", "dest": "R3", "op": "TRANSFER", "src_a": "R1", "src_b": None},
        {"rtl": "R3 ← R3 + R2", "dest": "R3", "op": "ADD", "src_a": "R3", "src_b": "R2"},
        {"rtl": "R4 ← R3", "dest": "R4", "op": "TRANSFER", "src_a": "R3", "src_b": None},
    ])
    from components.computer_architecture.datapath_model import apply_cycle

    registers = st.session_state.get(f"{key}_regs")
    step = st.session_state.get(f"{key}_step", 0)
    if registers is None:
        registers = {name: to_binary(val, width) for name, val in initial.items()}
        if "R4" not in registers and any(s["dest"] == "R4" for s in program):
            registers["R4"] = to_binary(0, width)
        st.session_state[f"{key}_regs"] = registers
        st.session_state[f"{key}_step"] = 0
        step = 0

    # Advancing past step 0 only ever happens via a real "Step" click
    # below - that is this stage's required interaction.
    if step > 0:
        interaction_tracking.mark_interacted(instance_id, "regsys")

    st.markdown("**Program (RTL notation)**")
    lines = []
    for i, stage in enumerate(program):
        marker = "-> " if i == step else ("[done] " if i < step else "   ")
        lines.append(f"{marker}Cycle {i + 1}: {stage['rtl']}")
    st.code("\n".join(lines), language=None)

    st.markdown("**Current register state**")
    st.code("\n".join(f"{n} = {int(v, 2)}" for n, v in registers.items()), language=None)

    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("▶ Step", key=f"{key}_step_btn", disabled=step >= len(program)):
            stage = program[step]
            result = apply_cycle(registers, stage["dest"], stage["op"], stage["src_a"], stage.get("src_b"))
            history = st.session_state.setdefault(f"{key}_history", [])
            history.append({"cycle": step + 1, "rtl": stage["rtl"], "before": dict(registers), "after": result["registers"]})
            st.session_state[f"{key}_regs"] = result["registers"]
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with b2:
        if st.button("↺ Reset", key=f"{key}_reset_btn"):
            st.session_state[f"{key}_regs"] = {name: to_binary(val, width) for name, val in initial.items()}
            if "R4" not in st.session_state[f"{key}_regs"] and any(s["dest"] == "R4" for s in program):
                st.session_state[f"{key}_regs"]["R4"] = to_binary(0, width)
            st.session_state[f"{key}_step"] = 0
            st.session_state[f"{key}_history"] = []
            st.rerun()
    with b3:
        st.caption(f"Step {step} / {len(program)}")

    history = st.session_state.get(f"{key}_history", [])
    if history:
        st.divider()
        st.markdown("**State snapshot per cycle**")
        for h in history:
            st.code(f"Cycle {h['cycle']}: {h['rtl']}\nBefore: " + ", ".join(f"{n}={int(v,2)}" for n, v in h["before"].items()) +
                     "\nAfter:  " + ", ".join(f"{n}={int(v,2)}" for n, v in h["after"].items()), language=None)

    if step >= len(program):
        st.success("Program complete - every line executed exactly as written, in order.")
        guidance_panel.render_explanation(
            "Each line above is a **microoperation**: one basic operation on register-held data, executed in one cycle. "
            "A real instruction is eventually broken down into a short sequence of exactly these - not yet how that decomposition or ordering gets decided, which is further ahead than this arc goes."
        )
