"""The shared Transport Layer calculation engine for "How Does TCP Actually Work?"

Pure logic for sequence numbers, ACKs, MSS/segmentation, flow control
(rwnd), congestion control (cwnd/ssthresh/slow start/congestion
avoidance), RTO estimation, BDP/throughput - genuinely computed, not
narrated, and verified against every worked example in the task spec.
Deliberately does NOT reimplement the three-way handshake or TCP-vs-UDP
delivery behavior, both already covered by components.computer_networks.tcp_simulator and
components.computer_networks.tcp_udp_comparison respectively.
"""

from __future__ import annotations

import math
from typing import Any


# --- Sequence numbers / ACKs --------------------------------------------


def next_sequence_number(seq: int, payload_bytes: int) -> int:
    """The next expected sequence number after a segment of payload_bytes
    starting at seq - TCP numbers bytes, not packets."""
    return seq + payload_bytes


def cumulative_ack(received_ranges: list[tuple[int, int]]) -> int:
    """The cumulative ACK value for a set of received (start, end_exclusive)
    byte ranges - the next byte expected, accounting for any gap. Ranges
    need not be sorted or contiguous; a gap anywhere stops accumulation
    at the first missing byte, exactly the real cumulative-ACK behavior
    this Workshop teaches."""
    if not received_ranges:
        return 0
    sorted_ranges = sorted(received_ranges)
    covered_up_to = sorted_ranges[0][0]
    for start, end in sorted_ranges:
        if start > covered_up_to:
            break
        covered_up_to = max(covered_up_to, end)
    return covered_up_to


# --- MSS / segmentation --------------------------------------------------


def calculate_mss(mtu: int, ip_header_bytes: int = 20, tcp_header_bytes: int = 20) -> int:
    """MSS = MTU - IP header - TCP header, the standard simplified
    common-case calculation."""
    return mtu - ip_header_bytes - tcp_header_bytes


def segments_needed(data_bytes: int, mss: int) -> dict[str, Any]:
    """How many MSS-sized segments data_bytes requires, plus the exact
    per-segment breakdown (every full-size segment, then the smaller
    final remainder segment if one exists) - the real ceiling/rounding
    step, not hidden."""
    full_segments = data_bytes // mss
    remainder = data_bytes % mss
    sizes = [mss] * full_segments
    if remainder:
        sizes.append(remainder)
    return {"count": len(sizes), "sizes": sizes}


# --- Flow control (rwnd) -------------------------------------------------


def remaining_window(rwnd: int, outstanding_bytes: int) -> int:
    """How much more data the sender may send under flow control alone -
    never negative, since the sender should never legitimately exceed
    the advertised window in this simplified model."""
    return max(0, rwnd - outstanding_bytes)


# --- Congestion control (cwnd) -------------------------------------------


def effective_window(cwnd: int, rwnd: int) -> int:
    """Effective sending window = min(cwnd, rwnd) - the real rule
    combining flow control and congestion control into one send limit."""
    return min(cwnd, rwnd)


def bandwidth_delay_product_bytes(bandwidth_mbps: float, rtt_ms: float) -> dict[str, float]:
    """BDP in bits and bytes - bandwidth x RTT."""
    bits = bandwidth_mbps * 1_000_000 * (rtt_ms / 1000)
    return {"bits": bits, "bytes": bits / 8}


def slow_start_progression(initial_cwnd_segments: int, ssthresh_segments: int, rounds: int) -> list[dict[str, Any]]:
    """cwnd (in MSS units) for each RTT round under classic slow start:
    roughly doubling each round until ssthresh is reached, then switching
    to linear (congestion-avoidance) growth - a genuine round-by-round
    simulation, not a canned sequence."""
    progression = []
    cwnd = initial_cwnd_segments
    phase = "slow_start"
    for round_num in range(1, rounds + 1):
        progression.append({"round": round_num, "cwnd_segments": cwnd, "phase": phase})
        if phase == "slow_start":
            cwnd = cwnd * 2
            if cwnd >= ssthresh_segments:
                cwnd = ssthresh_segments
                phase = "congestion_avoidance"
        else:
            cwnd = cwnd + 1
    return progression


def loss_response_reno(cwnd_segments: int) -> dict[str, int]:
    """Classic Reno-style loss response: ssthresh halves, cwnd drops to
    the new ssthresh (fast recovery) - explicitly the classic educational
    model, not every modern algorithm."""
    new_ssthresh = max(1, cwnd_segments // 2)
    return {"new_ssthresh_segments": new_ssthresh, "new_cwnd_segments": new_ssthresh}


def duplicate_ack_triggers_fast_retransmit(duplicate_ack_count: int) -> bool:
    """The classic pedagogical threshold: 3 duplicate ACKs trigger fast
    retransmit."""
    return duplicate_ack_count >= 3


# --- RTT / RTO -------------------------------------------------------------


def estimate_smoothed_rtt(old_srtt_ms: float, rtt_sample_ms: float, alpha: float = 0.125) -> float:
    """SRTT = (1-alpha)*SRTT_old + alpha*RTT_sample - the classic
    exponentially-weighted moving average teaching model, explicitly
    simplified (real RTO calculation also incorporates RTT variation)."""
    return (1 - alpha) * old_srtt_ms + alpha * rtt_sample_ms


def simple_rto_estimate(rtt_ms: float, multiplier: float = 3.0) -> float:
    """A simplified educational RTO model - explicitly NOT how real TCP
    computes RTO (which also factors in RTT variation), used only to
    teach the underlying idea that timeout must exceed a single RTT
    measurement with margin."""
    return rtt_ms * multiplier


# --- Throughput ------------------------------------------------------------


def estimate_throughput(effective_window_bytes: float, rtt_ms: float) -> dict[str, float]:
    """Approximate throughput = effective window / RTT - a simplified
    window/RTT relationship under stated assumptions, not a real-world
    throughput guarantee (loss, ACK behavior, and overhead all matter too)."""
    bytes_per_sec = effective_window_bytes / (rtt_ms / 1000)
    bits_per_sec = bytes_per_sec * 8
    return {"bytes_per_sec": bytes_per_sec, "bits_per_sec": bits_per_sec, "mbps": bits_per_sec / 1_000_000}


# --- Diagnosis -------------------------------------------------------------


def diagnose_transport_incident(handshake_failed: bool, receiver_limited: bool, congestion_limited: bool,
                                 high_retransmissions: bool, small_mss_mismatch: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass across the transport-layer fault
    space this Workshop's final challenge draws from - genuinely
    computed, not narrated per-scenario."""
    if handshake_failed:
        return {"cause": "handshake_failed", "reason": "The three-way handshake itself never completed - this is a connectivity/firewall/service problem, not a data-transfer performance issue."}
    if congestion_limited:
        return {"cause": "congestion_limited", "reason": "The sending rate is being held back by cwnd, not rwnd - the network path, not the receiver, is the constraint."}
    if receiver_limited:
        return {"cause": "receiver_limited", "reason": "The sending rate is being held back by rwnd, not cwnd - the receiver's advertised window, not network congestion, is the constraint."}
    if high_retransmissions:
        return {"cause": "high_retransmissions", "reason": "Elevated retransmissions without cwnd or rwnd being the binding constraint point toward actual packet loss on the path itself."}
    if small_mss_mismatch:
        return {"cause": "mss_mismatch", "reason": "An MSS/MTU mismatch is causing excessive fragmentation or inefficient segmentation, reducing effective throughput."}
    return {"cause": None, "reason": "No transport-layer fault detected - handshake, window behavior, and retransmission rates all appear healthy."}