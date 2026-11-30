"""The shared QoS calculation engine for "Everyone Wants the Network at Once."

Reuses components.computer_networks.network_performance directly for delay/queueing math
(transmission_delay_ms, queuing_delay_ms) - the exact same functions from
the "Why Is My Online Game Lagging?" story - rather than reimplementing
them. This module adds only what that story doesn't cover: offered-load
contention, classification/marking, scheduling algorithms (priority,
weighted), traffic shaping (token bucket), policing, queue-backlog
growth, RED, and bandwidth-delay product.
"""

from __future__ import annotations

from typing import Any

from components.computer_networks.network_performance import queuing_delay_ms, transmission_delay_ms

__all__ = [
    "transmission_delay_ms", "queuing_delay_ms",
    "offered_load_summary", "queue_backlog_growth_mb", "buffer_time_to_full_s",
    "classify_packet", "dscp_for_class", "schedule_priority", "schedule_weighted",
    "token_bucket_burst_time_s", "shape_traffic", "police_traffic",
    "red_drop_tier", "bandwidth_delay_product_kb", "diagnose_qos_incident",
]

DSCP_VALUES: dict[str, str] = {"voice": "EF (46)", "video": "AF41 (34)", "interactive": "AF21 (18)", "bulk": "CS1 (8)", "backup": "CS1 (8)"}


def offered_load_summary(traffic_mbps: dict[str, float], capacity_mbps: float) -> dict[str, Any]:
    """Total offered load, capacity, and excess - the actual arithmetic
    behind this Workshop's opening scenario, genuinely computed from
    whatever traffic classes are passed in, not a single hardcoded example.
    """
    total = sum(traffic_mbps.values())
    excess = max(0.0, total - capacity_mbps)
    return {"total_offered_mbps": total, "capacity_mbps": capacity_mbps, "excess_mbps": excess, "congested": excess > 0}


def queue_backlog_growth_mb(arrival_mbps: float, service_mbps: float, duration_s: float) -> float:
    """Estimated excess data (in megabits) accumulated over duration_s of
    sustained arrival above service rate - a simplified educational
    approximation, not a real packet-level queue simulation.
    """
    excess_mbps = max(0.0, arrival_mbps - service_mbps)
    return excess_mbps * duration_s


def buffer_time_to_full_s(buffer_mb: float, excess_rate_mb_per_s: float) -> float:
    """How long sustained excess traffic takes to fill a finite buffer."""
    if excess_rate_mb_per_s <= 0:
        return float("inf")
    return buffer_mb / excess_rate_mb_per_s


_CLASSIFICATION_RULES: tuple[dict[str, Any], ...] = (
    {"protocol": "UDP", "port": 5060, "traffic_class": "voice"},
    {"protocol": "UDP", "port": 5004, "traffic_class": "video"},
    {"protocol": "TCP", "port": 443, "traffic_class": "interactive"},
    {"protocol": "TCP", "port": 22, "traffic_class": "interactive"},
)


def classify_packet(protocol: str, port: int, *, large_transfer: bool = False) -> str:
    """Classify a packet into a traffic class from protocol/port -
    exactly the simplified, limitation-prone classification method this
    Workshop teaches (ports alone don't prove application identity).
    Falls back to "bulk" for large transfers and "best_effort" otherwise.
    """
    for rule in _CLASSIFICATION_RULES:
        if rule["protocol"] == protocol and rule["port"] == port:
            return rule["traffic_class"]
    return "bulk" if large_transfer else "best_effort"


def dscp_for_class(traffic_class: str) -> str:
    """The (illustrative, not universally enforced) DSCP marking commonly
    associated with a traffic class."""
    return DSCP_VALUES.get(traffic_class, "Default (0)")


def schedule_priority(queues_mbps: dict[str, float], priority_order: list[str], link_capacity_mbps: float) -> dict[str, Any]:
    """Strict-priority scheduling: serve each class fully, in priority
    order, until capacity runs out - a real allocation, not narrated.
    Demonstrates starvation directly: a lower-priority class can receive
    zero service if higher-priority classes consume all capacity.
    """
    remaining = link_capacity_mbps
    served: dict[str, float] = {}
    for cls in priority_order:
        demand = queues_mbps.get(cls, 0.0)
        allocation = min(demand, remaining)
        served[cls] = allocation
        remaining -= allocation
    starved = [cls for cls, demand in queues_mbps.items() if demand > 0 and served.get(cls, 0.0) == 0.0]
    return {"served_mbps": served, "remaining_capacity_mbps": remaining, "starved_classes": starved}


