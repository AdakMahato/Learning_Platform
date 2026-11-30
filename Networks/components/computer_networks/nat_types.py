"""Static NAT, dynamic NAT, port forwarding, and NAT vs. firewall.

    Investigation / Sandbox
          v
    Pure port-forward rule matching (this module) - a real evaluation of
    whether an inbound packet matches a configured forwarding rule
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

DYNAMIC_NAT_POOL = ["203.0.113.20", "203.0.113.21", "203.0.113.22", "203.0.113.23"]


def match_port_forward(rule: dict[str, str], public_port: str) -> dict[str, str] | None:
    """Whether an inbound packet to `public_port` matches a configured
    port-forwarding rule; if so, return where it should be forwarded.
    """
    if rule.get("public_port") == public_port:
        return {"internal_ip": rule["internal_ip"], "internal_port": rule["internal_port"]}
    return None


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "static_nat")
    renderer = {
        "static_nat": _render_static_nat,
        "dynamic_nat": _render_dynamic_nat,
        "comparison": _render_comparison,
        "outbound_vs_inbound": _render_outbound_vs_inbound,
        "port_forwarding": _render_port_forwarding,
        "nat_vs_firewall": _render_nat_vs_firewall,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown nat_types section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("nat_types_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("nat_types_instances", {})[instance_id] = True


# --- Section 1: Static NAT --------------------------------------------


def _render_static_nat(instance_id: str) -> None:
    st.markdown("#### 🔗 Static NAT")
    guidance_panel.render_task_intro(
        "Look at a one-to-one static mapping and compare it against the PAT sharing you just saw.",
        why="Not every NAT scenario shares one address across many devices - sometimes a device needs a consistent, dedicated public identity.",
        look_for="How this is fundamentally different from PAT's many-to-one sharing.",
    )
    _mark_interacted(instance_id)

    st.code("192.168.1.50  ↔  203.0.113.50", language=None)
    st.caption("A private home server, permanently mapped to its own dedicated public address.")

    guidance_panel.render_explanation(
        "**Static NAT** creates a persistent, one-to-one mapping between one private address and one "
        "public address - unlike PAT, this uses a full public address per device, not just a port. "
        "It's a common conceptual use case when a specific internal host needs a stable, dedicated "
        "public identity - at the cost of consuming a full public address for just one device."
    )
    guidance_panel.render_next_step("Compare this against a NAT approach that sits between static NAT and full PAT sharing.")


# --- Section 2: Dynamic NAT --------------------------------------------


def _render_dynamic_nat(instance_id: str) -> None:
    st.markdown("#### 🔄 Dynamic NAT")
    key = f"nat_types_{instance_id}_dynamic"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Connect a few internal devices and watch the gateway assign them addresses from a pool.",
            why="This sits conceptually between static NAT (one dedicated address) and PAT (one shared address for everyone).",
            look_for="What happens once every address in the pool is already assigned.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(f"**Public address pool:** {', '.join(DYNAMIC_NAT_POOL)}")
    internal_devices = ["192.168.1.20", "192.168.1.21", "192.168.1.22"]

    assigned = st.session_state.setdefault(f"{key}_assigned", {})
    for device in internal_devices:
        if st.button(f"➕ {device} requests a public address", key=f"{key}_{device}"):
            available = [ip for ip in DYNAMIC_NAT_POOL if ip not in assigned.values()]
            if available:
                assigned[device] = available[0]

    if assigned:
        st.table({"Internal device": list(assigned.keys()), "Assigned public address": list(assigned.values())})
    else:
        st.caption("(no assignments yet)")

    guidance_panel.render_explanation(
        "Each device gets a *temporary*, whole public address from the pool - not shared, but not "
        "permanent either. The real limitation is capacity: with only 4 addresses in this pool, only "
        "4 devices can have an assigned address at once, no matter how many devices exist internally."
    )
    with st.expander("📖 Learn more: Dynamic NAT vs. PAT"):
        st.markdown(
            "**Dynamic NAT** - many private hosts may need multiple whole public addresses from a pool, "
            "limited by pool size. **PAT** - many simultaneous *connections* can share a single public "
            "address through ports, without needing one address per device at all. PAT is generally far "
            "more address-efficient, which is exactly why it's what most home and small-business "
            "gateways actually use."
        )
    guidance_panel.render_next_step("See all four approaches compared side by side.")


# --- Section 3: Comparison --------------------------------------------


def _render_comparison(instance_id: str) -> None:
    st.markdown("#### ⚖️ NAT Type Comparison")
    guidance_panel.render_task_intro(
        "Compare all four approaches you've now seen.",
        why="Each solves a genuinely different problem - worth being able to tell them apart clearly.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Type": ["Static NAT", "Dynamic NAT", "PAT / NAPT", "Port forwarding"],
        "Mapping": ["One-to-one, persistent", "One-to-one, from a pool, temporary", "Many-to-one, via ports", "Explicit rule for inbound traffic"],
        "Typical direction": ["Either", "Outbound", "Outbound", "Inbound"],
        "Address cost": ["One public address per device", "One public address per active device (pool-limited)", "One public address total", "None extra (reuses existing address)"],
    })

    guidance_panel.render_explanation(
        "Static and dynamic NAT both give a device a *whole* public address, just with different "
        "persistence and capacity trade-offs. PAT shares one address across many devices using ports. "
        "Port forwarding, covered next, is different again - it's specifically about letting *inbound* "
        "connections reach an internal service."
    )
    guidance_panel.render_next_step("See exactly why inbound connections need something PAT alone can't provide.")


# --- Section 4: Outbound vs. Inbound ------------------------------------


def _render_outbound_vs_inbound(instance_id: str) -> None:
    st.markdown("#### ↔️ Outbound vs. Inbound Connections")
    guidance_panel.render_task_intro(
        "Compare what happens when the phone starts a connection versus when an outside device tries to start one.",
        why="This distinction explains exactly why reaching an internal server from the Internet needs something extra.",
        look_for="Why only one direction gets an automatic mapping.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Outbound**")
        st.code("Phone → Internet server", language=None)
        st.success("NAT mapping created automatically the moment the phone sends traffic.")
    with col2:
        st.markdown("**Inbound**")
        st.code("Internet user → Home server", language=None)
        st.error("No corresponding mapping exists - the router has no idea which internal host this traffic is for, unless a rule already tells it.")

    guidance_panel.render_explanation(
        "Outbound connections work automatically because the internal device itself initiates them - "
        "the router creates a mapping right then, as a direct response to the internal request. "
        "Inbound connections have no such trigger: nothing internal asked for this traffic, so nothing "
        "creates a mapping for it - unless an administrator configures one explicitly."
    )
    guidance_panel.render_next_step("Meet the mechanism that provides exactly that explicit mapping: port forwarding.")


# --- Section 5: Port Forwarding -----------------------------------------


def _render_port_forwarding(instance_id: str) -> None:
    st.markdown("#### ↪️ Port Forwarding")
    key = f"nat_types_{instance_id}_forwarding"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Configure a port-forwarding rule, then test whether an inbound packet successfully reaches your internal server.",
            why="Your friend, on another network, wants to reach a web server running inside your home network - exactly the inbound case from the last section.",
            look_for="Whether the packet's public port actually matches your configured rule.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Scenario:** Internet → `203.0.113.10:8080` → your router → an internal web server")

    col1, col2, col3 = st.columns(3)
    with col1:
        public_port = st.text_input("Public port", value="8080", key=f"{key}_pubport")
    with col2:
        internal_ip = st.text_input("Internal host", value="192.168.1.50", key=f"{key}_ip")
    with col3:
        internal_port = st.text_input("Internal port", value="80", key=f"{key}_intport")

    rule = {"public_port": public_port, "internal_ip": internal_ip, "internal_port": internal_port}

    st.markdown("**Test an incoming packet:**")
    incoming_port = st.text_input("Incoming packet's destination port", value="8080", key=f"{key}_incoming")
    if st.button("▶ Send the packet", key=f"{key}_send"):
        result = match_port_forward(rule, incoming_port)
        st.session_state[f"{key}_result"] = result

    result = st.session_state.get(f"{key}_result")
    if result:
        st.success(f"Rule matched - forwarded to `{result['internal_ip']}:{result['internal_port']}`")
    elif f"{key}_result" in st.session_state:
        st.error(f"No rule matches port {incoming_port} - the packet is dropped.")

    guidance_panel.render_explanation(
        "**Port forwarding creates an explicit mapping for inbound traffic** - unlike outbound NAT/PAT, "
        "which the router builds automatically, this mapping has to be configured ahead of time by an "
        "administrator, because nothing internal ever asked for this connection."
    )
    guidance_panel.render_next_step("One more essential distinction before moving on: port forwarding is not the same as security.")


# --- Section 6: NAT vs. Firewall -----------------------------------------


def _render_nat_vs_firewall(instance_id: str) -> None:
    st.markdown("#### 🛡️ NAT Is Not the Same as a Firewall")
    guidance_panel.render_task_intro(
        "Read through the distinction below carefully - it's a common point of confusion.",
        why="This preps you directly for a future activity on firewalls and access rules.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**NAT**")
        st.info("Translates addresses/ports.")
        st.caption("Question it answers: \"Where should this translated traffic map?\"")
    with col2:
        st.markdown("**Firewall**")
        st.info("Applies traffic policy - allow or deny.")
        st.caption("Question it answers: \"Should this traffic be allowed at all?\"")

    guidance_panel.render_explanation(
        "A home gateway commonly includes both functions in one device, which is exactly why they're "
        "easy to conflate - but they're conceptually distinct. NAT can create a mapping for traffic "
        "that a firewall would still block; a firewall can allow traffic that has nothing to do with "
        "any NAT mapping at all. Port forwarding making a service reachable doesn't automatically make "
        "it *secure* - that's a firewall's job, not NAT's."
    )
    guidance_panel.render_next_step("With every NAT concept in place, it's time to trace one packet's complete journey, start to finish.")