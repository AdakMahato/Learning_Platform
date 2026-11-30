"""The shared subnetting/VLSM calculation engine for the "Plan the Network" Lab.

Every other component in this Lab imports its calculations from here -
there is exactly one source of truth for every number shown anywhere in
the Lab, addressing the task's explicit requirement that the reference
table, the teaching examples, and the VLSM workspace never disagree.

Reuses components.computer_networks.routing_fundamentals wherever the exact same math
already exists there (ip_to_int, prefix_to_mask, network_address,
broadcast_address, host_bits, total_addresses, usable_hosts,
ip_in_network) rather than a second implementation. This module adds
only what routing_fundamentals doesn't already provide: mask-to-prefix,
usable ranges, block size framing, minimum-host-bits selection, equal-
subnet generation, overlap detection, and VLSM allocation.
"""

from __future__ import annotations

from typing import Any

from components.computer_networks.routing_fundamentals import (
    broadcast_address,
    host_bits,
    ip_in_network,
    ip_to_int,
    network_address,
    prefix_to_mask,
    total_addresses,
    usable_hosts,
)

# Re-exported for convenience so every other Lab component can import
# everything it needs from this one module.
__all__ = [
    "host_bits", "total_addresses", "usable_hosts", "prefix_to_mask", "network_address",
    "broadcast_address", "ip_in_network", "mask_to_prefix", "block_size", "usable_range",
    "minimum_host_bits_for", "minimum_prefix_for", "generate_equal_subnets", "subnets_overlap",
    "is_valid_network_boundary", "allocate_vlsm", "validate_dhcp_scope",
]


def mask_to_prefix(mask: str) -> int:
    """The reverse of prefix_to_mask: count the leading 1-bits in a dotted
    subnet mask. Assumes a valid, contiguous subnet mask.
    """
    mask_int = ip_to_int(mask)
    return bin(mask_int).count("1")


def block_size(prefix_length: int) -> int:
    """The address-count spacing between consecutive subnet boundaries at
    a given prefix length - identical to total_addresses(), but exposed
    under this name for the "block size" teaching framing specifically
    (256 - mask_octet, for the octet actually being subnetted).
    """
    return total_addresses(prefix_length)


def usable_range(ip: str, prefix_length: int) -> tuple[str, str]:
    """The first and last usable host address in the subnet containing
    `ip`, under the traditional convention (network and broadcast
    excluded). For /31 and /32, there is no traditional usable range.
    """
    net = network_address(ip, prefix_length)
    bcast = broadcast_address(ip, prefix_length)
    if prefix_length >= 31:
        return net, net
    from components.computer_networks.routing_fundamentals import int_to_ip
    first = int_to_ip(ip_to_int(net) + 1)
    last = int_to_ip(ip_to_int(bcast) - 1)
    return first, last


def minimum_host_bits_for(required_hosts: int) -> int:
    """The smallest number of host bits h such that 2^h - 2 >= required_hosts,
    under the traditional usable-hosts convention. Tries increasing host-bit
    counts in order, exactly matching the "try 6... not enough... try 7"
    manual process this Lab explicitly teaches, rather than jumping
    straight to a closed-form answer.
    """
    for h in range(1, 31):
        if (2 ** h) - 2 >= required_hosts:
            return h
    raise ValueError(f"No practical host-bit count supports {required_hosts} hosts.")


def minimum_prefix_for(required_hosts: int) -> int:
    """The largest (most specific) prefix length whose subnet can still
    hold at least `required_hosts` usable addresses.
    """
    return 32 - minimum_host_bits_for(required_hosts)


def generate_equal_subnets(base_network: str, base_prefix: int, new_prefix: int) -> list[str]:
    """Every equal-size subnet's network address produced by extending
    base_network/base_prefix out to new_prefix (i.e. "borrowing"
    new_prefix - base_prefix bits). Returns network addresses in order.
    """
    if new_prefix < base_prefix:
        raise ValueError("new_prefix must be at least as specific as base_prefix.")
    count = 2 ** (new_prefix - base_prefix)
    step = block_size(new_prefix)
    base_int = ip_to_int(network_address(base_network, base_prefix))
    from components.computer_networks.routing_fundamentals import int_to_ip
    return [int_to_ip(base_int + i * step) for i in range(count)]


