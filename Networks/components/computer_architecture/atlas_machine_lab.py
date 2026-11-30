"""ATLAS Machine Lab: the Arc 13 (final capstone) engine for Phase 0
(Machine Check-in) and Phase 1 (Read the Machine).

    architecture_overview   - the full ATLAS topology, inspectable
                            subsystem-by-subsystem from real snapshot
                            state (Phase 0).
    integration_prediction  - three short predict/reveal integration
                            questions spanning memory/VM/coherence
                            (Phase 0).
    instruction_probe       - ADD R3,R1,R2 with R1=17,R2=-6: predict R3,
                            then the real register-read -> ALU ->
                            write-back trace (Phase 1).
    memory_probe            - LOAD R4,[R2+12] with R2=0x2010: predict the
                            effective address (Phase 1).
    memory_journey          - the full, stepable EA -> VA -> VPN/offset
                            -> TLB -> page table -> PFN/offset -> PA ->
                            cache -> memory trace, built from real
                            virtual_memory_model + cache_model calls
                            (Phase 1) - the major integration moment.

    Arc 13 (final capstone) Phase 0 / Phase 1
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
from components.computer_architecture.isa_model import alu_apply, effective_address
from components.computer_architecture import cache_model

_NAMESPACE = "atlasmachine"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "architecture_overview")
    renderer = {
        "architecture_overview": _render_overview,
        "integration_prediction": _render_integration_prediction,
        "instruction_probe": _render_instruction_probe,
        "memory_probe": _render_memory_probe,
        "memory_journey": _render_memory_journey,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown atlas_machine_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _get_machine() -> dict[str, Any]:
    if "atlas_machine" not in st.session_state:
        st.session_state["atlas_machine"] = fc.new_atlas_machine()
    return st.session_state["atlas_machine"]


def _render_overview(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🖥️ ATLAS")
    st.caption("The same machine you built across Arcs 1–12 - now operating as one complete system.")
    machine = _get_machine()
    key = f"{_NAMESPACE}_{instance_id}_overview"
    if key not in st.session_state:
        st.session_state[key] = True

    st.code(
        "ATLAS\n"
        "  Core 0 [pipeline, L1I, L1D, TLB] --.\n"
        "  Core 1 [pipeline, L1I, L1D, TLB] --+-- INTERCONNECT --+-- MEMORY -- VIRTUAL MEMORY\n"
        "                                                        +-- DMA -- DEVICE\n"
        "                                                        '-- I/O CONTROLLER -- DEVICE",
        language=None,
    )

    st.markdown("**Inspect a subsystem's ACTUAL current state:**")
    choice = st.selectbox(
        "Subsystem",
        ["Core 0", "Core 1", "Interconnect", "L1 Cache", "TLB", "Page Table", "I/O Controller", "DMA", "Coherence"],
        index=None, placeholder="Choose a subsystem to inspect...",
        key=f"{key}_choice",
    )
    if choice is None:
        return
    snap = fc.snapshot_machine_state(machine)
    if choice == "Core 0" or choice == "Core 1":
        st.code(f"registers = {snap.get('registers', 'not yet running a program')}\npc = {snap.get('pc')}\nhalted = {snap.get('halted')}", language=None)
    elif choice == "Interconnect":
        st.code(f"topology = {machine['config']['interconnect']['topology']}\ncapacity = {machine['config']['interconnect']['capacity']} MB/s", language=None)
    elif choice == "L1 Cache":
        st.code(f"L1D sets = {len(machine['l1d']['sets'])}\nL1I sets = {len(machine['l1i']['sets'])}", language=None)
    elif choice == "TLB":
        st.code(f"entries = {snap['tlb_entries']} / {snap['tlb_capacity']}", language=None)
    elif choice == "Page Table":
        st.code(f"PTE count = {snap['page_table_entries']}", language=None)
    elif choice == "I/O Controller":
        st.code(f"status = {snap['io_status']}", language=None)
    elif choice == "DMA":
        st.code(f"active = {snap['dma_active']}", language=None)
    elif choice == "Coherence":
        st.code(f"Cache 0: X={snap['coherence_cache_0']['value']} {snap['coherence_cache_0']['state']}\nCache 1: X={snap['coherence_cache_1']['value']} {snap['coherence_cache_1']['state']}\nMemory: X={snap['shared_memory_value']}", language=None)

    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    guidance_panel.render_explanation("This state is real - it will change as you run programs, diagnose faults, and optimize ATLAS through the rest of this capstone.")


_PREDICTIONS = [
    {
        "key": "load_address",
        "prompt": "A LOAD instruction generates an address. In our teaching model, what must happen before physical memory can actually provide the data?",
        "options": ["Nothing - the address IS the physical location", "The address must be translated (virtual -> physical), then located in the cache hierarchy before reaching main memory"],
        "correct": 1,
        "explanation": "Every load address is a VIRTUAL address in this machine - it must be split into VPN+offset, translated via the TLB/page table, and only then checked against the cache before main memory is ever touched.",
    },
    {
        "key": "tlb_present",
        "prompt": "The TLB misses, but the PTE is present. Is this a page fault?",
        "options": ["Yes - any TLB miss is a page fault", "No - a TLB miss with a present PTE is resolved by a page-table walk and a TLB refill; the page was never actually missing"],
        "correct": 1,
        "explanation": "A TLB miss just means the translation wasn't cached - the page itself can still be perfectly resident. Only a present=False PTE is a genuine page fault.",
    },
    {
        "key": "coherence_react",
        "prompt": "Core 0 writes a cache line also held by Core 1. Which subsystem must react?",
        "options": ["The pipeline", "The cache coherence mechanism"],
        "correct": 1,
        "explanation": "Coherence is exactly the mechanism responsible for keeping Core 1's now-stale copy from being read as if it were current.",
    },
]


def _render_integration_prediction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔮 Quick Integration Predictions")
    idx = config.get("index", 0)
    p = _PREDICTIONS[idx]
    key = f"{_NAMESPACE}_{instance_id}_pred{idx}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(p["prompt"], why="These three questions span the entire memory/VM/coherence path you'll be diagnosing throughout this capstone.")
    st.session_state[key] = True

    guess = st.radio(p["prompt"], p["options"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if p["options"].index(guess) == p["correct"]:
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again(p["options"][p["correct"]])
        guidance_panel.render_explanation(p["explanation"])


def _render_instruction_probe(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔬 Instruction Probe: `ADD R3, R1, R2`")
    key = f"{_NAMESPACE}_{instance_id}_instrprobe"
    r1, r2 = 17, -6

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"R1 = {r1}, R2 = {r2}. Predict what the ALU should produce for R3.", why="This is the exact register-read -> ALU -> write-back trace from Arc 3, now inside ATLAS.")
    st.session_state[key] = True

    guess = st.number_input("Predict R3:", value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = alu_apply("ADD", r1, r2)
        st.code(f"register read: R1={r1}, R2={r2}\n  |\nALU: {r1} + {r2} = {result}\n  |\ndestination register: R3 <- {result}", language=None)
        if int(guess) == result:
            guidance_panel.render_success(f"Correct: R3 = {result}.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; ATLAS's real ALU produces {result}.")


def _render_memory_probe(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔬 Memory Probe: `LOAD R4, [R2 + 12]`")
    key = f"{_NAMESPACE}_{instance_id}_memprobe"
    r2 = 0x2010
    disp = 12

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"R2 = {hex(r2)}. Predict the effective address this instruction should generate.", why="This is the address that begins the full memory journey you'll trace next.")
    st.session_state[key] = True

    guess = st.text_input("Predict the effective address (hex, e.g. 0x2000):", key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        ea = effective_address(r2, disp)
        st.code(f"EA = value(R2) + displacement = {hex(r2)} + {disp} = {hex(ea)}", language=None)
        try:
            correct = int(guess.strip(), 16) == ea
        except ValueError:
            correct = False
        if correct:
            guidance_panel.render_success(f"Correct: {hex(ea)}.")
        else:
            guidance_panel.render_think_again(f"You predicted '{guess}'; the effective address is {hex(ea)}.")
        st.caption("This address is about to become the start of a full memory-system journey - continuing below.")


def _render_memory_journey(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🗺️ The Full Memory Journey")
    key = f"{_NAMESPACE}_{instance_id}_journey"
    va_bits = 16
    page_size = 4096

    if f"{key}_state" not in st.session_state:
        page_table = {}
        from components.computer_architecture import virtual_memory_model as vm
        vm.set_pte(page_table, vpn=2, pfn=5, present=True, permission="RW")
        tlb = vm.new_tlb(capacity=4)
        cache_config = cache_model.make_config(address_width=16, cache_capacity_bytes=64, block_size_bytes=4, associativity=1)
        cache_state = cache_model.new_state(cache_config)
        st.session_state[f"{key}_state"] = {"page_table": page_table, "tlb": tlb, "cache_config": cache_config, "cache_state": cache_state, "step": 0}

    st_ = st.session_state[f"{key}_state"]
    virtual_address = 2 * page_size + 10

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Instruction generates effective address -> treated as virtual address {hex(virtual_address)}. Step through EVERY stage this address must pass through before data comes back.",
            why="This is the major integration moment: address translation and the cache hierarchy, back to back, exactly as they'd really happen.",
        )
    st.session_state[key] = True

    steps = [
        "Instruction -> Effective Address",
        "Effective Address -> Virtual Address",
        "Virtual Address -> VPN + Offset",
        "VPN -> TLB lookup",
        "TLB miss -> Page-Table walk",
        "PFN + Offset -> Physical Address",
        "Physical Address -> L1 Cache",
        "Cache miss -> Memory",
    ]
    st.code("\n".join(f"{'-> ' if i == st_['step'] else '   '}{i+1}. {s}" for i, s in enumerate(steps)), language=None)

    if st_["step"] < len(steps):
        if st.button(f"Step: {steps[st_['step']]}", key=f"{key}_go"):
            from components.computer_architecture import virtual_memory_model as vm
            if st_["step"] == 0:
                st.session_state[f"{key}_log"] = [f"Effective address = {hex(virtual_address)}"]
            elif st_["step"] == 3:
                split = vm.split_virtual_address(virtual_address, va_bits, page_size)
                st_["split"] = split
                st.session_state.setdefault(f"{key}_log", []).append(f"VPN={split['vpn']}, offset={split['offset']}")
            elif st_["step"] == 5:
                result = vm.translate_virtual_address(virtual_address, va_bits, page_size, st_["page_table"], st_["tlb"], operation="READ")
                st_["translation"] = result
                st.session_state.setdefault(f"{key}_log", []).append(f"tlb_hit={result['tlb_hit']}, present={result['present']}, PFN={result['pfn']}, physical_address={hex(result['physical_address']) if result['physical_address'] is not None else None}")
            elif st_["step"] == 6:
                trace = cache_model.access(st_["cache_state"], st_["cache_config"], st_["translation"]["physical_address"])
                st_["cache_trace"] = trace
                st.session_state.setdefault(f"{key}_log", []).append(f"cache: hit={trace['hit']}, set={trace['decomposition']['set_index']}, tag={trace['decomposition']['tag']}")
            elif st_["step"] == 7:
                st.session_state.setdefault(f"{key}_log", []).append("Data returned from memory - the journey is complete.")
            st_["step"] += 1
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()

    for line in st.session_state.get(f"{key}_log", []):
        st.markdown(f"- {line}")

    if st_["step"] >= len(steps):
        guidance_panel.render_success("You've traced the complete path from instruction to data - the exact journey every LOAD/STORE in ATLAS takes.")
        if st.button("Restart journey", key=f"{key}_restart"):
            del st.session_state[f"{key}_state"]
            st.session_state[f"{key}_log"] = []
            st.rerun()
