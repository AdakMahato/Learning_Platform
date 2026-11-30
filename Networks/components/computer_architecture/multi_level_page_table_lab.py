"""Multi-Level Page Table Lab: the Arc 10 engine for Experience 10.4.

    scaling_problem   - derive a real flat page-table size at a
                         realistic scale (48-bit VA, 4 KiB pages) and
                         let it come out enormous BEFORE naming
                         hierarchy as the fix.
    hierarchy_intro   - a manageable two-level example; the learner
                         predicts BOTH level indices from a real binary
                         address before the walk is revealed.
    why_hierarchy_helps - sparse virtual-address usage; explains what
                         hierarchy actually buys (and does not buy),
                         with an explicit misconception check.

    Arc 10 experience 10.4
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
    flat_page_table_stats, format_bytes, multilevel_layout, split_multilevel_address,
)

_NAMESPACE = "mlpt"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "scaling_problem")
    renderer = {
        "scaling_problem": _render_scaling_problem,
        "hierarchy_intro": _render_hierarchy_intro,
        "why_hierarchy_helps": _render_why_helps,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown multi_level_page_table_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_scaling_problem(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📈 How Big Can a Flat Page Table Get?")
    key = f"{_NAMESPACE}_{instance_id}_scaling"
    va_bits = config.get("virtual_address_bits", 48)
    page_size = config.get("page_size_bytes", 4096)
    pte_size = config.get("pte_size_bytes", 8)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"A realistic machine: {va_bits}-bit virtual address, {page_size:,}-byte (4 KiB) pages, {pte_size}-byte "
            "PTEs. Predict roughly how large a FLAT page table for the whole address space would be - just the rough "
            "scale (KiB / MiB / GiB / TiB) - before calculating exactly.",
            why="10.3 showed virtual_pages = number of PTEs. At a realistic address width, that number gets extreme fast.",
        )
    st.session_state[key] = True

    guess = st.radio("Roughly how big is the flat page table?", ["A few KiB", "A few MiB", "A few GiB", "Hundreds of GiB or more"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Calculate exactly", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        stats = flat_page_table_stats(va_bits, page_size, pte_size)
        st.code(
            f"offset bits = log2({page_size:,}) = {stats['offset_bits']}\n"
            f"VPN bits = {va_bits} - {stats['offset_bits']} = {stats['vpn_bits']}\n"
            f"virtual pages = 2^{stats['vpn_bits']}\n"
            f"page-table size = 2^{stats['vpn_bits']} x {pte_size} = 2^{stats['vpn_bits']} x 2^{pte_size.bit_length() - 1} B\n"
            f"                = {stats['page_table_bytes']:,} B = {format_bytes(stats['page_table_bytes'])}",
            language=None,
        )
        actual = "Hundreds of GiB or more"
        if guess == actual:
            guidance_panel.render_success(f"Correct - {format_bytes(stats['page_table_bytes'])}. That's the ENTIRE flat page table, for one process.")
        else:
            guidance_panel.render_think_again(f"It's actually {format_bytes(stats['page_table_bytes'])} - far larger than most guesses.")
        st.divider()
        q = st.radio(
            "Would you really want one flat structure this large, even though most programs only ever touch a tiny fraction of their virtual address space?",
            ["Yes - simplicity is worth it", "No - allocating (and keeping resident) a structure this large for mostly-unused address space is wasteful"],
            index=None, key=f"{key}_q",
        )
        if q is not None:
            if q.startswith("No"):
                guidance_panel.render_success("Exactly the problem a multi-level page table exists to solve.")
            else:
                guidance_panel.render_think_again(f"A {format_bytes(stats['page_table_bytes'])} structure per process, mostly unused, is a real practical problem - this is exactly what motivates a different organization.")


def _render_hierarchy_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏗️ A Manageable Two-Level Table")
    key = f"{_NAMESPACE}_{instance_id}_hier"
    va_bits = config.get("virtual_address_bits", 16)
    page_size = config.get("page_size_bytes", 64)
    level_bits = config.get("level_bits", [5, 5])
    va = config.get("virtual_address", 0)

    layout = multilevel_layout(va_bits, page_size, level_bits)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{va_bits}-bit VA, {page_size}-byte pages ({layout['offset_bits']}-bit offset), and the remaining "
            f"{layout['vpn_bits']}-bit VPN is split into two {level_bits[0]}-bit level indices. Predict BOTH level "
            "indices for the given address before the walk is revealed.",
            why="Multi-level structure only changes how the SAME VPN is organized for lookup - never the VPN's total width or the offset.",
        )
    st.session_state[key] = True

    st.markdown(f"**Layout:** `| L1 {level_bits[0]}b | L2 {level_bits[1]}b | offset {layout['offset_bits']}b |`")
    va_bin = format(va, f"0{va_bits}b")
    st.code(f"Virtual address = {va_bin}", language=None)

    g1 = st.text_input(f"Predict L1 index ({level_bits[0]} bits, binary):", key=f"{key}_g1")
    g2 = st.text_input(f"Predict L2 index ({level_bits[1]} bits, binary):", key=f"{key}_g2")
    if (g1 or g2) and st.button("Reveal the walk", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        st.session_state[f"{key}_g1v"], st.session_state[f"{key}_g2v"] = g1, g2
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        real = split_multilevel_address(va, va_bits, page_size, level_bits)
        real_l1_bin = format(real["indices"][0], f"0{level_bits[0]}b")
        real_l2_bin = format(real["indices"][1], f"0{level_bits[1]}b")
        ok = st.session_state.get(f"{key}_g1v", "").strip() == real_l1_bin and st.session_state.get(f"{key}_g2v", "").strip() == real_l2_bin
        if ok:
            guidance_panel.render_success(f"Correct - L1 = {real_l1_bin}, L2 = {real_l2_bin}.")
        else:
            guidance_panel.render_think_again(f"The real indices are L1 = {real_l1_bin}, L2 = {real_l2_bin}.")
        offset_bin = format(real["offset"], f"0{layout['offset_bits']}b")
        st.code(
            f"virtual address\n  -> L1 index {real_l1_bin} (selects one L2 table out of {2**level_bits[0]})\n"
            f"  -> L2 index {real_l2_bin} (selects one PTE out of {2**level_bits[1]} in that table)\n"
            f"  -> PTE gives PFN\n  -> offset {offset_bin} unchanged, as always",
            language=None,
        )
        guidance_panel.render_explanation(
            f"This is a {real['walk_steps']}-step page-table WALK: each level index selects the NEXT table, until the "
            "final level's PTE supplies the PFN. The VPN's total meaning, and the offset, are exactly what they always "
            "were - hierarchy only changes how the mapping information is organized and looked up."
        )
        st.caption(
            "Teaching model note: real architectures pick their own number of levels and index widths for their own "
            "reasons (for example, some real 64-bit systems use four or five levels) - this two-level, 5+5-bit layout "
            "is a clean teaching example, not a claim about any specific real processor's exact page-table format."
        )


def _render_why_helps(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🕳️ What Hierarchy Actually Buys You")
    key = f"{_NAMESPACE}_{instance_id}_why"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A real program typically uses a small region near the bottom of its address space (code/data) and a "
            "small region near the top (stack) - with an enormous, completely unused region in between.",
            why="A flat table reserves an entry for EVERY virtual page, used or not. A hierarchical table doesn't have to.",
        )
    st.session_state[key] = True

    st.code(
        "Virtual address space:\n"
        "[USED: code/data]  <-- low addresses\n"
        "[                 ]\n"
        "[   ENORMOUS,      ]\n"
        "[   COMPLETELY     ]\n"
        "[   UNUSED         ]\n"
        "[                 ]\n"
        "[USED: stack]      <-- high addresses",
        language=None,
    )
    st.markdown(
        "A **flat** table must contain one PTE for every page in that unused middle region too - it can't skip them. "
        "A **multi-level** table can leave an entire top-level entry (and everything beneath it) unallocated when "
        "nothing in that region is ever mapped - only the branches that lead to actually-used pages need to exist."
    )
    q = st.radio(
        "What does a multi-level page table actually change?",
        ["It reduces the size of the virtual address space itself", "It changes how mapping information is organized/allocated, so unused regions don't need their lower-level tables built at all - it does NOT shrink the VPN, the offset, or the address space",
         "It removes the need for an offset field"],
        index=None, key=f"{key}_q",
    )
    if q is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if q.startswith("It changes how mapping"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("The virtual address space, the VPN's meaning, and the offset are all completely unchanged - only the STORAGE/ORGANIZATION of the mapping changes.")
        guidance_panel.render_explanation(
            "Multi-level page tables reduce the memory consumed by SPARSE mappings - but they add real lookup "
            "structure (multiple table accesses per translation) and can add walk cost. It is a genuine tradeoff, not "
            "a strictly free win: '10.5 is about to make that walk cost itself the next problem to solve."
        )
