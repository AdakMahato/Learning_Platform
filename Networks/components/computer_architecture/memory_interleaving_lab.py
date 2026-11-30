"""Memory Interleaving Lab: the Arc 9 engine for Experience 9.6 (and the
"Memory Interleaving Lab" Sandbox tool).

    one_bank_problem     - a single memory bank servicing several
                            requests one at a time - real serialization,
                            not asserted.
    interleaving_discovery - the SAME address stream against one bank vs.
                            several banks; predicts BOTH which sustains a
                            higher request rate AND (separately) whether
                            interleaving speeds up the very FIRST access
                            - the two must not be conflated.
    bank_conflicts       - an address stream that keeps mapping to the
                            SAME bank despite multiple banks existing;
                            predict, then see the benefit evaporate.
    numerical_example    - a full Givens -> Asked -> ... -> Interpretation
                            worked calculation comparing no/ideal/conflict
                            interleaving.

TECHNOLOGY NOTE: bank timelines are rendered as a compact vertical
per-bank HTML/CSS list (start/complete cycle per request) - the same
technique already established for Arc 6's timeline and Arc 9's own CPI
stack, never a hardcoded picture.

    Arc 9 experience 9.6 (+ Sandbox "Memory Interleaving Lab")
          v
    components.computer_architecture.performance_model.simulate_memory_interleaving
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.performance_model import simulate_memory_interleaving

_NAMESPACE = "interleave"

_TIMELINE_CSS = """
<style>
.il-bank { font-family: monospace; font-size: 0.8em; margin-bottom: 4px; }
.il-req { display: inline-block; padding: 2px 6px; margin: 1px; border-radius: 4px; border: 1px solid #999; }
.il-req-ok { background: #eef3ee; }
.il-req-conflict { background: #fbdada; border-color: #c77c1f; }
</style>
"""


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "interleaving_discovery")
    renderer = {
        "one_bank_problem": _render_one_bank,
        "interleaving_discovery": _render_discovery,
        "bank_conflicts": _render_conflicts,
        "numerical_example": _render_numerical,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_interleaving_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_timeline(result: dict[str, Any], num_banks: int) -> str:
    per_bank: list[list[dict[str, Any]]] = [[] for _ in range(num_banks)]
    for r in result["records"]:
        per_bank[r["bank"]].append(r)
    html = _TIMELINE_CSS
    for b, reqs in enumerate(per_bank):
        html += f'<div class="il-bank"><b>Bank {b}:</b> '
        for r in reqs:
            cls = "il-req-conflict" if r["conflict"] else "il-req-ok"
            html += f'<span class="il-req {cls}">addr {r["address"]} [{r["start_cycle"]}-{r["completion_cycle"]}]</span>'
        html += "</div>"
    return html


def _render_one_bank(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚧 One Bank, Several Requests")
    key = f"{_NAMESPACE}_{instance_id}_onebank"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A single memory bank can only accept one request at a time, and stays busy for several cycles once it "
            "does. Watch what happens when 5 requests arrive back to back.",
            why="This is the baseline every interleaving benefit is measured against.",
        )
    st.session_state[key] = True

    addrs = config.get("addresses", [0, 1, 2, 3, 4])
    busy_time = config.get("bank_busy_time", 4)
    result = simulate_memory_interleaving(addrs, num_banks=1, bank_busy_time=busy_time)
    st.markdown(f"**{len(addrs)} requests, 1 bank, each request keeps the bank busy for {busy_time} cycles**")
    st.markdown(_render_timeline(result, 1), unsafe_allow_html=True)
    st.metric("Total time", f"{result['total_time']} cycles", f"throughput = {result['throughput']:.2f} req/cycle")
    if st.button("I see the serialization", key=f"{key}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    guidance_panel.render_explanation(
        f"Every request after the first must wait for the bank to free - {len(addrs)} requests take {result['total_time']} "
        f"cycles total, even though each individual request only needs {busy_time} cycles once it starts."
    )


def _render_discovery(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚡ Does Splitting Memory Into Banks Actually Help?")
    key = f"{_NAMESPACE}_{instance_id}_discover"
    addrs = config.get("addresses", list(range(8)))
    num_banks = config.get("num_banks", 4)
    busy_time = config.get("bank_busy_time", 4)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"The SAME {len(addrs)}-request address stream, run first against 1 bank, then against {num_banks} "
            "interleaved banks. Make two separate predictions before either reveal.",
            why="Throughput (requests sustained per cycle) and the FIRST request's own latency are two different questions - interleaving does not necessarily affect both the same way.",
        )
    st.session_state[key] = True

    g1 = st.radio("Which arrangement sustains a HIGHER overall request rate?", ["1 bank", f"{num_banks} interleaved banks", "Same"], index=None, key=f"{key}_g1")
    g2 = st.radio("Does interleaving make the very FIRST access finish SOONER?", ["Yes, sooner", "No, about the same"], index=None, key=f"{key}_g2")

    if g1 is not None and g2 is not None and st.button("Reveal both timelines", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        r1 = simulate_memory_interleaving(addrs, num_banks=1, bank_busy_time=busy_time)
        rn = simulate_memory_interleaving(addrs, num_banks=num_banks, bank_busy_time=busy_time)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**1 bank**")
            st.markdown(_render_timeline(r1, 1), unsafe_allow_html=True)
            st.metric("Throughput", f"{r1['throughput']:.2f} req/cycle")
        with c2:
            st.markdown(f"**{num_banks} interleaved banks**")
            st.markdown(_render_timeline(rn, num_banks), unsafe_allow_html=True)
            st.metric("Throughput", f"{rn['throughput']:.2f} req/cycle")

        actual1 = f"{num_banks} interleaved banks" if rn["throughput"] > r1["throughput"] else "1 bank"
        if g1 == actual1:
            guidance_panel.render_success(f"Correct - {actual1} sustains the higher rate ({max(r1['throughput'], rn['throughput']):.2f} req/cycle).")
        else:
            guidance_panel.render_think_again(f"{actual1} actually sustains the higher rate.")

        first_same = r1["records"][0]["completion_cycle"] == rn["records"][0]["completion_cycle"]
        actual2 = "No, about the same" if first_same else "Yes, sooner"
        if g2 == actual2:
            guidance_panel.render_success(f"Correct - the first access completes at cycle {r1['records'][0]['completion_cycle']} either way.")
        else:
            guidance_panel.render_think_again(
                f"The first access completes at cycle {r1['records'][0]['completion_cycle']} with 1 bank and "
                f"{rn['records'][0]['completion_cycle']} with {num_banks} banks - interleaving's benefit is to THROUGHPUT "
                "across many requests, not to any one request's own latency."
            )
        guidance_panel.render_explanation(
            "Interleaving lets DIFFERENT banks work on DIFFERENT requests at the same time - that raises how many "
            "requests finish per unit time (bandwidth/throughput). It does nothing to shorten how long any ONE request, "
            "starting alone, takes to complete (latency) - those are genuinely different metrics."
        )


def _render_conflicts(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 💥 When Interleaving's Benefit Evaporates")
    key = f"{_NAMESPACE}_{instance_id}_conflicts"
    num_banks = config.get("num_banks", 4)
    busy_time = config.get("bank_busy_time", 4)
    good_addrs = config.get("good_addresses", list(range(8)))
    bad_addrs = config.get("conflict_addresses", [0, 4, 8, 12, 16, 20, 24, 28])

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Same {num_banks}-bank system, two different address streams. One spreads evenly across banks; the other "
            "keeps landing on the SAME bank. Predict what happens to the conflict-heavy one before revealing.",
            why="Having multiple banks only helps if requests actually spread across them - the mapping rule decides that, not the bank count alone.",
        )
    st.session_state[key] = True

    guess = st.radio(f"Address stream {bad_addrs[:5]}... all map to the same bank (address mod {num_banks} = 0). What happens to interleaving's benefit?",
                      ["It still helps just as much - more banks always help", "It mostly disappears - these requests can't actually run in parallel"],
                      index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal both streams", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        good = simulate_memory_interleaving(good_addrs, num_banks=num_banks, bank_busy_time=busy_time)
        bad = simulate_memory_interleaving(bad_addrs, num_banks=num_banks, bank_busy_time=busy_time)
        c1, c2 = st.columns(2)
        c1.metric("Well-distributed stream", f"{good['throughput']:.2f} req/cycle", f"{good['conflicts']} conflicts")
        c2.metric("Same-bank stream", f"{bad['throughput']:.2f} req/cycle", f"{bad['conflicts']} conflicts")
        st.markdown(_render_timeline(bad, num_banks), unsafe_allow_html=True)
        if guess.startswith("It mostly disappears"):
            guidance_panel.render_success(f"Correct - {bad['conflicts']} of {len(bad_addrs)} requests hit a busy bank; throughput collapses to {bad['throughput']:.2f} req/cycle, close to the single-bank case.")
        else:
            guidance_panel.render_think_again(f"The same-bank stream only reaches {bad['throughput']:.2f} req/cycle, vs. {good['throughput']:.2f} for the well-distributed one - the extra banks sat idle.")
        guidance_panel.render_explanation(
            f"Having {num_banks} banks doesn't help if the workload's own addresses never actually USE more than one of "
            "them at a time - the mapping rule and the workload's own address pattern together decide whether the "
            "available parallelism is ever exploited."
        )


def _render_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Worked Example: Quantifying the Interleaving Benefit")
    key = f"{_NAMESPACE}_{instance_id}_numeric"
    num_banks = config.get("num_banks", 4)
    busy_time = config.get("bank_busy_time", 4)
    n_requests = config.get("n_requests", 8)
    addrs = list(range(n_requests))
    conflict_addrs = [i * num_banks for i in range(n_requests)]

    st.markdown(f"**Givens:** {n_requests} sequential requests, {num_banks} banks, each bank busy for {busy_time} cycles per request, "
                f"bank = address mod {num_banks}")
    st.markdown("**Asked:** completion time and throughput under (a) no interleaving, (b) ideal interleaving, (c) conflict-heavy access")

    if st.button("Work through all three", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        r_none = simulate_memory_interleaving(addrs, num_banks=1, bank_busy_time=busy_time)
        r_ideal = simulate_memory_interleaving(addrs, num_banks=num_banks, bank_busy_time=busy_time)
        r_conflict = simulate_memory_interleaving(conflict_addrs, num_banks=num_banks, bank_busy_time=busy_time)
        st.markdown("**(a) No interleaving (1 bank):**")
        st.code(f"Completion time = {r_none['total_time']} cycles -> throughput = {n_requests}/{r_none['total_time']} = {r_none['throughput']:.3f} req/cycle", language=None)
        st.markdown(f"**(b) Ideal interleaving ({num_banks} banks, no conflicts):**")
        st.code(f"Completion time = {r_ideal['total_time']} cycles -> throughput = {n_requests}/{r_ideal['total_time']} = {r_ideal['throughput']:.3f} req/cycle", language=None)
        st.markdown(f"**(c) Conflict-heavy ({num_banks} banks, all requests same bank):**")
        st.code(f"Completion time = {r_conflict['total_time']} cycles -> throughput = {n_requests}/{r_conflict['total_time']} = {r_conflict['throughput']:.3f} req/cycle", language=None)
        st.markdown(
            f"**Interpretation:** ideal interleaving improved throughput by {r_ideal['throughput']/r_none['throughput']:.2f}× over no "
            f"interleaving, but the SAME bank count under conflict-heavy access only reached "
            f"{r_conflict['throughput']/r_none['throughput']:.2f}× - the bank count alone did not guarantee the benefit; "
            "the actual address pattern decided how much of it was realized."
        )
