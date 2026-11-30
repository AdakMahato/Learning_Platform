"""Virtual Memory Capstone Lab: the Arc 10 engine for Experience 10.8.

    diagnose_repair - one of six genuinely distinct, state-based faults
                       (config["fault"] = "A".."F"), each real
                       inconsistent state (never a fake label) that the
                       learner must Observe -> Diagnose -> Trace ->
                       Repair -> Verify, using the real
                       virtual_memory_model throughout.
    performance_phase - "it works now, why is it slow?" - the direct
                       Arc 9 continuation: diagnose the dominant real
                       contributor from real evidence.

Fault catalogue (all built from genuinely inconsistent/real model state,
never a hardcoded "fault_type" label with consistent underlying state):
    A - the VPN is split and looked up with the CORRECT page size (so
        the PTE lookup itself always succeeds, VPN and PFN are both
        genuinely correct), but the final physical-address COMPOSITION
        uses a misconfigured offset-bit width, silently corrupting the
        resulting address even though nothing "faults" - a wrong
        config, not a wrong mapping
    B - a page-table mapping that doesn't match the documented/intended
        allocation record
    C - a stale TLB entry that doesn't match the page table's own
        current mapping for the same VPN
    D - a TLB miss on a PRESENT page (a normal walk+refill - NOT a fault)
    E - a genuine page fault (TLB miss, PTE not present)
    F - a protection violation caused by a genuinely too-restrictive PTE
        permission (present=True, permission="R", but the access needs
        WRITE) - repaired by actually correcting the permission field to
        "RW", never by merely agreeing the access should be denied

    Arc 10 experience 10.8 (capstone)
          v
    components.computer_architecture.virtual_memory_model
          v
    Streamlit rendering
"""

from __future__ import annotations

import copy
from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.virtual_memory_model import (
    new_page_table, set_pte, new_tlb, tlb_refill, split_virtual_address, compose_physical_address,
    translate_virtual_address, resolve_page_fault, tlb_invalidate_entry, effective_memory_access_time,
    offset_bits_for_page_size,
)

_NAMESPACE = "vmcapstone"

_DIAGNOSIS_OPTIONS = [
    "Successful translation - nothing is actually wrong",
    "TLB miss, then a normal page-table walk (page present) - not a fault",
    "Page fault (the page itself is not present)",
    "Protection violation (page present, but the operation isn't permitted)",
    "Incorrect physical-address result caused by a misconfigured address split",
    "A stale/incorrect mapping - the TLB and page table (or the page table and its intended allocation) disagree",
]

_CORRECT_DIAGNOSIS = {
    "A": _DIAGNOSIS_OPTIONS[4],
    "B": _DIAGNOSIS_OPTIONS[5],
    "C": _DIAGNOSIS_OPTIONS[5],
    "D": _DIAGNOSIS_OPTIONS[1],
    "E": _DIAGNOSIS_OPTIONS[2],
    "F": _DIAGNOSIS_OPTIONS[3],
}

_VA_BITS, _PAGE_SIZE = 8, 16  # the machine's real, correct config throughout, except fault A


