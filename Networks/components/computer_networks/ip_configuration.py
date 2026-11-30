"""Interactive IPv4 configuration explorer.

Lets a student inspect and manipulate a host's IPv4 configuration - address,
CIDR prefix, gateway, and DNS server - and see the derived network math
(network/broadcast address, usable range, host count, subnet mask) update
live. Built entirely on Python's standard `ipaddress` module; there's no
NetworkX or Plotly involvement here since nothing in this component is a
graph or a numeric plot.

This is an exploration tool, not a bare calculator: every field has a short
explanation plus an expandable "Learn more" for genuine depth, and prefix
changes are shown as a visible bit-level split so the network/host
trade-off is something the student can see, not just read a number for.
"""

from __future__ import annotations

import ipaddress
from typing import Any

import streamlit as st

DEFAULT_CONFIG: dict[str, Any] = {
    "ip": "192.168.1.42",
    "prefix": 24,
    "gateway": "192.168.1.1",
    "dns": "192.168.1.1",
}


def render(config: dict[str, Any] | None = None) -> None:
    """Render the IP Configuration Explorer.

    config:
        instance_id: namespaces widget state (default "default").
        ip: starting IPv4 address (default "192.168.1.42").
        prefix: starting CIDR prefix, 0-32 (default 24).
        gateway: starting default gateway (default "192.168.1.1").
        dns: starting DNS server (default "192.168.1.1").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    key = f"ipcfg_{instance_id}"

    st.markdown("#### 🧮 IP Configuration Explorer")

    ip_col, prefix_col = st.columns([2, 1])
    with ip_col:
        ip_text = st.text_input(
            "IPv4 address", value=str(config.get("ip", DEFAULT_CONFIG["ip"])), key=f"{key}_ip"
        )
    with prefix_col:
        prefix = st.slider(
            "Prefix length (/n)", min_value=0, max_value=32,
            value=_safe_int(config.get("prefix"), DEFAULT_CONFIG["prefix"]), key=f"{key}_prefix",
        )

    ip = _parse_ip(ip_text)
    if ip is None:
        st.error(f"'{ip_text}' isn't a valid IPv4 address (expected four numbers 0-255, e.g. 192.168.1.42).")
        st.divider()
        _render_field_explanations()
        return

    network = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)

    _render_bit_diagram(ip, prefix)
    st.divider()
    _render_calculated_values(ip, network, prefix)
    st.divider()

    gateway_col, dns_col = st.columns(2)
    with gateway_col:
        gateway_text = st.text_input(
            "Default gateway", value=str(config.get("gateway", DEFAULT_CONFIG["gateway"])), key=f"{key}_gateway"
        )
        _render_gateway_check(gateway_text, network)
    with dns_col:
        dns_text = st.text_input(
            "DNS server", value=str(config.get("dns", DEFAULT_CONFIG["dns"])), key=f"{key}_dns"
        )
        _render_dns_check(dns_text)

    st.divider()
    _render_field_explanations()


def _safe_int(value: Any, default: int) -> int:
    """Best-effort int conversion for a possibly-malformed config value."""
    try:
        return max(0, min(32, int(value)))
    except (TypeError, ValueError):
        return default


def _parse_ip(text: str) -> ipaddress.IPv4Address | None:
    try:
        return ipaddress.IPv4Address(text.strip())
    except (ValueError, AttributeError):
        return None


def _render_bit_diagram(ip: ipaddress.IPv4Address, prefix: int) -> None:
    """Show the address in binary, with the network/host boundary marked.

    Each octet is rendered with its network-portion bits in bold, so the
    student can see exactly where the split falls - including mid-octet,
    which a plain "network address / host address" pair doesn't make clear.
    """
    st.markdown("###### Network vs. host bits")

    octet_lines = []
    for octet_index, octet_value in enumerate(ip.packed):
        bits = f"{octet_value:08b}"
        octet_start_bit = octet_index * 8
        network_bits_in_octet = max(0, min(8, prefix - octet_start_bit))
        network_part = bits[:network_bits_in_octet]
        host_part = bits[network_bits_in_octet:]
        if network_part and host_part:
            octet_lines.append(f"**{network_part}**{host_part}")
        elif network_part:
            octet_lines.append(f"**{network_part}**")
        else:
            octet_lines.append(host_part)

    st.markdown(f"{ip} = " + " . ".join(octet_lines))
    st.caption(f"**Bold** = network portion ({prefix} bits) · plain = host portion ({32 - prefix} bits)")

    bar = "█" * prefix + "░" * (32 - prefix)
    st.code(bar, language=None)
    st.caption(f"/{prefix}: {prefix} network bits, {32 - prefix} host bits")


def _render_calculated_values(
    ip: ipaddress.IPv4Address, network: ipaddress.IPv4Network, prefix: int
) -> None:
    st.markdown("###### Derived values")

    if prefix >= 31:
        # /31 (RFC 3021 point-to-point) and /32 (single host) don't have a
        # separate network/broadcast/usable-range split in the usual sense.
        first_usable = str(network.network_address)
        last_usable = str(network.broadcast_address)
        usable_count = network.num_addresses
    else:
        hosts = list(network.hosts())
        first_usable = str(hosts[0])
        last_usable = str(hosts[-1])
        usable_count = len(hosts)

    rows = {
        "CIDR notation": f"{ip}/{prefix}",
        "Subnet mask": str(network.netmask),
        "Network address": str(network.network_address),
        "Broadcast address": str(network.broadcast_address),
        "First usable address": first_usable,
        "Last usable address": last_usable,
        "Usable host addresses": f"{usable_count:,}",
    }
    st.table({"Field": list(rows.keys()), "Value": list(rows.values())})

    if prefix == 32:
        st.caption("/32 identifies a single host - there's no separate network/broadcast/usable range.")
    elif prefix == 31:
        st.caption(
            "/31 is commonly used for point-to-point links (RFC 3021) - both "
            "addresses are usable, with no distinct network/broadcast address."
        )


def _render_gateway_check(gateway_text: str, network: ipaddress.IPv4Network) -> None:
    gateway = _parse_ip(gateway_text)
    if gateway is None:
        st.error(f"'{gateway_text}' isn't a valid IPv4 address.")
        return
    if gateway not in network:
        st.warning(
            f"{gateway} is outside {network} - this host wouldn't be able to "
            "reach its configured gateway directly. This is a common "
            "misconfiguration to look for when troubleshooting."
        )
    elif gateway in (network.network_address, network.broadcast_address):
        st.warning(
            f"{gateway} is the network or broadcast address of {network}, not "
            "a usable host address - a real device can't be configured with it."
        )
    else:
        st.success(f"{gateway} is a valid, reachable gateway within {network}.")


def _render_dns_check(dns_text: str) -> None:
    dns = _parse_ip(dns_text)
    if dns is None:
        st.error(f"'{dns_text}' isn't a valid IPv4 address.")
        return
    st.success(f"{dns} is a syntactically valid DNS server address.")
    st.caption(
        "DNS servers are commonly outside the local subnet (e.g. a public "
        "resolver) - that's normal and doesn't affect basic IP connectivity."
    )


def _render_field_explanations() -> None:
    st.markdown("###### Learn more about each field")

    with st.expander("📶 IPv4 address"):
        st.markdown(
            "An IPv4 address is a **logical** address assigned to a network "
            "interface - it identifies where a device is on a network, "
            "independent of the physical hardware."
        )
        st.caption(
            "This is different from a MAC address, which is a physical "
            "address burned into the network interface itself. An IP address "
            "can change (e.g. via DHCP or moving networks); a MAC address "
            "normally doesn't. ARP is the mechanism that maps between the "
            "two on a local network."
        )

    with st.expander("🔢 Prefix / subnet mask"):
        st.markdown(
            "The prefix (e.g. `/24`) splits an address into a **network "
            "portion** and a **host portion**. The subnet mask expresses the "
            "same split as a 32-bit pattern of 1s (network) and 0s (host)."
        )
        st.caption(
            "A longer prefix (more network bits) leaves fewer bits for hosts, "
            "so the subnet has fewer usable addresses but more subnets like "
            "it can exist side by side. CIDR notation (`/n`) is just a "
            "compact way to write the subnet mask."
        )

    with st.expander("🚪 Default gateway"):
        st.markdown(
            "The default gateway is the router a host sends traffic to when "
            "the destination isn't on its local subnet."
        )
        st.caption(
            "Every host needs a gateway to reach anything outside its own "
            "network - without one (or with a misconfigured one), local "
            "communication can still work, but nothing beyond the local "
            "subnet is reachable."
        )

    with st.expander("🌐 DNS server"):
        st.markdown(
            "A DNS server translates human-readable names (like "
            "`example.com`) into IP addresses that can actually be routed."
        )
        st.caption(
            "DNS is a separate service from basic IP connectivity: a host can "
            "have full IP/gateway connectivity and still fail to 'get "
            "online' if DNS isn't working, since applications wouldn't be "
            "able to resolve names to addresses in the first place."
        )