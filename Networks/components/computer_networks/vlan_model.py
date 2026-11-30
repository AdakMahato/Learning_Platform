"""The shared VLAN/switching calculation engine for the "Separate the Network" Lab.

Pure Layer-2/Layer-3 logic: VLAN membership, trunk propagation, MAC
learning/forwarding, and inter-VLAN routing decisions. Every UI component
in this Lab calls into this module rather than reimplementing any of
this logic, so nothing can ever disagree across sections.

Addressing math (subnets, gateways, DHCP scopes, capacity) is reused
directly from components.computer_networks.subnet_calculator - this module adds only the
Layer-2/VLAN-specific logic that module doesn't cover.
"""

from __future__ import annotations

from typing import Any

# --- VLAN membership and Layer-2 reachability -----------------------------


def can_communicate_l2(vlan_a: int, vlan_b: int) -> bool:
    """Whether two ports/hosts can communicate directly at Layer 2 - true
    only when they're in the exact same VLAN. Different VLANs are
    different broadcast domains; a plain Layer-2 switch cannot bridge them.
    """
    return vlan_a == vlan_b


def broadcast_recipients(vlan_id: int, ports: list[dict[str, Any]]) -> list[str]:
    """Every port that would receive a broadcast sent within vlan_id -
    exactly the ports whose access VLAN (or, for trunks, allowed VLANs)
    includes vlan_id. Models the "broadcast domain" concept directly.
    """
    recipients = []
    for port in ports:
        if port["mode"] == "access" and port["vlan"] == vlan_id:
            recipients.append(port["port_id"])
        elif port["mode"] == "trunk" and vlan_id in port.get("allowed_vlans", []):
            recipients.append(port["port_id"])
    return recipients


# --- Trunking / 802.1Q ----------------------------------------------------


def vlan_allowed_on_trunk(vlan_id: int, trunk_allowed_vlans: list[int]) -> bool:
    """Whether a given VLAN's traffic is permitted to cross a trunk link -
    the trunk's allowed-VLAN policy is a real, independent gate, not
    automatic just because the VLAN exists.
    """
    return vlan_id in trunk_allowed_vlans


def port_modes_compatible(mode_a: str, mode_b: str) -> bool:
    """Whether two ends of a link have compatible expectations - the
    actual logic behind "access/trunk mismatch" troubleshooting. Two
    access ports can only communicate if later checked for matching
    VLAN separately; the fundamental mode compatibility check here is:
    trunk-trunk is compatible, access-access is compatible, but
    access-trunk is a mismatch (one end expects tagged frames for
    multiple VLANs, the other expects untagged single-VLAN frames).
    """
    return mode_a == mode_b


def frame_crosses_link(vlan_id: int, port_a: dict[str, Any], port_b: dict[str, Any]) -> tuple[bool, str]:
    """Whether a frame tagged for vlan_id can successfully cross the link
    between port_a and port_b, and why/why not - the single source of
    truth this Lab uses for every "can this frame get through?" question,
    whether access-access, trunk-trunk, or a genuine mismatch.
    """
    if not port_modes_compatible(port_a["mode"], port_b["mode"]):
        return False, f"Port mode mismatch: one end is {port_a['mode']}, the other is {port_b['mode']}."
    if port_a["mode"] == "access":
        if port_a["vlan"] != port_b["vlan"]:
            return False, f"Access ports are on different VLANs ({port_a['vlan']} vs {port_b['vlan']})."
        return True, f"Both access ports are on VLAN {port_a['vlan']}."
    # Both trunk.
    if not vlan_allowed_on_trunk(vlan_id, port_a.get("allowed_vlans", [])):
        return False, f"VLAN {vlan_id} is not in the allowed-VLAN list on this trunk."
    if not vlan_allowed_on_trunk(vlan_id, port_b.get("allowed_vlans", [])):
        return False, f"VLAN {vlan_id} is not in the allowed-VLAN list on the far end of this trunk."
    return True, f"VLAN {vlan_id} is allowed on both ends of the trunk."


# --- MAC learning / forwarding ---------------------------------------------


def learn_mac(mac_table: list[dict[str, Any]], mac: str, port: str, vlan: int) -> list[dict[str, Any]]:
    """Return a new MAC table with this (mac, vlan) association learned
    on this port - MAC learning is always scoped to a VLAN, exactly as
    this Lab teaches (the same MAC can appear in different VLANs on
    different ports without conflict).
    """
    updated = [e for e in mac_table if not (e["mac"] == mac and e["vlan"] == vlan)]
    updated.append({"mac": mac, "port": port, "vlan": vlan})
    return updated


