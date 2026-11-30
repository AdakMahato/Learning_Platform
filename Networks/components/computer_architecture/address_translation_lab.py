"""Address Translation Lab: the Arc 10 engine for Experiences 10.1 and
10.2 (and the "Address Translation Lab" Sandbox tool).

    two_programs         - 10.1: two programs with the SAME-looking
                            address; predict how they can safely refer
                            to different memory before virtual/physical
                            addressing is even named.
    address_space_sizes   - 10.1: virtual vs. physical address-space
                            size, from real 2^bits arithmetic; a fresh
                            transfer pair.
    derive_offset_bits    - 10.2: predict offset bits from a page size
                            before revealing log2(page_size).
    split_and_translate   - 10.2: split a concrete binary VA, then
                            translate it (VPN changes, offset doesn't) -
                            the arc's central invariant, plus two
                            explicit misconception checks.
    transfer_problem      - 10.2: a fresh VA/page-size pair, full
                            Given/Asked/Rule/.../Interpretation structure.
    free_explore          - Sandbox mode: freely configurable VA
                            width/page size/VA/mapping, always
                            recomputed from virtual_memory_model.

    Arc 10 experiences 10.1-10.2 (+ Sandbox "Address Translation Lab")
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
    split_virtual_address, compose_physical_address, offset_bits_for_page_size,
)

_NAMESPACE = "addrtrans"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "split_and_translate")
    renderer = {
        "two_programs": _render_two_programs,
        "address_space_sizes": _render_address_space_sizes,
        "derive_offset_bits": _render_derive_offset_bits,
        "split_and_translate": _render_split_and_translate,
        "transfer_problem": _render_transfer_problem,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown address_translation_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_two_programs(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Two Programs, the Same-Looking Address")
    key = f"{_NAMESPACE}_{instance_id}_two"
    addr = config.get("shared_address", "0x2040")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Program A accesses address {addr}. Program B, running at the same time, also accesses address {addr}. "
            "Predict how this is possible before any explanation.",
            why="If a CPU address were always a direct physical-memory location, two programs using the same address would collide.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "How can both programs safely use the same-looking address without colliding?",
        ["They can't - this would corrupt one program's memory", "Each program's address must be run through some kind of TRANSLATION before it reaches real memory, so the same address can map to different real locations",
         "The operating system runs them at different times so they never actually overlap"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        correct = "Each program's address must be run through some kind of TRANSLATION"
        if guess.startswith("Each program's address"):
            guidance_panel.render_success("Correct - that translation step is exactly what this arc builds.")
        else:
            guidance_panel.render_think_again("Both programs genuinely run concurrently and neither address is wrong - the resolution is that each address gets TRANSLATED before it reaches real memory.")
        st.markdown("**Virtual Address** - the address a program/CPU produces, drawn from that program's OWN address space, before translation.")
        st.markdown("**Physical Address** - the address identifying the real location in physical memory.")
        st.code("CPU  ->  Virtual Address  ->  [ Translation ]  ->  Physical Address", language=None)
        guidance_panel.render_explanation(
            f"Program A's {addr} and Program B's {addr} are both real virtual addresses - but they belong to DIFFERENT "
            "virtual address spaces, so translation can (and does) map them to two different physical addresses. "
            "Virtual memory is primarily an address-space and MAPPING mechanism, not simply 'memory stored somewhere else.'"
        )


def _render_address_space_sizes(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔢 Virtual and Physical Address Spaces Need Not Match")
    key = f"{_NAMESPACE}_{instance_id}_sizes"
    va_bits = config.get("virtual_address_bits", 8)
    pa_bits = config.get("physical_address_bits", 6)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"This machine's virtual address is {va_bits} bits; its physical address is {pa_bits} bits. Predict which "
            "address space is bigger before calculating.",
            why="Address-space size is 2^(number of bits) - it has nothing to do with which one 'sounds more real.'",
        )
    st.session_state[key] = True

    guess = st.radio("Which address space is larger?", ["Virtual", "Physical", "They're equal"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Calculate both", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        va_size = 2 ** va_bits
        pa_size = 2 ** pa_bits
        st.code(f"Virtual address space  = 2^{va_bits} = {va_size:,} bytes\nPhysical address space = 2^{pa_bits} = {pa_size:,} bytes", language=None)
        actual = "Virtual" if va_size > pa_size else ("Physical" if pa_size > va_size else "They're equal")
        if guess == actual:
            guidance_panel.render_success(f"Correct - {actual} is larger ({max(va_size, pa_size):,} vs {min(va_size, pa_size):,} bytes).")
        else:
            guidance_panel.render_think_again(f"{actual} is actually larger here.")
        guidance_panel.render_explanation(
            "A virtual address space and physical memory need not be the same size - a program can be WRITTEN as if it "
            "had more (or less) address space than the machine's real physical memory actually provides; translation "
            "is exactly what reconciles the two."
        )
        st.divider()
        st.markdown("**Transfer: a different pair**")
        va2, pa2 = config.get("transfer_va_bits", 10), config.get("transfer_pa_bits", 14)
        guess2 = st.radio(f"Now: virtual = {va2} bits, physical = {pa2} bits. Which is larger?", ["Virtual", "Physical", "They're equal"], index=None, key=f"{key}_guess2")
        if guess2 is not None:
            va2_size, pa2_size = 2 ** va2, 2 ** pa2
            actual2 = "Virtual" if va2_size > pa2_size else ("Physical" if pa2_size > va2_size else "They're equal")
            st.code(f"2^{va2} = {va2_size:,} vs 2^{pa2} = {pa2_size:,}", language=None)
            if guess2 == actual2:
                guidance_panel.render_success(f"Correct - {actual2} is larger this time (the ranking flipped from before).")
            else:
                guidance_panel.render_think_again(f"{actual2} is actually larger this time.")


def _render_derive_offset_bits(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📐 How Many Bits Does the Offset Need?")
    key = f"{_NAMESPACE}_{instance_id}_offsetbits"
    page_size = config.get("page_size_bytes", 64)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"A page is {page_size} bytes. Every byte inside the page needs its own distinct offset value. Predict how "
            "many bits that requires before calculating.",
            why="The offset must be able to name EVERY byte position inside one page, and only those positions.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the number of offset bits", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        offset_bits = offset_bits_for_page_size(page_size)
        st.code(f"page size = {page_size} = 2^{offset_bits}\n=> offset bits = {offset_bits}", language=None)
        if int(guess) == offset_bits:
            guidance_panel.render_success(f"Correct - {offset_bits} offset bits exactly names every byte 0..{page_size - 1} inside the page.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; it's actually {offset_bits} bits (log2({page_size})).")
        guidance_panel.render_explanation(
            f"A {page_size}-byte page has byte positions 0 through {page_size - 1} - exactly {page_size} distinct "
            f"positions, which needs exactly log2({page_size}) = {offset_bits} bits to number them all."
        )


def _render_split_and_translate(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✂️ Split the Address, Then Translate It")
    key = f"{_NAMESPACE}_{instance_id}_split"
    va_bits = config.get("virtual_address_bits", 12)
    page_size = config.get("page_size_bytes", 64)
    va = config.get("virtual_address", 0b101101100111)
    pfn = config.get("pfn", 0b001011)

    real = split_virtual_address(va, va_bits, page_size)
    offset_bits, vpn_bits = real["offset_bits"], real["vpn_bits"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Virtual address = {va:0{va_bits}b} (binary), page size = {page_size} bytes ({offset_bits}-bit offset). "
            "Predict the VPN and offset yourself before revealing the real split.",
            why="Arc 7 split addresses into tag|index|offset for caches - this split answers a different question: which page, and where inside it.",
        )
    st.session_state[key] = True
    st.code(f"Virtual address (binary) = {va:0{va_bits}b}  ({va_bits} bits total, {offset_bits}-bit offset => {vpn_bits}-bit VPN)", language=None)

    guess_vpn = st.text_input(f"Predict the VPN (top {vpn_bits} bits, as binary):", key=f"{key}_guess_vpn")
    guess_off = st.text_input(f"Predict the offset (bottom {offset_bits} bits, as binary):", key=f"{key}_guess_off")
    if (guess_vpn or guess_off) and st.button("Reveal the real split", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        st.session_state[f"{key}_guess_vpn_val"] = guess_vpn
        st.session_state[f"{key}_guess_off_val"] = guess_off
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        real_vpn_bin, real_off_bin = real["vpn_bin"], real["offset_bin"]
        vpn_ok = st.session_state.get(f"{key}_guess_vpn_val", "").strip() == real_vpn_bin
        off_ok = st.session_state.get(f"{key}_guess_off_val", "").strip() == real_off_bin
        if vpn_ok and off_ok:
            guidance_panel.render_success(f"Correct - VPN = {real_vpn_bin}, offset = {real_off_bin}.")
        else:
            guidance_panel.render_think_again(f"The real split is VPN = {real_vpn_bin}, offset = {real_off_bin}.")
        st.code(f"VPN = {real_vpn_bin}   |   offset = {real_off_bin}", language=None)

        st.divider()
        st.markdown(f"**Now translate: this VPN maps to PFN = `{pfn:0{vpn_bits}b}`. Construct the physical address.**")
        pa_guess = st.text_input("Predict the physical address (binary):", key=f"{key}_pa_guess")
        if pa_guess and st.button("Reveal physical address", key=f"{key}_pa_reveal"):
            st.session_state[f"{key}_pa_revealed"] = True
            st.session_state[f"{key}_pa_guess_val"] = pa_guess
            st.rerun()

        if st.session_state.get(f"{key}_pa_revealed"):
            real_pa = compose_physical_address(pfn, real["offset"], offset_bits)
            real_pa_bin = format(real_pa, f"0{vpn_bits + offset_bits}b")
            if st.session_state.get(f"{key}_pa_guess_val", "").strip() == real_pa_bin:
                guidance_panel.render_success(f"Correct - physical address = {real_pa_bin}.")
            else:
                guidance_panel.render_think_again(f"The real physical address is {real_pa_bin}.")
            st.code(f"virtual:  {real_vpn_bin} | {real_off_bin}\nphysical: {pfn:0{vpn_bits}b} | {real_off_bin}", language=None)
            guidance_panel.render_explanation(
                "Look at the offset field in both lines - it's IDENTICAL. A page's bytes occupy fixed positions (0, 1, "
                "2, ... within the page); when the page is placed into a physical frame, a byte's position within it "
                "doesn't change - only which page/frame it belongs to does. That's why translation only ever touches "
                "the VPN, never the offset."
            )
            st.divider()
            q1 = st.radio("Does translation change the page offset?", ["Yes, it can change", "No, the offset is always preserved exactly"], index=None, key=f"{key}_misc1")
            if q1 is not None:
                if q1.startswith("No"):
                    guidance_panel.render_success("Correct.")
                else:
                    guidance_panel.render_think_again("The offset is always preserved exactly - only the VPN->PFN mapping changes.")
            q2 = st.radio("Does a page occupy a physically contiguous range of addresses independent of which frame it's placed in?",
                          ["Yes, a page's physical location is fixed once and for all", "No - the SAME page can be placed in different physical frames at different times; only the offset WITHIN the page is fixed, not its physical location"],
                          index=None, key=f"{key}_misc2")
            if q2 is not None:
                if q2.startswith("No"):
                    guidance_panel.render_success("Correct.")
                else:
                    guidance_panel.render_think_again("A page's physical FRAME can change (that's the whole point of the PFN mapping) - only the byte position within whatever frame it's in stays fixed.")


def _render_transfer_problem(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Transfer: A Fresh Address")
    key = f"{_NAMESPACE}_{instance_id}_transfer"
    va_bits = config.get("virtual_address_bits", 14)
    page_size = config.get("page_size_bytes", 256)
    va = config.get("virtual_address", 0b10110101100110)
    pfn = config.get("pfn", 0b101101)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Given: a {va_bits}-bit virtual address, {page_size}-byte pages, VA = {va:0{va_bits}b}. Work through the "
            "full Given -> Asked -> Rule -> Substitute -> Result -> Interpretation structure yourself.",
            why="This is the same reasoning as before, on numbers you haven't seen, to prove it transfers.",
        )
    st.session_state[key] = True

    st.markdown(f"**Given:** VA bits = {va_bits}, page size = {page_size} B, VA = `{va:0{va_bits}b}`, VPN maps to PFN = `{pfn:0{va_bits - offset_bits_for_page_size(page_size)}b}`")
    st.markdown("**Asked:** offset bits, VPN, and the resulting physical address.")

    off_guess = st.number_input("1. Offset bits:", min_value=0, step=1, key=f"{key}_off")
    vpnbits_guess = st.number_input("2. VPN bits:", min_value=0, step=1, key=f"{key}_vpnbits")
    if st.button("Reveal step by step", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        real = split_virtual_address(va, va_bits, page_size)
        offset_bits, vpn_bits = real["offset_bits"], real["vpn_bits"]
        st.markdown("**Rule:** offset bits = log2(page size); VPN bits = VA bits - offset bits")
        st.code(f"offset bits = log2({page_size}) = {offset_bits}\nVPN bits = {va_bits} - {offset_bits} = {vpn_bits}", language=None)
        c1, c2 = st.columns(2)
        c1.metric("Your offset-bits guess", int(off_guess), "correct" if int(off_guess) == offset_bits else "check above")
        c2.metric("Your VPN-bits guess", int(vpnbits_guess), "correct" if int(vpnbits_guess) == vpn_bits else "check above")
        pa = compose_physical_address(pfn, real["offset"], offset_bits)
        st.markdown("**Substitute & compute:**")
        st.code(f"VPN = {real['vpn_bin']}, offset = {real['offset_bin']}\nphysical address = PFN {pfn:0{vpn_bits}b} | offset {real['offset_bin']} = {pa:0{va_bits}b}", language=None)
        guidance_panel.render_explanation(
            f"**Interpretation:** this {va_bits}-bit virtual address, split at a {page_size}-byte page boundary, names "
            f"byte {real['offset']} of virtual page {real['vpn']} - which this mapping places at physical frame {pfn}, "
            f"giving physical address {pa:0{va_bits}b}."
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Address Translation Lab")
    st.caption("Configure address widths, page size, a virtual address, and a VPN->PFN mapping - exploratory, no fixed answer.")
    va_bits = st.slider("Virtual address bits", 4, 20, config.get("virtual_address_bits", 12), key=f"{instance_id}_vab")
    page_size = st.selectbox("Page size (bytes)", [4, 8, 16, 32, 64, 128, 256, 512, 1024], index=4, key=f"{instance_id}_ps")
    offset_bits = offset_bits_for_page_size(page_size)
    if offset_bits > va_bits:
        st.warning(f"Page size needs {offset_bits} offset bits, more than the {va_bits}-bit address itself - pick a smaller page size or wider address.")
        return
    va = st.number_input("Virtual address (decimal)", min_value=0, max_value=2 ** va_bits - 1, value=min(config.get("virtual_address", 0), 2 ** va_bits - 1), key=f"{instance_id}_va")
    vpn_bits = va_bits - offset_bits
    pfn = st.number_input(f"Map this VPN to PFN (0-{2**vpn_bits - 1})", min_value=0, max_value=2 ** vpn_bits - 1, value=0, key=f"{instance_id}_pfn")

    if (va, page_size, va_bits, pfn) != (config.get("virtual_address", 0), config.get("page_size_bytes", 64), config.get("virtual_address_bits", 12), 0):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    split = split_virtual_address(va, va_bits, page_size)
    pa = compose_physical_address(pfn, split["offset"], offset_bits)
    c1, c2, c3 = st.columns(3)
    c1.metric("VPN", split["vpn_bin"])
    c2.metric("Offset", split["offset_bin"])
    c3.metric("Physical address", format(pa, f"0{vpn_bits + offset_bits}b"))