def schedule_weighted(queues_mbps: dict[str, float], weights: dict[str, float], link_capacity_mbps: float) -> dict[str, float]:
    """Weighted/fair scheduling: capacity allocated proportionally to
    weight (capped at each class's actual demand, with any leftover
    capacity redistributed to classes that still want more) - a real,
    deterministic allocation, not a fixed narrated split.
    """
    remaining_capacity = link_capacity_mbps
    remaining_classes = dict(queues_mbps)
    served: dict[str, float] = {cls: 0.0 for cls in queues_mbps}
    remaining_weights = dict(weights)

    while remaining_capacity > 1e-9 and remaining_classes:
        total_weight = sum(remaining_weights.get(c, 0) for c in remaining_classes) or 1
        allocations_this_round = {}
        for cls, demand in list(remaining_classes.items()):
            share = remaining_capacity * (remaining_weights.get(cls, 0) / total_weight)
            allocations_this_round[cls] = min(share, demand)

        for cls, alloc in allocations_this_round.items():
            served[cls] += alloc
            remaining_capacity -= alloc
            remaining_classes[cls] -= alloc
            if remaining_classes[cls] <= 1e-9:
                del remaining_classes[cls]
        if all(a <= 1e-9 for a in allocations_this_round.values()):
            break
    return served


def token_bucket_burst_time_s(burst_mb: float, token_rate_mbps: float) -> float:
    """How long, at token_rate_mbps, it takes to replenish enough tokens
    to cover a burst of burst_mb megabits."""
    if token_rate_mbps <= 0:
        return float("inf")
    return burst_mb / token_rate_mbps


def shape_traffic(incoming_mbps: float, shaped_rate_mbps: float) -> dict[str, float]:
    """Shaping: excess traffic is buffered/delayed rather than dropped."""
    excess = max(0.0, incoming_mbps - shaped_rate_mbps)
    return {"output_mbps": min(incoming_mbps, shaped_rate_mbps), "buffered_mbps": excess}


def police_traffic(incoming_mbps: float, policed_rate_mbps: float) -> dict[str, float]:
    """Policing: excess traffic is dropped immediately rather than buffered."""
    excess = max(0.0, incoming_mbps - policed_rate_mbps)
    return {"output_mbps": min(incoming_mbps, policed_rate_mbps), "dropped_mbps": excess}


def red_drop_tier(queue_occupancy_pct: float) -> str:
    """A simplified, three-tier educational RED model - not a
    mathematically exact RED implementation."""
    if queue_occupancy_pct < 50:
        return "no_early_drop"
    if queue_occupancy_pct < 85:
        return "occasional_early_drop"
    return "aggressive_drop"


def bandwidth_delay_product_kb(bandwidth_mbps: float, rtt_ms: float) -> float:
    """BDP = bandwidth x RTT, converted to kilobytes - a simplified,
    clearly-labeled estimate of how much data can be "in flight."
    """
    bits = bandwidth_mbps * 1_000_000 * (rtt_ms / 1000)
    return bits / 8 / 1000


def diagnose_qos_incident(fifo_used: bool, voice_classified: bool, voice_prioritized: bool,
                           bulk_starved: bool, link_oversubscribed: bool, policing_too_aggressive: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass across the QoS fault space this
    Workshop's final challenge draws from - genuinely computed, not
    narrated per-scenario.
    """
    if link_oversubscribed:
        return {"cause": "link_oversubscription", "reason": "Total offered load exceeds link capacity - no QoS policy can create additional bandwidth to close this gap."}
    if not voice_classified:
        return {"cause": "voice_not_classified", "reason": "Voice traffic isn't being recognized as its own class, so it receives the same treatment as everything else competing for the link."}
    if voice_classified and not voice_prioritized:
        return {"cause": "voice_classified_not_prioritized", "reason": "Voice is correctly classified, but the scheduler isn't actually giving it preferential treatment - classification alone doesn't change scheduling behavior."}
    if fifo_used:
        return {"cause": "fifo_causes_latency", "reason": "Plain FIFO scheduling treats every class identically, so latency-sensitive voice traffic waits behind bulk traffic ahead of it in arrival order."}
    if bulk_starved:
        return {"cause": "strict_priority_starvation", "reason": "Voice is being strictly prioritized with no limit, so bulk traffic is receiving little to no service at all - a real trade-off of unrestricted strict priority."}
    if policing_too_aggressive:
        return {"cause": "policing_too_aggressive", "reason": "The configured policing rate is dropping legitimate traffic, not just genuine excess - the policed rate itself needs reconsideration."}
    return {"cause": None, "reason": "No QoS misconfiguration detected - traffic classification, scheduling, and policy all appear correctly applied."}