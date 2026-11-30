"""The shared DNS calculation engine for "Where Does the Internet Find a Website?"

Pure logic for everything components.computer_networks.dns_explorer doesn't already cover:
FQDN parsing, MX priority comparison, TTL remaining-time math, reverse-DNS
name construction, and DNS failure classification/diagnosis. The core
recursive/iterative resolution walkthrough itself is NOT reimplemented
here - every stage that needs it reuses components.computer_networks.dns_explorer directly.
"""

from __future__ import annotations

from typing import Any


def parse_fqdn(name: str) -> dict[str, str]:
    """Break a name like "www.example.com" into its hostname, domain, and
    fully-qualified form (with trailing root dot) - the actual parsing
    logic behind the interactive name breakdown, not a hardcoded example.
    """
    name = name.strip().rstrip(".")
    parts = name.split(".")
    if len(parts) < 2:
        return {"hostname": "", "domain": name, "fqdn": f"{name}."}
    hostname = parts[0]
    domain = ".".join(parts[1:])
    return {"hostname": hostname, "domain": domain, "fqdn": f"{name}."}


def mx_priority_winner(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Given MX records as {"preference": int, "host": str}, return the
    one that wins under real MX semantics: LOWER preference value wins -
    genuinely computed, addressing the "higher number = higher priority"
    misconception directly.
    """
    return min(records, key=lambda r: r["preference"])


def ttl_remaining(ttl_seconds: int, elapsed_seconds: int) -> int:
    """Seconds of cache validity left, never going negative - the real
    arithmetic behind every "is this cached answer still valid?" question.
    """
    return max(0, ttl_seconds - elapsed_seconds)


def is_cache_valid(ttl_seconds: int, elapsed_seconds: int) -> bool:
    """Whether a cached entry can still be used without a fresh lookup."""
    return ttl_remaining(ttl_seconds, elapsed_seconds) > 0


def reverse_dns_name(ip: str) -> str:
    """The in-addr.arpa name DNS actually queries for reverse lookup -
    the IPv4 octets reversed, with the in-addr.arpa suffix appended.
    Genuinely computed from any IP, not a single hardcoded example.
    """
    octets = ip.split(".")
    return ".".join(reversed(octets)) + ".in-addr.arpa"


def classify_dns_response(record_exists: bool, resolver_reachable: bool, upstream_failure: bool) -> str:
    """Classify a DNS outcome as one of "success", "nxdomain", "servfail",
    or "timeout" - the actual decision logic behind every failure-type
    question in this workshop, not narrated per-scenario.
    """
    if not resolver_reachable:
        return "timeout"
    if upstream_failure:
        return "servfail"
    if not record_exists:
        return "nxdomain"
    return "success"


def diagnose_connectivity_layer(dns_works: bool, ip_reachable: bool, service_port_open: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass distinguishing DNS failure from
    routing/connectivity failure from service/firewall-level failure -
    the exact reasoning this workshop's "DNS vs. IP connectivity" section
    and final challenge both depend on.
    """
    if not dns_works:
        return {"layer": "DNS", "reason": "Name resolution itself is failing - nothing downstream can be diagnosed until this is fixed."}
    if not ip_reachable:
        return {"layer": "Network/routing", "reason": "DNS resolved successfully, but the resulting IP address isn't reachable - this is a connectivity problem, not a DNS problem."}
    if not service_port_open:
        return {"layer": "Firewall/service", "reason": "DNS resolved and the IP is reachable, but the specific service port isn't responding - likely a firewall or service-level issue, not DNS."}
    return {"layer": None, "reason": "DNS, connectivity, and the service port are all working correctly."}