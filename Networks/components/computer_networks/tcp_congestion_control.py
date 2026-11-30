"""TCP congestion control: cwnd, effective window, BDP, slow start,
congestion avoidance, duplicate ACKs, and fast retransmit/recovery.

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
from components.computer_networks.transport_model import (
    bandwidth_delay_product_bytes, duplicate_ack_triggers_fast_retransmit,
    effective_window, loss_response_reno, slow_start_progression,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "cwnd_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown tcp_congestion_control section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("tcc_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("tcc_instances", {})[instance_id] = True


# --- Section 1: Congestion Window Intro -----------------------------------


def _render_cwnd_intro(instance_id: str) -> None:
    st.markdown("#### 🚦 The Congestion Window (cwnd)")
    guidance_panel.render_task_intro(
        "Read through the sender-side counterpart to the receiver's rwnd.",
        why="rwnd protects the receiver; cwnd protects the network - genuinely different concerns, tracked by different sides of the connection.",
    )
    _mark_interacted(instance_id)

    st.info("**cwnd** is a sender-side control on how much data TCP is willing to have in flight, in response to congestion considerations.")
    st.code("Effective sending window = min(cwnd, rwnd)", language=None)

    guidance_panel.render_next_step("Put real numbers into that formula.")


# --- Section 2: Effective Window Calculation ------------------------------


def _render_effective_window_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 Effective Sending Window")
    key = f"tcc_{instance_id}_effwin"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different cwnd and rwnd combinations and watch which one actually constrains the sender.",
            why="Whichever value is smaller wins - this single rule ties flow control and congestion control together into one send limit.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    cwnd = st.slider("cwnd (bytes)", 1000, 10000, 8000, step=500, key=f"{key}_cwnd")
    rwnd = st.slider("rwnd (bytes)", 1000, 10000, 5000, step=500, key=f"{key}_rwnd")
    eff = effective_window(cwnd, rwnd)
    st.code(f"Effective window = min(cwnd, rwnd)\n                 = min({cwnd}, {rwnd})\n                 = {eff} bytes", language=None)
    constraint = "cwnd (congestion control)" if eff == cwnd and cwnd < rwnd else ("rwnd (flow control)" if eff == rwnd and rwnd < cwnd else "both equally")
    st.caption(f"Currently constrained by: {constraint}")

    guidance_panel.render_next_step("Connect this window size to how much of a high-bandwidth path it can actually keep full.")


# --- Section 3: BDP Connection -------------------------------------------


def _render_bdp_connection(instance_id: str) -> None:
    st.markdown("#### 📏 Bandwidth-Delay Product, Once More")
    key = f"tcc_{instance_id}_bdp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict BDP for a different path yourself before checking - the exact number that determines whether a given window can keep the pipe full.",
            why="A TCP window smaller than the path's BDP leaves capacity unused, no matter how fast the link actually is.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Worked example:** 100 Mbps, 50 ms RTT.")
    worked = bandwidth_delay_product_bytes(100, 50)
    st.code(
        f"BDP = Bandwidth × RTT\n"
        f"    = 100 Mbps × 50 ms\n"
        f"    = 100,000,000 bits/s × 0.05 s\n"
        f"    = {int(worked['bits']):,} bits\n"
        f"    = {int(worked['bytes']):,} bytes ≈ 625 KB",
        language=None,
    )

    st.markdown("**Now you try:** 200 Mbps, 80 ms RTT.")
    predict_bw, predict_rtt = 200, 80
    predict_result = bandwidth_delay_product_bytes(predict_bw, predict_rtt)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Bandwidth", f"{predict_bw} Mbps"), ("RTT", f"{predict_rtt} ms")],
        ask="What is the bandwidth-delay product, in bits and in bytes?",
        fields=[
            {"label": "BDP (bits)", "field_key": "bdp_bits", "correct": predict_result["bits"], "tolerance": 1000},
            {"label": "BDP (bytes)", "field_key": "bdp_bytes", "correct": predict_result["bytes"], "tolerance": 100},
        ],
        hints=[
            "Convert bandwidth to bits/second and RTT to seconds before multiplying.",
            "BDP = Bandwidth (bits/s) × RTT (s) gives bits - divide by 8 for bytes.",
        ],
        formula="BDP = Bandwidth × RTT",
        derivation=[
            f"BDP = {predict_bw} Mbps × {predict_rtt} ms",
            f"    = {predict_bw * 1_000_000:,} bits/s × {predict_rtt/1000} s",
            f"    = {int(predict_result['bits']):,} bits",
            f"    = {int(predict_result['bytes']):,} bytes",
        ],
        result_line=f"{int(predict_result['bits']):,} bits = {int(predict_result['bytes']):,} bytes",
        interpretation="This is the minimum window size needed to keep this specific path's pipe full - a smaller window leaves the link idle between bursts, no matter how fast the link itself is.",
    )

    if submitted:
        st.warning("A TCP window smaller than the path's BDP can't keep it fully utilized - this is precisely why the window can't simply start at its maximum value from the first packet.")
        guidance_panel.render_next_step("See how TCP actually grows the congestion window toward that target, starting from nearly nothing.")


# --- Section 4: Slow Start ------------------------------------------------


def _render_slow_start(instance_id: str) -> None:
    st.markdown("#### 🚀 Slow Start")
    guidance_panel.render_task_intro(
        "Watch cwnd grow round by round from a single MSS.",
        why="Starting small and growing avoids immediately overwhelming a path whose actual capacity is unknown.",
    )
    _mark_interacted(instance_id)

    rounds = slow_start_progression(1, 1000, 6)
    st.line_chart({"cwnd (MSS)": [r["cwnd_segments"] for r in rounds]})
    st.code(" → ".join(str(r["cwnd_segments"]) for r in rounds) + "  (MSS units, one value per RTT round)", language=None)
    st.error("This is an educational simplified representation - modern TCP implementations can have different details and pacing behavior.")

    guidance_panel.render_next_step("Do this exact doubling calculation yourself.")


# --- Section 5: Slow Start Calculation ------------------------------------


def _render_slow_start_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 Slow Start Calculation")
    key = f"tcc_{instance_id}_sscalc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict cwnd after a few rounds of doubling yourself before watching it computed live.",
            why="This is the real doubling arithmetic behind slow start's famous exponential-looking curve.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_mss = 1000
    predict_rounds = slow_start_progression(1, 10_000_000 // predict_mss, 3)
    final_round = predict_rounds[-1]
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Initial cwnd", "1 MSS"), ("MSS", f"{predict_mss} bytes"), ("Rounds elapsed (no loss)", "3")],
        ask="With no loss, cwnd roughly doubles every round in slow start. What is cwnd, in MSS units, after 3 rounds? What is that in bytes?",
        fields=[
            {"label": "cwnd after round 3 (MSS units)", "field_key": "cwnd_mss", "correct": final_round["cwnd_segments"]},
            {"label": "cwnd after round 3 (bytes)", "field_key": "cwnd_bytes", "correct": final_round["cwnd_segments"] * predict_mss},
        ],
        hints=[
            "Round 1 starts at the initial cwnd. Each subsequent round doubles the previous round's value.",
            "Round 1 = 1, round 2 = 1×2, round 3 = round 2 × 2 - then multiply by MSS to convert to bytes.",
        ],
        formula="cwnd(round) = cwnd(round - 1) × 2   (slow start, before ssthresh)",
        derivation=[f"Round {r['round']}: {r['cwnd_segments']} MSS = {r['cwnd_segments'] * predict_mss} bytes" for r in predict_rounds],
        result_line=f"{final_round['cwnd_segments']} MSS = {final_round['cwnd_segments'] * predict_mss} bytes",
        interpretation="This is why slow start's growth looks exponential on a graph even though the underlying rule per round is simple: double the previous round's value.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        mss = st.select_slider("MSS (bytes)", options=[500, 1000, 1460], value=1000, key=f"{key}_mss")
        rounds = slow_start_progression(1, 10_000_000 // mss, 4)  # effectively unlimited ssthresh for this pure-doubling demo
        for r in rounds:
            st.code(f"Round {r['round']}: {r['cwnd_segments']} × {mss} = {r['cwnd_segments'] * mss} bytes", language=None)
        guidance_panel.render_next_step("Learn the value that actually caps this exponential growth.")


# --- Section 6: Slow-Start Threshold (ssthresh) ----------------------------


def _render_ssthresh(instance_id: str) -> None:
    st.markdown("#### 🎚️ Slow-Start Threshold (ssthresh)")
    key = f"tcc_{instance_id}_ssthresh"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different ssthresh values and watch exactly where growth switches from doubling to linear.",
            why="ssthresh marks the transition from slow start's exponential-style growth to congestion avoidance's gentler linear growth.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    ssthresh = st.select_slider("ssthresh (MSS)", options=[4, 8, 16, 32], value=16, key=f"{key}_ssthresh")
    rounds = slow_start_progression(1, ssthresh, 8)
    st.line_chart({"cwnd (MSS)": [r["cwnd_segments"] for r in rounds]})
    for r in rounds:
        marker = "🚀 slow start" if r["phase"] == "slow_start" else "📈 congestion avoidance"
        st.code(f"Round {r['round']}: cwnd = {r['cwnd_segments']} MSS  ({marker})", language=None)
    st.caption("This simplified state model is not identical across every modern TCP implementation.")

    guidance_panel.render_next_step("Learn exactly what growth looks like once congestion avoidance takes over.")


# --- Section 7: Congestion Avoidance ---------------------------------------


def _render_congestion_avoidance(instance_id: str) -> None:
    st.markdown("#### 📈 Congestion Avoidance")
    guidance_panel.render_task_intro(
        "Compare slow start's steep growth against congestion avoidance's gentler growth on the same graph.",
        why="Once cwnd reaches ssthresh, growth becomes approximately linear per RTT in the classic educational model - a deliberate slowdown.",
    )
    _mark_interacted(instance_id)

    rounds = slow_start_progression(1, 16, 9)
    st.line_chart({"cwnd (MSS)": [r["cwnd_segments"] for r in rounds]})
    st.markdown("**Slow start:** steep, roughly doubling each round.")
    st.markdown("**Congestion avoidance:** gentler, roughly +1 MSS per round.")

    guidance_panel.render_next_step("See what happens to this careful growth the moment a loss occurs.")


# --- Section 8: Duplicate ACKs ---------------------------------------------


def _render_duplicate_acks(instance_id: str) -> None:
    st.markdown("#### 🔁 Duplicate ACKs")
    key = f"tcc_{instance_id}_dupack"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The receiver expects byte 3000, but keeps receiving byte 4000 instead. Watch the duplicate ACKs accumulate.",
            why="Repeated identical ACKs are a strong signal that a specific segment is genuinely missing, not just delayed.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    count = st.slider("Duplicate ACK count observed", 0, 5, 3, key=f"{key}_count")
    st.code("\n".join(["ACK 3000"] * max(count, 1)), language=None)
    triggers = duplicate_ack_triggers_fast_retransmit(count)
    st.error("**3 duplicate ACKs reached - fast retransmit triggers.**") if triggers else st.info(f"{count} duplicate ACK(s) so far - not yet enough to trigger fast retransmit under the classic model.")

    guidance_panel.render_next_step("Learn exactly what fast retransmit actually does once triggered.")


# --- Section 9: Fast Retransmit ---------------------------------------------


def _render_fast_retransmit(instance_id: str) -> None:
    st.markdown("#### ⚡ Fast Retransmit")
    guidance_panel.render_task_intro(
        "Read through what fast retransmit actually accomplishes.",
        why="Waiting for a full timeout is slow - fast retransmit reacts to strong evidence of loss much sooner.",
    )
    _mark_interacted(instance_id)

    st.info("TCP can retransmit a likely-lost segment **before** the retransmission timer fully expires, once enough duplicate ACKs indicate a gap.")
    st.code("3 duplicate ACKs\n  → fast retransmit", language=None)
    st.caption("This threshold is the classic pedagogical model, not a universal constant across every implementation.")

    guidance_panel.render_next_step("Learn how cwnd itself responds once a loss has actually been confirmed.")


# --- Section 10: Fast Recovery (with real loss-response calculation) --------


def _render_fast_recovery(instance_id: str) -> None:
    st.markdown("#### 🩹 Fast Recovery")
    key = f"tcc_{instance_id}_recovery"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict the classic Reno-style response to a detected loss yourself before checking.",
            why="After a detected loss, TCP reduces its rate according to its congestion-control algorithm - it doesn't necessarily fall all the way back to the minimum.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_cwnd = 16
    predict_result = loss_response_reno(predict_cwnd)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("cwnd at the moment loss is detected", f"{predict_cwnd} MSS")],
        ask="Under the classic Reno-style model, what is the new ssthresh, and what is the new cwnd, right after this loss?",
        fields=[
            {"label": "New ssthresh (MSS)", "field_key": "ssthresh", "correct": predict_result["new_ssthresh_segments"]},
            {"label": "New cwnd (MSS)", "field_key": "cwnd", "correct": predict_result["new_cwnd_segments"]},
        ],
        hints=[
            "Reno halves ssthresh at the point of loss - it doesn't reset all the way back to 1.",
            "After fast recovery, cwnd is set to the new ssthresh, not to the old cwnd or to 1.",
        ],
        formula="new ssthresh = cwnd_at_loss / 2\nnew cwnd = new ssthresh   (classic Reno fast recovery)",
        derivation=[
            f"new ssthresh = {predict_cwnd} / 2 = {predict_result['new_ssthresh_segments']} MSS",
            f"new cwnd = new ssthresh = {predict_result['new_cwnd_segments']} MSS",
        ],
        result_line=f"ssthresh = {predict_result['new_ssthresh_segments']} MSS, cwnd = {predict_result['new_cwnd_segments']} MSS",
        interpretation="This is why Reno's response is called a 'multiplicative decrease' rather than a full reset: the connection backs off substantially, but resumes at half its prior rate rather than starting over from cwnd = 1.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        cwnd_at_loss = st.slider("cwnd at the moment of loss (MSS)", 4, 20, 12, key=f"{key}_cwnd")
        result = loss_response_reno(cwnd_at_loss)
        st.code(
            f"Classic Reno-style response:\n"
            f"new ssthresh = cwnd / 2 = {cwnd_at_loss} / 2 = {result['new_ssthresh_segments']} MSS\n"
            f"new cwnd = new ssthresh = {result['new_cwnd_segments']} MSS",
            language=None,
        )
        st.warning("This is the classic Reno-style educational model, explicitly labeled - not every modern algorithm behaves identically.")
        guidance_panel.render_next_step("See why this matters: without any of this, congestion could spiral into a much worse problem across the whole network.")


_SECTION_RENDERERS = {
    "cwnd_intro": _render_cwnd_intro,
    "effective_window_calc": _render_effective_window_calc,
    "bdp_connection": _render_bdp_connection,
    "slow_start": _render_slow_start,
    "slow_start_calc": _render_slow_start_calc,
    "ssthresh": _render_ssthresh,
    "congestion_avoidance": _render_congestion_avoidance,
    "duplicate_acks": _render_duplicate_acks,
    "fast_retransmit": _render_fast_retransmit,
    "fast_recovery": _render_fast_recovery,
}