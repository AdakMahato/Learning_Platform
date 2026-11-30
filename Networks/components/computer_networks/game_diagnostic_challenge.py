"""Gaming-lag independent diagnosis challenge (the story's final test).

Presents one randomly-chosen scenario at a time from a small bank, sets
the shared network-conditions state (components.computer_networks.game_network_dashboard)
to that scenario's specific values, and gives the student free access to
every investigation tool - the same dashboard, Network Performance
sections, and TCP/UDP comparison used throughout the story - to diagnose
the cause on their own, with detailed evidence-based feedback afterward.

    Story
          v
    Game diagnostic model (this module) - owns the scenario bank,
    tool-usage tracking, and diagnosis state only
          v
    components.computer_networks.game_network_dashboard - the shared conditions state and
    derived metrics this challenge sets and the student reads
          v
    components.computer_networks.network_performance / tcp_udp_comparison - whichever
    existing tool the student picks, called directly (same
    "avoid a circular import with visualization_registry" pattern already
    used by components.computer_networks.diagnostic_challenge and
    components.computer_networks.website_diagnostic_challenge)

Mirrors the architecture of the platform's other two diagnostic
challenges closely (same free-tool-order philosophy, same transparent
scoring model, same reasons for not reusing the Mission Engine's
"variants" mechanism) but is a distinct module because the scenario bank,
tool set, and underlying shared state are specific to network performance
concepts, not local/IP-layer troubleshooting or the web-request journey.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components.computer_networks import game_network_dashboard as dashboard
from components.computer_networks import network_performance, tcp_udp_comparison

# --- Scenario bank ---------------------------------------------------------
# Each scenario sets the shared conditions to specific, internally
# consistent values (see components.computer_networks.game_network_dashboard.compute_metrics)
# and a category the diagnosis is checked against. Every scenario keeps
# bandwidth_mbps at 500 - matching the story's own "500 Mbps, still bad"
# premise - so link capacity is never itself the visible anomaly.

CATEGORIES: tuple[str, ...] = (
    "high_latency",
    "high_jitter",
    "packet_loss",
    "congestion",
    "bufferbloat",
    "throughput_shortfall",
)

CATEGORY_LABELS: dict[str, str] = {
    "high_latency": "High latency / long path distance",
    "high_jitter": "High jitter (unstable delay)",
    "packet_loss": "Packet loss",
    "congestion": "Congestion (queue building under load)",
    "bufferbloat": "Bufferbloat (excessive buffering under load)",
    "throughput_shortfall": "Throughput well below nominal capacity",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "high_latency": (
        "Latency vs. bandwidth",
        "A high-bandwidth link can still have high latency - bandwidth and propagation delay are "
        "governed by completely different things (link rate vs. physical distance). No amount of "
        "extra bandwidth reduces the time a signal takes to physically travel a long path.",
    ),
    "high_jitter": (
        "Jitter vs. latency",
        "Jitter is variation in delay, not the delay itself - a connection can have perfectly "
        "reasonable average latency while still feeling unstable because individual packets arrive "
        "at wildly inconsistent times, which is exactly what breaks smooth, predictable real-time "
        "interaction.",
    ),
    "packet_loss": (
        "Packet loss and application impact",
        "Lost packets mean missing information, independent of how fast the link nominally is. What "
        "happens next depends on the application/transport: reliable delivery retransmits (adding "
        "delay), while a real-time application might simply move on with stale or missing state.",
    ),
    "congestion": (
        "Congestion and queuing delay",
        "When offered traffic approaches a link's capacity, packets queue up waiting their turn - "
        "queuing delay rises sharply as utilization approaches 100%, and this shows up as growing "
        "latency well before the link is technically 'full.'",
    ),
    "bufferbloat": (
        "Bufferbloat",
        "A large buffer avoids immediate packet drops under load, but at the cost of every packet "
        "sitting in that buffer for a long time before its turn - high latency without much loss is "
        "the signature of bufferbloat, not evidence that the link is otherwise healthy.",
    ),
    "throughput_shortfall": (
        "Bandwidth vs. throughput",
        "A link's nominal bandwidth is a ceiling, not a guarantee - loss, congestion, protocol "
        "overhead, and how much traffic is actually offered all reduce real delivered throughput "
        "below that ceiling, sometimes substantially.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "high_latency", "category": "high_latency",
        "incident": "\"The game feels delayed - every action seems to take a moment to register.\"",
        "key_tool": "rtt",
        "conditions": {"bandwidth_mbps": 500, "packet_size_bytes": 1200, "distance_km": 12000,
                       "processing_delay_ms": 0.5, "offered_load_pct": 20, "queue_size": 50,
                       "loss_probability": 0.002, "jitter_variability_ms": 3},
        "evidence": (
            ("Bandwidth is 500 Mbps, well above what the game needs", False),
            ("RTT is consistently high, driven mainly by propagation delay over a long path", True),
            ("Jitter and packet loss are both low and unremarkable", False),
        ),
    },
    {
        "id": "high_jitter", "category": "high_jitter",
        "incident": "\"Movement feels inconsistent - sometimes smooth, sometimes jerky, even though the average speed test looks fine.\"",
        "key_tool": "jitter",
        "conditions": {"bandwidth_mbps": 500, "packet_size_bytes": 1200, "distance_km": 800,
                       "processing_delay_ms": 0.5, "offered_load_pct": 25, "queue_size": 50,
                       "loss_probability": 0.003, "jitter_variability_ms": 45},
        "evidence": (
            ("Average latency/RTT is unremarkable on its own", False),
            ("Jitter is high - individual packet delays vary widely around that average", True),
            ("Packet loss remains low", False),
        ),
    },
    {
        "id": "packet_loss", "category": "packet_loss",
        "incident": "\"Every so often the game seems to skip - like a chunk of what just happened never showed up.\"",
        "key_tool": "packet_loss",
        "conditions": {"bandwidth_mbps": 500, "packet_size_bytes": 1200, "distance_km": 800,
                       "processing_delay_ms": 0.5, "offered_load_pct": 20, "queue_size": 50,
                       "loss_probability": 0.06, "jitter_variability_ms": 4},
        "evidence": (
            ("Latency and jitter both look reasonable", False),
            ("Packet loss is clearly elevated well above baseline", True),
            ("The delay breakdown shows nothing unusual", False),
        ),
    },
    {
        "id": "congestion", "category": "congestion",
        "incident": "\"It was fine earlier, but now that more people have joined the event, things feel sluggish.\"",
        "key_tool": "congestion_queue",
        "conditions": {"bandwidth_mbps": 500, "packet_size_bytes": 1200, "distance_km": 800,
                       "processing_delay_ms": 0.5, "offered_load_pct": 96, "queue_size": 40,
                       "loss_probability": 0.01, "jitter_variability_ms": 8},
        "evidence": (
            ("Offered traffic load is very close to the link's capacity", True),
            ("Queuing delay and the queue status are both climbing as a direct result", True),
            ("Packet loss is only mildly elevated - the queue is absorbing most of the load, for now", False),
        ),
    },
    {
        "id": "bufferbloat", "category": "bufferbloat",
        "incident": "\"Under load, latency spikes noticeably, but we're barely seeing any dropped packets.\"",
        "key_tool": "bufferbloat",
        "conditions": {"bandwidth_mbps": 500, "packet_size_bytes": 9000, "distance_km": 800,
                       "processing_delay_ms": 0.5, "offered_load_pct": 99, "queue_size": 500,
                       "loss_probability": 0.002, "jitter_variability_ms": 6},
        "evidence": (
            ("Packet loss remains very low even under heavy, sustained load", True),
            ("Queue size is unusually large, and utilization is essentially at capacity", True),
            ("Latency is meaningfully elevated above baseline despite the near-total absence of drops", True),
        ),
    },
    {
        "id": "throughput_shortfall", "category": "throughput_shortfall",
        "incident": "\"The connection is rated at 500 Mbps, but downloads and game data both seem to move much slower than that.\"",
        "key_tool": "bandwidth_throughput",
        "conditions": {"bandwidth_mbps": 500, "packet_size_bytes": 1200, "distance_km": 800,
                       "processing_delay_ms": 0.5, "offered_load_pct": 80, "queue_size": 50,
                       "loss_probability": 0.25, "jitter_variability_ms": 10},
        "evidence": (
            ("Nominal bandwidth is a healthy 500 Mbps", False),
            ("Observed throughput is well below that nominal capacity - only a fraction of it", True),
            ("Packet loss is high enough to substantially explain the shortfall on its own", True),
        ),
    },
)

_SCENARIOS_BY_ID = {scenario["id"]: scenario for scenario in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("dashboard", "🎮 Game Network Status"),
    ("delay_breakdown", "⏱️ Delay Breakdown"),
    ("rtt", "🔁 Latency / RTT"),
    ("packet_loss", "📉 Packet Loss"),
    ("jitter", "📶 Jitter"),
    ("bandwidth_throughput", "🚰 Bandwidth vs. Throughput"),
    ("congestion_queue", "🚦 Congestion / Queuing"),
    ("bufferbloat", "🎈 Bufferbloat"),
    ("tcp_udp", "🆚 TCP vs. UDP"),
)
_TOOL_LABELS = dict(TOOLS)
_PLACEHOLDER_TOOL = "— Select a tool —"


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("game_diagnostic_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    """Start a fresh attempt: a new random scenario, applied to the shared
    dashboard conditions, and a new attempt number folded into every
    widget key and embedded-tool instance_id, so a "New Scenario" click
    can never inherit a stale tool selection or sub-instance state.
    """
    counters = st.session_state.setdefault("game_diagnostic_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    dashboard_instance_id = f"{instance_id}_{counters[instance_id]}_dashboard"
    all_conditions = st.session_state.setdefault("game_network_conditions", {})
    all_conditions[dashboard_instance_id] = dict(scenario["conditions"])
    return {
        "scenario_id": scenario["id"],
        "dashboard_instance_id": dashboard_instance_id,
        "tools_used": set(),
        "submitted": False,
        "attempt": counters[instance_id],
    }


def _compute_score(scenario: dict[str, Any], tools_used: set[str], selected_category: str) -> tuple[int, list[str]]:
    correct = selected_category == scenario["category"]
    breakdown: list[str] = []
    score = 0

    if correct:
        score += 100
        breakdown.append("+100 - correct diagnosis")
    else:
        breakdown.append("+0 - diagnosis was not correct")

    key_tool = scenario["key_tool"]
    if key_tool in tools_used:
        score += 20
        breakdown.append(f"+20 - used a tool directly relevant to this fault ({_TOOL_LABELS[key_tool]})")

    if correct and len(tools_used) >= 2:
        score += 20
        breakdown.append("+20 - diagnosis was backed by more than one piece of evidence")

    extra_tools = max(0, len(tools_used) - 5)
    if extra_tools:
        penalty = 5 * extra_tools
        score -= penalty
        breakdown.append(f"-{penalty} - broad, unfocused exploration ({len(tools_used)} tools checked)")

    return score, breakdown


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("game_diagnostic_instances", {}).get(instance_id)
    return bool(state and state["submitted"])


def render(config: dict[str, Any] | None = None) -> None:
    """Render the gaming-lag diagnostic challenge.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.markdown("#### 🕵️ Diagnose the Lag")
    st.info(f"**🎮 NETWORK INCIDENT**\n\n{scenario['incident']}\n\n*The connection is rated at 500 Mbps.*")
    st.caption(
        "Use any of the tools below, in any order, to gather evidence before diagnosing. "
        "All nine tools are always available, regardless of what's actually wrong."
    )

    _render_tool_selector(instance_id, state)
    st.divider()
    _render_diagnosis_panel(instance_id, state, scenario)


