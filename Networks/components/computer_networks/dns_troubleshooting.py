"""DNS troubleshooting: workflow, CLI nslookup workshop, guided incidents, final synthesis + challenge.

Mirrors the architecture of this platform's other diagnostic challenges.
Reuses components.computer_networks.cli_terminal directly for the nslookup workshop (no
second terminal built) and components.computer_networks.dns_model for classification logic.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import cli_terminal
from components.computer_networks.dns_model import classify_dns_response, diagnose_connectivity_layer

_WORKFLOW_STEPS = [
    "Is the host configured with a DNS resolver?", "Can the host reach the resolver?",
    "Does the resolver respond?", "Does the name exist?", "What record type is being requested?",
    "Is the answer cached?", "What does TTL indicate?", "Is the answer authoritative?",
    "Is there a routing/firewall problem?", "Is the result NXDOMAIN?", "Is it SERVFAIL?",
    "Is there a timeout?", "Could DNSSEC validation be involved?", "Is the problem internal/split DNS?",
]

CATEGORIES: tuple[str, ...] = ("resolver_unreachable", "nxdomain", "wrong_record", "stale_cache", "firewall_blocks_dns", "routing_not_dns")

CATEGORY_LABELS: dict[str, str] = {
    "resolver_unreachable": "The DNS resolver itself is unreachable (timeout)",
    "nxdomain": "The domain genuinely doesn't exist (NXDOMAIN)",
    "wrong_record": "DNS resolves, but returns the wrong address",
    "stale_cache": "The resolver is serving a stale cached answer",
    "firewall_blocks_dns": "A firewall is blocking DNS traffic itself",
    "routing_not_dns": "DNS works correctly - the actual problem is routing, not DNS",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "resolver_unreachable": ("Timeout", "The client can't even reach its configured resolver - nothing downstream (records, cache, TTL) can be diagnosed until this connectivity itself is restored."),
    "nxdomain": ("NXDOMAIN", "The authoritative server responded - it just says the name doesn't exist. This is a valid, complete answer, not a communication failure."),
    "wrong_record": ("Incorrect record, correct DNS", "DNS is functioning exactly as designed - it's returning precisely what's configured, and what's configured happens to be wrong."),
    "stale_cache": ("TTL and caching", "The authoritative record changed, but the resolver's cached answer is still within its TTL - exactly the 'why didn't my change take effect' scenario from earlier."),
    "firewall_blocks_dns": ("DNS transport blocked", "DNS traffic (UDP or TCP port 53) is being blocked at the network level - this looks like a DNS failure but the actual cause is a firewall policy."),
    "routing_not_dns": ("DNS vs. connectivity", "DNS resolved correctly and returned a valid answer - the real problem is that the resolved IP address itself isn't reachable, a routing issue, not a DNS issue."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "resolver_unreachable", "category": "resolver_unreachable", "record_exists": True, "resolver_reachable": False, "upstream_failure": False, "dns_works": False, "ip_reachable": True, "service_port_open": True, "cache_stale": False, "firewall_blocks": False},
    {"id": "nxdomain", "category": "nxdomain", "record_exists": False, "resolver_reachable": True, "upstream_failure": False, "dns_works": True, "ip_reachable": True, "service_port_open": True, "cache_stale": False, "firewall_blocks": False},
    {"id": "wrong_record", "category": "wrong_record", "record_exists": True, "resolver_reachable": True, "upstream_failure": False, "dns_works": True, "ip_reachable": True, "service_port_open": True, "cache_stale": False, "firewall_blocks": False, "wrong_ip": True},
    {"id": "stale_cache", "category": "stale_cache", "record_exists": True, "resolver_reachable": True, "upstream_failure": False, "dns_works": True, "ip_reachable": True, "service_port_open": True, "cache_stale": True, "firewall_blocks": False},
    {"id": "firewall_blocks_dns", "category": "firewall_blocks_dns", "record_exists": True, "resolver_reachable": False, "upstream_failure": False, "dns_works": False, "ip_reachable": True, "service_port_open": True, "cache_stale": False, "firewall_blocks": True},
    {"id": "routing_not_dns", "category": "routing_not_dns", "record_exists": True, "resolver_reachable": True, "upstream_failure": False, "dns_works": True, "ip_reachable": False, "service_port_open": True, "cache_stale": False, "firewall_blocks": False},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("dns_status", "🔍 DNS Resolution Status"), ("cache", "💾 Cache State"),
    ("connectivity", "🌐 IP Connectivity"), ("firewall", "🛡️ Firewall Status"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "workflow")
    if section == "workflow":
        _render_workflow(instance_id)
    elif section == "nslookup_workshop":
        _render_nslookup_workshop(instance_id)
    elif section.startswith("guided_incident_"):
        _render_guided_incident(instance_id, section)
    elif section == "final_synthesis":
        _render_final_synthesis(instance_id)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown dns_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("dns_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("dns_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("dns_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 DNS Troubleshooting Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="DNS problems can look similar on the surface but have genuinely different causes.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Practice with the actual diagnostic tool: nslookup, reusing the CLI you already know.")


# --- Section: nslookup Workshop (reuses cli_terminal directly) ----------


def _render_nslookup_workshop(instance_id: str) -> None:
    st.markdown("#### 💻 nslookup Workshop")
    cli_terminal.render({
        "instance_id": f"dns_ts_{instance_id}_nslookup",
        "intro": "Type `nslookup example.com` to look up the A record, then try `nslookup mail.example.com` for a name that doesn't exist.",
        "why": "nslookup is the standard tool for directly querying DNS - exactly what you'd reach for during a real incident.",
        "look_for": "How the output differs between a name that resolves and one that doesn't.",
        "state_overrides": {"dns_zone": {"example.com": "93.184.216.34", "www.example.com": "93.184.216.34"}},
    })
    _mark_viewed(instance_id)
    guidance_panel.render_next_step("Apply this tool to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_unreachable": "resolver_unreachable", "guided_incident_nxdomain": "nxdomain",
    "guided_incident_wrong_record": "wrong_record", "guided_incident_stale": "stale_cache",
}


def _render_guided_incident(instance_id: str, section: str) -> None:
    category = _GUIDED_INCIDENTS[section]
    scenario = _SCENARIOS_BY_ID[category]
    st.markdown(f"#### 🔎 Guided Incident: {CATEGORY_LABELS[category]}")
    guidance_panel.render_task_intro(
        "Walk through the evidence for this specific incident.",
        why="Seeing exactly how each cause surfaces prepares you for the final challenge, where nothing will be labeled.",
    )
    _mark_viewed(instance_id)

    classification = classify_dns_response(scenario["record_exists"], scenario["resolver_reachable"], scenario["upstream_failure"])
    with st.expander("🔧 Check DNS resolution status"):
        st.code(f"nslookup result: {classification.upper()}", language=None)

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the final synthesis once you've seen enough.")


# --- Final Synthesis (guided, not a challenge) ---------------------------


def _render_final_synthesis(instance_id: str) -> None:
    st.markdown("#### 🌐 Trace This Website")
    guidance_panel.render_task_intro(
        "Step through a complete lookup of www.example.com one more time, naming every piece as you go.",
        why="This is the synthesis moment - every concept from this Workshop, working together on one real lookup.",
    )
    _mark_viewed(instance_id)

    steps = [
        "Identify the name being queried: www.example.com",
        "Determine the configured resolver (learned via DHCP)",
        "Check local cache - miss, so resolution is required",
        "Client asks the resolver recursively",
        "Resolver walks root → TLD → authoritative iteratively",
        "Identify the record type: A",
        "Inspect the answer: 93.184.216.34",
        "Determine the TTL: 300 seconds",
        "Resolver caches the answer for that TTL",
        "Explain the returned IP: this is what the application will actually connect to",
        "Trace the next step: TCP handshake, then TLS, then HTTP/HTTPS to 93.184.216.34:443",
    ]
    step_index = st.session_state.get(f"dns_ts_{instance_id}_synth_step", 0)
    if st.button("▶ Next step", key=f"dns_ts_{instance_id}_synth_next", disabled=step_index >= len(steps)):
        st.session_state[f"dns_ts_{instance_id}_synth_step"] = step_index + 1
        st.rerun()
    for i, step in enumerate(steps[:step_index]):
        st.markdown(f"**{i + 1}.** {step}")

    if step_index >= len(steps):
        st.success("DNS does not transmit the webpage itself - it helps the client learn where to connect. The actual content arrives over the TCP/TLS/HTTP connection that follows.")

    guidance_panel.render_next_step("Take on one final challenge with reduced guidance: is DNS actually the problem?")


# --- Final Challenge -------------------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dns_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("dns_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Is DNS the Problem?")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nThe website isn't loading. Investigate DNS resolution status, cache state, IP connectivity, and firewall status - in any order - before determining whether DNS is actually the problem.")
    st.caption("It might not be DNS at all.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"dns_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "dns_status":
                classification = classify_dns_response(scenario["record_exists"], scenario["resolver_reachable"], scenario["upstream_failure"])
                st.code(f"nslookup result: {classification.upper()}" + (" (wrong address returned)" if scenario.get("wrong_ip") else ""), language=None)
            elif tool_id == "cache":
                st.markdown("Cache state: " + ("⚠️ Stale entry still within TTL" if scenario["cache_stale"] else "Normal"))
            elif tool_id == "connectivity":
                result = diagnose_connectivity_layer(scenario["dns_works"], scenario["ip_reachable"], scenario["service_port_open"])
                st.error(f"Layer: {result['layer']}") if result["layer"] else st.success("All layers reachable.")
            elif tool_id == "firewall":
                st.markdown("Firewall: " + ("⚠️ Blocking DNS traffic (UDP/TCP 53)" if scenario["firewall_blocks"] else "Not blocking DNS"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"dns_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["dns_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"dns_ts_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=70)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({"submitted": True, "selected_category": selected_category, "correct": selected_category == scenario["category"], "fix": fix})
        st.rerun()


def _render_result(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the actual cause was **{CATEGORY_LABELS[scenario['category']]}**.")

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("Replaying the lookup after the fix should show a correct, consistent answer across DNS status, cache, connectivity, and firewall checks.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "nslookup_workshop": _render_nslookup_workshop, "final_synthesis": _render_final_synthesis, "final_challenge": _render_final_challenge}