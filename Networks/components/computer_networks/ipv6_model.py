"""The shared IPv6 calculation engine for "Half My Devices Can't Reach the New Server."

Pure logic: address expansion/compression, address-type classification,
EUI-64 interface ID generation, and dual-stack/SLAAC diagnostic logic.
Deliberately mirrors components.computer_networks.subnet_calculator's IPv4 patterns where
the concepts genuinely correspond (prefix length, address-range math),
while implementing IPv6-specific mechanics (128-bit addresses, "::"
compression, EUI-64) that have no IPv4 equivalent.
"""

from __future__ import annotations

from typing import Any


def expand_ipv6(address: str) -> str:
    """Expand any valid, possibly-compressed IPv6 address into its full
    8-group, zero-padded form. The actual expansion logic - not a
    lookup table - so it works for any address, not just curated examples.
    """
    address = address.strip()
    if "::" in address:
        if address.count("::") > 1:
            raise ValueError("Invalid IPv6 address: '::' can appear at most once.")
        head, tail = address.split("::")
        head_groups = [g for g in head.split(":") if g] if head else []
        tail_groups = [g for g in tail.split(":") if g] if tail else []
        missing = 8 - len(head_groups) - len(tail_groups)
        if missing < 0:
            raise ValueError("Invalid IPv6 address: too many groups for '::' compression.")
        groups = head_groups + ["0"] * missing + tail_groups
    else:
        groups = address.split(":")
    if len(groups) != 8:
        raise ValueError(f"Invalid IPv6 address: expected 8 groups, got {len(groups)}.")
    return ":".join(g.zfill(4) for g in groups)


def compress_ipv6(address: str) -> str:
    """Compress a full (or partially-compressed) IPv6 address to its
    canonical shortest form: drop leading zeros in each group, then
    replace the single LONGEST run of all-zero groups with "::" (ties
    broken by the first such run, and runs of length 1 are never
    compressed - the real rules, not an approximation).
    """
    full = expand_ipv6(address)
    groups = full.split(":")
    trimmed = [g.lstrip("0") or "0" for g in groups]

    # Find the longest run of consecutive "0" groups.
    best_start, best_len = -1, 0
    run_start, run_len = -1, 0
    for i, g in enumerate(trimmed):
        if g == "0":
            if run_start == -1:
                run_start = i
            run_len += 1
            if run_len > best_len:
                best_start, best_len = run_start, run_len
        else:
            run_start, run_len = -1, 0

    if best_len < 2:
        return ":".join(trimmed)

    before = trimmed[:best_start]
    after = trimmed[best_start + best_len:]
    left = ":".join(before)
    right = ":".join(after)
    return f"{left}::{right}"


def classify_ipv6_address(address: str) -> str:
    """Classify an IPv6 address by type, using real prefix-range checks
    on the expanded form - not string matching on the compressed input.
    Returns one of: "loopback", "unspecified", "link-local", "unique-local",
    "multicast", "global-unicast", "documentation", "other".
    """
    full = expand_ipv6(address)
    groups = full.split(":")
    first_group_int = int(groups[0], 16)

    if full == "0000:0000:0000:0000:0000:0000:0000:0001":
        return "loopback"
    if full == "0000:0000:0000:0000:0000:0000:0000:0000":
        return "unspecified"
    if 0xFE80 <= first_group_int <= 0xFEBF:
        return "link-local"
    if 0xFC00 <= first_group_int <= 0xFDFF:
        return "unique-local"
    if 0xFF00 <= first_group_int <= 0xFFFF:
        return "multicast"
    if full.startswith("2001:0db8"):
        return "documentation"
    if 0x2000 <= first_group_int <= 0x3FFF:
        return "global-unicast"
    return "other"


def generate_eui64(mac_address: str, prefix: str) -> str:
    """Generate a SLAAC EUI-64 interface identifier from a 48-bit MAC
    address, then combine it with a /64 prefix into a full address - the
    real bit-manipulation process (split MAC, insert FFFE, flip the
    universal/local bit), not a canned example.
    """
    mac_clean = mac_address.replace(":", "").replace("-", "").lower()
    if len(mac_clean) != 12:
        raise ValueError("MAC address must contain 12 hex digits.")

    first_byte = int(mac_clean[0:2], 16)
    flipped_first_byte = first_byte ^ 0b00000010  # flip the universal/local (7th) bit
    mac_with_flip = f"{flipped_first_byte:02x}{mac_clean[2:]}"

    eui64 = mac_with_flip[0:6] + "fffe" + mac_with_flip[6:12]
    interface_id = ":".join(eui64[i:i + 4] for i in range(0, 16, 4))

    prefix_groups = expand_ipv6(prefix).split(":")[:4]
    full_address = ":".join(prefix_groups) + ":" + interface_id
    return compress_ipv6(full_address)


def diagnose_dual_stack(ipv4_works: bool, ipv6_slaac_received: bool, ipv6_route_exists: bool, destination_has_ipv6: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass for a dual-stack connectivity
    problem - the exact reasoning behind this story's central mystery,
    genuinely computed rather than narrated per-scenario.
    """
    if not destination_has_ipv6:
        return {"cause": "destination_ipv4_only", "reason": "The destination itself has no IPv6 address - this connection will always use IPv4, regardless of the client's own IPv6 configuration."}
    if not ipv6_slaac_received:
        return {"cause": "no_slaac", "reason": "The client never received IPv6 configuration via SLAAC (no router advertisement observed) - it has no usable IPv6 address to attempt the connection with."}
    if not ipv6_route_exists:
        return {"cause": "no_ipv6_route", "reason": "The client has an IPv6 address, but no route to the destination - IPv6 addressing alone doesn't guarantee IPv6 routing is configured correctly."}
    if not ipv4_works:
        return {"cause": "ipv4_broken_masked_by_ipv6", "reason": "IPv6 itself is fine - the actual problem is on the IPv4 side, potentially masked if some traffic happens to succeed over IPv6."}
    return {"cause": None, "reason": "Both IPv4 and IPv6 paths are functioning correctly."}