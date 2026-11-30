"""IPv6 fundamentals: the opening mystery, 128-bit addressing, and notation.

    Story / Sandbox
          v
    components.computer_networks.ipv6_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.ipv6_model import compress_ipv6, expand_ipv6


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_mystery")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown ipv6_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ipv6_fund_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ipv6_fund_instances", {})[instance_id] = True


# --- Section 1: Opening Mystery ------------------------------------------


def _render_opening_mystery(instance_id: str) -> None:
    st.markdown("#### 🖥️ Half My Devices Can't Reach the New Server")
    guidance_panel.render_task_intro(
        "The university just deployed a new server. Some devices connect instantly. Others time out. Look at the pattern before reading further.",
        why="This exact scenario is what this story exists to explain.",
        look_for="What's actually different between the devices that work and the ones that don't.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.success("Laptop A: connects instantly ✅")
        st.success("Phone A: connects instantly ✅")
    with col2:
        st.error("Laptop B: times out ✗")
        st.error("Desktop C: times out ✗")

    st.markdown("**What could explain this pattern?**")
    answer = st.radio("Your hypothesis", ["Some devices are simply broken", "The devices are using different IP versions to reach the server", "It's random"],
                       key=f"ipv6_fund_{instance_id}_mystery", index=None)
    if answer and "different IP versions" in answer:
        st.caption("Keep this in mind - the rest of this story explains exactly why.")

    guidance_panel.render_next_step("Before diagnosing this, make sure the addressing system itself is completely clear.")


# --- Section 2: Why IPv6 Exists ------------------------------------------


def _render_why_ipv6(instance_id: str) -> None:
    st.markdown("#### 🌍 Why Does IPv6 Exist?")
    guidance_panel.render_task_intro(
        "Think about how many devices exist on Earth right now - phones, laptops, servers, smart devices - versus how many unique IPv4 addresses actually exist.",
        why="This is the actual, concrete motivation behind IPv6 - not an abstract design preference.",
    )
    _mark_interacted(instance_id)

    st.code("IPv4 address space: 2^32 ≈ 4.3 billion addresses\nIPv6 address space: 2^128 ≈ 340 undecillion addresses", language=None)
    st.info("**IPv4 address exhaustion** - combined with NAT (from the NAT Investigation) - was one of the practical realities motivating IPv6's much larger address space.")
    st.caption("NAT extended IPv4's usable lifespan considerably - it didn't eliminate the underlying scarcity, and it adds its own translation complexity (as you saw in that investigation).")

    guidance_panel.render_next_step("See exactly how much larger an IPv6 address actually is.")


# --- Section 3: 128-bit Addressing ---------------------------------------


def _render_128_bit(instance_id: str) -> None:
    st.markdown("#### 🔢 128 Bits")
    guidance_panel.render_task_intro(
        "Compare an IPv4 address and an IPv6 address side by side, bit for bit.",
        why="This single comparison explains why IPv6 needed an entirely new notation, not just a bigger version of dotted-decimal.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**IPv4 - 32 bits**")
        st.code("192.168.1.1\n\n4 groups of 8 bits\n(decimal, dot-separated)", language=None)
    with col2:
        st.markdown("**IPv6 - 128 bits**")
        st.code("2001:0db8:0000:0000:\n0000:8a2e:0370:7334\n\n8 groups of 16 bits\n(hexadecimal, colon-separated)", language=None)

    guidance_panel.render_explanation(
        "IPv6 uses **128-bit addresses** - four times the bit-length of IPv4, expressed as 8 groups "
        "of 16 bits each, written in **hexadecimal** rather than decimal. That's exactly why IPv6 "
        "addresses look so much longer and use colons instead of dots."
    )
    guidance_panel.render_next_step("See why IPv6 addresses are almost never written out in this full form.")


# --- Section 4: Compression (::and leading zeros) ------------------------


def _render_compression(instance_id: str) -> None:
    st.markdown("#### ✂️ Compressing an IPv6 Address")
    key = f"ipv6_fund_{instance_id}_compression"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch a full IPv6 address get compressed step by step.",
            why="Every real IPv6 address you'll ever see in practice uses this compressed form - worth understanding exactly how it's derived.",
            look_for="That leading zeros disappear within each group, and consecutive all-zero groups collapse into '::' - but only the longest such run.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    full = "2001:0db8:0000:0000:0000:8a2e:0370:7334"
    compressed = compress_ipv6(full)
    st.code(f"Full:       {full}\n\nStep 1 - drop leading zeros per group:\n2001:db8:0:0:0:8a2e:370:7334\n\nStep 2 - compress the longest run of zero groups:\n{compressed}", language=None)

    guidance_panel.render_explanation(
        "Two separate rules, applied together: **leading zeros within a group** can be dropped "
        "(`0db8` → `db8`), and the **single longest consecutive run of all-zero groups** can be "
        "replaced with `::` - but only one `::` is ever allowed in an address, since otherwise the "
        "expansion would be genuinely ambiguous."
    )
    guidance_panel.render_next_step("Practice this compression yourself, on a variety of addresses.")


# --- Section 5: Compression/Expansion Practice ----------------------------

_COMPRESSION_EXAMPLES = [
    "0000:0000:0000:0000:0000:0000:0000:0001",
    "fe80:0000:0000:0000:0000:0000:0000:0001",
    "2001:0db8:0000:0001:0000:0002:0000:0003",
]


def _render_compression_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Compression Practice")
    key = f"ipv6_fund_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compress each full address yourself before checking.",
            why="Repetition across genuinely different patterns (including one with no valid '::' compression) builds real fluency.",
            look_for="The third example specifically - notice it has three separate single-zero groups, none of which qualify for '::' compression.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for i, full in enumerate(_COMPRESSION_EXAMPLES):
        st.markdown(f"**Full:** `{full}`")
        answer = st.text_input("Compressed form", key=f"{key}_{i}")
        if st.button("Check", key=f"{key}_check_{i}"):
            correct = compress_ipv6(full)
            if answer.strip() == correct:
                st.success(f"Correct - {correct}")
            else:
                st.error(f"Not quite. Correct answer: {correct}")
        st.divider()

    guidance_panel.render_next_step("Now practice the reverse direction: expanding a compressed address back to its full form.")


# --- Section 6: Expansion Practice ----------------------------------------


def _render_expansion_practice(instance_id: str) -> None:
    st.markdown("#### 🔁 Expansion Practice")
    key = f"ipv6_fund_{instance_id}_expansion"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try expanding your own compressed address and see the full form derived live.",
            why="Being able to go both directions fluently is what actually matters for reading real configuration and documentation.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    compressed = st.text_input("Try a compressed IPv6 address", value="2001:db8::1", key=f"{key}_input")
    if compressed.strip():
        try:
            full = expand_ipv6(compressed.strip())
            st.code(f"{compressed}\n  ↓\n{full}", language=None)
        except ValueError as e:
            st.error(str(e))

    guidance_panel.render_next_step("With notation solid, learn what the different parts of an IPv6 address actually mean.")


# --- Section 7: Address Structure (Prefix + Interface ID) -----------------


def _render_address_structure(instance_id: str) -> None:
    st.markdown("#### 🏗️ Address Structure")
    guidance_panel.render_task_intro(
        "See how a /64 IPv6 address splits into two meaningful halves.",
        why="This structure is what makes SLAAC (coming up next) possible in the first place.",
    )
    _mark_interacted(instance_id)

    st.code("2001:0db8:0000:0001 : 8a2e:0370:7334:5678\n└──── Network prefix ────┘ └──── Interface ID ────┘\n        (64 bits)                   (64 bits)", language=None)
    st.info("A **/64 prefix** is overwhelmingly the standard subnet size for IPv6 - a deliberate design choice, not a coincidence, since it leaves exactly 64 bits for the interface identifier.")

    guidance_panel.render_next_step("Learn that not every IPv6 address serves the same purpose - some are private to a link, others are globally reachable.")


_SECTION_RENDERERS = {
    "opening_mystery": _render_opening_mystery,
    "why_ipv6": _render_why_ipv6,
    "128_bit": _render_128_bit,
    "compression": _render_compression,
    "compression_practice": _render_compression_practice,
    "expansion_practice": _render_expansion_practice,
    "address_structure": _render_address_structure,
}