def _setup(fault: str) -> dict[str, Any]:
    pt = new_page_table()
    tlb = new_tlb(4)
    if fault == "A":
        set_pte(pt, 3, pfn=9, present=True, permission="RW")  # VPN 3 -> PFN 9, built assuming 16-byte pages
        va = (3 << 4) | 5  # VPN=3, offset=5 under the CORRECT 16-byte page size
        return {"pt": pt, "tlb": tlb, "va": va, "operation": "READ", "documented_page_size": 16, "configured_page_size": 32}
    if fault == "B":
        set_pte(pt, 3, pfn=6, present=True, permission="RW")  # WRONG: should be 5 per allocation record
        va = (3 << 4) | 2
        return {"pt": pt, "tlb": tlb, "va": va, "operation": "READ", "intended_pfn": 5}
    if fault == "C":
        set_pte(pt, 5, pfn=9, present=True, permission="RW")
        tlb_refill(tlb, 5, pfn=3, permission="RW")  # stale: TLB says 3, page table says 9
        va = (5 << 4) | 0
        return {"pt": pt, "tlb": tlb, "va": va, "operation": "READ"}
    if fault == "D":
        set_pte(pt, 12, pfn=7, present=True, permission="RW")  # present - TLB just doesn't have it yet
        va = (12 << 4) | 1
        return {"pt": pt, "tlb": tlb, "va": va, "operation": "READ"}
    if fault == "E":
        set_pte(pt, 20 & 0xF, pfn=None, present=False)
        va = ((20 & 0xF) << 4) | 3
        return {"pt": pt, "tlb": tlb, "va": va, "operation": "READ"}
    if fault == "F":
        set_pte(pt, 8 & 0xF, pfn=4, present=True, permission="R")  # WRONG: this access needs WRITE, so permission should be RW
        va = ((8 & 0xF) << 4) | 6
        return {"pt": pt, "tlb": tlb, "va": va, "operation": "WRITE", "intended_permission": "RW"}
    raise ValueError(f"Unknown fault: {fault!r}")


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "diagnose_repair")
    if mode == "diagnose_repair":
        _render_diagnose_repair(instance_id, config)
    elif mode == "performance_phase":
        _render_performance_phase(instance_id, config)
    else:
        st.error(f"Unknown virtual_memory_capstone_lab mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _fault_a_result(state: dict[str, Any], va: int, pt: dict) -> dict[str, Any]:
    """Fault A's real, silent-corruption path: the VPN is always split
    and looked up with the CORRECT (documented) page size - so VPN and
    PFN are both genuinely correct - but the final physical address is
    COMPOSED using whatever offset-bit width the (possibly misconfigured)
    `configured_page_size` implies. No fault_type is ever raised here
    (the bug is silent), which is itself the point: a misconfigured
    address split doesn't announce itself the way a page fault does."""
    correct_split = split_virtual_address(va, _VA_BITS, _PAGE_SIZE)
    pte = pt.get(correct_split["vpn"])
    pfn = pte["pfn"] if pte and pte.get("present") else None
    used_offset_bits = offset_bits_for_page_size(state.get("configured_page_size", _PAGE_SIZE))
    physical_address = None
    if pfn is not None and correct_split["offset"] < 2 ** used_offset_bits:
        physical_address = compose_physical_address(pfn, correct_split["offset"], used_offset_bits)
    return {
        "vpn": correct_split["vpn"], "offset": correct_split["offset"], "pfn": pfn,
        "physical_address": physical_address, "fault_type": None, "present": True, "tlb_hit": None,
    }


def _render_diagnose_repair(instance_id: str, config: dict[str, Any]) -> None:
    fault = config.get("fault", "E")
    key = f"{_NAMESPACE}_{instance_id}"
    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = _setup(fault)
    state = st.session_state[f"{key}_state"]
    pt, tlb, va, operation = state["pt"], state["tlb"], state["va"], state["operation"]

    st.markdown(f"#### 🩺 Diagnose: Virtual Address {va} ({operation})")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Observe the real evidence below. Predict what should happen, trace the actual values by hand, then "
            "repair and verify - in that order.",
            why="Evidence alone should let you infer the diagnosis - it should never simply announce it.",
        )
    st.session_state[key] = True

    # --- Phase 0: Evidence ---
    real_split = split_virtual_address(va, _VA_BITS, _PAGE_SIZE)
    st.markdown("**Evidence**")
    ev_lines = [f"Virtual address = {va} (binary {va:08b}), operation = {operation}"]
    if fault == "A":
        ev_lines.append(f"Documented page size for this system: {state['documented_page_size']} bytes")
        ev_lines.append(f"Current address-composition configuration: {state['configured_page_size']} bytes")
    ev_lines.append(f"TLB contents: {dict(tlb['entries']) or 'empty'}")
    pte = pt.get(real_split["vpn"])
    ev_lines.append(f"Page-table entry for the relevant VPN: {pte}")
    if fault == "B":
        ev_lines.append(f"Allocation record (documentation): this VPN should map to PFN {state['intended_pfn']}")
    ev_lines.append("Cache: (not relevant to this fault) assume HIT, contributing a small fixed cost")
    st.code("\n".join(ev_lines), language=None)

    # --- Phase 1: Predict/Diagnose ---
    st.markdown("**Diagnosis**")
    diag_guess = st.radio("What should happen with this access?", _DIAGNOSIS_OPTIONS, index=None, key=f"{key}_diag")
    if diag_guess is not None and st.button("Submit diagnosis", key=f"{key}_diag_submit"):
        st.session_state[f"{key}_diag_submitted"] = diag_guess
        st.rerun()

    if not st.session_state.get(f"{key}_diag_submitted"):
        return
    submitted = st.session_state[f"{key}_diag_submitted"]
    if submitted == _CORRECT_DIAGNOSIS[fault]:
        guidance_panel.render_success("Correct diagnosis.")
    else:
        guidance_panel.render_think_again(f"The real diagnosis is: {_CORRECT_DIAGNOSIS[fault]}")

    # --- Phase 2: Trace ---
    st.divider()
    st.markdown("**Trace the actual values**")
    vpn_guess = st.number_input("VPN (using the CORRECT, documented page size):", min_value=0, step=1, key=f"{key}_vpn_guess")
    off_guess = st.number_input("Offset (using the CORRECT, documented page size):", min_value=0, step=1, key=f"{key}_off_guess")
    if st.button("Check trace", key=f"{key}_trace_check"):
        st.session_state[f"{key}_traced"] = True
        st.rerun()

    if not st.session_state.get(f"{key}_traced"):
        return
    correct_split = split_virtual_address(va, _VA_BITS, _PAGE_SIZE)  # always the DOCUMENTED/correct page size
    if int(vpn_guess) == correct_split["vpn"] and int(off_guess) == correct_split["offset"]:
        guidance_panel.render_success(f"Correct - VPN = {correct_split['vpn']}, offset = {correct_split['offset']}.")
    else:
        guidance_panel.render_think_again(f"The correct split is VPN = {correct_split['vpn']}, offset = {correct_split['offset']}.")
    if fault == "A":
        real_result = _fault_a_result(state, va, pt)
    else:
        # A non-mutating SNAPSHOT of the real TLB - shows the actual current
        # state (including a stale entry, for Fault C) without prematurely
        # refilling/touching the real TLB the Repair/Verify phases still need
        # to see untouched (e.g. Fault D's own walk-and-refill repair step).
        tlb_snapshot = copy.deepcopy(tlb)
        real_result = translate_virtual_address(va, _VA_BITS, _PAGE_SIZE, pt, tlb_snapshot, operation=operation)
    st.code(f"With the CURRENT (possibly faulty) state: {real_result}", language=None)

    # --- Phase 3: Repair ---
    st.divider()
    st.markdown("**Repair**")
    repaired = st.session_state.get(f"{key}_repaired", False)
    if not repaired:
        if fault == "A":
            fix = st.number_input("Set the CORRECT page size (bytes):", min_value=1, value=16, key=f"{key}_fix")
            if st.button("Apply fix", key=f"{key}_apply"):
                if int(fix) == state["documented_page_size"]:
                    state["configured_page_size"] = int(fix)
                    st.session_state[f"{key}_repaired"] = True
                    st.rerun()
                else:
                    st.warning(f"That doesn't match the documented page size ({state['documented_page_size']} bytes).")
        elif fault == "B":
            fix = st.number_input("Set the correct PFN for this PTE:", min_value=0, value=0, key=f"{key}_fix")
            if st.button("Apply fix", key=f"{key}_apply"):
                if int(fix) == state["intended_pfn"]:
                    set_pte(pt, real_split["vpn"], pfn=int(fix), present=True, permission="RW")
                    st.session_state[f"{key}_repaired"] = True
                    st.rerun()
                else:
                    st.warning(f"That doesn't match the allocation record (PFN {state['intended_pfn']}).")
        elif fault == "C":
            if st.button("Invalidate the stale TLB entry", key=f"{key}_apply"):
                tlb_invalidate_entry(tlb, real_split["vpn"])
                st.session_state[f"{key}_repaired"] = True
                st.rerun()
        elif fault == "D":
            st.caption("Nothing is actually broken here - the correct next step is simply to let the walk complete.")
            if st.button("Complete the page-table walk (refill the TLB)", key=f"{key}_apply"):
                st.session_state[f"{key}_repaired"] = True
                st.rerun()
        elif fault == "E":
            fix = st.number_input("Choose a free physical frame to bring the page into:", min_value=0, value=15, key=f"{key}_fix")
            if st.button("Resolve the page fault", key=f"{key}_apply"):
                resolve_page_fault(pt, real_split["vpn"], pfn=int(fix), permission="RW")
                st.session_state[f"{key}_repaired"] = True
                st.rerun()
        elif fault == "F":
            fix = st.selectbox("Set the correct permission for this page:", ["R", "RW"], index=None, key=f"{key}_fix", placeholder="Choose a permission")
            if fix is not None and st.button("Apply fix", key=f"{key}_apply"):
                if fix == state["intended_permission"]:
                    existing_pte = pt[real_split["vpn"]]
                    set_pte(pt, real_split["vpn"], pfn=existing_pte["pfn"], present=True, permission=fix)
                    st.session_state[f"{key}_repaired"] = True
                    st.rerun()
                else:
                    st.warning("That permission still won't allow the requested operation - look again at what the access actually needs.")

    if not st.session_state.get(f"{key}_repaired"):
        return

    # --- Phase 4: Verify ---
    st.divider()
    st.markdown("**Verify**")
    if fault == "A":
        verify_result = _fault_a_result(state, va, pt)
    else:
        verify_result = translate_virtual_address(va, _VA_BITS, _PAGE_SIZE, pt, tlb, operation=operation)
    st.code(f"Re-running the SAME access now: {verify_result}", language=None)

    if fault == "A":
        correct_pa = compose_physical_address(verify_result["pfn"], verify_result["offset"], offset_bits_for_page_size(_PAGE_SIZE))
        symptom_gone = verify_result["physical_address"] == correct_pa
    else:
        symptom_gone = verify_result["fault_type"] is None

    confirm = st.radio("Did the original symptom actually disappear?", ["Yes", "No"], index=None, key=f"{key}_confirm")
    if confirm is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if (confirm == "Yes") == bool(symptom_gone):
            guidance_panel.render_success("Correct - the repair is verified.")
        else:
            guidance_panel.render_think_again("Look again at the re-run result above before confirming.")
        guidance_panel.render_explanation(
            "A repair is only real once the SAME original access is re-run and genuinely produces the expected "
            "outcome - changing a field without re-verifying proves nothing."
        )


