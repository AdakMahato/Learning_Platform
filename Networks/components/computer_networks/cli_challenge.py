"""Diagnostic Mode challenge: command-line-only fault diagnosis.

Presents one randomly-chosen network-fault scenario at a time, entirely
through components.computer_networks.cli_terminal - there is no GUI shortcut here, every
piece of evidence has to be gathered by actually typing commands. Mirrors
the architecture of this platform's other diagnostic challenges
(components.computer_networks.diagnostic_challenge, components.computer_networks.website_diagnostic_challenge,
components.computer_networks.game_diagnostic_challenge, components.computer_networks.routing_diagnostic_challenge,
components.computer_networks.dhcp_failure_lab) closely, adapted for CLI-only investigation:
scenario bank with genuinely distinct root causes, free investigation
order, transparent scoring, and detailed evidence-based feedback.

    Sandbox
          v
    Scenario bank (this module) - each scenario is a components.computer_networks.cli_commands
    state_overrides dict (device_config / routing_table / dns_zone /
    arp_cache / network_faults), reusing the exact same override
    mechanism any other caller of components.computer_networks.cli_terminal could use
          v
    components.computer_networks.cli_terminal - the actual terminal UI and command
    execution, completely unaware this is a "challenge" rather than a
    free-exploration session
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import cli_commands, cli_terminal

CATEGORIES: tuple[str, ...] = (
    "dhcp_failure", "wrong_gateway", "dns_unreachable", "missing_route", "arp_failure",
)

CATEGORY_LABELS: dict[str, str] = {
    "dhcp_failure": "DHCP failure (device fell back to a link-local/APIPA address)",
    "wrong_gateway": "Incorrect default gateway configured",
    "dns_unreachable": "DNS server unreachable",
    "missing_route": "Missing route to the destination network",
    "arp_failure": "Local ARP resolution failure",
}

# Which command is most directly diagnostic for each category - used for
# the "used a relevant tool" score bonus, mirroring the same scoring
# pattern this platform's other diagnostic challenges already use.
_KEY_COMMAND: dict[str, str] = {
    "dhcp_failure": "ipconfig",
    "wrong_gateway": "route",
    "dns_unreachable": "nslookup",
    "missing_route": "route",
    "arp_failure": "arp",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "dhcp_failure": (
        "APIPA / link-local addressing",
        "A 169.254.x.x address with no gateway or DNS is exactly what a device falls back to when "
        "normal DHCP-based configuration fails - it's a strong troubleshooting clue visible directly "
        "in `ipconfig`, not something that needs guessing.",
    ),
    "wrong_gateway": (
        "The routing table can look fine while still being wrong",
        "`route print` can show a default route pointing at a next hop that simply doesn't exist "
        "as a real device on the network - `ping`ing that exact address directly confirms it, "
        "rather than assuming the configuration is correct just because it's present.",
    ),
    "dns_unreachable": (
        "Connectivity and name resolution are separate failures",
        "`ping` succeeding while `nslookup` times out is a specific, diagnosable pattern: the "
        "network path itself works, but the configured DNS server specifically isn't answering.",
    ),
    "missing_route": (
        "A route has to exist for a destination to be reachable at all",
        "`route print` showing no entry that covers a destination - and no default route either - "
        "means there's genuinely no path this device even knows to try, regardless of whether the "
        "destination itself is up.",
    ),
    "arp_failure": (
        "IP reachability doesn't guarantee working local delivery",
        "`arp -a` showing no entry (or a missing one) for a local device explains a `ping` failure "
        "that a working IP configuration alone wouldn't predict - address resolution is a distinct "
        "step from having a correct IP address.",
    ),
}


def _dhcp_failure_scenario() -> dict[str, Any]:
    return {
        "device_config": {"hostname": "student-laptop", "ip": "169.254.83.12", "prefix": "16", "gateway": "", "dns": "", "mac": "AA:BB:CC:11:22:33"},
        "routing_table": [("169.254.0.0", 16, "connected", "eth0")],
    }


def _wrong_gateway_scenario() -> dict[str, Any]:
    return {
        "device_config": {**cli_commands.DEVICE_CONFIG, "gateway": "192.168.1.254"},
        "routing_table": [
            ("192.168.1.0", 24, "connected", "eth0"),
            ("0.0.0.0", 0, "192.168.1.254", "eth0"),
        ],
        "network_faults": {"router_ip_override": "192.168.1.1"},
    }


def _dns_unreachable_scenario() -> dict[str, Any]:
    return {"dns_unreachable": True}


def _missing_route_scenario() -> dict[str, Any]:
    return {
        "routing_table": [("192.168.1.0", 24, "connected", "eth0")],  # no default route at all
        "network_faults": {"fail_links": [("router", "server")]},
    }


def _arp_failure_scenario() -> dict[str, Any]:
    return {
        "arp_cache": [],
        "network_faults": {"fail_links": [("laptop", "router")]},
    }


SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "dhcp_failure", "category": "dhcp_failure",
        "incident": "A student's laptop shows Wi-Fi connected, but nothing loads - no websites, nothing.",
        "overrides": _dhcp_failure_scenario(),
        "evidence": (("`ipconfig` shows a 169.254.x.x address with no gateway or DNS", True), ("This is the classic signature of a failed DHCP configuration", True)),
    },
    {
        "id": "wrong_gateway", "category": "wrong_gateway",
        "incident": "A device has a valid-looking IP address, but can't reach anything outside its own local network.",
        "overrides": _wrong_gateway_scenario(),
        "evidence": (("`ipconfig` shows a real, correctly-formatted IP address and gateway", False), ("`ping`ing the configured gateway directly times out - no such device responds", True), ("The real router, at a different address, is reachable", True)),
    },
    {
        "id": "dns_unreachable", "category": "dns_unreachable",
        "incident": "A user reports \"the internet is down,\" but says they can still use some apps that don't need a website name.",
        "overrides": _dns_unreachable_scenario(),
        "evidence": (("`ping` to a known IP address succeeds normally", True), ("`nslookup` to any domain times out completely", True), ("Basic IP connectivity is unaffected - the failure is specific to name resolution", True)),
    },
    {
        "id": "missing_route", "category": "missing_route",
        "incident": "A device can reach everything on its own local network, but nothing beyond it.",
        "overrides": _missing_route_scenario(),
        "evidence": (("`route print` shows only the local connected network - no default route at all", True), ("There is genuinely no route this device could use to reach anything remote", True)),
    },
    {
        "id": "arp_failure", "category": "arp_failure",
        "incident": "A device has correct IP configuration, but can't even reach another device on the same local network.",
        "overrides": _arp_failure_scenario(),
        "evidence": (("`ipconfig` shows completely valid local addressing", False), ("`ping` to a local address fails", True), ("`arp -a` shows no entries at all - address resolution isn't working on this link", True)),
    },
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

_HINTS: dict[str, list[str]] = {
    "dhcp_failure": [
        "Start with the same command you'd use to check any device's own configuration.",
        "Look closely at the IP address range shown - does it look like a normal, DHCP-assigned address?",
        "A 169.254.x.x address with no gateway or DNS is the signature of a DHCP configuration failure.",
    ],
    "wrong_gateway": [
        "Check the device's own configuration first, then compare it against the routing table.",
        "Try pinging the gateway address directly - does anything actually respond?",
        "The configured gateway and the real router's address might not be the same thing here.",
    ],
    "dns_unreachable": [
        "Try testing basic connectivity first, separately from anything involving a domain name.",
        "Compare a plain `ping` to a known IP address against an `nslookup` for any domain.",
        "If ping works but nslookup doesn't, the failure is specific to DNS, not general connectivity.",
    ],
    "missing_route": [
        "Check what the device can and can't currently reach.",
        "Look at the full routing table - what's actually listed there?",
        "Is there a default route at all? What happens to traffic with no more specific match if there isn't one?",
    ],
    "arp_failure": [
        "Confirm the device's own IP configuration is actually fine first.",
        "Try pinging another device on the same local network specifically.",
        "Check what the device currently knows about other local devices' hardware addresses.",
    ],
}


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("cli_challenge_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("cli_challenge_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {
        "scenario_id": scenario["id"], "attempt": counters[instance_id],
        "hints_used": 0, "submitted": False, "practice_mode": None,
    }


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("cli_challenge_instances", {}).get(instance_id)
    return bool(state and state["submitted"])


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.markdown("#### 🕵️ Diagnostic Mode Challenge")

    if state["practice_mode"] is None:
        _render_mode_selection(instance_id, state)
        return

    mode_label = "🎓 Practice Mode" if state["practice_mode"] else "🏆 Challenge Mode"
    st.caption(mode_label)
    st.info(f"**INCIDENT**\n\n{scenario['incident']}")
    st.caption("Investigate entirely through the terminal below - there's no GUI shortcut for this one.")

    terminal_instance_id = f"{instance_id}_{state['attempt']}_terminal"
    cli_terminal.render({
        "instance_id": terminal_instance_id,
        "state_overrides": scenario["overrides"],
        "intro": "Type commands to investigate - try 'help' if you're not sure where to start.",
        "show_hints": state["practice_mode"],
    })

    st.divider()
    _render_hints(instance_id, state, scenario)
    st.divider()

    if state["submitted"]:
        _render_result(instance_id, state, scenario, terminal_instance_id)
        if st.button("🔄 New Scenario", key=f"cli_challenge_{instance_id}_{state['attempt']}_new"):
            st.session_state["cli_challenge_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    _render_diagnosis_form(instance_id, state, scenario, terminal_instance_id)


def _render_mode_selection(instance_id: str, state: dict[str, Any]) -> None:
    guidance_panel.render_task_intro(
        "Choose how you'd like to approach this challenge.",
        why="Practice Mode keeps hints and starter suggestions visible while you get comfortable; "
            "Challenge Mode hides them and scores hint usage - pick whichever fits what you want "
            "out of this attempt.",
    )
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.markdown("**🎓 Practice Mode**")
            st.caption("Starter command suggestions stay visible. Hints don't affect scoring.")
            if st.button("Start in Practice Mode", key=f"cli_challenge_{instance_id}_practice"):
                state["practice_mode"] = True
                st.rerun()
    with col2:
        with st.container(border=True):
            st.markdown("**🏆 Challenge Mode**")
            st.caption("No starter suggestions. Each hint used costs points.")
            if st.button("Start in Challenge Mode", key=f"cli_challenge_{instance_id}_challenge"):
                state["practice_mode"] = False
                st.rerun()


def _render_hints(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    hints = _HINTS[scenario["category"]]
    st.markdown("###### 💡 Hints")
    if state["hints_used"] > 0:
        for hint in hints[: state["hints_used"]]:
            st.caption(f"💡 {hint}")
    if state["hints_used"] < len(hints) and not state["submitted"]:
        label = f"Show hint {state['hints_used'] + 1} of {len(hints)}"
        if not state["practice_mode"]:
            label += " (−10 points)"
        if st.button(label, key=f"cli_challenge_{instance_id}_{state['attempt']}_hint"):
            state["hints_used"] += 1
            st.rerun()


def _render_diagnosis_form(instance_id: str, state: dict[str, Any], scenario: dict[str, Any], terminal_instance_id: str) -> None:
    terminal_state = st.session_state.get("cli_terminal_instances", {}).get(terminal_instance_id, {})
    if not terminal_state.get("history"):
        st.caption("Run at least one command in the terminal above before submitting a diagnosis.")
        return

    key = f"cli_challenge_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=80)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({"submitted": True, "selected_category": selected_category, "correct": selected_category == scenario["category"], "fix": fix})
        st.rerun()


def _score(scenario: dict[str, Any], correct: bool, hints_used: int, practice_mode: bool, commands_used: set[str]) -> tuple[int, list[str]]:
    breakdown: list[str] = []
    score = 0
    if correct:
        score += 100
        breakdown.append("+100 - correct diagnosis")
    else:
        breakdown.append("+0 - diagnosis was not correct")

    key_command = _KEY_COMMAND[scenario["category"]]
    if key_command in commands_used:
        score += 20
        breakdown.append(f"+20 - used a directly relevant command ('{key_command}')")

    if not practice_mode:
        if hints_used:
            penalty = 10 * hints_used
            score -= penalty
            breakdown.append(f"-{penalty} - {hints_used} hint(s) used")
        extra_commands = max(0, len(commands_used) - 5)
        if extra_commands:
            penalty = 5 * extra_commands
            score -= penalty
            breakdown.append(f"-{penalty} - broad, unfocused investigation ({len(commands_used)} distinct commands)")
    else:
        breakdown.append("Practice Mode - hints and command count don't affect scoring")

    return score, breakdown


def _render_result(instance_id: str, state: dict[str, Any], scenario: dict[str, Any], terminal_instance_id: str) -> None:
    terminal_state = st.session_state.get("cli_terminal_instances", {}).get(terminal_instance_id, {})
    commands_used = {cli_commands.parse_command(line)[0] for line in terminal_state.get("history", [])}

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

    st.markdown("**Score**")
    score, breakdown = _score(scenario, state["correct"], state["hints_used"], state["practice_mode"], commands_used)
    for line in breakdown:
        st.caption(line)
    st.markdown(f"Total: **{score}**")
    st.caption(f"Commands used: {', '.join(sorted(commands_used)) if commands_used else '(none)'}")