"""DHCP failure investigation: the 169.254.x.x mystery through the final challenge.

    Puzzle
          v
    Scenario bank (this module) - a small set of genuinely distinct DHCP
    failure causes, each with real, inspectable evidence
          v
    Streamlit rendering - a guided failure walkthrough, then an
    independent final diagnostic challenge (mirroring the architecture of
    this platform's other diagnostic challenges:
    components.computer_networks.diagnostic_challenge, components.computer_networks.website_diagnostic_challenge,
    components.computer_networks.game_diagnostic_challenge, components.computer_networks.routing_diagnostic_challenge)
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel

APIPA_RANGE = "169.254.0.0/16"

CATEGORIES: tuple[str, ...] = (
    "server_unavailable", "pool_exhausted", "relay_missing", "wrong_relay_target", "wrong_vlan",
)

CATEGORY_LABELS: dict[str, str] = {
    "server_unavailable": "DHCP server unavailable",
    "pool_exhausted": "DHCP pool exhausted",
    "relay_missing": "No DHCP relay configured on this subnet's router",
    "wrong_relay_target": "DHCP relay is pointed at the wrong server address",
    "wrong_vlan": "Client is on the wrong VLAN/subnet for its intended DHCP scope",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "server_unavailable": (
        "No response at all",
        "When no DHCP server responds to a Discover, the client eventually falls back to a "
        "link-local address (on IPv4, in the 169.254.0.0/16 range) rather than staying completely "
        "unconfigured - exactly what triggered this investigation.",
    ),
    "pool_exhausted": (
        "The DHCP message log shows Discover going out, but no Offer ever returns",
        "A server that's alive but has no address left to offer behaves, from the client's "
        "perspective, almost identically to no server existing at all - the pool/lease table is "
        "what actually distinguishes these two causes.",
    ),
    "relay_missing": (
        "Broadcasts don't cross routers on their own",
        "Exactly the problem the relay agent exists to solve - without one configured on the "
        "client's subnet, its Discover broadcast never reaches a DHCP server on another subnet at all.",
    ),
    "wrong_relay_target": (
        "A relay can be present and still misconfigured",
        "The relay agent existing isn't enough by itself - its configured forwarding target has to "
        "actually match a real, working DHCP server.",
    ),
    "wrong_vlan": (
        "Scope and VLAN have to correspond",
        "A client requesting DHCP on a VLAN/subnet the server has no matching scope for won't "
        "receive a usable offer, even if the DHCP server itself is otherwise completely healthy.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "server_unavailable", "category": "server_unavailable",
        "log": ["Client: DHCP Discover sent (broadcast)", "(no response within timeout)", "(retransmit) Client: DHCP Discover sent", "(no response within timeout)"],
        "server_status": "DHCP Server: unreachable (service down)",
        "pool_status": "Pool status: unknown (server unreachable)",
        "relay_status": "Relay: configured correctly, forwarding to 192.168.50.10",
        "evidence": (("The message log shows repeated Discover attempts with no response at all", True), ("The relay configuration is correct", False), ("The server itself is reported unreachable", True)),
    },
    {
        "id": "pool_exhausted", "category": "pool_exhausted",
        "log": ["Client: DHCP Discover sent (broadcast)", "Server: Discover received", "(no Offer sent - pool exhausted)"],
        "server_status": "DHCP Server: reachable and responding",
        "pool_status": "Pool status: 50/50 addresses leased (exhausted)",
        "relay_status": "Relay: configured correctly, forwarding to 192.168.50.10",
        "evidence": (("The server received the Discover but never sent an Offer", True), ("The pool shows every address already leased", True), ("The relay configuration is correct", False)),
    },
    {
        "id": "relay_missing", "category": "relay_missing",
        "log": ["Client: DHCP Discover sent (broadcast)", "(broadcast did not cross the router - no relay configured)"],
        "server_status": "DHCP Server: reachable and responding (on a different subnet)",
        "pool_status": "Pool status: 3/50 addresses leased (plenty available)",
        "relay_status": "Relay: NOT configured on this subnet's router",
        "evidence": (("The client's broadcast never reached the router's far side at all", True), ("The DHCP server itself is healthy with plenty of pool capacity", False), ("No relay is configured on this subnet's router", True)),
    },
    {
        "id": "wrong_relay_target", "category": "wrong_relay_target",
        "log": ["Client: DHCP Discover sent (broadcast)", "Relay: forwarding Discover to 192.168.99.99", "(no response - 192.168.99.99 is not a DHCP server)"],
        "server_status": "DHCP Server: reachable and responding (at 192.168.50.10)",
        "pool_status": "Pool status: 3/50 addresses leased (plenty available)",
        "relay_status": "Relay: configured, forwarding to 192.168.99.99",
        "evidence": (("The relay is present and does forward the Discover somewhere", True), ("The forwarding target (192.168.99.99) does not match the real DHCP server (192.168.50.10)", True), ("The real DHCP server, if reached, has plenty of available addresses", False)),
    },
    {
        "id": "wrong_vlan", "category": "wrong_vlan",
        "log": ["Client: DHCP Discover sent (broadcast) on VLAN 30", "Server: Discover received on VLAN 30", "(no matching scope configured for VLAN 30 - no Offer sent)"],
        "server_status": "DHCP Server: reachable and responding",
        "pool_status": "Pool status: scope exists for VLAN 10, none for VLAN 30",
        "relay_status": "Relay: configured correctly, forwarding to 192.168.50.10",
        "evidence": (("The server did receive the Discover on VLAN 30", True), ("No DHCP scope is configured to match VLAN 30 specifically", True), ("A scope does exist, just for a different VLAN (10), not this client's (30)", True)),
    },
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dhcp_failure_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("dhcp_failure_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "failure_intro")
    if section == "failure_intro":
        _render_failure_intro(instance_id)
    elif section == "guided_investigation":
        _render_guided_investigation(instance_id)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown dhcp_failure_lab section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("dhcp_failure_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("dhcp_failure_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("dhcp_failure_viewed", {})[instance_id] = True


# --- Section 1: Failure Intro (the 169.254.x.x mystery) -----------------


def _render_failure_intro(instance_id: str) -> None:
    st.markdown("#### 🚨 Something's Wrong")
    guidance_panel.render_task_intro(
        "Look at this phone's configuration and figure out what it suggests before reading further.",
        why="This specific IP pattern is one of the most useful troubleshooting clues in IPv4 networking.",
        look_for="The IP address specifically - it doesn't look like the addresses from earlier in this puzzle.",
    )
    _mark_viewed(instance_id)

    with st.container(border=True):
        st.markdown("**📱 Phone**")
        st.markdown("Wi-Fi: Connected ✅")
        st.markdown("IP: `169.254.x.x`")
        st.markdown("Gateway: none")
        st.markdown("DNS: none")
        st.markdown("Internet: ❌")

    st.markdown("**What happened?**")
    with st.expander("📖 Learn more: APIPA / link-local addressing"):
        st.markdown(
            f"An IPv4 host may self-assign a **link-local address** in the `{APIPA_RANGE}` range "
            "(often called **APIPA**, Automatic Private IP Addressing) when normal DHCP configuration "
            "is unavailable - exact behavior depends on the operating system. **Importantly: a "
            "169.254.x.x address is not proof of one single specific failure** - it's a strong "
            "troubleshooting *clue* that normal DHCP-based configuration didn't succeed, not a "
            "diagnosis by itself. No gateway and no DNS came with it, which is exactly why "
            "connectivity fails even though Wi-Fi itself shows as connected."
        )
    guidance_panel.render_next_step("Investigate what's actually going wrong, using the same kind of evidence a real network engineer would check.")


# --- Section 2: Guided Investigation ---------------------------------


def _render_guided_investigation(instance_id: str) -> None:
    st.markdown("#### 🔎 Guided Investigation")
    guidance_panel.render_task_intro(
        "Walk through checking the DHCP message log, then the server status, then the pool, then the relay - in that order.",
        why="This is the same systematic order a real investigation follows: start with what actually happened on the wire, then work outward.",
        look_for="How each piece of evidence either rules something out or points toward the actual cause.",
    )
    _mark_viewed(instance_id)

    scenario = _SCENARIOS_BY_ID["pool_exhausted"]  # fixed scenario for the guided walkthrough

    with st.expander("📋 Step 1: DHCP message log"):
        for line in scenario["log"]:
            st.code(line, language=None)
        st.caption("A Discover went out, and the server received it - but no Offer ever came back.")

    with st.expander("🖥️ Step 2: DHCP server status"):
        st.code(scenario["server_status"], language=None)
        st.caption("The server itself is healthy and reachable - so the problem isn't that it's down.")

    with st.expander("🗂️ Step 3: Address pool"):
        st.code(scenario["pool_status"], language=None)
        st.caption("Every address is already leased - this is the actual cause.")

    st.success(f"**Diagnosis:** {CATEGORY_LABELS['pool_exhausted']}")
    guidance_panel.render_explanation(
        "Notice the *order* mattered: checking the message log first told us the server received "
        "the request (ruling out \"server unavailable\" or \"relay missing\"), and only the pool "
        "status revealed the actual cause. Jumping straight to assumptions without checking evidence "
        "in order can easily lead to the wrong diagnosis."
    )
    guidance_panel.render_next_step("Now do this yourself, independently, on a new scenario with no guidance.")


# --- Section 3: Final Independent Challenge -------------------------


TOOLS: tuple[tuple[str, str], ...] = (
    ("log", "📋 DHCP Message Log"),
    ("server", "🖥️ Server Status"),
    ("pool", "🗂️ Address Pool"),
    ("relay", "🌉 Relay Configuration"),
)


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Diagnose the DHCP Failure")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info(
        "**INCIDENT — \"My Phone Says Connected\"**\n\nA new phone joins the home Wi-Fi. Wi-Fi shows connected, but the "
        "Internet doesn't work. The phone's IP is `169.254.73.21`, no gateway, no DNS."
    )
    st.caption("Investigate using any of the tools below, in any order, before submitting a diagnosis.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"dhcpfail_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "log":
                for line in scenario["log"]:
                    st.code(line, language=None)
            elif tool_id == "server":
                st.code(scenario["server_status"], language=None)
            elif tool_id == "pool":
                st.code(scenario["pool_status"], language=None)
            elif tool_id == "relay":
                st.code(scenario["relay_status"], language=None)
        st.caption(f"Inspected so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(state, scenario)
        if st.button("🔄 New Scenario", key=f"dhcpfail_{instance_id}_{state['attempt']}_new"):
            st.session_state["dhcp_failure_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    key = f"dhcpfail_{instance_id}_{state['attempt']}"
    selected_label = st.radio("Diagnosis", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=80)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({"submitted": True, "selected_category": selected_category, "correct": selected_category == scenario["category"], "fix": fix})
        st.rerun()


def _render_result(state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the actual cause was **{CATEGORY_LABELS[scenario['category']]}**.")

    st.markdown("**Evidence**")
    for observation, supports in scenario["evidence"]:
        st.markdown(f"{'✓' if supports else '○'} {observation}")

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("With the fix applied: Client → DHCP Discover → Server → DHCP Offer → Client → DHCP Request → Server → DHCP ACK → Client fully configured.")