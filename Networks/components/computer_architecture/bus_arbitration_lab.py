"""Bus Arbitration Lab: the Arc 11 engine for Experience 11.7.

    shared_bus_intro    - motivate: CPU and DMA controller can both want
                        the bus at once. Predict what has to decide.
    fixed_priority_lab  - a REAL fixed-priority arbitration run, stepped
                        cycle by cycle via io_model.simulate_bus_schedule.
    round_robin_lab     - same, but round-robin policy - predict/compare
                        fairness against fixed-priority using the SAME
                        demand.
    starvation_check    - explicit demonstration that fixed-priority can
                        starve a low-priority requester.
    bandwidth_numerical - 500+400+300 = 1200 MB/s demand vs. 1000 MB/s
                        capacity -> oversubscribed, achievable_bandwidth.
    bus_master_misconception - explicit block: CPU is not necessarily the
                        only bus master (DMA controller, I/O processor
                        can also be masters).

    Arc 11 experience 11.7
          v
    components.computer_architecture.io_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.io_model import simulate_bus_schedule, achievable_bandwidth

_NAMESPACE = "busarb"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "fixed_priority_lab")
    renderer = {
        "shared_bus_intro": _render_intro,
        "fixed_priority_lab": _render_fixed_priority,
        "round_robin_lab": _render_round_robin,
        "starvation_check": _render_starvation,
        "bandwidth_numerical": _render_bandwidth,
        "bus_master_misconception": _render_bus_master,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown bus_arbitration_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚏 Two Masters, One Bus")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The CPU wants to read memory. At the same moment, the DMA controller you just built wants to write "
            "memory over the same interconnect. Predict what resolves this conflict.",
            why="A bus is a shared resource - and shared resources need an explicit rule for who goes first.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What decides who actually uses the bus this cycle?",
        ["They share it simultaneously - buses can carry two transfers at once", "An arbitration mechanism grants the bus to exactly one requester per cycle, using some defined policy"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("An arbitration"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("A single shared bus grants ownership to exactly one requester at a time - simultaneous use would corrupt both transfers.")
        st.markdown("**Bus arbitration** - the mechanism that decides, cycle by cycle, which requester is granted ownership of a shared bus.")
        guidance_panel.render_explanation("Two real policies exist for this. The next two tasks run both, using the exact same demand, so you can compare them directly.")


def _render_fixed_priority(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🥇 Fixed-Priority Arbitration")
    key = f"{_NAMESPACE}_{instance_id}_fp"
    demand = config.get("demand", {"CPU": 3, "DMA": 4, "IOP": 2})
    priority_order = config.get("priority_order", ["CPU", "DMA", "IOP"])

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Demand this round: {demand}. Priority order: {' > '.join(priority_order)}. Predict which requester "
            "goes FIRST in the resulting schedule, before running it.",
            why="Fixed-priority is deterministic - the same priority order and demand always produce the same schedule.",
        )
    st.session_state[key] = True

    guess = st.selectbox("Which requester gets the bus on cycle 1?", priority_order, index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run fixed-priority schedule", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        sched = simulate_bus_schedule(demand, policy="fixed_priority", priority_order=priority_order)
        actual_first = sched["timeline"][0]["owner"]
        if guess == actual_first:
            guidance_panel.render_success(f"Correct - {actual_first} (highest priority) goes first.")
        else:
            guidance_panel.render_think_again(f"{actual_first} goes first - it's highest in the priority order and has pending demand.")
        st.markdown("**Cycle-by-cycle grant timeline:**")
        st.code(" | ".join(f"c{t['cycle']}:{t['owner']}" for t in sched["timeline"]), language=None)
        st.markdown(f"**Grants:** {sched['grants']} · **Wait cycles:** {sched['wait_cycles']} · **Total cycles:** {sched['total_cycles']}")
        guidance_panel.render_explanation(
            "Fixed-priority always resolves ties the same way: whoever is highest in the priority order and "
            "currently has pending demand wins - deterministically, every time this exact demand is run again."
        )


def _render_round_robin(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 Round-Robin Arbitration - Same Demand")
    key = f"{_NAMESPACE}_{instance_id}_rr"
    demand = config.get("demand", {"CPU": 3, "DMA": 4, "IOP": 2})

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Same demand as before: {demand}. This time the policy rotates fairly among pending requesters instead "
            "of always favoring one. Predict whether each requester's TOTAL granted cycles will change compared to "
            "fixed-priority.",
            why="The total demand doesn't change - only the ORDER in which it's serviced. Does the total per-requester grant count change too?",
        )
    st.session_state[key] = True

    guess = st.radio(
        "Compared to fixed-priority, will each requester's total granted cycles change under round-robin?",
        ["Yes - round-robin changes how many total cycles each requester eventually gets", "No - each requester still eventually gets cycles equal to its own demand; only the ORDER changes, not the total"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Run round-robin schedule", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        rr = simulate_bus_schedule(demand, policy="round_robin")
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("Total demand is always fully serviced eventually in this model - round-robin only changes the ORDER, not each requester's total grant count.")
        st.markdown("**Cycle-by-cycle grant timeline:**")
        st.code(" | ".join(f"c{t['cycle']}:{t['owner']}" for t in rr["timeline"]), language=None)
        st.markdown(f"**Grants:** {rr['grants']} · **Wait cycles:** {rr['wait_cycles']} · **Total cycles:** {rr['total_cycles']}")
        guidance_panel.render_explanation(
            "Notice the grants total matches the original demand exactly - round-robin redistributes WHEN each "
            "requester is serviced (interleaved, more fairly) rather than changing HOW MUCH each one eventually gets."
        )


def _render_starvation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚫 Can Fixed-Priority Starve a Requester?")
    key = f"{_NAMESPACE}_{instance_id}_starve"
    demand = config.get("demand", {"CPU": 20, "IOP": 4})
    priority_order = config.get("priority_order", ["CPU", "IOP"])

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"CPU demand = {demand['CPU']} cycles (high priority), IOP demand = {demand['IOP']} cycles (low priority). "
            "Predict: does IOP wait noticeably longer under fixed-priority than it would under round-robin?",
            why="A real cost of fixed-priority is exactly this: a persistent high-priority requester can heavily delay a low-priority one.",
        )
    st.session_state[key] = True

    guess = st.radio("Will IOP experience significant wait cycles under fixed-priority here?", ["Yes", "No - all requesters wait about equally"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run comparison", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        fp = simulate_bus_schedule(demand, policy="fixed_priority", priority_order=priority_order)
        rr = simulate_bus_schedule(demand, policy="round_robin")
        if guess == "Yes":
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("IOP does pay significantly more wait under fixed-priority here - CPU's continuous demand keeps winning arbitration first.")
        st.code(
            f"Fixed-priority wait_cycles: {fp['wait_cycles']}\n"
            f"Round-robin wait_cycles:    {rr['wait_cycles']}",
            language=None,
        )
        guidance_panel.render_explanation(
            "This is not a claim that fixed-priority is always wrong - a genuinely more time-critical requester "
            "SHOULD sometimes win consistently. It's a real tradeoff: predictability and simplicity (fixed-priority) "
            "versus fairness (round-robin), decided by what the system actually needs."
        )


def _render_bandwidth(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 When Total Demand Exceeds Bus Capacity")
    key = f"{_NAMESPACE}_{instance_id}_bw"
    capacity = config.get("capacity", 1000)
    demands = config.get("demands", {"CPU": 500, "DMA": 400, "IOP": 300})

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Bus capacity = {capacity} MB/s. Demands: {demands}. Predict whether this bus can satisfy all demand "
            "simultaneously, BEFORE calculating the total.",
            why="Bandwidth is a hard shared limit - and it can be oversubscribed just like the CPU-cycle budgets you've already measured.",
        )
    st.session_state[key] = True

    guess = st.radio("Can the bus satisfy all demand simultaneously?", ["Yes", "No - total demand exceeds capacity"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        bw = achievable_bandwidth(capacity, demands)
        total = " + ".join(str(v) for v in demands.values())
        st.code(
            f"total demand = {total} = {bw['total_demand']} MB/s\n"
            f"capacity     = {bw['capacity']} MB/s\n"
            f"oversubscribed = {bw['oversubscribed']}\n"
            f"achieved (proportional share) = {bw['achieved']}",
            language=None,
        )
        if guess.startswith("No") == bw["oversubscribed"]:
            guidance_panel.render_success(f"Correct - {bw['total_demand']} MB/s demanded against {bw['capacity']} MB/s capacity.")
        else:
            guidance_panel.render_think_again(f"Total demand is {bw['total_demand']} MB/s against {bw['capacity']} MB/s capacity, so oversubscribed = {bw['oversubscribed']}.")
        guidance_panel.render_explanation(
            "When oversubscribed, each requester achieves only its proportional share of the available capacity - "
            "none of them gets their full requested bandwidth. This is the same 'shared, limited resource' pattern "
            "as bus-cycle arbitration, just measured in bytes/sec instead of cycles."
        )


def _render_bus_master(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❗ Is the CPU the Only Bus Master?")
    key = f"{_NAMESPACE}_{instance_id}_master"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict: is the CPU necessarily the only device on the system that can initiate a bus transaction?",
            why="You just watched DMA and IOP both request the bus in these labs - that wasn't decorative.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "Is the CPU necessarily the sole bus master?",
        ["Yes - only the CPU can ever initiate a bus transaction", "No - a DMA controller or an I/O processor can also act as a bus master and initiate transactions of its own"],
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
            guidance_panel.render_think_again("You already ran schedules where DMA and IOP request the bus directly - both can be bus masters.")
        st.markdown(
            "**Bus master** - any component capable of initiating a bus transaction (not just responding to one). "
            "A DMA controller is a bus master while performing a transfer; a dedicated I/O processor can be one too."
        )
        guidance_panel.render_explanation(
            "This is why arbitration exists at all: if the CPU were the only possible initiator, there would be "
            "nothing to arbitrate. Multiple potential masters is the precondition for the entire topic of this experience."
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Bus Arbitration Lab")
    st.caption("Configure demand for three requesters and a policy; see the real cycle-by-cycle schedule recompute.")
    key = f"{_NAMESPACE}_{instance_id}_free"

    c1, c2, c3 = st.columns(3)
    with c1:
        cpu_demand = st.slider("CPU demand (cycles)", 0, 100, 40, key=f"{key}_cpu")
    with c2:
        dma_demand = st.slider("DMA demand (cycles)", 0, 100, 45, key=f"{key}_dma")
    with c3:
        iop_demand = st.slider("IOP demand (cycles)", 0, 100, 5, key=f"{key}_iop")
    policy = st.selectbox("Arbitration policy", ["fixed_priority", "round_robin"], key=f"{key}_policy")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    demand = {k: v for k, v in {"CPU": cpu_demand, "DMA": dma_demand, "IOP": iop_demand}.items() if v > 0}
    if not demand:
        st.info("Set at least one requester's demand above 0 to run a schedule.")
        return
    kwargs = {"priority_order": ["CPU", "DMA", "IOP"]} if policy == "fixed_priority" else {}
    sched = simulate_bus_schedule(demand, policy=policy, **kwargs)
    st.code(
        f"timeline (first 30 cycles) = {' | '.join(t['owner'] for t in sched['timeline'][:30])}\n"
        f"grants = {sched['grants']}\nwait_cycles = {sched['wait_cycles']}\ntotal_cycles = {sched['total_cycles']}",
        language=None,
    )

    st.markdown("**Bandwidth check** (treating demands as MB/s against a fixed capacity):")
    capacity = st.slider("Bus capacity (MB/s)", 100, 2000, 1000, key=f"{key}_capacity")
    bw = achievable_bandwidth(capacity, demand)
    st.code(f"total_demand={bw['total_demand']} vs capacity={bw['capacity']} -> oversubscribed={bw['oversubscribed']}\nachieved={bw['achieved']}", language=None)
