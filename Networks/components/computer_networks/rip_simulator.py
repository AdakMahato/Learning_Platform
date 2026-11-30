"""RIP / distance-vector routing simulator.

    Story / Sandbox
          v
    Pure distance-vector propagation functions (this module) - real
    hop-count arithmetic on a small chain topology
          v
    Streamlit rendering - propagation animation, calculation walkthrough,
    and a controlled routing-loop demonstration
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components import numeric_predict

RIP_MAX_METRIC = 16  # RIP's "infinity" - real routers treat 16 as unreachable
CHAIN = ["A", "B", "C", "D"]  # A - B - C - D, each hop cost 1


def propagate_distance_vector(chain: list[str]) -> list[dict[str, Any]]:
    """Return one entry per propagation round, each showing which router
    just learned a route to the chain's starting network and at what
    hop-count cost - a pure simulation of RIP's core update logic on this
    simple linear topology (each hop costs exactly 1).
    """
    rounds = []
    known_cost = {chain[0]: 0}
    for i in range(1, len(chain)):
        upstream, learner = chain[i - 1], chain[i]
        new_cost = known_cost[upstream] + 1
        known_cost[learner] = new_cost
        rounds.append({
            "round": i, "advertiser": upstream, "learner": learner,
            "advertised_cost": known_cost[upstream], "link_cost": 1, "new_cost": new_cost,
        })
    return rounds


def rip_hop_count(path_hop_costs: list[int]) -> int:
    """Total RIP metric for a path, given each hop's individual cost
    (RIP itself always uses 1 per hop, but this stays generic).
    """
    return sum(path_hop_costs)


def is_reachable(metric: int) -> bool:
    return metric < RIP_MAX_METRIC


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("rip_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"round": 0, "loop_running": False, "loop_round": 0}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "intro")
    renderer = {
        "intro": _render_intro,
        "propagation": _render_propagation,
        "calculation": _render_calculation,
        "loops": _render_loops,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown rip_simulator section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("rip_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Section 1: Intro / metrics --------------------------------------


def _render_intro(instance_id: str) -> None:
    st.markdown("#### 📡 Dynamic Routing & RIP")
    guidance_panel.render_task_intro(
        "Compare two candidate paths to the same destination by their cost, before RIP itself comes up.",
        why="Before learning any specific protocol, it helps to understand what a routing metric is actually for: comparing paths.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Two paths to the same destination:**")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Path A:** `A → B → C`")
        st.code("cost = 10", language=None)
    with col2:
        st.markdown("**Path B:** `A → D → E → C`")
        st.code("cost = 20", language=None)
    st.success("Path A wins - lower cost.")

    guidance_panel.render_explanation(
        "A **metric** is just a number a routing protocol uses to compare candidate routes to the "
        "same destination - lower generally means preferred, but *what the number represents* "
        "varies by protocol. **Routing Information Protocol (RIP)** is a **distance-vector** "
        "protocol whose metric is simply **hop count** - the number of routers a packet crosses."
    )
    with st.expander("📖 Learn more: RIP is not a modern Internet-scale solution"):
        st.markdown(
            "RIP is one of the oldest routing protocols still in occasional use, valuable here "
            "specifically because its logic is simple enough to trace by hand. Its hop-count-only "
            "metric ignores bandwidth entirely - a 1-hop path over a slow link scores better than a "
            "2-hop path over two fast links, which is a real, known limitation. Modern networks "
            "generally use OSPF or BGP instead, covered next."
        )
    guidance_panel.render_next_step("Watch a route actually propagate, hop by hop, across a small chain of routers.")


# --- Section 2: Propagation -----------------------------------------------


def _render_propagation(instance_id: str) -> None:
    st.markdown("#### 📶 Route Propagation")
    key = f"rip_{instance_id}_prop"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step forward through each round and watch a route to Router A's network spread across B, C, and D.",
            why="This is exactly how RIP builds routing tables in real networks - not instantly, but through repeated neighbor-to-neighbor advertisements.",
            look_for="Each router's routing table growing by exactly one new entry per round, with a cost one higher than its neighbor's.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.code(" — ".join(CHAIN), language=None)
    state = _get_state(instance_id)
    rounds = propagate_distance_vector(CHAIN)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next round", key=f"{key}_next", disabled=state["round"] >= len(rounds)):
            state["round"] += 1
    with col2:
        if st.button("↺ Reset", key=f"{key}_reset"):
            state["round"] = 0

    if state["round"] == 0:
        st.caption("Nothing has propagated yet - press Next round to begin.")
    else:
        for r in rounds[:state["round"]]:
            st.markdown(
                f"**Round {r['round']}:** {r['advertiser']} advertises \"I can reach A's network with "
                f"cost {r['advertised_cost']}\" → {r['learner']} adds cost {r['advertised_cost']} + 1 "
                f"(this link) = **{r['new_cost']}**"
            )

    if state["round"] >= len(rounds):
        guidance_panel.render_explanation(
            "Each router only ever talks to its direct neighbors - D never hears from A directly. "
            "The route still reaches D because each router along the way adds its own link cost and "
            "passes the updated information forward. This neighbor-by-neighbor spreading is the "
            "defining behavior of distance-vector routing."
        )
    guidance_panel.render_next_step("See the exact same process expressed as a hop-count calculation you can reproduce by hand.")


# --- Section 3: Calculation ------------------------------------------------


def _render_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 RIP Hop-Count Calculation")
    key = f"rip_{instance_id}_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Work out a path's RIP metric yourself first, before exploring the slider below.",
            why="Every number RIP produces should be reproducible by hand - let's make that concrete.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_hops = 16
    predict_total = rip_hop_count([1] * predict_hops)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Routers between source and destination", str(predict_hops)), ("RIP's maximum metric (infinity)", str(RIP_MAX_METRIC))],
        ask="What is the total RIP metric for this path, and is the destination reachable under RIP?",
        fields=[
            {"label": "Total RIP metric", "field_key": "metric", "correct": predict_total},
            {"label": "Reachable? (yes/no)", "field_key": "reachable", "correct": "yes" if is_reachable(predict_total) else "no", "kind": "text"},
        ],
        hints=["RIP's metric is simply the number of routers (hops) crossed - one per router.", f"Compare your total against RIP's maximum of {RIP_MAX_METRIC} - meeting or exceeding it means unreachable."],
        formula="RIP metric = number of hops. Unreachable if metric ≥ RIP_MAX_METRIC.",
        derivation=[f"Metric = {' + '.join(['1'] * predict_hops)} = {predict_total}", f"{predict_total} {'≥' if predict_total >= RIP_MAX_METRIC else '<'} {RIP_MAX_METRIC} → {'unreachable' if predict_total >= RIP_MAX_METRIC else 'reachable'}"],
        result_line=f"Metric = {predict_total}, {'unreachable' if predict_total >= RIP_MAX_METRIC else 'reachable'}",
        interpretation=f"This is exactly why RIP is considered impractical for large networks: a perfectly working {predict_hops}-hop path becomes formally unreachable simply because it's 'too far' by RIP's own counting rule, regardless of how good the actual links are.",
    )
    if not submitted:
        return

    st.markdown("**▶ Explore dynamically**")
    hop_count = st.slider("Number of routers between source and destination network", 1, 10, 3, key=f"rip_{instance_id}_hops")
    hop_costs = [1] * hop_count
    total = rip_hop_count(hop_costs)

    st.markdown("**Calculation**")
    st.code(f"{' + '.join(['1'] * hop_count)} = {total} hop(s)", language=None)
    st.metric("Total RIP metric", total)

    if not is_reachable(total):
        st.error(f"A metric of {total} meets or exceeds RIP's maximum of {RIP_MAX_METRIC} - RIP treats this destination as unreachable.")
    guidance_panel.render_explanation(
        f"RIP simply counts routers crossed - every worked example in this section is exactly that "
        f"simple sum. RIP also defines {RIP_MAX_METRIC} as effectively \"infinity\": once a route's "
        "metric reaches that value, RIP treats the destination as unreachable, which limits how "
        "large a RIP network can practically grow."
    )
    guidance_panel.render_next_step("Now see what can go wrong when two routers each believe the other has a working route.")


# --- Section 4: Loops -------------------------------------------------


def _render_loops(instance_id: str) -> None:
    st.markdown("#### 🔄 Routing Loops")
    key = f"rip_{instance_id}_loop"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch what happens when Router A's real route to Network X fails, but Router B still advertises a route to it.",
            why="This is one of distance-vector routing's best-known failure modes - worth seeing happen in a controlled example, not just reading a warning about it.",
            look_for="What A and B each believe about reaching Network X, round by round, after the real link fails.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    state = _get_state(instance_id)
    if st.button("💥 Fail A's direct link to Network X", key=f"{key}_fail"):
        state["loop_running"] = True
        state["loop_round"] = 0
    if st.button("▶ Next round", key=f"{key}_next", disabled=not state["loop_running"]):
        state["loop_round"] += 1
    if st.button("↺ Reset", key=f"{key}_reset"):
        state["loop_running"] = False
        state["loop_round"] = 0

    if not state["loop_running"]:
        st.code("A --- Network X   (A's direct link, cost 1)\nA --- B           (cost 1)\nB believes: \"Network X via A, cost 2\"", language=None)
    else:
        round_num = state["loop_round"]
        st.markdown(f"**Round {round_num}**")
        if round_num == 0:
            st.error("A's direct link to Network X just failed. A no longer has a working route.")
        elif round_num == 1:
            st.warning("Before A can advertise the failure, B (still holding its old information) advertises: \"I can reach Network X, cost 2\" - to A.")
            st.markdown("A, having just lost its own route, believes B: **A now thinks:** Network X via B, cost 2 + 1 = 3")
        elif round_num == 2:
            st.warning("A now advertises its new (bad) route back toward B: \"I can reach Network X, cost 3.\"")
            st.markdown("B updates: **B now thinks:** Network X via A, cost 3 + 1 = 4")
        else:
            st.error(f"Round {round_num}: the cost keeps climbing (A ↔ B ↔ A ↔ B...) as each side keeps believing the other still has a working path - this is **count-to-infinity**.")

    guidance_panel.render_explanation(
        "Neither router is lying - each genuinely believes its neighbor still has a valid route, "
        "because that's exactly what was advertised most recently. The real failure has already "
        "happened; the *routing information* just hasn't caught up yet, and passing a slightly-worse "
        "version of the same bad information back and forth makes the metric climb every round."
    )
    with st.expander("📖 Learn more: how RIP tries to prevent this"):
        st.markdown(
            "- **Count-to-infinity** - the exact failure demonstrated above: cost climbing every "
            f"round until it reaches RIP's maximum ({RIP_MAX_METRIC}), at which point the route is "
            "finally treated as unreachable.\n"
            "- **Split horizon** - a router never advertises a route back out the same interface it "
            "learned that route from, which would have stopped B from re-advertising to A in this "
            "exact scenario.\n"
            "- **Poison reverse** - a stricter variant: instead of just staying silent (split "
            "horizon), a router actively advertises that route back with a metric of infinity, "
            "explicitly signaling \"this path doesn't work through me.\"\n\n"
            "**Important:** these techniques reduce specific loop patterns - they don't guarantee "
            "routing loops can never happen under any circumstance, especially in more complex "
            "topologies than this simple two-router example."
        )
    guidance_panel.render_next_step("Distance-vector routing has real limitations - see a fundamentally different approach next: link-state routing.")