def lookup_mac(mac_table: list[dict[str, Any]], mac: str, vlan: int) -> dict[str, Any] | None:
    """Find a learned entry for this MAC within this specific VLAN - a
    lookup outside the correct VLAN context deliberately finds nothing,
    reflecting that MAC tables are per-VLAN.
    """
    for entry in mac_table:
        if entry["mac"] == mac and entry["vlan"] == vlan:
            return entry
    return None


def forwarding_decision(mac_table: list[dict[str, Any]], dest_mac: str, vlan: int, all_vlan_ports: list[str]) -> dict[str, Any]:
    """Whether a frame to dest_mac within vlan is forwarded to one known
    port, or flooded to every port in that VLAN because the destination
    hasn't been learned yet - the real switch-forwarding decision model.
    """
    entry = lookup_mac(mac_table, dest_mac, vlan)
    if entry:
        return {"action": "forward", "port": entry["port"]}
    return {"action": "flood", "ports": all_vlan_ports}


# --- Inter-VLAN routing ----------------------------------------------------


def requires_l3_routing(source_vlan: int, dest_vlan: int) -> bool:
    """Whether traffic between these two VLANs needs Layer-3 involvement -
    true whenever the VLANs differ, false when it's the exact same VLAN
    (in which case Layer-2 switching alone is sufficient).
    """
    return source_vlan != dest_vlan


def resolve_gateway(vlan_configs: dict[int, dict[str, Any]], vlan_id: int) -> str | None:
    """The configured default gateway for a given VLAN, or None if that
    VLAN has no Layer-3 configuration at all.
    """
    config = vlan_configs.get(vlan_id)
    return config.get("gateway") if config else None


def inter_vlan_path(source_vlan: int, dest_vlan: int, method: str) -> list[str]:
    """The ordered list of conceptual hops a packet takes crossing from
    source_vlan to dest_vlan, for either inter-VLAN routing architecture
    this Lab teaches. Purely descriptive (drives the packet-journey
    visualizations), not a claim that every implementation is identical.
    """
    if source_vlan == dest_vlan:
        return [f"VLAN {source_vlan} (same VLAN - Layer-2 switching only, no Layer-3 involved)"]
    if method == "router_on_a_stick":
        return [
            f"Source host (VLAN {source_vlan})", "Access switch port", "802.1Q trunk to router",
            f"Router subinterface (VLAN {source_vlan})", "Layer-3 routing lookup",
            f"Router subinterface (VLAN {dest_vlan})", "802.1Q trunk back to switch",
            "Access switch port", f"Destination host (VLAN {dest_vlan})",
        ]
    if method == "svi":
        return [
            f"Source host (VLAN {source_vlan})", "Access switch port",
            f"Layer-3 switch SVI (VLAN {source_vlan})", "Layer-3 routing lookup",
            f"Layer-3 switch SVI (VLAN {dest_vlan})", "Access switch port",
            f"Destination host (VLAN {dest_vlan})",
        ]
    raise ValueError(f"Unknown inter-VLAN routing method: {method!r}")


# --- Fault diagnosis (reused by the guided failures + final challenge) -----


def diagnose_link(vlan_id: int, port_a: dict[str, Any], port_b: dict[str, Any],
                   gateway_configured: str | None, expected_gateway: str | None,
                   firewall_allows: bool = True) -> dict[str, Any]:
    """A single, real diagnostic pass across the full stack this Lab
    teaches: Layer-2 link compatibility, then (if relevant) gateway
    correctness, then firewall policy - stopping at the first failure
    found, exactly mirroring the Lab's own troubleshooting workflow.
    """
    l2_ok, l2_reason = frame_crosses_link(vlan_id, port_a, port_b)
    if not l2_ok:
        return {"layer": "L2", "ok": False, "reason": l2_reason}
    if expected_gateway is not None and gateway_configured != expected_gateway:
        return {"layer": "L3", "ok": False, "reason": f"Gateway is configured as {gateway_configured}, but should be {expected_gateway}."}
    if not firewall_allows:
        return {"layer": "policy", "ok": False, "reason": "Layer-2 and Layer-3 are both correct, but a firewall/ACL rule blocks this traffic."}
    return {"layer": None, "ok": True, "reason": l2_reason}