def _render_performance_phase(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📉 It Works. Why Is It Still Slow?")
    key = f"{_NAMESPACE}_{instance_id}_perf"
    profile = config.get("profile", {"tlb_hit_rate": 0.80, "cache_hit_rate": 0.97, "page_fault_rate": 0.00002})

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The virtual-memory system you just repaired now translates and accesses memory correctly, every time. "
            "But it's still slower than it should be. Diagnose the dominant real contributor.",
            why="This is the direct continuation of Arc 9: correctness and performance are two separate questions.",
        )
    st.session_state[key] = True

    st.markdown(f"**Evidence:** TLB hit rate = {profile['tlb_hit_rate']:.0%}, cache hit rate = {profile['cache_hit_rate']:.0%}, page-fault rate = {profile['page_fault_rate']:.4%}")
    guess = st.radio("Which deserves immediate performance attention?", ["TLB hit rate", "Cache hit rate", "Page-fault rate"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Quantify all three", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        r = effective_memory_access_time(
            tlb_hit_rate=profile["tlb_hit_rate"], tlb_lookup_time=1, page_table_time=50,
            cache_hit_rate=profile["cache_hit_rate"], cache_time=1, memory_time=50,
            page_fault_rate=profile["page_fault_rate"], page_fault_penalty=5_000_000,
        )
        st.code(f"translation contribution = {r['translation_time']:.2f} ns\ndata-access contribution = {r['data_access_time']:.2f} ns\npage-fault contribution = {r['fault_contribution']:.2f} ns", language=None)
        contributions = {"TLB hit rate": r["translation_time"], "Cache hit rate": r["data_access_time"], "Page-fault rate": r["fault_contribution"]}
        worst = max(contributions, key=contributions.get)
        if guess == worst:
            guidance_panel.render_success(f"Correct - {worst} is the dominant contributor ({contributions[worst]:.2f} ns).")
        else:
            guidance_panel.render_think_again(f"{worst} is actually dominant here ({contributions[worst]:.2f} ns).")
        guidance_panel.render_explanation(
            "Correctness and performance are genuinely separate questions - this system was 100% functionally correct "
            "throughout the repair phases, and still had a real, quantifiable bottleneck hiding in its translation "
            "hit rate. Measuring is the only way to find it."
        )
