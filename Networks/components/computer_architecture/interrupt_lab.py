"""Interrupt Lab: the Arc 11 engine for Experience 11.4.

    device_call_intro   - motivate "could the device tell the CPU?" and
                        name the interrupt as a hardware signal, not
                        magic notification.
    interrupt_flow      - a REAL step-through of request -> recognize ->
                        vector -> handler -> return, built on
                        io_model.simulate_interrupt_flow.
    vector_table_lab    - multiple devices, one vector table; predict
                        which handler runs for which source.
    interrupt_vs_polling_numerical - 10,000 interrupts/sec x 500 cycles
                        vs. clock rate -> CPU utilization fraction.
    interrupt_dma_distinction - explicit misconception check:
                        interrupt = notification, not bulk data movement.

    Arc 11 experience 11.4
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
    new_interrupt_state, raise_interrupt, interrupt_recognized, acknowledge_interrupt,
    select_handler, simulate_interrupt_flow, interrupt_cpu_cost, cpu_utilization_fraction,
    polling_cpu_cost,
)

_NAMESPACE = "interrupt"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "interrupt_flow")
    renderer = {
        "device_call_intro": _render_intro,
        "interrupt_flow": _render_flow,
        "vector_table_lab": _render_vector_table,
        "interrupt_vs_polling_numerical": _render_numerical,
        "interrupt_dma_distinction": _render_distinction,
        "compare_lab": _render_compare_lab,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown interrupt_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📞 Could the Device Just... Call You?")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Instead of the CPU repeatedly asking 'are you ready yet?', what if the DEVICE raised a signal the moment "
            "it actually became ready? Predict what hardware mechanism this requires, before it's named.",
            why="Every polling loop wastes cycles on 'not ready' answers. Turning the question around is the next real idea.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What must exist for a device to 'call' the CPU?",
        ["Nothing extra - devices already interrupt CPUs automatically for free", "A dedicated signal line the device can assert, plus CPU logic that checks that line and reacts"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("A dedicated"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("A real signal line - an interrupt request (IRQ) - and CPU logic to notice it are both required. Nothing is free.")
        st.markdown("**Interrupt** - a hardware signal a device (or other source) raises to request the CPU's attention, instead of the CPU asking repeatedly.")
        guidance_panel.render_explanation(
            "This is the same problem you just measured in polling, approached from the other direction: instead of "
            "the CPU spending cycles asking, the device spends a signal telling. The next steps make that flow, and "
            "its own real cost, precise."
        )


def _render_flow(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚡ Step Through a Real Interrupt")
    key = f"{_NAMESPACE}_{instance_id}_flow"
    device_latency = config.get("device_latency", 10)
    recognition_delay = config.get("recognition_delay", 2)
    handler_cycles = config.get("handler_cycles", 500)
    clock_rate_hz = config.get("clock_rate_hz", 2e9)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict the ORDER of these 5 events before revealing the real sequence: device raises request, CPU "
            "recognizes interrupt, handler executes, CPU acknowledges, CPU returns to prior work.",
            why="Each step is a genuinely distinct piece of the mechanism, not decoration.",
        )
    st.session_state[key] = True

    order_guess = st.multiselect(
        "Put these in order (select in sequence):",
        ["CPU returns to prior work", "Device raises interrupt request", "Handler executes", "CPU acknowledges interrupt", "CPU recognizes the pending interrupt"],
        key=f"{key}_order",
    )
    if len(order_guess) == 5 and st.button("Run the real interrupt flow", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        flow = simulate_interrupt_flow(device_latency, recognition_delay, handler_cycles, clock_rate_hz, acknowledge=True)
        correct_order = ["Device raises interrupt request", "CPU recognizes the pending interrupt", "Handler executes", "CPU acknowledges interrupt", "CPU returns to prior work"]
        if order_guess == correct_order:
            guidance_panel.render_success("Correct order.")
        else:
            guidance_panel.render_think_again(f"The real order is: {' -> '.join(correct_order)}")
        st.code(
            f"request_time            = {flow['request_time']}\n"
            f"recognition_time        = {flow['recognition_time']}  (delay = {flow['interrupt_latency']})\n"
            f"handler_start           = {flow['handler_start']}\n"
            f"handler_end             = {flow['handler_end']}\n"
            f"handler_time_seconds    = {flow['handler_time_seconds']:.9f} s\n"
            f"return_time             = {flow['return_time']}\n"
            f"cpu_cycles (handler)    = {flow['cpu_cycles']}\n"
            f"interrupt acknowledged  -> irq_pending = {flow['interrupt_state']['irq_pending']}",
            language=None,
        )
        guidance_panel.render_explanation(
            "The handler itself costs real CPU cycles too - the interrupt isn't free, it's just spent differently "
            "than polling: a burst of work when there's actually something to do, instead of continuous checking."
        )


def _render_vector_table(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗂️ One Signal Line, Many Devices - Which Handler Runs?")
    key = f"{_NAMESPACE}_{instance_id}_vt"
    vector_table = config.get("vector_table", {"KEYBOARD": "handle_keyboard", "DISK": "handle_disk", "TIMER": "handle_timer"})

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Several devices can each raise an interrupt. Predict: how does the CPU know WHICH handler to run for "
            "WHICH device?",
            why="An interrupt without a source identity would run the wrong code for the wrong device.",
        )
    st.session_state[key] = True

    st.write("**Vector table:**")
    st.json(vector_table)
    source = st.selectbox("Which device raised the interrupt?", list(vector_table.keys()), index=None, key=f"{key}_source")
    guess = st.text_input("Which handler should run?", key=f"{key}_guess")
    if source is not None and guess and st.button("Check", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        st.session_state[f"{key}_src"] = source
        st.session_state[f"{key}_g"] = guess
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        actual = select_handler(vector_table, st.session_state[f"{key}_src"])
        if st.session_state[f"{key}_g"].strip() == actual:
            guidance_panel.render_success(f"Correct - {st.session_state[f'{key}_src']} maps to `{actual}`.")
        else:
            guidance_panel.render_think_again(f"{st.session_state[f'{key}_src']} maps to `{actual}`, not '{st.session_state[f'{key}_g']}'.")
        guidance_panel.render_explanation(
            "The interrupt vector is what carries the device's identity forward, mapping a raw signal to the specific "
            "handler that knows how to service that specific device. A wrong mapping means the CPU runs the WRONG "
            "code in response to a real event - a distinct kind of bug from the device never being noticed at all."
        )


def _render_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Interrupts Aren't Free Either")
    key = f"{_NAMESPACE}_{instance_id}_num"
    rate = config.get("interrupt_rate_per_sec", 10_000)
    handler_cycles = config.get("handler_cycles", 500)
    clock_rate_hz = config.get("clock_rate_hz", 2e9)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{rate:,} interrupts/sec arrive, each costing {handler_cycles} handler cycles, on a {clock_rate_hz/1e9:.0f} "
            "GHz CPU. Predict the fraction of total CPU capacity this consumes, BEFORE calculating.",
            why="A rate x cost calculation, same shape as the polling one - but now for events, not continuous checks.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict CPU utilization from interrupt handling (%):", min_value=0.0, max_value=100.0, step=0.1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        cycles_per_sec = interrupt_cpu_cost(rate, handler_cycles)
        util = cpu_utilization_fraction(cycles_per_sec, clock_rate_hz)
        st.code(
            f"CPU cycles/sec used = {rate:,} x {handler_cycles} = {cycles_per_sec:,.0f} cycles/sec\n"
            f"CPU utilization     = {cycles_per_sec:,.0f} / {clock_rate_hz:,.0f} = {util:.4f} = {util*100:.2f}%",
            language=None,
        )
        if abs(guess - util * 100) < 0.05:
            guidance_panel.render_success(f"Correct: {util*100:.2f}%.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}%; it's {util*100:.2f}%.")

        poll_cycles = polling_cpu_cost(rate, 2)
        st.markdown(
            f"For comparison: continuously polling at the same rate with a 2-cycle check would cost "
            f"`{poll_cycles:,.0f}` cycles/sec regardless of whether the device was ever actually ready - interrupts "
            "here spend cycles only when there is real work, which is why the fraction stays small."
        )
        guidance_panel.render_explanation(
            "0.25% CPU utilization is very cheap - but that's a property of THIS rate and cost, not of interrupts in "
            "general. A high enough interrupt rate (interrupt storms) can dominate a CPU exactly the way polling can."
        )


def _render_distinction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❗ Interrupt ≠ DMA")
    key = f"{_NAMESPACE}_{instance_id}_dist"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A device raises an interrupt to say 'I need attention.' Predict: does the interrupt ITSELF move the "
            "device's data into memory?",
            why="This exact confusion - notification vs. bulk data movement - is one of the most common mix-ups in this topic.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "Does raising an interrupt, by itself, transfer data?",
        ["Yes - the interrupt signal carries the data into memory", "No - the interrupt is only a notification; something else (the CPU, or a DMA controller) still has to move the actual data"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("An interrupt is purely a notification signal - it carries no data. Something else must still move the bytes.")
        st.markdown(
            "**Interrupt** = a notification (\"something needs attention now\").\n\n"
            "**DMA** = a bulk data-movement mechanism (moves the actual bytes).\n\n"
            "They compose: a DMA transfer commonly ends by raising an interrupt to say 'the bulk transfer you asked "
            "for is now done' - but the interrupt is the announcement, not the transfer itself."
        )
        guidance_panel.render_explanation(
            "This distinction matters for what's coming next: the next experience asks who actually moves large "
            "blocks of data if not the CPU checking one word at a time - and the answer will raise its OWN interrupt "
            "when finished, which is exactly the composition just described."
        )


def _render_compare_lab(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Polling vs. Interrupt Lab")
    st.caption("Adjust the workload and watch both strategies' real CPU cost recompute.")
    key = f"{_NAMESPACE}_{instance_id}_compare"

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Polling**")
        checks_per_sec = st.slider("Checks needed per second", 1, 20_000, 5_000, key=f"{key}_checks")
        cycles_per_check = st.slider("Cycles per check", 1, 20, 2, key=f"{key}_cpc")
    with c2:
        st.markdown("**Interrupts**")
        events_per_sec = st.slider("Events per second", 1, 20_000, 5_000, key=f"{key}_events")
        handler_cycles = st.slider("Cycles per handler invocation", 10, 2000, 500, key=f"{key}_hc")

    clock_ghz = st.slider("Clock rate (GHz)", 0.5, 5.0, 2.0, step=0.1, key=f"{key}_clock")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    poll_cycles = polling_cpu_cost(checks_per_sec, cycles_per_check)
    int_cycles = interrupt_cpu_cost(events_per_sec, handler_cycles)
    poll_util = cpu_utilization_fraction(poll_cycles, clock_ghz * 1e9)
    int_util = cpu_utilization_fraction(int_cycles, clock_ghz * 1e9)

    st.code(
        f"Polling:    {checks_per_sec:,} checks/sec x {cycles_per_check} cycles = {poll_cycles:,.0f} cycles/sec -> {poll_util*100:.3f}% CPU\n"
        f"Interrupts: {events_per_sec:,} events/sec x {handler_cycles} cycles = {int_cycles:,.0f} cycles/sec -> {int_util*100:.3f}% CPU",
        language=None,
    )
    if poll_cycles < int_cycles:
        st.info("At this rate and cost, **polling** is cheaper - the per-event handler overhead outweighs cheap, frequent checks.")
    elif int_cycles < poll_cycles:
        st.info("At this rate and cost, **interrupts** are cheaper - continuous checking wastes more than occasional handler bursts.")
    else:
        st.info("Both strategies cost the CPU the same at this exact configuration.")
    st.caption("There is no universal winner - drag the sliders to find the crossover point yourself.")
