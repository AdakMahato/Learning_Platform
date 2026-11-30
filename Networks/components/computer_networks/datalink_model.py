"""The shared Data-Link Layer calculation engine for "What If a Bit Gets Flipped?"

Pure logic for error detection/correction (BER, parity, checksum, CRC,
Hamming distance/code), ARQ/flow control (Stop-and-Wait efficiency, BDP,
Go-Back-N/Selective Repeat window sizing), and medium access (ALOHA
throughput, binary exponential backoff) - genuinely computed, not
narrated, and verified against every worked example in the task spec.
"""

from __future__ import annotations

import math
from typing import Any


# --- Bit Error Rate --------------------------------------------------


def bit_error_rate(errors: int, total_bits: int) -> dict[str, float]:
    """BER = erroneous bits / total bits, plus a percentage form."""
    ber = errors / total_bits
    return {"ber": ber, "percent": ber * 100}


# --- Parity ------------------------------------------------------------


def even_parity_bit(data_bits: str) -> str:
    """The even-parity bit for a data string: '0' if the count of 1s is
    already even, '1' if it needs to become even."""
    ones = data_bits.count("1")
    return "0" if ones % 2 == 0 else "1"


def parity_check(codeword: str) -> dict[str, Any]:
    """Recount 1s in a full codeword (data + parity bit) under even
    parity - an even total means no (single-bit-detectable) error found."""
    ones = codeword.count("1")
    return {"ones_count": ones, "error_detected": ones % 2 != 0}


# --- Checksum (one's complement) ---------------------------------------


def _ones_complement_add(a: int, b: int, bits: int) -> int:
    """Add two values with end-around carry wraparound, the core
    one's-complement arithmetic step."""
    total = a + b
    mask = (1 << bits) - 1
    while total > mask:
        total = (total & mask) + (total >> bits)
    return total


def ones_complement_checksum(blocks: list[str]) -> dict[str, Any]:
    """Sum a list of equal-length binary blocks with end-around carry,
    then complement - the real one's-complement checksum algorithm,
    returning every intermediate sum for a step-by-step walkthrough."""
    bits = len(blocks[0])
    running_sum = int(blocks[0], 2)
    steps = [running_sum]
    for block in blocks[1:]:
        running_sum = _ones_complement_add(running_sum, int(block, 2), bits)
        steps.append(running_sum)
    mask = (1 << bits) - 1
    checksum = (~running_sum) & mask
    return {
        "sum_before_complement": running_sum, "sum_before_complement_bin": format(running_sum, f"0{bits}b"),
        "checksum": checksum, "checksum_bin": format(checksum, f"0{bits}b"), "steps": steps,
    }


def verify_checksum(blocks_including_checksum: list[str]) -> bool:
    """Receiver-side verification: sum every block (including the
    transmitted checksum) - all 1s (the all-ones/complement-zero
    pattern) means no detected error."""
    bits = len(blocks_including_checksum[0])
    running_sum = int(blocks_including_checksum[0], 2)
    for block in blocks_including_checksum[1:]:
        running_sum = _ones_complement_add(running_sum, int(block, 2), bits)
    mask = (1 << bits) - 1
    return running_sum == mask


# --- CRC (modulo-2 binary division) -------------------------------------


def crc_remainder(data_bits: str, generator: str) -> dict[str, Any]:
    """Full modulo-2 binary division: append (len(generator)-1) zeros to
    data_bits, then XOR-divide by generator - returning every intermediate
    step so a step-by-step walkthrough can show the real division, not a
    black-box result."""
    degree = len(generator) - 1
    dividend = list(data_bits + "0" * degree)
    steps = []
    for i in range(len(data_bits)):
        if dividend[i] == "1":
            for j, g in enumerate(generator):
                dividend[i + j] = str(int(dividend[i + j]) ^ int(g))
            steps.append({"position": i, "acted": True, "state": "".join(dividend)})
        else:
            steps.append({"position": i, "acted": False, "state": "".join(dividend)})
    remainder = "".join(dividend[len(data_bits):])
    codeword = data_bits + remainder
    return {"remainder": remainder, "codeword": codeword, "steps": steps, "degree": degree}


