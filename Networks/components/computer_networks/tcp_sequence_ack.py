"""Sequence numbers, cumulative ACKs, out-of-order/loss, and RTT/RTO.

    Workshop / Sandbox
          v
    components.computer_networks.transport_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components import numeric_predict
from components.computer_networks.transport_model import cumulative_ack, estimate_smoothed_rtt, next_sequence_number, simple_rto_estimate


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "why_sequence_numbers")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tcp_sequence_ack section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("tsa_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("tsa_instances", {})[instance_id] = True


# --- Section 1: Why Sequence Numbers --------------------------------------


def _render_why_sequence_numbers(instance_id: str) -> None:
    st.markdown("#### 🔢 Why TCP Needs Sequence Numbers")
    guidance_panel.render_task_intro(
        "The sender sends three segments. The network delays the middle one.",
        why="This exact scenario is why TCP numbers every byte, not just every packet.",
    )
    _mark_interacted(instance_id)

    st.code("Sender sends:  A  B  C\nNetwork delays B.\nReceiver gets: A  C  (then B, later)", language=None)
    st.markdown("**How does the receiver know where C belongs?**")
    answer = st.radio("Your thinking", ["It can't - it just guesses the order", "Something in each segment identifies its position", "Not sure"], key=f"tsa_{instance_id}_q1", index=None)
    if answer and "position" in answer:
        st.success("Exactly right - that's a sequence number.")

    guidance_panel.render_next_step("Learn exactly what a TCP sequence number actually counts.")


# --- Section 2: Sequence Number Calculations ------------------------------


def _render_sequence_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 Sequence Number Calculations")
    key = f"tsa_{instance_id}_seqcalc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Work through a worked example, then predict the next sequence number and the ACK yourself before checking.",
            why="Every later calculation in this Workshop - ACKs, windows, retransmission - depends on getting this arithmetic right.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Worked example:** starting sequence number `1000`, payload `500` bytes.")
    st.code("Segment covers bytes 1000–1499\nNext sequence number = 1000 + 500 = 1500\nACK the receiver sends back = 1500 (the next byte it expects)", language=None)

    st.markdown("**Now you try:**")
    predict_seq, predict_payload = 4000, 750
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Starting sequence number", str(predict_seq)), ("Payload length", f"{predict_payload} bytes")],
        ask="What sequence number will the sender use for its *next* segment, and what ACK number will the receiver send back for *this* segment?",
        fields=[
            {"label": "Next sequence number (sender)", "field_key": "next_seq", "correct": next_sequence_number(predict_seq, predict_payload)},
            {"label": "ACK number (receiver)", "field_key": "ack", "correct": next_sequence_number(predict_seq, predict_payload)},
        ],
        hints=[
            "TCP numbers bytes, not packets - this segment occupies a contiguous range of byte numbers starting at the given sequence number.",
            "The segment covers `payload` bytes starting at the sequence number - work out the last byte number it covers, then add one.",
        ],
        formula="next_sequence_number = seq + payload_bytes\nACK = next_sequence_number (cumulative-ACK model, no gaps before it)",
        derivation=[
            f"Segment covers bytes {predict_seq}–{predict_seq + predict_payload - 1}",
            f"Next sequence number = {predict_seq} + {predict_payload} = {next_sequence_number(predict_seq, predict_payload)}",
        ],
        result_line=f"{next_sequence_number(predict_seq, predict_payload)}",
        interpretation="The receiver's ACK and the sender's next sequence number are the same value here because nothing before this segment is missing - the receiver is simply confirming everything up to and including what it just got.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        st.caption("Now try your own numbers and watch the result update live.")
        seq = st.number_input("Starting sequence number", min_value=0, value=1000, step=1, key=f"{key}_seq")
        payload = st.number_input("Payload length (bytes)", min_value=1, value=500, step=1, key=f"{key}_payload")
        next_seq = next_sequence_number(seq, payload)
        st.code(f"Segment covers bytes {seq}–{seq + payload - 1}\nNext sequence number = {seq} + {payload} = {next_seq}", language=None)
        guidance_panel.render_next_step("Learn how the receiver actually communicates back which bytes it has.")


# --- Section 3: ACKs ---------------------------------------------------


def _render_acks(instance_id: str) -> None:
    st.markdown("#### ✅ Acknowledgements")
    guidance_panel.render_task_intro(
        "Read carefully what a TCP ACK number actually means.",
        why="This is one of the most commonly-misunderstood parts of TCP - getting it wrong here causes confusion in everything that follows.",
    )
    _mark_interacted(instance_id)

    st.code("Receiver has received bytes: 1000–1499\n\nExpected next byte: 1500\n\nACK: 1500", language=None)
    st.error("**Do NOT read ACK as \"the last byte received.\"**")
    st.success("**ACK indicates the next byte expected**, under the simplified cumulative-ACK model this Workshop teaches.")

    guidance_panel.render_next_step("See how one ACK can cover multiple segments at once.")


# --- Section 4: Cumulative ACKs (interactive) -----------------------------


def _render_cumulative_acks(instance_id: str) -> None:
    st.markdown("#### 📚 Cumulative ACKs")
    key = f"tsa_{instance_id}_cumack"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict what the cumulative ACK will be when the middle segment has a gap, then check yourself before exploring freely.",
            why="A cumulative ACK can cover several segments at once - but only up to the first gap.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[
            ("Segment 1000–1499", "arrived"), ("Segment 1500–1999", "NOT arrived (missing)"),
            ("Segment 2000–2499", "arrived"),
        ],
        ask="What cumulative ACK number does the receiver send back in this situation?",
        fields=[{"label": "Cumulative ACK", "field_key": "ack", "correct": cumulative_ack([(1000, 1500), (2000, 2500)])}],
        hints=[
            "A cumulative ACK confirms every byte received with no gaps before it, starting from the very first byte of the connection.",
            "Segment 2000–2499 arrived, but it can't be acknowledged yet - something earlier is still missing.",
        ],
        formula="Cumulative ACK = next byte expected, counting only up to the first gap",
        derivation=[
            "Received ranges: 1000–1499 (contiguous from the start), 2000–2499 (arrived, but after a gap)",
            "1500–1999 is missing, so nothing after byte 1499 can be confirmed yet",
            f"Cumulative ACK = {cumulative_ack([(1000, 1500), (2000, 2500)])}",
        ],
        result_line=f"{cumulative_ack([(1000, 1500), (2000, 2500)])}",
        interpretation="Segment 3 arriving early doesn't help - the ACK is stuck at the first gap, even though later data already arrived. This is exactly why a single lost segment can stall progress until it's retransmitted.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        st.caption("Toggle which segments have arrived and watch the cumulative ACK update live.")
        seg1 = st.checkbox("Segment 1000–1499 arrived", value=True, key=f"{key}_s1")
        seg2 = st.checkbox("Segment 1500–1999 arrived", value=True, key=f"{key}_s2")
        seg3 = st.checkbox("Segment 2000–2499 arrived", value=True, key=f"{key}_s3")

        ranges = []
        if seg1:
            ranges.append((1000, 1500))
        if seg2:
            ranges.append((1500, 2000))
        if seg3:
            ranges.append((2000, 2500))

        ack = cumulative_ack(ranges)
        st.code(f"Cumulative ACK: {ack}", language=None)
        if seg1 and not seg2 and seg3:
            st.warning("Notice: segment 3 arrived, but the ACK is still stuck at 1500 - the gap at segment 2 blocks the cumulative ACK from advancing further, even though later data has already arrived.")

        guidance_panel.render_next_step("See this exact gap scenario play out as a full out-of-order arrival.")


# --- Section 5: Out-of-Order Arrival ---------------------------------------


def _render_out_of_order(instance_id: str) -> None:
    st.markdown("#### 🔀 Out-of-Order Arrival")
    guidance_panel.render_task_intro(
        "Watch three segments arrive in the wrong order.",
        why="TCP uses sequence information - not arrival order - to reconstruct the correct byte stream.",
    )
    _mark_interacted(instance_id)

    st.code("Segment 1 → delayed\nSegment 2 → arrives\nSegment 3 → arrives", language=None)
    st.info("TCP uses the sequence numbers carried in each segment to identify correct ordering - not the order segments happen to arrive in. Receiver buffering behavior for out-of-order data varies by implementation; this is a simplified educational model.")

    guidance_panel.render_next_step("Now see what happens when a segment doesn't arrive at all.")


# --- Section 6: Packet Loss ------------------------------------------------


def _render_packet_loss(instance_id: str) -> None:
    st.markdown("#### 💥 Packet Loss")
    guidance_panel.render_task_intro(
        "Watch what happens to the cumulative ACK when the middle segment is lost outright, not just delayed.",
        why="This leads directly into duplicate ACKs and retransmission, covered next.",
    )
    _mark_interacted(instance_id)

    st.code("Segment 1 ✅\nSegment 2 ❌ (lost)\nSegment 3 ✅", language=None)
    st.warning("The missing sequence range means the receiver's cumulative ACK continues indicating the point right before the gap - exactly the same mechanism you just saw with the toggled segments.")

    guidance_panel.render_next_step("Connect this to timing - how does the sender know a segment might be lost at all?")


# --- Section 7: RTT -----------------------------------------------------


def _render_rtt(instance_id: str) -> None:
    st.markdown("#### ⏱️ RTT")
    guidance_panel.render_task_intro(
        "Recall RTT from the earlier performance material, now in a TCP-specific context.",
        why="TCP needs more than just an average RTT - it needs to decide, moment to moment, whether a specific segment might be lost.",
    )
    _mark_interacted(instance_id)

    st.info("**RTT** - round-trip time - is the time for a path there and back. TCP uses ongoing RTT measurements to decide how long to wait before assuming a segment was lost.")

    guidance_panel.render_next_step("See the actual concept TCP builds on top of RTT: the retransmission timeout.")


# --- Section 8: Retransmission Timeout Concept ------------------------------


def _render_rto_concept(instance_id: str) -> None:
    st.markdown("#### ⏲️ Retransmission Timeout (RTO)")
    key = f"tsa_{instance_id}_rto"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different measured RTTs and watch a simplified timeout estimate computed live.",
            why="Too short a timeout wastes bandwidth on unnecessary retransmissions; too long makes real loss recovery slow.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    rtt = st.slider("Measured RTT (ms)", 10, 300, 100, key=f"{key}_rtt")
    rto = simple_rto_estimate(rtt)
    st.code(f"Simplified estimated timeout = RTT × 3 = {rtt} × 3 = {rto:.0f} ms\n\nIf no ACK arrives within {rto:.0f} ms, retransmission occurs in this simplified model.", language=None)
    st.error("**Real TCP does NOT simply use RTO = 3 × RTT.** This is a clearly labeled educational simplification - the actual calculation is more sophisticated, covered next.")

    guidance_panel.render_next_step("See the real, adaptive timing model TCP actually uses.")


# --- Section 9: TCP RTT Estimation (optional deep dive) ---------------------


def _render_rtt_estimation(instance_id: str) -> None:
    st.markdown("#### 🔵 TCP RTT Estimation (Deep Dive)")
    key = f"tsa_{instance_id}_srtt"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try a new RTT sample and watch the smoothed RTT (SRTT) update live.",
            why="Real TCP adapts its timeout using a weighted history of RTT samples, not a single fixed constant.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    old_srtt = st.number_input("Current SRTT (ms)", min_value=1.0, value=100.0, key=f"{key}_old")
    sample = st.number_input("New RTT sample (ms)", min_value=1.0, value=120.0, key=f"{key}_sample")
    alpha = 0.125
    new_srtt = estimate_smoothed_rtt(old_srtt, sample, alpha)
    st.code(f"SRTT = (1-α)·SRTT_old + α·RTT_sample\n     = (1-{alpha})·{old_srtt} + {alpha}·{sample}\n     = {(1-alpha)*old_srtt:.2f} + {alpha*sample:.2f}\n     = {new_srtt:.2f} ms", language=None)
    st.caption("Real TCP RTO calculation also incorporates RTT **variation**, not just this smoothed average - this is a simplified teaching model of one piece of that calculation.")

    guidance_panel.render_next_step("With sequence numbers, ACKs, and timing covered, watch a real TCP connection actually get established.")


_SECTION_RENDERERS = {
    "why_sequence_numbers": _render_why_sequence_numbers,
    "sequence_calc": _render_sequence_calc,
    "acks": _render_acks,
    "cumulative_acks": _render_cumulative_acks,
    "out_of_order": _render_out_of_order,
    "packet_loss": _render_packet_loss,
    "rtt": _render_rtt,
    "rto_concept": _render_rto_concept,
    "rtt_estimation": _render_rtt_estimation,
}