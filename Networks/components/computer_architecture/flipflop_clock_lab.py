"""Flip-Flop / Clock Lab: the Arc 2 engine for Experience 2.9 (merged into
"The Machine Learns to Remember", CAX-2.8).

Models a single D flip-flop against an explicit, learner-triggered clock:
D can be changed freely at any time, but Q (the stored value) only ever
updates at the instant a clock edge is applied - never in between, and
always to whatever D is at that instant.

TECHNOLOGY NOTE (D/Q timing trace): rendered as a small inline SVG via
`st.markdown(..., unsafe_allow_html=True)` - the same mechanism
`living_computer.py` and `hex_binary_lens.py` already use elsewhere in
this course, so it introduces zero new dependency. Matplotlib was
considered (a genuinely rendered D(t)/Q(t) step-plot was the audited
request) but is not a dependency used anywhere else in this repository -
adding it for one small timing diagram would be a new, unverified
deployment dependency for marginal benefit over a hand-drawn step trace,
so inline SVG was used instead. Every point on the trace comes directly
from the real recorded `history` (actual D values offered and actual Q
values captured at actual edges/resets) - never a decorative animation.

    Arc 2 experience 2.9
          v
    components.computer_architecture.logic_model.flipflop_next
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.logic_model import flipflop_next


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "flipflop")
    renderer = {"flipflop": _render_flipflop}.get(mode)
    if renderer is None:
        st.error(f"Unknown flipflop_clock_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "flipflop")


def _render_timing_diagram(history: list[dict[str, Any]]) -> str:
    """A small inline-SVG D(t)/Q(t) step trace built directly from the real
    recorded history: D's lane shows what was offered at each recorded
    instant, Q's lane shows what was actually captured - with a vertical
    marker at every event so "Q's step lines up exactly with an edge,
    D's doesn't have to" is visible in one glance, not read from a log."""
    n = len(history)
    step_w = 90
    margin_l, margin_r, margin_t = 70, 30, 24
    width = margin_l + margin_r + step_w * max(n, 1)
    height = 150
    d_hi, d_lo = 40, 62
    q_hi, q_lo = 100, 122

    def lane(y_hi: int, y_lo: int, values: list[int], label: str, color: str) -> str:
        pts = []
        x = margin_l
        y = y_hi if values[0] else y_lo
        pts.append(f"M{x},{y}")
        for i, v in enumerate(values):
            x2 = margin_l + (i + 1) * step_w
            y2 = y_hi if v else y_lo
            pts.append(f"L{x},{y}")
            pts.append(f"L{x},{y2}")
            pts.append(f"L{x2},{y2}")
            x, y = x2, y2
        path = " ".join(pts)
        return (f'<path d="{path}" stroke="{color}" stroke-width="2.5" fill="none"/>'
                f'<text x="8" y="{(y_hi + y_lo) // 2 + 4}" font-size="12" fill="{color}" font-family="monospace">{label}</text>')

    d_values = [h["d"] for h in history]
    q_values = [history[0]["q_before"]] + [h["q_after"] for h in history]
    q_values = q_values[1:]  # align length with events, using q_after at each event

    markers = []
    for i, h in enumerate(history):
        x = margin_l + (i + 1) * step_w
        is_reset = h["event"] == "reset"
        color = "#b03a3a" if is_reset else "#3c6e6e"
        dash = "4,3" if is_reset else "0"
        label = "RST" if is_reset else "EDGE"
        markers.append(
            f'<line x1="{x}" y1="{margin_t}" x2="{x}" y2="{height - 14}" stroke="{color}" stroke-width="1.5" stroke-dasharray="{dash}"/>'
            f'<text x="{x}" y="{margin_t - 8}" font-size="10" fill="{color}" text-anchor="middle" font-family="monospace">{label}</text>'
        )

    d_lane = lane(d_hi, d_lo, d_values, "D", "#3c6e6e")
    q_lane = lane(q_hi, q_lo, q_values, "Q", "#a8501f")

    svg = (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'xmlns="http://www.w3.org/2000/svg" style="max-width:100%;background:transparent;">'
        f'<line x1="{margin_l}" y1="{margin_t}" x2="{margin_l}" y2="{height - 14}" stroke="#888" stroke-width="1"/>'
        + "".join(markers) + d_lane + q_lane +
        f'</svg>'
    )
    return svg