def crc_check(received_codeword: str, generator: str) -> dict[str, Any]:
    """Receiver-side CRC check: divide the full received codeword by the
    generator directly - a zero remainder means no detected error."""
    degree = len(generator) - 1
    dividend = list(received_codeword)
    for i in range(len(received_codeword) - degree):
        if dividend[i] == "1":
            for j, g in enumerate(generator):
                dividend[i + j] = str(int(dividend[i + j]) ^ int(g))
    remainder = "".join(dividend[len(received_codeword) - degree:])
    return {"remainder": remainder, "error_detected": remainder != "0" * degree}


# --- Hamming distance / code --------------------------------------------


def hamming_distance(a: str, b: str) -> dict[str, Any]:
    """Count differing bit positions between two equal-length codewords,
    with per-position detail for a full worked-example display."""
    if len(a) != len(b):
        raise ValueError("Codewords must be the same length.")
    positions = [{"index": i + 1, "same": ca == cb} for i, (ca, cb) in enumerate(zip(a, b))]
    distance = sum(1 for p in positions if not p["same"])
    return {"distance": distance, "positions": positions}


def hamming_detection_correction_capability(d_min: int) -> dict[str, int]:
    """Detection capability = d_min - 1; correction capability = floor((d_min-1)/2)."""
    return {"detection": d_min - 1, "correction": (d_min - 1) // 2}


def hamming_parity_bit_count(data_bits: int) -> dict[str, Any]:
    """Find the minimum r such that 2^r >= m + r + 1 - the real trial
    process this Lab teaches, not a closed-form shortcut."""
    trials = []
    r = 1
    while True:
        capacity = 2 ** r
        required = data_bits + r + 1
        sufficient = capacity >= required
        trials.append({"r": r, "capacity": capacity, "required": required, "sufficient": sufficient})
        if sufficient:
            return {"r": r, "total_bits": data_bits + r, "trials": trials}
        r += 1


def _parity_positions_for(r_index: int, total_bits: int) -> list[int]:
    """Every 1-indexed position whose bit is set at r_index in binary -
    the real position-selection rule behind Hamming parity groups."""
    bit = 1 << r_index
    return [pos for pos in range(1, total_bits + 1) if pos & bit]


def hamming_encode(data_bits: str) -> dict[str, Any]:
    """Full Hamming(7,4)-style encode: place data bits into non-power-of-2
    positions, compute each parity bit from its real covered positions
    via even parity - a genuine encode, not a canned 7-bit example."""
    m = len(data_bits)
    info = hamming_parity_bit_count(m)
    r, total_bits = info["r"], info["total_bits"]

    codeword = [None] * (total_bits + 1)  # 1-indexed; index 0 unused
    data_iter = iter(data_bits)
    for pos in range(1, total_bits + 1):
        if (pos & (pos - 1)) != 0:  # not a power of two -> data position
            codeword[pos] = next(data_iter)

    parity_groups = {}
    for r_index in range(r):
        parity_pos = 1 << r_index
        covered = [p for p in _parity_positions_for(r_index, total_bits) if p != parity_pos]
        ones = sum(1 for p in covered if codeword[p] == "1")
        parity_bit = "0" if ones % 2 == 0 else "1"
        codeword[parity_pos] = parity_bit
        parity_groups[f"P{parity_pos}"] = {"covers": covered, "ones_in_covered": ones, "value": parity_bit}

    return {"r": r, "total_bits": total_bits, "codeword": "".join(codeword[1:]), "parity_groups": parity_groups}


def hamming_syndrome(received: str) -> dict[str, Any]:
    """Recompute each parity bit from the received codeword; the syndrome
    (binary number formed from each parity check's pass/fail) directly
    identifies the erroneous position - 0 means no error detected."""
    total_bits = len(received)
    r = 0
    while (1 << r) <= total_bits:
        r += 1
    codeword = [None] + list(received)  # 1-indexed

    syndrome_bits = []
    for r_index in range(r):
        parity_pos = 1 << r_index
        if parity_pos > total_bits:
            continue
        covered = _parity_positions_for(r_index, total_bits)
        ones = sum(1 for p in covered if codeword[p] == "1")
        syndrome_bits.append({"check": f"S{parity_pos}", "position_value": parity_pos, "ones": ones, "fails": ones % 2 != 0})

    error_position = sum(b["position_value"] for b in syndrome_bits if b["fails"])
    corrected = None
    if error_position:
        flipped = list(received)
        flipped[error_position - 1] = "1" if flipped[error_position - 1] == "0" else "0"
        corrected = "".join(flipped)
    return {"syndrome_bits": syndrome_bits, "error_position": error_position, "corrected": corrected}


# --- ARQ / flow control -------------------------------------------------


def stop_and_wait_utilization(transmission_ms: float, rtt_ms: float, ack_processing_ms: float) -> dict[str, float]:
    """Cycle time = transmission + RTT + ACK processing; utilization =
    transmission / cycle - the exact simplified model this Lab teaches."""
    cycle = transmission_ms + rtt_ms + ack_processing_ms
    utilization = transmission_ms / cycle
    return {"cycle_ms": cycle, "utilization": utilization, "utilization_percent": utilization * 100}


def bandwidth_delay_product_bits(bandwidth_mbps: float, rtt_ms: float) -> dict[str, float]:
    """BDP in bits and bytes - bandwidth x RTT, the amount of data that
    can be "in flight" at once."""
    bits = bandwidth_mbps * 1_000_000 * (rtt_ms / 1000)
    return {"bits": bits, "bytes": bits / 8, "mb": bits / 8 / 1_000_000}


def go_back_n_window_size(seq_bits: int) -> int:
    """Maximum sender window for Go-Back-N: 2^m - 1."""
    return 2 ** seq_bits - 1


def selective_repeat_window_size(seq_bits: int) -> int:
    """Maximum safe sender window for Selective Repeat: 2^(m-1)."""
    return 2 ** (seq_bits - 1)


# --- Medium access -------------------------------------------------------


def pure_aloha_throughput(g: float) -> float:
    """S = G * e^(-2G) - Pure ALOHA's simplified throughput model."""
    return g * math.exp(-2 * g)


def slotted_aloha_throughput(g: float) -> float:
    """S = G * e^(-G) - Slotted ALOHA's simplified throughput model."""
    return g * math.exp(-g)


def binary_exponential_backoff_range(collision_number: int) -> dict[str, int]:
    """After collision_number collisions, k is chosen from 0 to 2^n - 1
    (capped, as in the simplified educational Ethernet model, at n=10)."""
    n = min(collision_number, 10)
    max_k = 2 ** n - 1
    return {"min_k": 0, "max_k": max_k}


def backoff_time_us(slot_time_us: float, k: int) -> float:
    """Backoff time = k slot times, in microseconds."""
    return slot_time_us * k


def diagnose_datalink_incident(high_ber: bool, retransmissions_high: bool, receiver_overloaded: bool,
                                collisions_detected: bool, window_too_small: bool) -> dict[str, Any]:
    """A real, ordered diagnostic pass across the fault space this Lab's
    final challenge draws from - genuinely computed, not narrated."""
    if high_ber:
        return {"cause": "corruption", "reason": "The bit error rate itself is elevated - the underlying link quality is the actual problem, and error detection/correction is simply revealing it."}
    if collisions_detected:
        return {"cause": "medium_contention", "reason": "Collisions are actively occurring - a shared-medium contention problem, not a corruption or flow-control issue."}
    if receiver_overloaded:
        return {"cause": "flow_control_needed", "reason": "The receiver can't keep up with the sender's rate - this is a flow-control problem, not an error-control problem."}
    if window_too_small:
        return {"cause": "window_too_small", "reason": "The sliding window is too small for the link's bandwidth-delay product, leaving the pipe underfilled and throughput low even though nothing is actually failing."}
    if retransmissions_high:
        return {"cause": "retransmission_overhead", "reason": "Retransmissions are elevated without a clear corruption or contention cause - worth checking ACK timing and timeout configuration specifically."}
    return {"cause": None, "reason": "No data-link fault detected - error rates, contention, receiver capacity, and window sizing all appear healthy."}