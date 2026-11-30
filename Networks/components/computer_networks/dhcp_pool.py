"""DHCP address pool / scope: derivation, calculation, allocation, exhaustion.

    Puzzle / Sandbox
          v
    Pure pool/lease-table functions (this module) - real subnet-size
    arithmetic (reusing components.computer_networks.routing_fundamentals where the exact
    same math already exists, rather than a second CIDR implementation)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.routing_fundamentals import host_bits, total_addresses, usable_hosts

INITIAL_LEASES: list[dict[str, str]] = [
    {"ip": "192.168.10.100", "device": "Laptop A"},
    {"ip": "192.168.10.101", "device": "Phone B"},
    {"ip": "192.168.10.102", "device": "Printer"},
]

POOL_START, POOL_END = "192.168.10.100", "192.168.10.200"


def pool_ip_range(start: str, end: str) -> list[str]:
    """Return every IPv4 address from start to end inclusive, assuming
    both share the first three octets (true for every pool this puzzle
    uses) - simple enough to stay obviously correct without a general
    IP-range library.
    """
    start_last = int(start.rsplit(".", 1)[1])
    end_last = int(end.rsplit(".", 1)[1])
    prefix = start.rsplit(".", 1)[0]
    return [f"{prefix}.{i}" for i in range(start_last, end_last + 1)]


def next_available_ip(pool: list[str], leased_ips: set[str]) -> str | None:
    for ip in pool:
        if ip not in leased_ips:
            return ip
    return None


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dhcp_pool_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"leases": [dict(l) for l in INITIAL_LEASES]}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "pool_intro")
    renderer = {
        "pool_intro": _render_pool_intro,
        "calculation": _render_calculation,
        "allocation": _render_allocation,
        "exhaustion": _render_exhaustion,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown dhcp_pool section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dhcp_pool_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Section 1: Pool Intro ---------------------------------------------


def _render_pool_intro(instance_id: str) -> None:
    st.markdown("#### 🗂️ DHCP Address Pool / Scope")
    guidance_panel.render_task_intro(
        "Look at the server's current pool and its existing leases.",
        why="A DHCP server doesn't invent addresses out of nowhere - it hands them out from a specific, administrator-defined range.",
        look_for="How many addresses are already leased versus how many the pool actually contains.",
    )
    _mark_interacted(instance_id)

    state = _get_state(instance_id)
    st.markdown(f"**DHCP pool:** `{POOL_START} – {POOL_END}`")
    st.markdown("**Existing leases:**")
    st.table({"Address": [l["ip"] for l in state["leases"]], "Device": [l["device"] for l in state["leases"]]})

    guidance_panel.render_explanation(
        "The **pool** (or **scope**) is the specific range of addresses an administrator has "
        "designated for DHCP to hand out - not automatically the entire subnet. Addresses outside "
        "the pool, even within the same subnet, are reserved for other purposes (like the server "
        "itself, the gateway, or statically-configured infrastructure)."
    )
    guidance_panel.render_next_step("See exactly where a pool's boundaries come from, starting with the subnet itself.")


# --- Section 2: Calculation ------------------------------------------------


def _render_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 Where Does the Pool Come From?")
    guidance_panel.render_task_intro(
        "See the full calculation from subnet to usable address count, then compare that to the actual configured pool.",
        why="A DHCP pool is chosen *within* the available address space - understanding the ceiling helps explain why the pool doesn't just use every address.",
        look_for="How much smaller the actual pool is than the subnet's full usable-host count.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Subnet:** `192.168.10.0/24`")
    hbits = host_bits(24)
    total = total_addresses(24)
    usable = usable_hosts(24)
    st.code(f"Total addresses = 2^{hbits} = {total}\nUsable host addresses = {total} - 2 = {usable}", language=None)

    pool_size = len(pool_ip_range(POOL_START, POOL_END))
    st.markdown(f"**Possible pool:** `{POOL_START}–{POOL_END}` ({pool_size} addresses)")
    st.caption(f"Only {pool_size} of the {usable} usable addresses in this subnet are actually in the DHCP pool.")

    guidance_panel.render_explanation(
        "An administrator deliberately chooses a pool that's smaller than the full usable range, "
        "reserving the rest for things that shouldn't be handed out dynamically - the gateway "
        "address, the DHCP server itself, and any statically-configured or reserved addresses "
        "(covered later in this puzzle) stay outside the dynamic pool entirely."
    )
    guidance_panel.render_next_step("Watch a real allocation happen when a new device joins.")


# --- Section 3: Allocation ---------------------------------------------


def _render_allocation(instance_id: str) -> None:
    st.markdown("#### ➕ Allocate an Address")
    key = f"dhcp_pool_{instance_id}_alloc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A new device just joined. Pick an available address from the pool for it.",
            why="This is exactly what happens automatically during the Offer step of DORA - here, you'll do it deliberately and see the lease table update.",
            look_for="Which addresses are already unavailable, and how the table changes once you pick one.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    state = _get_state(instance_id)
    pool = pool_ip_range(POOL_START, POOL_END)
    leased_ips = {l["ip"] for l in state["leases"]}
    available = [ip for ip in pool if ip not in leased_ips]

    st.markdown("**Existing leases:**")
    st.table({"Address": [l["ip"] for l in state["leases"]], "Device": [l["device"] for l in state["leases"]]})

    if not available:
        st.warning("No available addresses remain in this pool.")
        return

    chosen = st.selectbox("Available addresses", available, key=f"{key}_select")
    if st.button("Assign to New Device", key=f"{key}_assign"):
        state["leases"].append({"ip": chosen, "device": "New Device"})
        st.rerun()

    guidance_panel.render_explanation(
        "The moment an address is assigned, it's added to the server's active-lease table - "
        "exactly the same table you're looking at - so the very next client to request an address "
        "will see this one correctly excluded from the available list."
    )
    guidance_panel.render_next_step("See what happens when every address in a small pool is already taken.")


# --- Section 4: Exhaustion -----------------------------------------------

_SMALL_POOL = ["192.168.10.100", "192.168.10.101", "192.168.10.102", "192.168.10.103"]


def _render_exhaustion(instance_id: str) -> None:
    st.markdown("#### 🚫 Pool Exhaustion")
    guidance_panel.render_task_intro(
        "A small 4-address pool already has 4 devices leased. A fifth device just joined - try to allocate it an address.",
        why="Pools are finite - worth seeing exactly what happens, and why, when one genuinely runs out.",
        look_for="What the server actually does when no address remains.",
    )
    _mark_interacted(instance_id)

    st.markdown(f"**Small pool:** `{_SMALL_POOL[0]} – {_SMALL_POOL[-1]}`")
    leases = {ip: f"Device {i+1}" for i, ip in enumerate(_SMALL_POOL)}
    st.table({"Address": list(leases.keys()), "Device": list(leases.values())})

    st.markdown("**A fifth device joins and sends a Discover...**")
    available = next_available_ip(_SMALL_POOL, set(leases.keys()))
    if available is None:
        st.error("🚫 No address available - the pool is exhausted. The server cannot offer this device a configuration.")

    guidance_panel.render_explanation(
        "Every address in this pool is already leased, so there's nothing left to offer - the "
        "fifth device's Discover goes unanswered (or is explicitly declined, depending on server "
        "behavior), and it won't receive a working IP configuration."
    )
    with st.expander("📖 Learn more: what administrators can actually do about this"):
        st.markdown(
            "- **Expand the scope** - if the subnet has room, widen the pool's range.\n"
            "- **Shorten or adjust leases** - shorter leases free up unused addresses faster, though "
            "this isn't a universal fix and adds more renewal traffic.\n"
            "- **Remove stale allocations** - some leases may belong to devices that are long gone.\n"
            "- **Redesign the subnet** - if none of the above is enough, the address space itself "
            "may genuinely be too small for the number of devices.\n\n"
            "Blindly shortening leases doesn't solve a pool that's fundamentally too small for the "
            "number of devices actually present - it only reclaims addresses faster from devices "
            "that have already left."
        )
    guidance_panel.render_next_step("Learn how a lease actually works over time - not just how it's assigned.")