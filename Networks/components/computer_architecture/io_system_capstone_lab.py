"""I/O System Capstone: the Arc 11 engine for Experience 11.8.

One simulated I/O subsystem, six independent injected faults (A-F), each
walked through the same loop:

    Observe -> Predict -> Diagnose -> Trace -> Repair -> Verify

followed by a Performance Analysis stage and an Arc 12 doorway.

NO FAKE DIAGNOSTICS: every fault's underlying model state is genuinely
inconsistent (built with real io_model calls put into a wrong
configuration) - never a hardcoded "fault_type" label sitting on top of
otherwise-consistent state. Repair calls the SAME io_model mutators a
correct learner action would call; Verify re-derives its confirmation
from that same real state, never from a stored flag.

Known-bug guards deliberately followed here:
  - st.rerun() is called ONLY in the success branch of a repair check.
    A wrong repair attempt falls through to a st.warning() that is
    allowed to actually render (never immediately wiped by a rerun).
  - Every "trace" preview reads a copy.deepcopy() snapshot of the real
    mutable state - never a None/default bypass - so the displayed
    symptom is always the actual current (possibly still-broken) state.

    Arc 11 experience 11.8 (capstone)
          v
    components.computer_architecture.io_model
          v
    Streamlit rendering
"""

from __future__ import annotations

import copy
from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.io_model import (
    new_controller, issue_command, device_step, complete_transfer, simulate_polling,
    new_interrupt_state, raise_interrupt, interrupt_recognized, acknowledge_interrupt,
    select_handler, new_dma_controller, configure_dma, start_dma, simulate_dma,
    simulate_bus_schedule, polling_cpu_cost, interrupt_cpu_cost, dma_cpu_cost,
    cpu_driven_transfer_cost, dma_breakeven_units,
)

_NAMESPACE = "iosystemcapstone"
_FAULT_IDS = ("A", "B", "C", "D", "E", "F")
_FAULT_TITLES = {
    "A": "Fault A - Wrong Controller Command",
    "B": "Fault B - Wrong Polling Condition",
    "C": "Fault C - Interrupt Never Acknowledged",
    "D": "Fault D - Wrong Interrupt Vector Mapping",
    "E": "Fault E - DMA Configured With the Wrong Destination",
    "F": "Fault F - Bus Arbitration Starving a Requester",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "capstone_intro")
    if mode == "capstone_intro":
        _render_intro(instance_id, config)
    elif mode == "capstone_fault":
        fault_id = config.get("fault_id", "A")
        _render_fault(instance_id, config, fault_id)
    elif mode == "capstone_performance":
        _render_performance(instance_id, config)
    elif mode == "capstone_doorway":
        _render_doorway(instance_id, config)
    else:
        st.error(f"Unknown io_system_capstone_lab mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# ---------------------------------------------------------------- intro ---

def _render_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🛠️ Break the I/O System")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    guidance_panel.render_instruction(
        "The I/O subsystem you've been building - controller, polling, interrupts, DMA, and the shared bus - has six "
        "independent faults hiding in it. Each one is a REAL inconsistency in the underlying state, not a scripted "
        "label. For each fault you will:"
    )
    st.markdown(
        "1. **Observe** the reported symptom\n"
        "2. **Predict** what's likely wrong before looking closer\n"
        "3. **Diagnose** the root cause from the real state\n"
        "4. **Trace** the actual (unmodified) system state that produces the symptom\n"
        "5. **Repair** it by taking the genuine corrective action\n"
        "6. **Verify** the repair against freshly re-derived state"
    )
    for fid in _FAULT_IDS:
        st.markdown(f"- **{fid}**: {_FAULT_TITLES[fid].split(' - ', 1)[1]}")
    guidance_panel.render_explanation(
        "Every fault touches a different part of the subsystem - no single fix will resolve more than one. Work "
        "through them one at a time."
    )


# ------------------------------------------------------------- dispatch ---

def _render_fault(instance_id: str, config: dict[str, Any], fault_id: str) -> None:
    st.markdown(f"### 🔧 {_FAULT_TITLES.get(fault_id, fault_id)}")
    handlers = {
        "A": _fault_a, "B": _fault_b, "C": _fault_c,
        "D": _fault_d, "E": _fault_e, "F": _fault_f,
    }
    handler = handlers.get(fault_id)
    if handler is None:
        st.error(f"Unknown fault id: '{fault_id}'")
        return
    handler(instance_id, config)


