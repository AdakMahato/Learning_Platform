"""ATLAS VM & I/O Lab: the Arc 13 (final capstone) engine for Phase 5.

    vm_case_tlb_miss     - TLB miss, PTE present -> NOT a page fault;
                          resolved by a page-table walk + TLB refill.
    vm_case_page_fault   - TLB miss, PTE not present -> a genuine page
                          fault, then real recovery + retry.
    vm_case_protection   - Present=1, Permission=R, Operation=WRITE ->
                          a protection violation, explicitly distinct
                          from a page fault.
    vm_performance_case  - TLB/page-table/cache/memory/page-fault costs
                          combined; identify the dominant term.
    io_controller_fault  - requested=START, actual CONTROL=STOP.
    polling_vs_interrupt - an objective-specific comparison (NOT "which
                          is best").
    dma_fault            - a real wrong DMA destination, diagnosed and
                          repaired.

    Arc 13 (final capstone) Phase 5
          v
    components.computer_architecture.final_capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture import final_capstone_model as fc

_NAMESPACE = "atlasvmio"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "vm_case_tlb_miss")
    renderer = {
        "vm_case_tlb_miss": _render_tlb_miss,
        "vm_case_page_fault": _render_page_fault,
        "vm_case_protection": _render_protection,
        "vm_performance_case": _render_vm_performance,
        "io_controller_fault": _render_io_fault,
        "polling_vs_interrupt": _render_polling_vs_interrupt,
        "dma_fault": _render_dma_fault,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown atlas_vm_io_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_tlb_miss(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔎 Case 1: TLB Miss, PTE Present")
    key = f"{_NAMESPACE}_{instance_id}_tlbmiss"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "TLB reports a miss for this address. The page table shows the PTE IS present. Predict: is this a page fault?",
            why="This distinction gets confused constantly - and the evidence alone should settle it.",
        )
    st.session_state[key] = True

    guess = st.radio("Is a TLB miss with a present PTE a page fault?", ["Yes", "No - it's resolved by a page-table walk and TLB refill; the page was never actually missing"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run the real translation", key=f"{key}_run"):
        st.session_state[f"{key}_result"] = fc.vm_case_tlb_miss_present()
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        r = st.session_state[f"{key}_result"]["result"]
        st.code(f"tlb_hit={r['tlb_hit']}, present={r['present']}, fault_type={r['fault_type']}, physical_address={hex(r['physical_address'])}\npath_taken={r['path_taken']}", language=None)
        if guess.startswith("No"):
            guidance_panel.render_success("Correct - fault_type is None. This resolved via page_table_walk + tlb_refill.")
        else:
            guidance_panel.render_think_again("fault_type is None here - this was resolved by a page-table walk and TLB refill, not a page fault.")


def _render_page_fault(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔎 Case 2: Page Fault")
    key = f"{_NAMESPACE}_{instance_id}_pf"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "TLB misses. This time the page table shows the PTE is NOT present. Predict what ATLAS must do next.",
            why="A genuinely different underlying cause from Case 1 - even though both started with a TLB miss.",
        )
    st.session_state[key] = True

    guess = st.radio("What should happen?", ["Translation fails silently, returning garbage data", "A page fault is raised; the page is brought in, the PTE updated, and the SAME access retried"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run the real translation", key=f"{key}_run"):
        st.session_state[f"{key}_result"] = fc.vm_case_page_fault()
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        case = st.session_state[f"{key}_result"]
        r = case["result"]
        st.code(f"tlb_hit={r['tlb_hit']}, present={r['present']}, fault_type={r['fault_type']}", language=None)
        if guess.startswith("A page fault"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again(f"fault_type = '{r['fault_type']}' - a genuine page fault, requiring real recovery.")

        if st.button("Recover: bring the page in and retry", key=f"{key}_recover"):
            import components.computer_architecture.virtual_memory_model as vm
            vm.resolve_page_fault(case["page_table"], vpn=r["vpn"], pfn=11, permission="RW")
            retry = vm.translate_virtual_address(case["virtual_address"], 16, 4096, case["page_table"], case["tlb"], operation="READ")
            st.session_state[f"{key}_retry"] = retry
            st.rerun()
        if st.session_state.get(f"{key}_retry"):
            retry = st.session_state[f"{key}_retry"]
            st.code(f"retry: fault_type={retry['fault_type']}, physical_address={hex(retry['physical_address'])}", language=None)
            if retry["fault_type"] is None:
                guidance_panel.render_success("✅ Verified - the SAME access now succeeds after recovery.")


def _render_protection(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔎 Case 3: Protection Violation")
    key = f"{_NAMESPACE}_{instance_id}_prot"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Present=1, Permission=R (read-only), Operation=WRITE. Predict what kind of failure this is.",
            why="A third, genuinely distinct outcome - not a page fault, not a TLB event.",
        )
    st.session_state[key] = True

    guess = st.radio("What kind of failure is this?", ["A page fault - the page must not be resident", "A protection violation - the page IS resident, but this operation isn't permitted"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run the real translation", key=f"{key}_run"):
        st.session_state[f"{key}_result"] = fc.vm_case_protection_violation()
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        r = st.session_state[f"{key}_result"]["result"]
        st.code(f"present={r['present']}, permission={r['permission']}, permission_ok={r['permission_ok']}, fault_type={r['fault_type']}", language=None)
        if guess.startswith("A protection"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again(f"present=True here - the page is resident. fault_type = '{r['fault_type']}', not a page fault.")
        guidance_panel.render_explanation("TLB miss, page fault, and protection violation are three genuinely distinct outcomes - you've now produced and distinguished all three from real evidence.")


def _render_vm_performance(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🧮 Which Term Actually Dominates?")
    key = f"{_NAMESPACE}_{instance_id}_vmperf"
    params = dict(tlb_hit_rate=0.9, tlb_time=1.0, page_table_time=8.0, memory_time=12.0, page_fault_rate=0.0001, page_fault_penalty=5_000_000.0)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"TLB hit rate={params['tlb_hit_rate']*100:.0f}%, page-fault rate={params['page_fault_rate']*100:.4f}%, "
            f"page-fault penalty={params['page_fault_penalty']:,.0f} ns. Predict which term dominates effective access time: "
            "ordinary translation, or the rare page fault.",
            why="A tiny rate times an enormous penalty can still dominate - the same rare-event reasoning from Arc 9/10.",
        )
    st.session_state[key] = True

    guess = st.radio("Which term dominates?", ["Ordinary TLB/page-table translation cost", "The rare page-fault contribution"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Calculate", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = fc.vm_performance_case(**params)
        st.code(f"translation_time = {result['translation_time']:.3f} ns\nfault_contribution = {result['fault_contribution']:.3f} ns\ntotal = {result['total']:.3f} ns", language=None)
        dominant = "The rare page-fault contribution" if result["fault_contribution"] > result["translation_time"] else "Ordinary TLB/page-table translation cost"
        if guess == dominant:
            guidance_panel.render_success(f"Correct - {dominant.lower()} dominates.")
        else:
            guidance_panel.render_think_again(f"{dominant} actually dominates here.")


def _render_io_fault(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔌 A Real Controller Fault")
    key = f"{_NAMESPACE}_{instance_id}_iofault"
    phase = st.session_state.get(f"{key}_phase", "evidence")

    if phase == "evidence":
        scenario = fc.io_controller_fault_scenario()
        st.code(f"requested command = {scenario['requested_command']}\ncontroller.control = {scenario['controller']['control']}\ncontroller.status = {scenario['controller']['status']}", language=None)
        st.session_state[f"{key}_ctrl"] = scenario["controller"]
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        diag = st.radio("Diagnose:", ["The device itself is broken", "The wrong command was issued to the controller"], index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p2"):
            if diag.startswith("The wrong command"):
                guidance_panel.render_success("Correct.")
                st.session_state[f"{key}_phase"] = "repair"
                st.rerun()
            else:
                st.warning("Compare `controller.control` against the requested command above.")
    elif phase == "repair":
        if st.button("Issue the correct START command", key=f"{key}_apply"):
            import components.computer_architecture.io_model as io
            io.issue_command(st.session_state[f"{key}_ctrl"], "START", ticks_required=2)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{key}_phase"] = "verify"
            st.rerun()
    elif phase == "verify":
        ctrl = st.session_state[f"{key}_ctrl"]
        st.code(f"control={ctrl['control']}, status={ctrl['status']}", language=None)
        if ctrl["control"] == "START" and ctrl["status"] == "BUSY":
            guidance_panel.render_success("✅ Verified - the device is now genuinely BUSY executing the requested transfer.")


def _render_polling_vs_interrupt(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### ⚖️ Which Strategy Minimizes CPU Consumption?")
    key = f"{_NAMESPACE}_{instance_id}_pvi"
    params = dict(checks=500, cycles_per_check=2, interrupt_rate_per_sec=10_000, handler_cycles=500, clock_rate_hz=2e9)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Device completion takes 500 status checks x 2 cycles, OR the device could interrupt at "
            f"{params['interrupt_rate_per_sec']:,}/sec at {params['handler_cycles']} cycles/handler. "
            "Predict which strategy minimizes CPU consumption for THIS specific workload.",
            why="This is a specific, answerable question - not the vague 'which is best'.",
        )
    st.session_state[key] = True

    guess = st.radio("Which strategy minimizes CPU consumption here?", ["Polling", "Interrupts"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Compute both", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = fc.polling_vs_interrupt_comparison(**params)
        st.code(f"polling: {result['polling_cycles']:.0f} cycles (one-time, for this transfer)\ninterrupt: {result['interrupt_cycles_per_sec']:,.0f} cycles/sec (ongoing rate)", language=None)
        guidance_panel.render_explanation("These two numbers are not even the same UNITS (one-time cost vs. an ongoing rate) - the objective-specific question matters more than a vague 'which is best'.")


def _render_dma_fault(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 📦 A Real DMA Configuration Fault")
    key = f"{_NAMESPACE}_{instance_id}_dmafault"
    phase = st.session_state.get(f"{key}_phase", "evidence")
    intended, faulty = "0x9000", "0x1000"

    if phase == "evidence":
        scenario = fc.dma_fault_scenario(intended, faulty, 512)
        st.code(f"dma.destination = {scenario['dma']['destination']}\ndma.completed = {scenario['dma']['completed']}\nintended destination = {scenario['intended_destination']}", language=None)
        st.session_state[f"{key}_dma"] = scenario["dma"]
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        diag = st.radio("Diagnose:", ["The DMA controller silently failed", "DMA was configured with the wrong destination"], index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p2"):
            if diag.startswith("DMA was configured"):
                guidance_panel.render_success("Correct.")
                st.session_state[f"{key}_phase"] = "repair"
                st.rerun()
            else:
                st.warning(f"The transfer genuinely completed - compare `dma.destination` to the intended destination ({intended}).")
    elif phase == "repair":
        entered = st.text_input("Correct destination:", key=f"{key}_entered")
        if st.button("Reconfigure and re-run", key=f"{key}_apply"):
            if entered.strip() == intended:
                import components.computer_architecture.io_model as io
                fixed = io.new_dma_controller()
                io.configure_dma(fixed, source="DEVICE", destination=intended, direction="device_to_memory", count=512)
                io.start_dma(fixed)
                io.simulate_dma(fixed, chunk=64)
                st.session_state[f"{key}_fixed"] = fixed
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.session_state[f"{key}_phase"] = "verify"
                st.rerun()
            else:
                st.warning(f"The intended destination was stated as {intended}.")
    elif phase == "verify":
        fixed = st.session_state[f"{key}_fixed"]
        st.code(f"destination={fixed['destination']}, completed={fixed['completed']}", language=None)
        if fixed["destination"] == intended and fixed["completed"]:
            guidance_panel.render_success("✅ Verified - the transfer now lands at the intended destination.")