def _render_tool_selector(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("###### 🔧 Investigation")
    options = [_PLACEHOLDER_TOOL] + [label for _, label in TOOLS]
    chosen_label = st.selectbox(
        "Choose a tool to use", options, key=f"gamediag_{instance_id}_{state['attempt']}_tool_select"
    )

    if chosen_label == _PLACEHOLDER_TOOL:
        st.caption("Pick a tool above to start gathering evidence.")
        return

    tool_id = next(tid for tid, label in TOOLS if label == chosen_label)
    state["tools_used"].add(tool_id)

    tool_instance_id = f"{instance_id}_{state['attempt']}_{tool_id}"
    with st.container(border=True):
        if tool_id == "dashboard":
            dashboard.render({"instance_id": state["dashboard_instance_id"], "adjustable": False})
        elif tool_id == "tcp_udp":
            tcp_udp_comparison.render({"instance_id": tool_instance_id})
        else:
            network_performance.render({"instance_id": tool_instance_id, "section": tool_id})

    st.caption(f"Tools checked so far: {', '.join(_TOOL_LABELS[t] for t in sorted(state['tools_used']))}")


def _render_diagnosis_panel(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🩺 Submit a Diagnosis")

    if state["submitted"]:
        _render_result(state, scenario)
        if st.button("🔄 New Scenario", key=f"gamediag_{instance_id}_{state['attempt']}_new_scenario"):
            st.session_state["game_diagnostic_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["tools_used"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"gamediag_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diagnosis_choice")

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        score, breakdown = _compute_score(scenario, state["tools_used"], selected_category)
        state.update({
            "submitted": True, "selected_category": selected_category,
            "correct": selected_category == scenario["category"],
            "score": score, "score_breakdown": breakdown,
        })
        st.rerun()


def _render_result(state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(
            f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the "
            f"actual cause was **{CATEGORY_LABELS[scenario['category']]}**."
        )

    st.markdown("**Evidence**")
    for observation, supports_diagnosis in scenario["evidence"]:
        marker = "✓" if supports_diagnosis else "○"
        st.markdown(f"{marker} {observation}")

    st.markdown("**Reasoning**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    st.markdown("**Alternative possibilities**")
    st.markdown(_alternatives_note(scenario["category"]))

    st.markdown("**Recommended action**")
    st.markdown(_recommended_action(scenario["category"]))

    st.markdown("**Score**")
    for line in state["score_breakdown"]:
        st.caption(line)
    st.markdown(f"Total: **{state['score']}**")


def _alternatives_note(category: str) -> str:
    notes = {
        "high_latency": "High jitter or heavy congestion can also make a game feel 'delayed,' but both "
                         "would show up as variable or load-dependent delay - here the delay is high but "
                         "*consistently* high, which points to a fixed cause like distance rather than a "
                         "variable one.",
        "high_jitter": "Packet loss can also cause visible inconsistency, but loss shows up as missing "
                        "data, not just inconsistent timing - here the packets are almost all arriving, "
                        "just at uneven times.",
        "packet_loss": "Congestion can also cause loss (via buffer overflow), so elevated loss alongside "
                        "a very high queue utilization would point to congestion as the deeper cause "
                        "rather than loss occurring independently, as it does here.",
        "congestion": "Bufferbloat looks similar (delay rises under load) but is distinguished by queue "
                      "size and loss pattern - a very large queue with very few drops points to "
                      "bufferbloat instead, which isn't the case here.",
        "bufferbloat": "Plain congestion with a normal-sized queue would show more packet loss and less "
                        "extreme delay than what's observed here - the unusually large queue combined "
                        "with very low loss is what specifically points to bufferbloat.",
        "throughput_shortfall": "This could also look like plain packet loss - the distinguishing step is "
                                 "comparing nominal bandwidth against *measured* throughput directly, "
                                 "which is what actually confirms a shortfall rather than assuming one.",
    }
    return notes[category]


def _recommended_action(category: str) -> str:
    actions = {
        "high_latency": "Consider a server/region closer to players, or a lower-latency path - no amount of added bandwidth will fix distance-driven delay.",
        "high_jitter": "Investigate the specific link segment causing timing variability (often local Wi-Fi or an overloaded intermediate device); a jitter buffer can help absorb it at the cost of some added delay.",
        "packet_loss": "Identify where loss is occurring (often local wireless or a specific congested hop) and address it there; reliable-delivery protocols can recover correctness at the cost of added delay.",
        "congestion": "Reduce offered load on the link, prioritize latency-sensitive traffic, or increase capacity at the actual bottleneck point.",
        "bufferbloat": "Reduce excessive buffer sizes or apply active queue management so packets aren't held for excessively long periods under load.",
        "throughput_shortfall": "Investigate the specific cause of the shortfall (loss, congestion, or overhead) directly rather than assuming the link itself is at fault.",
    }
    return actions[category]