def _phase(key: str) -> str:
    return st.session_state.get(f"{key}_phase", "observe")


def _advance(key: str, next_phase: str) -> None:
    st.session_state[f"{key}_phase"] = next_phase


# ------------------------------------------------------------- Fault A ---

def _fault_a(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_A"
    if f"{key}_ctrl" not in st.session_state:
        ctrl = new_controller()
        issue_command(ctrl, "RESET", ticks_required=5)  # wrong command: never actually starts the device
        st.session_state[f"{key}_ctrl"] = ctrl
    ctrl = st.session_state[f"{key}_ctrl"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(
            "A technician reports: 'I issued a command to start the transfer 500 simulated cycles ago. The device "
            "status is still showing IDLE. Nothing has happened.'"
        )
        if st.button("Predict the cause", key=f"{key}_to_predict"):
            _advance(key, "predict")
            st.rerun()

    elif phase == "predict":
        guess = st.radio(
            "Before looking at any state, what's your best guess?",
            ["The device itself is physically broken", "The wrong command was issued to the controller", "The interrupt is masked", "The bus is oversubscribed"],
            index=None, key=f"{key}_predict_guess",
        )
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_to_diagnose"):
            st.session_state[f"{key}_predict"] = guess
            _advance(key, "diagnose")
            st.rerun()

    elif phase == "diagnose":
        st.markdown(f"Your prediction: *{st.session_state.get(f'{key}_predict')}*")
        options = ["The device itself is physically broken", "The wrong command was issued to the controller", "The interrupt is masked", "The bus is oversubscribed"]
        diag = st.radio("Now diagnose - inspect the real controller state below first, then choose:", options, index=None, key=f"{key}_diag")
        st.code(f"controller = {ctrl}", language=None)
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_confirm_diag"):
            if diag == "The wrong command was issued to the controller":
                guidance_panel.render_success(f"Correct - `control` register reads `'{ctrl['control']}'`, not `'START'`. Status stayed IDLE because RESET never starts a device.")
                _advance(key, "trace")
                st.rerun()
            else:
                st.warning("Look at the `control` field in the state above - it does not read `'START'`.")

    elif phase == "trace":
        snapshot = copy.deepcopy(ctrl)
        st.code(f"controller (real, unmodified) = {snapshot}", language=None)
        guidance_panel.render_explanation("`control='RESET'`, `status='IDLE'` - this device was never actually told to start.")
        if st.button("Proceed to repair", key=f"{key}_to_repair"):
            _advance(key, "repair")
            st.rerun()

    elif phase == "repair":
        st.markdown("Issue the correct command to the controller.")
        cmd = st.selectbox("Command to issue:", ["NONE", "START", "STOP", "RESET", "ENABLE", "DISABLE"], key=f"{key}_cmd")
        ticks = st.number_input("ticks_required (if starting):", min_value=1, value=5, key=f"{key}_ticks")
        if st.button("Issue command", key=f"{key}_apply"):
            if cmd == "START":
                issue_command(ctrl, "START", ticks_required=int(ticks))
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify")
                st.rerun()
            else:
                st.warning(f"Issuing '{cmd}' will not move the device out of IDLE. Choose the command that actually begins a transfer.")

    elif phase == "verify":
        st.markdown(f"**Post-repair state:** `control={ctrl['control']}`, `status={ctrl['status']}`")
        if ctrl["control"] == "START" and ctrl["status"] == "BUSY":
            guidance_panel.render_success("✅ Verified - the controller is now genuinely BUSY executing the transfer.")
            st.markdown("**Performance note:** the wrong command cost 500 cycles of wall-clock time with zero progress - a control-path bug, not a data-path bug, but still a real performance cost.")
        else:
            st.warning("State doesn't show a started transfer yet - return to Repair.")


# ------------------------------------------------------------- Fault B ---

def _fault_b(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_B"
    if f"{key}_ctrl" not in st.session_state:
        ctrl = new_controller()
        issue_command(ctrl, "START", ticks_required=5)
        st.session_state[f"{key}_ctrl"] = ctrl
        st.session_state[f"{key}_poll_target"] = "BUSY"  # wrong: should be READY
    ctrl = st.session_state[f"{key}_ctrl"]
    poll_target = st.session_state[f"{key}_poll_target"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(
            "The polling loop reports the device 'ready' after just 1 check, and immediately proceeds to read data. "
            "The data register still reads 0 - the transfer clearly isn't finished."
        )
        if st.button("Predict the cause", key=f"{key}_to_predict"):
            _advance(key, "predict")
            st.rerun()

    elif phase == "predict":
        guess = st.radio(
            "Best guess?",
            ["The controller was given the wrong command", "The polling loop is checking for the wrong status value", "The interrupt vector is wrong", "DMA is misconfigured"],
            index=None, key=f"{key}_predict_guess",
        )
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_to_diagnose"):
            st.session_state[f"{key}_predict"] = guess
            _advance(key, "diagnose")
            st.rerun()

    elif phase == "diagnose":
        st.markdown(f"Your prediction: *{st.session_state.get(f'{key}_predict')}*")
        st.code(f"controller = {ctrl}\npolling loop configured to poll_for_status = '{poll_target}'", language=None)
        options = ["The controller was given the wrong command", "The polling loop is checking for the wrong status value", "The interrupt vector is wrong", "DMA is misconfigured"]
        diag = st.radio("Diagnose:", options, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_confirm_diag"):
            if diag == "The polling loop is checking for the wrong status value":
                guidance_panel.render_success(f"Correct - the loop polls for `'{poll_target}'`, which the controller already satisfies while merely BUSY, long before the transfer is actually done.")
                _advance(key, "trace")
                st.rerun()
            else:
                st.warning(f"The controller's own command sequence is fine. Look at what status value the polling loop is actually checking for: `'{poll_target}'`.")

    elif phase == "trace":
        r = simulate_polling(copy.deepcopy(ctrl), poll_for_status=poll_target, max_checks=50)
        st.code(f"simulate_polling(poll_for_status='{poll_target}') -> {r}", language=None)
        guidance_panel.render_explanation(f"It reports complete after just {r['checks']} check(s) because BUSY is true almost immediately - not because the device is actually done.")
        if st.button("Proceed to repair", key=f"{key}_to_repair"):
            _advance(key, "repair")
            st.rerun()

    elif phase == "repair":
        st.markdown("Set the polling loop to check for the correct completion status.")
        new_target = st.selectbox("poll_for_status:", ["IDLE", "BUSY", "READY", "DONE", "ERROR"], key=f"{key}_newtarget")
        if st.button("Apply polling condition", key=f"{key}_apply"):
            if new_target == "READY":
                st.session_state[f"{key}_poll_target"] = "READY"
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify")
                st.rerun()
            else:
                st.warning("The controller only reaches READY once its tick count is satisfied - that's the correct condition to poll for.")

    elif phase == "verify":
        ctrl2 = new_controller()
        issue_command(ctrl2, "START", ticks_required=5)
        r = simulate_polling(ctrl2, poll_for_status=st.session_state[f"{key}_poll_target"], max_checks=50)
        st.code(f"corrected simulate_polling(poll_for_status='READY') -> {r}", language=None)
        if r["completed"] and r["final_status"] == "READY" and r["checks"] > 1:
            complete_transfer(ctrl2)
            guidance_panel.render_success(f"✅ Verified - it now takes {r['checks']} genuine checks and the device is actually READY before proceeding.")
            st.markdown("**Performance note:** polling for the wrong condition doesn't just under-report - it can make an incomplete transfer look finished, which is far worse than merely being slow.")
        else:
            st.warning("Not yet correctly repaired - return to Repair.")


# ------------------------------------------------------------- Fault C ---

def _fault_c(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_C"
    if f"{key}_istate" not in st.session_state:
        istate = new_interrupt_state()
        raise_interrupt(istate, "DISK")
        # handler "ran" but the acknowledge step was skipped - irq_pending stays True
        st.session_state[f"{key}_istate"] = istate
        st.session_state[f"{key}_handler_runs"] = 1
    istate = st.session_state[f"{key}_istate"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(
            f"The disk interrupt handler has now run {st.session_state[f'{key}_handler_runs']} time(s) for what should "
            "have been a single completed transfer. Each time it finishes, the CPU immediately re-enters the handler again."
        )
        if st.button("Predict the cause", key=f"{key}_to_predict"):
            _advance(key, "predict")
            st.rerun()

    elif phase == "predict":
        guess = st.radio(
            "Best guess?",
            ["The device is raising a new interrupt every time, legitimately", "The interrupt is never being acknowledged, so it still looks pending", "The vector table points at the wrong handler", "This is a bus contention issue"],
            index=None, key=f"{key}_predict_guess",
        )
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_to_diagnose"):
            st.session_state[f"{key}_predict"] = guess
            _advance(key, "diagnose")
            st.rerun()

    elif phase == "diagnose":
        st.markdown(f"Your prediction: *{st.session_state.get(f'{key}_predict')}*")
        st.code(f"interrupt_state = {istate}", language=None)
        options = ["The device is raising a new interrupt every time, legitimately", "The interrupt is never being acknowledged, so it still looks pending", "The vector table points at the wrong handler", "This is a bus contention issue"]
        diag = st.radio("Diagnose:", options, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_confirm_diag"):
            if diag == "The interrupt is never being acknowledged, so it still looks pending":
                guidance_panel.render_success("Correct - `irq_pending` is still `True` after the handler ran. Nothing ever cleared it.")
                _advance(key, "trace")
                st.rerun()
            else:
                st.warning("Check `irq_pending` in the real state above after the handler supposedly finished.")

    elif phase == "trace":
        snapshot = copy.deepcopy(istate)
        st.code(f"interrupt_state (real, unmodified) = {snapshot}", language=None)
        guidance_panel.render_explanation(f"`interrupt_recognized()` still returns `{interrupt_recognized(istate)}` - as far as the CPU can tell, this interrupt has never been handled at all.")
        if st.button("Proceed to repair", key=f"{key}_to_repair"):
            _advance(key, "repair")
            st.rerun()

    elif phase == "repair":
        st.markdown("The handler must acknowledge the interrupt once it has genuinely serviced it.")
        if st.button("Acknowledge interrupt", key=f"{key}_apply"):
            acknowledge_interrupt(istate)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            _advance(key, "verify")
            st.rerun()

    elif phase == "verify":
        st.markdown(f"**Post-repair state:** `irq_pending={istate['irq_pending']}`")
        if not istate["irq_pending"] and not interrupt_recognized(istate):
            guidance_panel.render_success("✅ Verified - the interrupt is cleared; the handler will not re-enter for this event.")
            st.markdown("**Performance note:** an un-acknowledged interrupt doesn't just waste cycles - left unresolved it can re-trigger the handler indefinitely, consuming far more CPU time than the original transfer ever would have.")
        else:
            st.warning("Still pending - return to Repair.")


# ------------------------------------------------------------- Fault D ---

def _fault_d(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_D"
    if f"{key}_vt" not in st.session_state:
        st.session_state[f"{key}_vt"] = {"DISK": "handle_disk", "KEYBOARD": "handle_disk"}  # KEYBOARD wrongly mapped
    vt = st.session_state[f"{key}_vt"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(
            "Every time the keyboard raises an interrupt, disk-handling code runs instead - no keystroke is ever "
            "actually processed."
        )
        if st.button("Predict the cause", key=f"{key}_to_predict"):
            _advance(key, "predict")
            st.rerun()

    elif phase == "predict":
        guess = st.radio(
            "Best guess?",
            ["The keyboard controller was given the wrong command", "The vector table maps KEYBOARD to the wrong handler", "The keyboard's interrupt is masked", "DMA is stealing the keyboard's data"],
            index=None, key=f"{key}_predict_guess",
        )
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_to_diagnose"):
            st.session_state[f"{key}_predict"] = guess
            _advance(key, "diagnose")
            st.rerun()

    elif phase == "diagnose":
        st.markdown(f"Your prediction: *{st.session_state.get(f'{key}_predict')}*")
        st.json(vt)
        options = ["The keyboard controller was given the wrong command", "The vector table maps KEYBOARD to the wrong handler", "The keyboard's interrupt is masked", "DMA is stealing the keyboard's data"]
        diag = st.radio("Diagnose:", options, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_confirm_diag"):
            if diag == "The vector table maps KEYBOARD to the wrong handler":
                guidance_panel.render_success(f"Correct - `select_handler(vector_table, 'KEYBOARD')` returns `'{select_handler(vt, 'KEYBOARD')}'`, not a keyboard handler.")
                _advance(key, "trace")
                st.rerun()
            else:
                st.warning("Look up KEYBOARD in the vector table above - which handler name does it actually resolve to?")

    elif phase == "trace":
        snapshot = copy.deepcopy(vt)
        st.code(f"vector_table (real, unmodified) = {snapshot}\nselect_handler(vt, 'KEYBOARD') = '{select_handler(vt, 'KEYBOARD')}'", language=None)
        guidance_panel.render_explanation("This is a routing bug, not a signaling bug - the interrupt IS being recognized, but dispatched to the wrong code.")
        if st.button("Proceed to repair", key=f"{key}_to_repair"):
            _advance(key, "repair")
            st.rerun()

    elif phase == "repair":
        st.markdown("Fix the vector table entry for KEYBOARD.")
        new_handler = st.text_input("Correct handler name for KEYBOARD:", key=f"{key}_newhandler")
        if st.button("Fix vector table entry", key=f"{key}_apply"):
            if new_handler.strip() == "handle_keyboard":
                vt["KEYBOARD"] = "handle_keyboard"
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify")
                st.rerun()
            else:
                st.warning("The convention used elsewhere in this table is `handle_<device>` - what should KEYBOARD's entry read?")

    elif phase == "verify":
        st.markdown(f"**Post-repair vector table:** {vt}")
        if select_handler(vt, "KEYBOARD") == "handle_keyboard":
            guidance_panel.render_success("✅ Verified - KEYBOARD now correctly dispatches to `handle_keyboard`.")
            st.markdown("**Performance note:** this bug cost zero extra cycles - the interrupt overhead was identical - but it produced a completely wrong OUTCOME. Not every I/O bug shows up as a performance number.")
        else:
            st.warning("Not yet correct - return to Repair.")


# ------------------------------------------------------------- Fault E ---

def _fault_e(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_E"
    intended_destination = "0x9000"
    if f"{key}_dma" not in st.session_state:
        dma = new_dma_controller()
        configure_dma(dma, source="DISK_CONTROLLER", destination="0x1000", direction="device_to_memory", count=512)  # wrong destination only
        start_dma(dma)
        simulate_dma(dma, chunk=64)
        st.session_state[f"{key}_dma"] = dma
    dma = st.session_state[f"{key}_dma"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(
            f"The DMA transfer reports `completed=True`, but the buffer at the intended address ({intended_destination}) "
            "is still empty. The application reading from that buffer sees nothing."
        )
        if st.button("Predict the cause", key=f"{key}_to_predict"):
            _advance(key, "predict")
            st.rerun()

    elif phase == "predict":
        guess = st.radio(
            "Best guess?",
            ["The DMA controller silently failed", "The DMA was configured with the wrong parameter", "The interrupt announcing completion was never sent", "The bus was oversubscribed during the transfer"],
            index=None, key=f"{key}_predict_guess",
        )
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_to_diagnose"):
            st.session_state[f"{key}_predict"] = guess
            _advance(key, "diagnose")
            st.rerun()

    elif phase == "diagnose":
        st.markdown(f"Your prediction: *{st.session_state.get(f'{key}_predict')}*")
        st.code(f"dma = {dma}\nintended_destination = '{intended_destination}'", language=None)
        options = ["The DMA controller silently failed", "The DMA was configured with the wrong parameter", "The interrupt announcing completion was never sent", "The bus was oversubscribed during the transfer"]
        diag = st.radio("Diagnose - exactly ONE configuration parameter is wrong. Which?", options, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_confirm_diag"):
            if diag == "The DMA was configured with the wrong parameter":
                guidance_panel.render_success(f"Correct - `destination='{dma['destination']}'`, but the intended buffer was `'{intended_destination}'`. Source, direction, and count are all correct - only the destination is wrong.")
                _advance(key, "trace")
                st.rerun()
            else:
                st.warning(f"The transfer genuinely completed (`completed={dma['completed']}`) and no bus schedule is involved yet - compare `destination` to the intended address.")

    elif phase == "trace":
        snapshot = copy.deepcopy(dma)
        st.code(f"dma (real, unmodified) = {snapshot}\nintended_destination = '{intended_destination}'", language=None)
        guidance_panel.render_explanation("Every byte really did move - just to the wrong place. This is a configuration bug, not a movement bug.")
        if st.button("Proceed to repair", key=f"{key}_to_repair"):
            _advance(key, "repair")
            st.rerun()

    elif phase == "repair":
        st.markdown("Reconfigure the DMA transfer with the correct destination (source, direction, and count are already correct).")
        new_dest = st.text_input("Destination address:", key=f"{key}_newdest")
        if st.button("Reconfigure DMA", key=f"{key}_apply"):
            if new_dest.strip() == intended_destination:
                fresh = new_dma_controller()
                configure_dma(fresh, source="DISK_CONTROLLER", destination=intended_destination, direction="device_to_memory", count=512)
                start_dma(fresh)
                st.session_state[f"{key}_dma"] = fresh
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify")
                st.rerun()
            else:
                st.warning(f"The intended buffer address was stated as {intended_destination} - use that exact value.")

    elif phase == "verify":
        dma2 = st.session_state[f"{key}_dma"]
        simulate_dma(dma2, chunk=64)
        st.code(f"corrected dma = {dma2}", language=None)
        if dma2["completed"] and dma2["destination"] == intended_destination:
            guidance_panel.render_success(f"✅ Verified - transfer completed with `destination='{dma2['destination']}'`, matching the intended buffer.")
            st.markdown("**Performance note:** this fix cost nothing in cycles - the original wall-clock transfer time is unchanged. The bug was purely about correctness, a reminder that fast and correct are independent properties.")
        else:
            st.warning("Not yet correctly repaired - return to Repair.")


# ------------------------------------------------------------- Fault F ---

def _fault_f(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_F"
    demand = {"CPU": 40, "DMA": 45, "IOP": 5}
    priority_order = ["CPU", "DMA", "IOP"]
    if f"{key}_policy" not in st.session_state:
        st.session_state[f"{key}_policy"] = "fixed_priority"
    policy = st.session_state[f"{key}_policy"]
    phase = _phase(key)

    original_sched = simulate_bus_schedule(demand, policy="fixed_priority", priority_order=priority_order)

    if phase == "observe":
        guidance_panel.render_observation(
            f"The I/O processor (IOP) needs only {demand['IOP']} bus cycles to finish its work, but it is taking far "
            f"longer than that in practice - it waited {original_sched['wait_cycles']['IOP']} cycles before getting the bus at all."
        )
        if st.button("Predict the cause", key=f"{key}_to_predict"):
            _advance(key, "predict")
            st.rerun()

    elif phase == "predict":
        guess = st.radio(
            "Best guess?",
            ["The IOP's controller was given the wrong command", "The bus arbitration policy is starving the IOP", "The IOP's interrupt vector is wrong", "The IOP's DMA is misconfigured"],
            index=None, key=f"{key}_predict_guess",
        )
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_to_diagnose"):
            st.session_state[f"{key}_predict"] = guess
            _advance(key, "diagnose")
            st.rerun()

    elif phase == "diagnose":
        st.markdown(f"Your prediction: *{st.session_state.get(f'{key}_predict')}*")
        st.code(f"demand = {demand}\npolicy = '{policy}'\npriority_order = {priority_order}\nwait_cycles = {original_sched['wait_cycles']}", language=None)
        options = ["The IOP's controller was given the wrong command", "The bus arbitration policy is starving the IOP", "The IOP's interrupt vector is wrong", "The IOP's DMA is misconfigured"]
        diag = st.radio("Diagnose:", options, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_confirm_diag"):
            if diag == "The bus arbitration policy is starving the IOP":
                guidance_panel.render_success(f"Correct - under fixed-priority with CPU and DMA both ranked above IOP, IOP waits {original_sched['wait_cycles']['IOP']} cycles even though its own demand is tiny.")
                _advance(key, "trace")
                st.rerun()
            else:
                st.warning("No controller, vector, or DMA state is involved in this fault - look at the arbitration schedule's wait_cycles above.")

    elif phase == "trace":
        st.code(f"fixed_priority timeline (first 15 cycles) = {original_sched['timeline'][:15]}\nwait_cycles = {original_sched['wait_cycles']}\ntotal_cycles = {original_sched['total_cycles']}", language=None)
        guidance_panel.render_explanation("CPU and DMA together demand 85 of the bus's cycles at high priority; IOP's 5-cycle need keeps losing arbitration until both are satisfied.")
        if st.button("Proceed to repair", key=f"{key}_to_repair"):
            _advance(key, "repair")
            st.rerun()

    elif phase == "repair":
        st.markdown("Choose an arbitration policy that will stop starving the IOP.")
        new_policy = st.selectbox("Arbitration policy:", ["fixed_priority", "round_robin"], key=f"{key}_newpolicy")
        if st.button("Apply arbitration policy", key=f"{key}_apply"):
            if new_policy == "round_robin":
                st.session_state[f"{key}_policy"] = "round_robin"
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify")
                st.rerun()
            else:
                st.warning("Fixed-priority is what caused the starvation - keeping it will keep IOP waiting near the back of every round.")

    elif phase == "verify":
        rr_sched = simulate_bus_schedule(demand, policy="round_robin")
        st.code(f"round_robin wait_cycles = {rr_sched['wait_cycles']}  (was {original_sched['wait_cycles']} under fixed_priority)", language=None)
        if rr_sched["wait_cycles"]["IOP"] < original_sched["wait_cycles"]["IOP"]:
            guidance_panel.render_success(f"✅ Verified - IOP's wait dropped from {original_sched['wait_cycles']['IOP']} to {rr_sched['wait_cycles']['IOP']} cycles under round-robin.")
            st.markdown("**Performance note:** total bus-cycles granted didn't change - round-robin just stopped concentrating all the waiting on one requester. This is a fairness fix, not a throughput fix.")
        else:
            st.warning("Not yet repaired - return to Repair.")


# --------------------------------------------------------- performance ---

def _render_performance(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 📊 Performance Analysis - Putting It All Together")
    key = f"{_NAMESPACE}_{instance_id}_perf"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    guidance_panel.render_task_intro(
        "One workload: an 8 MiB block must move from a disk controller into memory, 10,000 times per second a "
        "smaller status event must also be serviced. Predict which strategy - pure polling, pure interrupts, or "
        "DMA with interrupt-based completion - costs the CPU the least, before the numbers are computed.",
        why="This is the same cost-accounting discipline from Arc 9, applied to the full I/O stack you just repaired.",
    )

    guess = st.radio(
        "Which strategy costs the CPU the fewest cycles for the big 8 MiB transfer?",
        ["Pure polling (CPU checks status repeatedly until done)", "DMA with an interrupt on completion (CPU configures DMA, does other work, handles one interrupt at the end)"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Compute all costs", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        size_bytes = 8 * 2**20
        cdt = cpu_driven_transfer_cost(size_bytes, 8, 6)
        dma_cycles = dma_cpu_cost(1000, 300)
        status_poll_cycles = polling_cpu_cost(10_000, 2)
        status_interrupt_cycles = interrupt_cpu_cost(10_000, 500)
        be = dma_breakeven_units(dma_cycles, 6)

        st.code(
            f"Big transfer, CPU-driven word-by-word: {cdt['cycles']:,.0f} cycles\n"
            f"Big transfer, DMA setup+completion:     {dma_cycles:,.0f} cycles\n\n"
            f"Small recurring status event, 10,000/sec:\n"
            f"  polled (2 cyc/check):     {status_poll_cycles:,.0f} cycles/sec\n"
            f"  interrupt (500 cyc/each): {status_interrupt_cycles:,.0f} cycles/sec\n\n"
            f"DMA break-even point: {be:.2f} -> {int(be) + 1} units (below this, CPU-driven can be cheaper)",
            language=None,
        )
        if guess.startswith("DMA"):
            guidance_panel.render_success(f"Correct - DMA costs the CPU only {dma_cycles:,.0f} cycles vs. {cdt['cycles']:,.0f} for a CPU-driven word-by-word transfer.")
        else:
            guidance_panel.render_think_again(f"DMA costs only {dma_cycles:,.0f} CPU cycles; CPU-driven costs {cdt['cycles']:,.0f}.")
        guidance_panel.render_explanation(
            "Notice the SECOND result went the other way: for a frequent, small, predictable event, polling "
            f"({status_poll_cycles:,.0f} cycles/sec) beats interrupts ({status_interrupt_cycles:,.0f} cycles/sec) here, "
            "because each interrupt's handler overhead outweighs a cheap poll at this rate. There is no universally "
            "'best' strategy - only a best strategy for a given size, rate, and cost structure."
        )


# ------------------------------------------------------------- doorway ---

def _render_doorway(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🚪 One Machine Is No Longer Enough")
    key = f"{_NAMESPACE}_{instance_id}_doorway"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    guidance_panel.render_explanation(
        "Everything in this arc assumed one CPU, one memory, one bus, and devices that talk to that single machine. "
        "But a DMA controller writing into memory while a CPU also reads and writes that same memory is already a "
        "hint of a bigger question: what happens when there is more than one processor, each with its own view of "
        "memory, all sharing the same underlying data? That question - and what it takes to keep multiple "
        "processors' views of memory consistent - is where the next arc begins."
    )
    st.caption("Arc 12 is not part of this build.")
