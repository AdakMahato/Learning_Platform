"""Page Table Lab: the Arc 10 engine for Experience 10.3.

    table_intro          - "where should the VPN->PFN mapping live?";
                            reveal the page table and its PTE fields.
    pte_lookup_numerical - a full Given/Asked/Rule/... numerical: derive
                            offset/VPN bits, then predict the physical
                            address from a real PTE lookup.
    present_bit_demo     - toggle a page's present bit; see the real
                            effect (no PFN can be used while absent) -
                            and that "not present" is not "invalid".
    protection_demo      - present=1, permission=R, operation=WRITE;
                            "is the page missing?" - no, it's present,
                            the OPERATION is denied.
    page_table_size_micro - virtual_pages = PTEs; a small worked example.

    Arc 10 experience 10.3
          v
    components.computer_architecture.virtual_memory_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.virtual_memory_model import (
    split_virtual_address, compose_physical_address, new_page_table, set_pte,
    translate_virtual_address, permission_allows, flat_page_table_stats, format_bytes,
)

_NAMESPACE = "pagetable"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "table_intro")
    renderer = {
        "table_intro": _render_intro,
        "pte_lookup_numerical": _render_pte_numerical,
        "present_bit_demo": _render_present_bit,
        "protection_demo": _render_protection,
        "page_table_size_micro": _render_size_micro,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown page_table_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗂️ Where Does the VPN → PFN Mapping Live?")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "VPN 000 -> ?, VPN 001 -> ?, VPN 010 -> ? ... Something has to record these mappings. Predict what kind of "
            "structure that should be, before it's named.",
            why="A CPU can't consult a person - the mapping needs to live somewhere the hardware can look it up quickly.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What kind of structure should record every VPN -> PFN mapping?",
        ["A single global counter the CPU increments", "A table indexed by VPN, with one entry per virtual page, recording its frame (if any) and status",
         "The mapping doesn't need to be stored - it can be recomputed from the VPN each time"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("A table indexed"):
            guidance_panel.render_success("Correct - this is exactly the Page Table.")
        else:
            guidance_panel.render_think_again("The mapping is genuinely per-page information (which frame, if any, and whether it's usable right now) - it needs a real table indexed by VPN, not a formula or a single counter.")
        st.markdown("**Page Table** - a table mapping each VPN to a Page-Table Entry (PTE).")
        pt_rows = [
            {"VPN": "000", "PFN": "101", "Present": "1", "Permission": "RW"},
            {"VPN": "001", "PFN": "011", "Present": "1", "Permission": "R"},
            {"VPN": "010", "PFN": "—", "Present": "0", "Permission": "—"},
            {"VPN": "011", "PFN": "100", "Present": "1", "Permission": "RW"},
        ]
        st.table(pt_rows)
        guidance_panel.render_explanation(
            "Each PTE (Page-Table Entry) in this teaching model carries: the frame it maps to, whether that mapping is "
            "currently PRESENT (usable), and what PERMISSIONS the operation must satisfy. Real page tables carry more "
            "metadata - this is the minimum needed to reason about translation, faults, and protection."
        )
        st.divider()
        st.markdown("**Critical distinction:** the page table maps **VPN → PFN** - a whole page to a whole frame. It does NOT map individual bytes. The offset (which you already derived in 10.2) is what picks out the byte position within whichever page/frame is involved - the page table never touches it.")


def _render_pte_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 A Real Page-Table Lookup")
    key = f"{_NAMESPACE}_{instance_id}_num"
    va_bits = config.get("virtual_address_bits", 13)
    page_size = config.get("page_size_bytes", 128)
    mapped_vpn = config.get("mapped_vpn", 0b101011)
    pfn = config.get("pfn", 0b001101)
    offset_value = config.get("offset", 0b0011010)

    offset_bits_probe = split_virtual_address(0, va_bits, page_size)
    offset_bits, vpn_bits = offset_bits_probe["offset_bits"], offset_bits_probe["vpn_bits"]
    split = {"offset": offset_value, "offset_bin": format(offset_value, f"0{offset_bits}b")}

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"VA bits = {va_bits}, page size = {page_size} B. The page table says VPN `{mapped_vpn:0{vpn_bits}b}` -> PFN "
            f"`{pfn:0{vpn_bits}b}`. Derive the offset/VPN bit split, then predict the physical address for VPN "
            f"`{mapped_vpn:0{vpn_bits}b}`, offset `{split['offset_bin']}`.",
            why="Same address arithmetic as 10.2 - now driven by a real page-table lookup instead of a given PFN.",
        )
    st.session_state[key] = True
    st.markdown(f"**Derived split:** offset bits = log2({page_size}) = {offset_bits}, VPN bits = {va_bits} - {offset_bits} = {vpn_bits}")

    pa_guess = st.text_input("Predict the physical address (binary):", key=f"{key}_pa_guess")
    if pa_guess and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        st.session_state[f"{key}_pa_guess_val"] = pa_guess
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        pa = compose_physical_address(pfn, split["offset"], offset_bits)
        pa_bin = format(pa, f"0{vpn_bits + offset_bits}b")
        if st.session_state.get(f"{key}_pa_guess_val", "").strip() == pa_bin:
            guidance_panel.render_success(f"Correct - physical address = {pa_bin}.")
        else:
            guidance_panel.render_think_again(f"The real physical address is {pa_bin}.")
        st.code(f"PTE lookup: VPN {mapped_vpn:0{vpn_bits}b} -> PFN {pfn:0{vpn_bits}b}\nphysical address = {pfn:0{vpn_bits}b} | {split['offset_bin']} = {pa_bin}", language=None)


def _render_present_bit(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚦 Present = 1 vs. Present = 0")
    key = f"{_NAMESPACE}_{instance_id}_present"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle a page's present bit and watch what translation can actually produce.",
            why="'Present = 0' means the page isn't currently resident through a usable mapping - it does NOT mean the virtual address itself is invalid.",
        )
    st.session_state[key] = True

    pt = new_page_table()
    present = st.radio("Set this page's present bit:", [1, 0], index=0, key=f"{key}_present", horizontal=True)
    set_pte(pt, 0, pfn=5 if present else None, present=bool(present), permission="RW")
    if present != 1:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    va_bits, page_size = 8, 16
    result = translate_virtual_address(3, va_bits, page_size, pt, None, operation="READ")
    if present:
        st.success(f"✅ Translation succeeds: physical address = {result['physical_address']} (PFN {result['pfn']} | offset {result['offset']}).")
    else:
        st.error("❌ Translation cannot produce a physical address - `present=0` means there is no usable frame mapping right now.")
        guidance_panel.render_observation(
            "Notice this is NOT an error about the virtual address itself - address 3 is a perfectly legal address in "
            "this address space. The PAGE it belongs to simply isn't backed by a present, usable mapping at this moment."
        )
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _render_protection(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔒 Present, But Not Permitted")
    key = f"{_NAMESPACE}_{instance_id}_protect"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A page is present, mapped, and readable-only. The CPU attempts a WRITE to it. Predict what happens before revealing.",
            why="Presence and permission are two entirely separate questions.",
        )
    st.session_state[key] = True

    st.markdown("**Given:** page present = 1, permission = R (read-only), operation = WRITE")
    guess = st.radio(
        "Is the page missing?",
        ["Yes - a failed access always means the page is missing", "No - the page IS present and correctly mapped; the WRITE operation itself is simply not permitted by this page's permission"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        pt = new_page_table()
        set_pte(pt, 0, pfn=9, present=True, permission="R")
        result = translate_virtual_address(0, 8, 16, pt, None, operation="WRITE")
        st.code(f"present = {result['present']}, permission = {result['permission']}, operation = WRITE\n=> fault_type = {result['fault_type']}", language=None)
        if guess.startswith("No"):
            guidance_panel.render_success("Correct - this is a PROTECTION VIOLATION, not a missing page.")
        else:
            guidance_panel.render_think_again("The page is genuinely present and its mapping is valid - the model reports `protection_violation`, never `page_fault`, for this case.")
        guidance_panel.render_explanation(
            "Presence answers 'does this page have a usable physical mapping right now?' Permission answers 'is THIS "
            "operation allowed on it?' A page can pass the first question and fail the second - that is a protection "
            "violation, a completely different event from a page fault."
        )


def _render_size_micro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📏 How Big Is a Flat Page Table?")
    key = f"{_NAMESPACE}_{instance_id}_size"
    va_bits = config.get("virtual_address_bits", 10)
    page_size = config.get("page_size_bytes", 64)
    pte_size = config.get("pte_size_bytes", 4)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{va_bits}-bit virtual address, {page_size}-byte pages, {pte_size}-byte PTEs. A FLAT page table needs "
            "exactly one PTE per virtual page. Predict how many PTEs that is before calculating.",
            why="number of virtual pages = number of PTEs, for a flat (single-level) table - no sharing, no sparsity exploited yet.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the number of PTEs needed", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        stats = flat_page_table_stats(va_bits, page_size, pte_size)
        st.code(
            f"offset bits = log2({page_size}) = {stats['offset_bits']}\n"
            f"VPN bits = {va_bits} - {stats['offset_bits']} = {stats['vpn_bits']}\n"
            f"virtual pages = number of PTEs = 2^{stats['vpn_bits']} = {stats['num_ptes']:,}\n"
            f"page-table size = {stats['num_ptes']:,} x {pte_size} B = {stats['page_table_bytes']:,} B = {format_bytes(stats['page_table_bytes'])}",
            language=None,
        )
        if int(guess) == stats["num_ptes"]:
            guidance_panel.render_success(f"Correct - {stats['num_ptes']:,} PTEs, {format_bytes(stats['page_table_bytes'])} total.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess):,}; it's actually {stats['num_ptes']:,} PTEs.")
        guidance_panel.render_explanation(
            "Every possible virtual page needs its own entry in a flat table, whether or not the program ever actually "
            "uses that page - this is exactly the assumption Experience 10.4 is about to stress-test at a much larger scale."
        )