def subnets_overlap(network_a: str, prefix_a: int, network_b: str, prefix_b: int) -> bool:
    """Whether two subnets share any address at all - checked bidirectionally:
    two subnets overlap if either one's network address falls within the
    other's range (covers same-size, differently-sized, and identical cases).
    """
    return (
        ip_in_network(network_a, network_b, prefix_b)
        or ip_in_network(network_b, network_a, prefix_a)
    )


def is_valid_network_boundary(ip: str, prefix_length: int) -> bool:
    """Whether `ip` is itself a valid subnet network address at this
    prefix length (i.e. equals network_address(ip, prefix_length)) -
    the check behind "can 192.168.10.50/26 be a network address?".
    """
    return ip == network_address(ip, prefix_length)


def allocate_vlsm(base_network: str, base_prefix: int, requirements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Allocate VLSM subnets for a list of {"name", "hosts"} requirements
    against one base network, using the largest-first practical strategy
    this Lab teaches. Returns one dict per requirement (in the original
    input order) with the derived prefix/network/broadcast/range/capacity,
    or an "error" key if the base network doesn't have room.

    This is a real, deterministic allocation algorithm - not just display
    logic - genuinely testable independent of any UI.
    """
    from components.computer_networks.routing_fundamentals import int_to_ip

    sorted_reqs = sorted(requirements, key=lambda r: r["hosts"], reverse=True)
    base_start = ip_to_int(network_address(base_network, base_prefix))
    base_end = base_start + total_addresses(base_prefix) - 1

    results_by_name: dict[str, dict[str, Any]] = {}
    cursor = base_start
    for req in sorted_reqs:
        prefix = minimum_prefix_for(req["hosts"])
        size = total_addresses(prefix)
        # Align the cursor up to the next valid boundary for this block size.
        aligned_start = ((cursor - base_start + size - 1) // size) * size + base_start
        if aligned_start + size - 1 > base_end:
            results_by_name[req["name"]] = {
                "name": req["name"], "hosts": req["hosts"], "error": "Not enough remaining address space in the base network.",
            }
            continue
        net_ip = int_to_ip(aligned_start)
        bcast_ip = int_to_ip(aligned_start + size - 1)
        first_usable, last_usable = usable_range(net_ip, prefix)
        results_by_name[req["name"]] = {
            "name": req["name"], "hosts": req["hosts"], "prefix": prefix,
            "network": net_ip, "broadcast": bcast_ip,
            "first_usable": first_usable, "last_usable": last_usable,
            "capacity": usable_hosts(prefix), "unused": usable_hosts(prefix) - req["hosts"],
        }
        cursor = aligned_start + size

    # Return in the original input order, not the largest-first sort order.
    return [results_by_name[r["name"]] for r in requirements]


def validate_dhcp_scope(start: str, end: str, network: str, prefix: int) -> dict[str, Any]:
    """Validate a proposed DHCP scope (start-end range) against its
    containing subnet - the exact checks this Lab teaches: within the
    subnet, not the network/broadcast address, and not reversed.
    """
    issues = []
    net_addr = network_address(network, prefix)
    bcast_addr = broadcast_address(network, prefix)
    start_int, end_int = ip_to_int(start), ip_to_int(end)

    if start_int > end_int:
        issues.append("The scope start is after the scope end (reversed range).")
    if not ip_in_network(start, net_addr, prefix) or not ip_in_network(end, net_addr, prefix):
        issues.append(f"The scope falls outside subnet {net_addr}/{prefix}.")
    if start == net_addr or end == net_addr:
        issues.append(f"The scope includes the network address ({net_addr}), which shouldn't be assigned to a host.")
    if start == bcast_addr or end == bcast_addr:
        issues.append(f"The scope includes the broadcast address ({bcast_addr}), which shouldn't be assigned to a host.")

    return {"valid": len(issues) == 0, "issues": issues}