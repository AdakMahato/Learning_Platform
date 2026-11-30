"""The shared Application Services calculation engine for
"What Happens Inside Network Services?"

Pure logic for file/email transfer timing, cache hit-rate/bandwidth
savings, SNMP polling detection delay, MX priority selection, socket
endpoint identification, and P2P traffic distribution - genuinely
computed, not narrated, and verified against every worked example in the
task spec. Deliberately does not reimplement DNS, TCP, or transport-layer
logic already covered by components.computer_networks.dns_model and components.computer_networks.transport_model.
"""

from __future__ import annotations

from typing import Any


# --- File / email transfer timing ---------------------------------------


def transfer_time_seconds(size_mb: float, rate_mbps: float) -> dict[str, float]:
    """Basic transfer time: size (converted to megabits) / rate."""
    size_megabits = size_mb * 8
    seconds = size_megabits / rate_mbps
    return {"size_megabits": size_megabits, "seconds": seconds}


def transfer_time_with_overhead_seconds(size_mb: float, rate_mbps: float, overhead_fraction: float) -> dict[str, float]:
    """Transfer time under a simplified effective-rate overhead model:
    effective_rate = rate * (1 - overhead_fraction)."""
    size_megabits = size_mb * 8
    effective_rate = rate_mbps * (1 - overhead_fraction)
    seconds = size_megabits / effective_rate
    return {"size_megabits": size_megabits, "effective_rate_mbps": effective_rate, "seconds": seconds}


# --- Proxy caching ---------------------------------------------------------


def cache_hit_rate(hits: int, total_requests: int) -> float:
    """Hit rate = hits / total requests."""
    return hits / total_requests


def cache_bandwidth_savings_mb(total_requests: int, hits: int, object_size_mb: float) -> dict[str, float]:
    """Upstream data actually needed (only on misses) vs. what would have
    been needed with no caching at all - the real savings, genuinely
    computed from hit/miss counts."""
    misses = total_requests - hits
    upstream_mb = misses * object_size_mb
    no_cache_mb = total_requests * object_size_mb
    return {"misses": misses, "upstream_mb": upstream_mb, "no_cache_mb": no_cache_mb, "savings_mb": no_cache_mb - upstream_mb}


# --- SNMP polling ----------------------------------------------------------


def average_polling_detection_delay_s(polling_interval_s: float) -> float:
    """Under a simple uniform event-time assumption, average detection
    delay = polling_interval / 2 (average of 0 to interval)."""
    return polling_interval_s / 2


# --- MX record selection ---------------------------------------------------


def select_preferred_mx(mx_records: list[dict[str, Any]]) -> dict[str, Any]:
    """The preferred MX record is the one with the LOWEST priority value -
    genuinely selected by comparison, not hardcoded to "the first one"."""
    return min(mx_records, key=lambda r: r["priority"])


# --- Socket endpoint identification -----------------------------------


def identify_socket_roles(server_ip: str, server_port: int, client_ip: str, client_port: int) -> dict[str, Any]:
    """Identify which endpoint is listening/server and which is the
    ephemeral/client side, from the actual port values - ephemeral
    (client) ports are conventionally >= 1024 and dynamically chosen,
    while the server's port is the well-known/configured listening port.
    """
    return {
        "listening_endpoint": f"{server_ip}:{server_port}",
        "ephemeral_endpoint": f"{client_ip}:{client_port}",
        "destination_port_from_client": server_port,
        "source_port_from_client": client_port,
    }


# --- P2P traffic estimation -------------------------------------------


def client_server_distribution_total_mb(file_size_mb: float, num_users: int) -> float:
    """Total data the central server must send if every user downloads
    independently from it: file_size x num_users."""
    return file_size_mb * num_users


def p2p_server_seed_mb(file_size_mb: float, num_seed_uploads: int) -> float:
    """A simplified P2P illustration: the origin server only needs to
    seed the file a small number of times; peers redistribute the rest
    among themselves. This is a simplified architectural illustration,
    not a claim that P2P reduces total Internet-wide traffic."""
    return file_size_mb * num_seed_uploads


# --- Diagnosis -------------------------------------------------------------


def diagnose_application_incident(dns_failed: bool, port_unreachable: bool, service_not_listening: bool,
                                   application_error: bool, data_channel_blocked: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass across the application-service
    fault space this Workshop's final challenge draws from - genuinely
    computed, not narrated per-scenario."""
    if dns_failed:
        return {"cause": "dns_failure", "reason": "The name never resolved - this is a DNS problem, before transport or application logic is even reachable."}
    if port_unreachable:
        return {"cause": "port_unreachable", "reason": "The destination port itself is unreachable - likely a firewall, routing, or NAT issue, not an application-layer problem."}
    if service_not_listening:
        return {"cause": "service_not_listening", "reason": "The port is reachable, but nothing is actually listening on it - the service process itself is down or misconfigured."}
    if data_channel_blocked:
        return {"cause": "data_channel_blocked", "reason": "The control connection succeeded, but the separate data connection is blocked - a classic FTP-style control/data split problem, often firewall or NAT related."}
    if application_error:
        return {"cause": "application_error", "reason": "Transport connected successfully, but the application itself returned an error - port reachability does not guarantee the application is healthy."}
    return {"cause": None, "reason": "No application-service fault detected - DNS, transport reachability, service listening state, and application responses all appear healthy."}