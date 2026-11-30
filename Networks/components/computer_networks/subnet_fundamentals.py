"""Subnetting fundamentals: what a subnet is, 32 bits, network/host bits, /24, masks, capacity.

Deliberately paced for a complete beginner - one concept, one example,
one guided calculation at a time, per the Lab's explicit teaching
standard. Every calculation is computed live via components.computer_networks.subnet_calculator,
never a hardcoded answer string.

    Lab / Sandbox
          v
    components.computer_networks.subnet_calculator - the one shared calculation engine
          v
    Streamlit rendering - progressive, beginner-paced
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.routing_fundamentals import ip_to_binary
from components.computer_networks.subnet_calculator import (
    host_bits, mask_to_prefix, prefix_to_mask, total_addresses, usable_hosts,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "what_is_a_subnet")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown subnet_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("subnet_fundamentals_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("subnet_fundamentals_instances", {})[instance_id] = True


# --- Section 1: The opening scenario --------------------------------------

_REQUIREMENTS: list[tuple[str, int]] = [
    ("Computer Lab", 60), ("Administration", 25), ("Faculty", 25),
    ("CCTV", 20), ("Servers", 10), ("Guest Wi-Fi", 40),
]


def _render_opening_scenario(instance_id: str) -> None:
    st.markdown("#### 🏫 The University Needs a New Address Plan")
    guidance_panel.render_task_intro(
        "Look at these six requirements and think about whether they could all just share one network.",
        why="This exact scenario is what this entire Lab teaches you to solve - by hand, by the end.",
        look_for="Whether putting every device in one flat network seems like a reasonable idea.",
    )
    _mark_interacted(instance_id)

    st.markdown(f"**The university has been given:** `192.168.10.0/24`")
    st.table({"Department": [n for n, _ in _REQUIREMENTS], "Hosts needed": [h for _, h in _REQUIREMENTS]})

    st.markdown("**Can we simply put all these devices in one network?**")
    answer = st.radio("Your answer", ["Yes, one network is simplest", "No, there are good reasons to divide it", "Not sure yet"],
                       key=f"subnet_fund_{instance_id}_opening", index=None)
    if answer:
        st.caption("Keep reasoning about this - the explanation below will make the case explicit.")

    guidance_panel.render_explanation(
        "**Subnetting** divides a larger IP network into smaller logical IP networks. Organizations "
        "do this for several real reasons: organization, routing efficiency, reducing broadcast scope, "
        "segmentation, easier address management, and address efficiency. Combined with other controls "
        "(like the firewall rules from an earlier investigation), it can also support policy/security "
        "boundaries - though subnetting alone doesn't provide security by itself."
    )
    guidance_panel.render_next_step("Build the visual intuition for what dividing a network actually looks like.")


# --- Section 2: What is a subnet (visual) ---------------------------------


def _render_what_is_a_subnet(instance_id: str) -> None:
    st.markdown("#### ✂️ What Is a Subnet?")
    guidance_panel.render_task_intro(
        "Look at one network being divided into two smaller ones.",
        why="Before any calculation, it helps to have a simple mental picture of what subnetting actually does.",
    )
    _mark_interacted(instance_id)

    st.markdown("**One network:**")
    st.code("|---------------------- 192.168.10.0/24 ----------------------|", language=None)
    st.markdown("**Divided into two subnets:**")
    st.code("|----------- subnet -----------|----------- subnet -----------|", language=None)

    guidance_panel.render_explanation(
        "The exact same address space can be partitioned into multiple smaller networks - nothing "
        "about the total address range changes, only how it's divided up and used. The rest of this "
        "Lab is about exactly *how* to calculate that division precisely."
    )
    guidance_panel.render_next_step("Before dividing anything, make sure the address itself is completely clear - starting with its actual size.")


# --- Section 3: IPv4 is 32 bits -------------------------------------------


def _render_32_bits(instance_id: str) -> None:
    st.markdown("#### 🔢 IPv4 Is 32 Bits")
    key = f"subnet_fund_{instance_id}_32bits"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Look at an IPv4 address written both ways: the familiar dotted form, and its full binary form.",
            why="Every subnetting calculation in this Lab is really binary arithmetic underneath - seeing it once, clearly, makes everything after this easier to trust.",
            look_for="That 32 bits split into exactly four groups of 8.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    ip = st.text_input("Try your own IPv4 address", value="192.168.10.0", key=f"{key}_ip")
    try:
        binary = ip_to_binary(ip)
    except (ValueError, IndexError):
        st.error("Enter a valid IPv4 address.")
        return

    st.code(f"{ip}\n\n8 bits . 8 bits . 8 bits . 8 bits\n\n{binary}", language=None)
    st.caption(f"Total: {len(binary.replace('.', ''))} bits.")

    guidance_panel.render_explanation(
        "Every IPv4 address is exactly 32 bits, written as four 8-bit groups (each group's value "
        "ranges 0-255) separated by dots purely for human readability. This fixed 32-bit size is "
        "exactly what every calculation in this Lab is built on."
    )
    guidance_panel.render_next_step("See how a prefix length actually splits those 32 bits into two meaningful parts.")


# --- Section 4: Network bits vs host bits ---------------------------------


def _render_network_vs_host_bits(instance_id: str) -> None:
    st.markdown("#### ⚖️ Network Bits vs. Host Bits")
    key = f"subnet_fund_{instance_id}_netvhost"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Drag the prefix length below and watch the network/host bit split change.",
            why="A prefix length is really just a statement about where this 32-bit split happens.",
            look_for="How more network bits always means fewer host bits, and vice versa - they always add up to 32.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    prefix = st.select_slider("Prefix length", options=[16, 20, 24, 26, 28], value=24, key=f"{key}_prefix")
    hbits = host_bits(prefix)
    st.code(f"{'NETWORK ' * (prefix // 4)}| {'HOST ' * (hbits // 4)}".strip(), language=None)
    col1, col2 = st.columns(2)
    col1.metric("Network bits", prefix)
    col2.metric("Host bits", hbits)

    guidance_panel.render_explanation(
        "More network bits means more, smaller subnets are possible (since more of the 32 bits are "
        "spoken for by the network portion). More host bits means each individual subnet can hold "
        "more addresses. This isn't a memorization trick - it's the direct, mechanical consequence of "
        "network bits and host bits always summing to exactly 32."
    )
    guidance_panel.render_next_step("Work through exactly what one specific, familiar prefix actually means: /24.")


# --- Section 5: What does /24 actually mean -------------------------------


def _render_what_does_24_mean(instance_id: str) -> None:
    st.markdown("#### 📐 What Does /24 Actually Mean?")
    guidance_panel.render_task_intro(
        "Work through every step of what /24 tells us about 192.168.10.0, in order.",
        why="This exact five-step process - not a shortcut - is what you'll repeat, by hand, for every prefix in this Lab.",
        look_for="Where the 254 number everyone associates with /24 actually comes from.",
    )
    _mark_interacted(instance_id)

    prefix = 24
    hbits = host_bits(prefix)
    total = total_addresses(prefix)
    usable = usable_hosts(prefix)
    st.code(
        f"Step 1: 32 total IPv4 bits\n"
        f"Step 2: {prefix} network bits (given by /{prefix})\n"
        f"Step 3: 32 - {prefix} = {hbits} host bits\n"
        f"Step 4: 2^{hbits} = {total} total addresses\n"
        f"Step 5: Traditional usable hosts = {total} - 2 = {usable}",
        language=None,
    )

    guidance_panel.render_explanation(
        f"The two subtracted addresses are, by convention, reserved: the **network address** "
        f"(identifies the subnet itself) and the **broadcast address** (reaches every host on the "
        f"subnet at once) - neither is assigned to an individual device."
    )
    with st.expander("📖 Learn more: is -2 always the rule?"):
        st.caption(
            "This 'subtract 2' classroom rule has real exceptions - /31 point-to-point links and /32 "
            "host routes have different, special-purpose roles rather than following this convention "
            "directly. This Lab teaches the standard classroom model first and flags exceptions "
            "explicitly where they matter, rather than letting them complicate the main lesson early on."
        )
    guidance_panel.render_next_step("See exactly how /24 relates to the dotted subnet mask you may have seen before.")


# --- Section 6: Subnet mask derivation ------------------------------------


def _render_subnet_mask(instance_id: str) -> None:
    st.markdown("#### 🎭 Subnet Mask")
    key = f"subnet_fund_{instance_id}_mask"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the prefix and watch the binary mask - and the resulting dotted mask - derive live.",
            why="A subnet mask isn't a separate thing to memorize alongside the prefix - it's the exact same information, just written differently.",
            look_for="How each octet's binary pattern of 1s directly produces its decimal value.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    prefix = st.select_slider("Prefix", options=[24, 25, 26, 27, 28], value=26, key=f"{key}_prefix")
    mask = prefix_to_mask(prefix)
    mask_binary = ip_to_binary(mask)

    st.code(f"/{prefix}\n\nBinary mask:\n{mask_binary}\n\nDotted mask:\n{mask}", language=None)

    guidance_panel.render_explanation(
        f"Every bit that's part of the network portion becomes a `1` in the mask; every host bit "
        f"becomes a `0`. /{prefix} means {prefix} leading 1-bits - reading those 8-bit groups back as "
        f"decimal numbers is exactly how {mask} is derived, not looked up from a table."
    )
    guidance_panel.render_next_step("Practice converting between prefix and mask yourself, in both directions.")


# --- Section 7: Prefix <-> mask practice -----------------------------------


def _render_prefix_mask_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Prefix ↔ Mask Practice")
    key = f"subnet_fund_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Solve both directions yourself: prefix to mask, and mask to prefix.",
            why="Being able to go either direction fluently is what actually matters - real documentation and tools use both forms interchangeably.",
            look_for="Whether your answer matches after you submit - the full derivation is shown either way.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Activity A: Given `/27`, what's the subnet mask?**")
    answer_a = st.text_input("Subnet mask", key=f"{key}_a", placeholder="e.g. 255.255.255.0")
    if st.button("Check Activity A", key=f"{key}_check_a"):
        correct = prefix_to_mask(27)
        if answer_a.strip() == correct:
            st.success(f"Correct - {correct}")
        else:
            st.error(f"Not quite. /27 = {host_bits(27)} host bits, so the mask is {correct}.")

    st.markdown("**Activity B: Given `255.255.255.240`, what's the prefix length?**")
    answer_b = st.text_input("Prefix length (number only)", key=f"{key}_b", placeholder="e.g. 24")
    if st.button("Check Activity B", key=f"{key}_check_b"):
        correct = mask_to_prefix("255.255.255.240")
        if answer_b.strip() == str(correct):
            st.success(f"Correct - /{correct}")
        else:
            st.error(f"Not quite. 255.255.255.240 in binary has {correct} leading 1-bits, so it's /{correct}.")

    guidance_panel.render_next_step("With prefix/mask solid, learn how many actual addresses each prefix provides.")


# --- Section 8: Host bits and address count -------------------------------

_COMMON_PREFIXES = [24, 25, 26, 27, 28, 29, 30]


def _render_host_bits_and_address_count(instance_id: str) -> None:
    st.markdown("#### 🧮 Host Bits and Address Count")
    guidance_panel.render_task_intro(
        "Work through the calculation for /27 completely, then see the same process applied to every common prefix.",
        why="This is the exact formula (2^host bits) behind every capacity number you'll use for the rest of the Lab.",
        look_for="That the reference table below is generated by this same calculation, not a separate memorized list.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Worked example: /27**")
    hbits = host_bits(27)
    st.code(f"32 - 27 = {hbits} host bits\n2^{hbits} = {total_addresses(27)} total addresses\nTraditional usable hosts = {total_addresses(27)} - 2 = {usable_hosts(27)}", language=None)

    st.markdown("**The same calculation, for every common prefix:**")
    st.table({
        "Prefix": [f"/{p}" for p in _COMMON_PREFIXES],
        "Host bits": [host_bits(p) for p in _COMMON_PREFIXES],
        "Total addresses": [total_addresses(p) for p in _COMMON_PREFIXES],
        "Traditional usable hosts": [usable_hosts(p) for p in _COMMON_PREFIXES],
    })

    guidance_panel.render_explanation(
        "You don't need to memorize this table - you need to be able to *regenerate* any row of it in "
        "seconds, using exactly the three-step process shown for /27. That's the actual skill this "
        "Lab is building."
    )
    guidance_panel.render_next_step("Now find out which specific subnet a given address actually belongs to.")


_SECTION_RENDERERS = {
    "opening_scenario": _render_opening_scenario,
    "what_is_a_subnet": _render_what_is_a_subnet,
    "32_bits": _render_32_bits,
    "network_vs_host_bits": _render_network_vs_host_bits,
    "what_does_24_mean": _render_what_does_24_mean,
    "subnet_mask": _render_subnet_mask,
    "prefix_mask_practice": _render_prefix_mask_practice,
    "host_bits_and_address_count": _render_host_bits_and_address_count,
}