def _render_flipflop(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏱️ Give the Machine a Beat — the D Flip-Flop")
    key = f"flipflop_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change D freely with the toggle below. Notice that Q does not move. Only pressing \"Clock edge ↑\" updates Q - and only to whatever D currently is at that instant.",
            why="If the machine can remember, something has to decide exactly WHEN that memory is allowed to change - otherwise stored values would drift constantly.",
        )
    st.session_state[key] = True

    q = st.session_state.get(f"{key}_q", 0)
    ticks = st.session_state.setdefault(f"{key}_ticks", 0)
    history = st.session_state.setdefault(f"{key}_history", [])

    st.markdown("**Clock waveform so far**")
    wave = "".join("‾" if (t % 2 == 1) else "_" for t in range(max(ticks, 1) * 2))
    st.code(wave if ticks else "_ _ _ _  (no edges yet)", language=None)

    d = int(st.checkbox("D (data input)", key=f"{key}_d"))

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("D (current)", d)
    with col2:
        st.metric("Q (stored)", q)
    with col3:
        st.caption("Q only changes on a clock edge - watch it hold steady while you flip D above.")

    b1, b2 = st.columns(2)
    with b1:
        if st.button("⬆️ Clock edge (Q updates now)", key=f"{key}_edge"):
            new_q = flipflop_next(q, d, clock_edge=True, reset=False)
            history.append({"event": "clock edge", "d": d, "q_before": q, "q_after": new_q})
            st.session_state[f"{key}_q"] = new_q
            st.session_state[f"{key}_ticks"] = ticks + 1
            st.session_state[f"{key}_d_toggles_since_edge"] = 0
            st.session_state[f"{key}_q_at_last_edge"] = new_q
            st.rerun()
    with b2:
        if st.button("🔁 Reset (Q → 0 immediately)", key=f"{key}_reset"):
            new_q = flipflop_next(q, d, clock_edge=False, reset=True)
            history.append({"event": "reset", "d": d, "q_before": q, "q_after": new_q})
            st.session_state[f"{key}_q"] = new_q
            st.session_state[f"{key}_d_toggles_since_edge"] = 0
            st.session_state[f"{key}_q_at_last_edge"] = new_q
            st.rerun()

    # Count D toggles that happen with no edge/reset in between - real
    # evidence for the predict-then-reveal check below, not a decorative
    # counter.
    prev_d = st.session_state.get(f"{key}_prev_d")
    if prev_d is not None and prev_d != d:
        st.session_state[f"{key}_d_toggles_since_edge"] = st.session_state.get(f"{key}_d_toggles_since_edge", 0) + 1
    st.session_state[f"{key}_prev_d"] = d

    if history:
        st.divider()
        st.markdown("**Event history**")
        lines = [f"{i + 1}. {h['event']}: D was {h['d']}, Q went {h['q_before']} → {h['q_after']}" for i, h in enumerate(history)]
        st.code("\n".join(lines), language=None)
        guidance_panel.render_explanation(
            "**D** is what you're offering right now. **Q** is what the flip-flop actually remembers. "
            "**Reset** forces Q to a known value (0) immediately, independent of the clock - useful for starting a machine in a defined state rather than an unknown one."
        )

        st.markdown("**D(t) / Q(t), aligned to every edge and reset**")
        st.markdown(_render_timing_diagram(history), unsafe_allow_html=True)
        st.caption("Q's step always lines up exactly with an EDGE or RST marker - D's step can happen anywhere, since D is free to change any time.")

    if config.get("show_no_edge_check", True):
        st.divider()
        st.markdown("**Predict, then check: does Q follow D with no clock edge?**")
        no_edge_key = f"{key}_no_edge"
        prediction = st.radio(
            "Flip D a few times above WITHOUT pressing the clock-edge button. Will Q change?",
            ["Yes - Q follows D immediately, like a plain wire", "No - Q holds steady until the next clock edge"],
            index=None, key=f"{no_edge_key}_predict",
        )
        if st.button("Check it", key=f"{no_edge_key}_check", disabled=prediction is None):
            st.session_state[f"{no_edge_key}_checked"] = True

        if st.session_state.get(f"{no_edge_key}_checked"):
            toggles_since = st.session_state.get(f"{key}_d_toggles_since_edge", 0)
            q_at_last_edge = st.session_state.get(f"{key}_q_at_last_edge", 0)
            if toggles_since == 0:
                st.info("Flip D at least once above (without pressing a clock edge or reset), then check again - there's no evidence yet to compare your prediction against.")
            else:
                q_held_steady = (q == q_at_last_edge)
                predicted_no_change = prediction is not None and prediction.startswith("No")
                if predicted_no_change and q_held_steady:
                    guidance_panel.render_observation(f"Confirmed: you flipped D {toggles_since} time(s) with no clock edge, and Q stayed at {q} the entire time.")
                elif (not predicted_no_change) and (not q_held_steady):
                    guidance_panel.render_think_again("Q did change here - but check whether a clock edge or reset happened in between, since that (not D alone) is what would move it.")
                elif predicted_no_change and (not q_held_steady):
                    guidance_panel.render_think_again("Your prediction was right in general, but Q changed here because an edge or reset actually occurred in between - try again watching only D, with no edge pressed at all.")
                else:
                    guidance_panel.render_think_again(f"Q did NOT change, even though D was flipped {toggles_since} time(s) - Q only samples D at a clock edge, never in between.")

    # Pressing a clock edge (or reset) at least once is the required
    # interaction - the flip-flop simply rendering at Q=0, ticks=0 is not.
    if history:
        interaction_tracking.mark_interacted(instance_id, "flipflop")
