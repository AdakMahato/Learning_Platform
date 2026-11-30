"""Address Breakdown Lab: the Arc 7 engine for Experience 7.3.

    field_derivation - derive offset, index, and tag bit widths from
                        real givens (block size, line count, address
                        width), one field at a time, with the learner
                        computing each 2^n relationship themselves.
    address_entry    - the learner enters any real address and gets its
                        full tag/index/offset decomposition, in decimal,
                        hex, and binary, from the real cache_model - never
                        a hardcoded example.

TECHNOLOGY NOTE: a fixed three-field bit layout (TAG | INDEX | OFFSET) is
exactly the shape this course already renders as plain st.code diagrams
throughout Arc 4/5's own instruction-field work - no new technology
needed for something this course has already solved well.

    Arc 7 experience 7.3
          v
    components.computer_architecture.cache_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.cache_model import make_config, decompose_address


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "field_derivation")
    renderer = {"field_derivation": _render_derivation, "address_entry": _render_entry}.get(mode)
    if renderer is None:
        st.error(f"Unknown address_breakdown_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "addrbreak")


def _render_derivation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 If the Cache Only Sees a Binary Number...")
    key = f"addrbreak_{instance_id}_deriv"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The cache receives nothing but a raw binary address. How can it possibly know where in itself to even look? Work out each field's "
            "width yourself, one at a time, from the real numbers below.",
            why="Every field width comes from the exact same 2^n relationship Arc 1 already taught - nothing new to learn here, only a new place to apply it.",
        )
    st.session_state[key] = True

    address_width = config.get("address_width", 10)
    block_size = config.get("block_size_bytes", 4)
    num_lines = config.get("num_lines", 8)
    st.markdown(f"**Givens:** this machine addresses memory in bytes, with a {address_width}-bit address. Block size = {block_size} bytes. This cache has {num_lines} lines (direct-mapped, so {num_lines} sets).")

    offset_guess = st.number_input(f"Block size = {block_size} bytes = 2^? bytes. How many OFFSET bits are needed to name one byte inside a block?",
                                    min_value=0, max_value=16, value=0, key=f"{key}_offset_guess")
    index_guess = st.number_input(f"{num_lines} lines = 2^? lines. How many INDEX bits are needed to select one line?",
                                   min_value=0, max_value=16, value=0, key=f"{key}_index_guess")
    if st.button("Check both, then derive the tag", key=f"{key}_check"):
        st.session_state[f"{key}_checked"] = True
        interaction_tracking.mark_interacted(instance_id, "addrbreak")
        st.rerun()

    if st.session_state.get(f"{key}_checked"):
        import math
        real_offset = int(math.log2(block_size))
        real_index = int(math.log2(num_lines))
        real_tag = address_width - real_offset - real_index
        if offset_guess == real_offset:
            st.success(f"Offset bits correct: 2^{real_offset} = {block_size}, so {real_offset} offset bits.")
        else:
            st.error(f"Offset bits: 2^b = {block_size} means b = {real_offset}, not {int(offset_guess)}.")
        if index_guess == real_index:
            st.success(f"Index bits correct: 2^{real_index} = {num_lines}, so {real_index} index bits.")
        else:
            st.error(f"Index bits: 2^i = {num_lines} means i = {real_index}, not {int(index_guess)}.")
        st.markdown("**Whatever bits are left over must be the tag**")
        st.code(f"tag bits = address width - index bits - offset bits = {address_width} - {real_index} - {real_offset} = {real_tag}", language=None)
        st.markdown("**The layout, to scale**")
        st.code(
            f"┌{'─' * (real_tag * 2)}┬{'─' * (real_index * 2)}┬{'─' * (real_offset * 2)}┐\n"
            f"│{'TAG'.center(real_tag * 2)}│{'IDX'.center(real_index * 2)}│{'OFF'.center(real_offset * 2)}│\n"
            f"│{f'{real_tag} bits'.center(real_tag * 2)}│{f'{real_index} bits'.center(real_index * 2)}│{f'{real_offset} bits'.center(real_offset * 2)}│\n"
            f"└{'─' * (real_tag * 2)}┴{'─' * (real_index * 2)}┴{'─' * (real_offset * 2)}┘",
            language=None,
        )


def _render_entry(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔢 Enter Any Address, Get Its Real Breakdown")
    key = f"addrbreak_{instance_id}_entry"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Enter any address within range - the breakdown below is computed for real, from this exact address, every time.",
            why="Manually decomposing several DIFFERENT addresses (not just one memorized example) is what makes tag/index/offset a real, repeatable skill.",
        )
    st.session_state[key] = True

    cfg = make_config(
        address_width=config.get("address_width", 10),
        cache_capacity_bytes=config.get("cache_capacity_bytes", 32),
        block_size_bytes=config.get("block_size_bytes", 4),
        associativity=config.get("associativity", 1),
    )
    max_addr = (1 << cfg["address_width"]) - 1
    address = st.number_input(f"Address (0 to {max_addr})", min_value=0, max_value=max_addr, value=0, key=f"{key}_addr",
                               on_change=interaction_tracking.make_touch_callback(f"{key}_addr"))

    d = decompose_address(int(address), cfg)
    st.code(
        f"Decimal:  {d['address']}\n"
        f"Hex:      0x{d['address']:X}\n"
        f"Binary:   {d['address_bin']}",
        language=None,
    )
    st.markdown(f"**Split into TAG ({cfg['tag_bits']} bits) | INDEX ({cfg['index_bits']} bits) | OFFSET ({cfg['offset_bits']} bits)**")
    st.code(f"{d['tag_bin']} | {d['index_bin']} | {d['offset_bin']}", language=None)
    c1, c2, c3 = st.columns(3)
    c1.metric("Tag", d["tag"])
    c2.metric("Index (set)", d["set_index"])
    c3.metric("Offset", d["offset"])
    st.caption(f"Block number = address // block size = {d['address']} // {cfg['block_size_bytes']} = {d['block_number']}. This block maps to cache line/set {d['set_index']}.")

    if interaction_tracking.was_touched(f"{key}_addr"):
        interaction_tracking.mark_interacted(instance_id, "addrbreak")

    st.divider()
    st.markdown("**Four addresses worth comparing**")
    examples = [
        ("A straightforward address", config.get("example_plain", 42)),
        ("An address with leading zero bits", config.get("example_leading_zero", 3)),
        ("An address right at a block boundary", cfg["block_size_bytes"] * 5),
        ("An address right at a cache-line (set) boundary", cfg["block_size_bytes"] * cfg["num_sets"]),
    ]
    for label, ex_addr in examples:
        ed = decompose_address(ex_addr, cfg)
        st.code(f"{label} ({ex_addr}): tag={ed['tag']}, index={ed['set_index']}, offset={ed['offset']}", language=None)
