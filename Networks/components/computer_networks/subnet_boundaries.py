"""Block size, network/broadcast identification, and the subnet generator.

    Lab / Sandbox
          v
    components.computer_networks.subnet_calculator - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.subnet_calculator import (
    block_size, broadcast_address, generate_equal_subnets, host_bits,
    network_address, prefix_to_mask, total_addresses, usable_hosts, usable_range,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "block_size")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown subnet_boundaries section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("subnet_boundaries_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("subnet_boundaries_instances", {})[instance_id] = True


# --- Section 1: Block size -------------------------------------------


def _render_block_size(instance_id: str) -> None:
    st.markdown("#### 📏 Block Size")
    guidance_panel.render_task_intro(
        "Work through where /26's subnet boundaries (0, 64, 128, 192) actually come from.",
        why="Block size isn't a shortcut to memorize separately - it comes directly from the mask you already know how to derive.",
    )
    _mark_interacted(instance_id)

    prefix = 26
    mask = prefix_to_mask(prefix)
    mask_octet = int(mask.split(".")[-1])
    size = block_size(prefix)
    st.code(f"/{prefix}\nMask: {mask}\n\nBlock size = 256 - {mask_octet}\n           = {size}", language=None)
    boundaries = [i * size for i in range(total_addresses(prefix) // size + 1) if i * size <= 255]
    st.markdown(f"**Subnet boundaries occur every {size} addresses:** {', '.join(str(b) for b in boundaries)}")

    guidance_panel.render_explanation(
        f"The mask's last non-255 octet ({mask_octet}) tells you directly how far apart subnet "
        f"boundaries fall: 256 - {mask_octet} = {size}. This isn't a separate magic shortcut - it's "
        "exactly the same information the mask already encodes, just read a different way."
    )
    guidance_panel.render_next_step("Use block size to actually find which subnet a specific address belongs to.")


# --- Section 2: Find the network address ----------------------------------

_NETWORK_EXAMPLES = ["192.168.10.20", "192.168.10.130", "192.168.10.200"]


def _render_find_network_address(instance_id: str) -> None:
    st.markdown("#### 🎯 Find the Network Address")
    key = f"subnet_bound_{instance_id}_findnet"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Work through 192.168.10.73/26 fully, then try three more on your own.",
            why="This is the single most common subnetting calculation - worth being completely fluent in it.",
            look_for="Which pair of boundaries (0-63, 64-127, 128-191, 192-255) the address actually falls between.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Worked example: `192.168.10.73/26`**")
    st.code(f"Subnet boundaries (block size 64): 0, 64, 128, 192\n\n73 falls between 64 and 127\n\nNetwork address = 192.168.10.64", language=None)

    st.markdown("**Now you try:**")
    for ip in _NETWORK_EXAMPLES:
        answer = st.text_input(f"Network address for {ip}/26", key=f"{key}_{ip}")
        if st.button(f"Check {ip}", key=f"{key}_check_{ip}"):
            correct = network_address(ip, 26)
            if answer.strip() == correct:
                st.success(f"Correct - {correct}")
            else:
                last_octet = int(ip.split(".")[-1])
                boundary = (last_octet // 64) * 64
                st.error(f"Not quite. {last_octet} falls in the {boundary}-{boundary+63} range, so the network address is {correct}.")

    guidance_panel.render_next_step("Now find the other end of the subnet: the broadcast address.")


# --- Section 3: Find the broadcast address --------------------------------


def _render_find_broadcast_address(instance_id: str) -> None:
    st.markdown("#### 📢 Find the Broadcast Address")
    guidance_panel.render_task_intro(
        "Continue from the network address you just found, to derive the broadcast address and full usable range.",
        why="The broadcast address is simply 'one before the next subnet starts' - directly derived from the block size.",
    )
    _mark_interacted(instance_id)

    ip, prefix = "192.168.10.64", 26
    net = network_address(ip, prefix)
    size = block_size(prefix)
    bcast = broadcast_address(ip, prefix)
    first, last = usable_range(ip, prefix)

    st.code(
        f"Network: {net}\nBlock size: {size}\nNext subnet starts at: 128\n\nBroadcast = 128 - 1 = {bcast}\n\n"
        f"Usable range: {first} through {last}",
        language=None,
    )

    guidance_panel.render_next_step("Combine both skills into one complete exercise: all four important values at once.")


# --- Section 4: Identify all 4 values -------------------------------------

_FOUR_VALUES_TARGET = ("192.168.10.73", 26)


def _render_identify_four_values(instance_id: str) -> None:
    st.markdown("#### 🧩 Identify All Four Important Values")
    key = f"subnet_bound_{instance_id}_fourvalues"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "For 192.168.10.73/26, calculate the network address, broadcast address, first usable address, and last usable address - then submit all four together.",
            why="This is exactly the combination of skills the rest of this Lab (and the final challenges) will require repeatedly.",
            look_for="Your answers won't be revealed as correct/incorrect until you submit all four - solve it fully first.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    ip, prefix = _FOUR_VALUES_TARGET
    st.markdown(f"**Given: `{ip}/{prefix}`**")
    col1, col2 = st.columns(2)
    with col1:
        net_answer = st.text_input("1. Network address", key=f"{key}_net")
        bcast_answer = st.text_input("2. Broadcast address", key=f"{key}_bcast")
    with col2:
        first_answer = st.text_input("3. First usable address", key=f"{key}_first")
        last_answer = st.text_input("4. Last usable address", key=f"{key}_last")

    if st.button("Submit all four", key=f"{key}_submit"):
        correct_net = network_address(ip, prefix)
        correct_bcast = broadcast_address(ip, prefix)
        correct_first, correct_last = usable_range(ip, prefix)
        results = [
            ("Network address", net_answer, correct_net), ("Broadcast address", bcast_answer, correct_bcast),
            ("First usable", first_answer, correct_first), ("Last usable", last_answer, correct_last),
        ]
        for label, given, correct in results:
            if given.strip() == correct:
                st.success(f"{label}: ✅ {correct}")
            else:
                st.error(f"{label}: ❌ you said '{given}', correct answer is {correct}")
        with st.expander("📐 Show the complete derivation"):
            st.code(
                f"Block size for /{prefix} = 64\nBoundaries: 0, 64, 128, 192\n73 falls in 64-127\n\n"
                f"Network = {correct_net}\nBroadcast = {correct_bcast}\nUsable range = {correct_first} - {correct_last}",
                language=None,
            )

    guidance_panel.render_next_step("See this entire process applied to an entire network at once: dividing it into many subnets simultaneously.")


# --- Section 5: Subnet generator -----------------------------------------


def _render_subnet_generator(instance_id: str) -> None:
    st.markdown("#### 🗺️ Subnet Generator")
    key = f"subnet_bound_{instance_id}_generator"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose a new prefix for 192.168.50.0/24 and watch every resulting subnet appear at once.",
            why="Seeing the whole address space divided at once - not just one subnet in isolation - makes the relationship between prefix and subnet count visually obvious.",
            look_for="How many subnets appear, and how their sizes compare, as you increase the prefix.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    base_ip, base_prefix = "192.168.50.0", 24
    new_prefix = st.select_slider("New prefix", options=[25, 26, 27, 28], value=26, key=f"{key}_prefix")
    subnets = generate_equal_subnets(base_ip, base_prefix, new_prefix)

    st.markdown(f"**{len(subnets)} subnets, {usable_hosts(new_prefix)} usable hosts each:**")
    rows = []
    for net in subnets:
        bcast = broadcast_address(net, new_prefix)
        first, last = usable_range(net, new_prefix)
        rows.append({"network": f"{net}/{new_prefix}", "broadcast": bcast, "range": f"{first} - {last}"})
    st.table({"Network": [r["network"] for r in rows], "Broadcast": [r["broadcast"] for r in rows], "Usable range": [r["range"] for r in rows]})

    bar_segments = " | ".join(["███"] * len(subnets))
    st.code(bar_segments, language=None)
    st.caption(f"The full /24 address space, divided into {len(subnets)} equal segments.")

    guidance_panel.render_next_step("With equal-size division understood visually, learn exactly why 'borrowing bits' produces this specific subnet count.")


_SECTION_RENDERERS = {
    "block_size": _render_block_size,
    "find_network_address": _render_find_network_address,
    "find_broadcast_address": _render_find_broadcast_address,
    "identify_four_values": _render_identify_four_values,
    "subnet_generator": _render_subnet_generator,
}