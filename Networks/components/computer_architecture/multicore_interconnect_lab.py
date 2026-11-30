"""Multicore Interconnect Lab: the Arc 12 engine for Experience 12.2.

    shared_resource_intro   - can multiple agents reach memory
                            independently at exactly the same time?
    shared_bus_demo         - real simulate_bus() run.
    crossbar_demo           - real simulate_crossbar() run.
    multistage_demo         - real simulate_multistage_network() run.
    comparison_table        - strength/limitation summary (no single
                            "best" answer).
    bandwidth_numerical     - 600+600 MB/s vs. 1 GB/s capacity.
    latency_vs_throughput   - explicit distinction.
    free_explore            - Sandbox: Multicore Interconnect Lab.

    Arc 12 experience 12.2
          v
    components.computer_architecture.multicore_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.multicore_model import (
    simulate_bus, simulate_crossbar, simulate_multistage_network, simulate_interconnect,
)

_NAMESPACE = "interconnectlab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "shared_bus_demo")
    renderer = {
        "shared_resource_intro": _render_intro,
        "shared_bus_demo": _render_bus_demo,
        "crossbar_demo": _render_crossbar_demo,
        "multistage_demo": _render_multistage_demo,
        "comparison_table": _render_comparison,
        "bandwidth_numerical": _render_bandwidth_numerical,
        "latency_vs_throughput": _render_latency_vs_throughput,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown multicore_interconnect_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔌 Can Everyone Reach Memory at Once?")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Core 0, Core 1, and DMA can all issue memory requests. Predict: can all of them communicate with "
            "memory independently, at exactly the same time?",
            why="You already met this exact shape of problem in Arc 11's bus arbitration.",
        )
    st.session_state[key] = True

    st.code("Core 0 --.\nCore 1 --+--> shared resource --> Memory\nDMA    --'", language=None)
    guess = st.radio(
        "Can all three reach memory independently at the same instant?",
        ["Yes - shared just means everyone gets simultaneous access", "No - they share a finite resource; something has to mediate simultaneous demand"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("A shared interconnect is a finite resource - simultaneous full-speed access for everyone isn't automatic.")
        st.markdown("**Interconnect** - the hardware structure that connects cores, memory, and other agents so they can communicate.")
        guidance_panel.render_explanation("Different interconnect structures make very different tradeoffs about how much simultaneous communication they can support.")


def _render_bus_demo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚌 Shared Bus")
    key = f"{_NAMESPACE}_{instance_id}_bus"
    demands = config.get("demands", {"Core 0": 600, "Core 1": 600, "DMA": 300})
    capacity = config.get("capacity", 1000)

    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.code("Core 0 --.\nCore 1 --+-- Shared Bus -- Memory\nDMA    --'", language=None)
    result = simulate_bus(demands, capacity)
    st.code(f"demand = {demands}\ncapacity = {capacity}\noversubscribed = {result['oversubscribed']}\nachieved = { {k: round(v,1) for k,v in result['achieved'].items()} }", language=None)
    guidance_panel.render_explanation("Simple and cheap - but ALL traffic shares one resource, so heavy simultaneous demand is throttled proportionally.")


def _render_crossbar_demo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⊞ Crossbar")
    key = f"{_NAMESPACE}_{instance_id}_crossbar"
    demands = config.get("demands", {"Core 0": 600, "Core 1": 600})
    capacity_per_path = config.get("capacity_per_path", 800)

    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.code("Core 0 --+-- Memory 0\n         '-- Memory 1\n\nCore 1 --+-- Memory 0\n         '-- Memory 1", language=None)
    result = simulate_crossbar(demands, capacity_per_path)
    st.code(f"demand = {demands}\ncapacity per independent path = {capacity_per_path}\nachieved = {result['achieved']}", language=None)
    guidance_panel.render_explanation("Each requester gets an independent path - one requester's traffic doesn't throttle another's, at the cost of much greater wiring/switching complexity.")


def _render_multistage_demo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 Multistage Interconnect")
    key = f"{_NAMESPACE}_{instance_id}_multistage"
    demands = config.get("demands", {"Core 0": 600, "Core 1": 600})
    capacity = config.get("capacity", 1000)
    stages = config.get("stages", 2)

    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.code("Core\n  |\nswitch\n  |\nswitch\n  |\nMemory", language=None)
    result = simulate_multistage_network(demands, capacity, stages=stages)
    st.code(f"demand = {demands}\nper-stage capacity = {capacity}, stages = {stages} -> effective capacity = {result['effective_capacity']}\noversubscribed = {result['oversubscribed']}", language=None)
    guidance_panel.render_explanation("Multiple switching stages provide a scalable structure without a direct wire between every pair - more paths than a single bus, less hardware than a full crossbar.")


def _render_comparison(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Three Tradeoffs, No Universal Winner")
    key = f"{_NAMESPACE}_{instance_id}_cmp"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.markdown(
        "| Interconnect | Strength | Cost / limitation |\n|---|---|---|\n"
        "| Shared bus | simple | shared bottleneck |\n"
        "| Crossbar | high connectivity | greater resource/circuit cost |\n"
        "| Multistage | scalable structure | routing/contention complexity |"
    )
    guidance_panel.render_explanation("No single one of these is universally best - the right choice depends on how many agents need to communicate simultaneously and what complexity/cost the system can afford.")


def _render_bandwidth_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Can Both Sustain Their Full Demand?")
    key = f"{_NAMESPACE}_{instance_id}_bw"
    capacity = config.get("capacity", 1000)
    demands = config.get("demands", {"Core 0": 600, "Core 1": 600})

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Interconnect bandwidth = {capacity} MB/s. Core 0 demands {demands['Core 0']} MB/s. Core 1 demands "
            f"{demands['Core 1']} MB/s. Predict: can both sustain their full demand simultaneously?",
            why="Adding a second core adds demand - and demand has to fit inside a real, finite capacity.",
        )
    st.session_state[key] = True

    guess = st.radio("Can both sustain full demand?", ["Yes", "No - combined demand exceeds capacity"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = simulate_bus(demands, capacity)
        total = " + ".join(str(v) for v in demands.values())
        st.code(f"total demand = {total} = {result['total_demand']} MB/s\ncapacity = {result['capacity']} MB/s\noversubscribed = {result['oversubscribed']}\nachieved = {result['achieved']}", language=None)
        if guess.startswith("No") == result["oversubscribed"]:
            guidance_panel.render_success(f"Correct - {result['total_demand']} MB/s demanded against {result['capacity']} MB/s capacity.")
        else:
            guidance_panel.render_think_again(f"Total demand is {result['total_demand']} MB/s against {result['capacity']} MB/s capacity.")
        guidance_panel.render_explanation("Additional compute resources are useless if communication becomes the bottleneck - a second core's ideal speedup means nothing if the interconnect can't deliver the data it needs.")


def _render_latency_vs_throughput(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏱️ Latency vs. Throughput")
    key = f"{_NAMESPACE}_{instance_id}_lat"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.markdown(
        "**Latency** - the time for ONE operation/transaction to complete.\n\n"
        "**Throughput** - the amount of data transferred per unit time, across many transactions."
    )
    guidance_panel.render_explanation(
        "An interconnect can have low latency but limited throughput, or vice versa - they are genuinely different "
        "quantities, the same distinction Arc 11 drew for a single device's handshake."
    )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Multicore Interconnect Lab")
    st.caption("Configure core count, memory endpoints, interconnect type, bandwidth, and latency; see the real achieved traffic.")
    key = f"{_NAMESPACE}_{instance_id}_free"

    num_cores = st.slider("Core count", 1, 8, 2, key=f"{key}_cores")
    topology = st.selectbox("Interconnect type", ["shared_bus", "crossbar", "multistage"], key=f"{key}_topo")
    capacity = st.slider("Capacity (MB/s per link/bus)", 100, 4000, 1000, key=f"{key}_cap")
    demand_per_core = st.slider("Demand per core (MB/s)", 50, 2000, 500, key=f"{key}_demand")
    stages = st.slider("Stages (multistage only)", 1, 4, 2, key=f"{key}_stages") if topology == "multistage" else 2
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    demands = {f"Core {i}": demand_per_core for i in range(num_cores)}
    result = simulate_interconnect(topology, demands, capacity, stages=stages)
    st.code(f"topology = {topology}\ndemands = {demands}\nresult = {result}", language=None)
    if result.get("oversubscribed"):
        st.warning("Oversubscribed at this configuration - each requester achieves only a partial share.")
    else:
        st.success("Every requester's full demand is achievable at this configuration.")
