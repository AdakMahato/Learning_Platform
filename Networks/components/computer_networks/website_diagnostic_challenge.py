"""Reusable website-request diagnostic challenge (Mission 2's final test).

Presents one randomly-chosen fault scenario at a time from a small bank,
gives the student free-choice access to the same six investigation tools
regardless of which fault they got, and only accepts a diagnosis after some
investigation has happened. Built entirely on existing components - it
never builds a NetworkModel, packet, DNS zone, TCP handshake, or HTTP
response itself:

    Mission / Sandbox
          v
    Website diagnostic challenge (this module) - owns scenario bank,
    tool-usage tracking, diagnosis state, and scoring
          v
    network_graph / dns_explorer / tcp_simulator / tls_visualizer /
    http_explorer / url_explorer - whichever existing tool the student
    picks, called directly (matching the same "avoid a circular import
    with visualization_registry" pattern already used by
    components.computer_networks.diagnostic_challenge)

This mirrors components.computer_networks.diagnostic_challenge's architecture and design
choices closely (same reasons for not reusing the Mission Engine's
"variants" mechanism, same free-tool-order philosophy, same transparent
scoring model) but is a distinct module because the tool set, scenario
bank, and category list are entirely different - Mission 1's fault bank is
about local/IP-layer troubleshooting, this one is about the web-request
journey (DNS -> TCP -> TLS -> HTTP).

Every value shown (IPs, DNS records, TCP/TLS/HTTP outcomes) is part of a
small built-in educational scenario bank - none of it is a real request.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components.computer_networks import dns_explorer, http_explorer, network_graph, tcp_simulator, tls_visualizer, url_explorer

# --- Scenario bank ---------------------------------------------------------

_HEALTHY_NETWORK: dict[str, Any] = {
    "nodes": [
        {"id": "client", "type": "host", "label": "Laptop", "ip": "192.168.1.42", "mac": "AA:BB:CC:11:22:33"},
        {"id": "router", "type": "router", "label": "Router", "ip": "192.168.1.1", "mac": "AA:BB:CC:00:00:FF"},
        {"id": "server", "type": "server", "label": "Web Server", "ip": "203.0.113.10", "mac": "AA:BB:CC:00:00:50"},
    ],
    "links": [
        {"source": "client", "target": "router", "type": "ethernet"},
        {"source": "router", "target": "server", "type": "wan"},
    ],
}

_BROKEN_PATH_NETWORK: dict[str, Any] = {
    "nodes": [
        {"id": "client", "type": "host", "label": "Laptop", "ip": "192.168.1.42", "mac": "AA:BB:CC:11:22:33"},
        {"id": "router", "type": "router", "label": "Router", "ip": "192.168.1.1", "mac": "AA:BB:CC:00:00:FF",
         "status": "failed"},
        {"id": "server", "type": "server", "label": "Web Server", "ip": "203.0.113.10", "mac": "AA:BB:CC:00:00:50"},
    ],
    "links": [
        {"source": "client", "target": "router", "type": "ethernet"},
        {"source": "router", "target": "server", "type": "wan"},
    ],
}

_URL = "https://www.example.com/products?id=42"

# Fixed, ordered list of possible diagnoses - always shown in full,
# regardless of the active scenario, so the option list itself never leaks
# which fault is active.
CATEGORIES: tuple[str, ...] = (
    "dns_failure",
    "network_path_failure",
    "http_404",
    "http_500",
    "http_redirect",
)

CATEGORY_LABELS: dict[str, str] = {
    "dns_failure": "DNS resolution failure",
    "network_path_failure": "Broken network path (TCP connection can't be established)",
    "http_404": "Requested resource doesn't exist (404)",
    "http_500": "Server-side error (500)",
    "http_redirect": "Resource has moved (redirect) - not actually a failure",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "dns_failure": (
        "DNS failure modes",
        "As in Mission 1, a resolver can fail to get an answer from the authoritative server for a "
        "domain. Without a resolved IP address, nothing downstream - TCP, TLS, HTTP - can even begin.",
    ),
    "network_path_failure": (
        "Local vs. remote communication",
        "DNS resolving successfully only proves the name lookup worked - it says nothing about whether "
        "the path to that IP address is actually up. A broken link or failed device along the route "
        "prevents the TCP handshake from ever completing, even with a perfectly good IP address in hand.",
    ),
    "http_404": (
        "HTTP status codes",
        "TCP, TLS, and even the HTTP request itself can all succeed, and the server can still report "
        "that the specific resource requested doesn't exist. That's a world away from a connectivity "
        "problem - the server is reachable and responding.",
    ),
    "http_500": (
        "HTTP status codes",
        "A 500 means the server received the request just fine but hit a problem trying to fulfill it. "
        "From the network's point of view, everything worked - the failure is inside the application "
        "the server is running.",
    ),
    "http_redirect": (
        "HTTP redirects",
        "A 301/302 isn't a failure at all - it's the server telling the browser the resource lives "
        "somewhere else now. A browser automatically makes a second request to the new location; a "
        "student diagnosing this should recognize normal behavior rather than treating it as broken.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "dns_failure",
        "category": "dns_failure",
        "incident": "A user reports that www.example.com won't load. The browser sits and eventually gives up.",
        "key_tool": "dns",
        "network": _HEALTHY_NETWORK,
        "dns_simulate_mode": "Authoritative server unavailable",
        "http_path": "/products",
        "evidence": (
            ("The URL itself is well-formed", False),
            ("DNS resolution never completes - the authoritative server doesn't respond", True),
            ("Without a resolved IP address, no TCP connection can even be attempted", True),
        ),
    },
    {
        "id": "network_path_failure",
        "category": "network_path_failure",
        "incident": "A user reports that a website is not loading. DNS succeeds, but the browser receives no response at all.",
        "key_tool": "tcp",
        "network": _BROKEN_PATH_NETWORK,
        "dns_simulate_mode": "Normal",
        "http_path": "/products",
        "evidence": (
            ("DNS resolves www.example.com to a valid IP address", False),
            ("The Network Graph shows the router between the client and server has failed", True),
            ("The TCP handshake sends a SYN but never receives a SYN-ACK", True),
        ),
    },
    {
        "id": "http_404",
        "category": "http_404",
        "incident": "A user reports a broken link on the site - the page shows an error instead of content.",
        "key_tool": "http",
        "network": _HEALTHY_NETWORK,
        "dns_simulate_mode": "Normal",
        "http_path": "/missing.html",
        "evidence": (
            ("DNS, TCP, and TLS all complete normally", False),
            ("The HTTP request reaches the server successfully", False),
            ("The server responds with 404 Not Found - the specific resource doesn't exist", True),
        ),
    },
    {
        "id": "http_500",
        "category": "http_500",
        "incident": "A user reports that a specific page on the site shows an error, while the rest of the site works fine.",
        "key_tool": "http",
        "network": _HEALTHY_NETWORK,
        "dns_simulate_mode": "Normal",
        "http_path": "/error",
        "evidence": (
            ("DNS, TCP, and TLS all complete normally", False),
            ("The HTTP request reaches the server successfully", False),
            ("The server responds with 500 Internal Server Error - it broke while handling the request", True),
        ),
    },
    {
        "id": "http_redirect",
        "category": "http_redirect",
        "incident": "A user reports that an old bookmarked link seems to behave strangely - it doesn't show an error, but also doesn't look right at first.",
        "key_tool": "http",
        "network": _HEALTHY_NETWORK,
        "dns_simulate_mode": "Normal",
        "http_path": "/old",
        "evidence": (
            ("DNS, TCP, and TLS all complete normally", False),
            ("The server responds with 301 Moved Permanently, pointing at /new", True),
            ("The browser automatically follows the redirect and successfully loads /new", False),
        ),
    },
)

_SCENARIOS_BY_ID = {scenario["id"]: scenario for scenario in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("url", "🔗 URL Explorer"),
    ("network_graph", "🗺️ Network Graph"),
    ("dns", "🔍 DNS"),
    ("tcp", "🤝 TCP"),
    ("tls", "🔒 TLS/HTTPS"),
    ("http", "🌐 HTTP"),
)
_TOOL_LABELS = dict(TOOLS)
_PLACEHOLDER_TOOL = "— Select a tool —"


# --- State (pure logic, no Streamlit) --------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("website_diagnostic_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    """Start a fresh attempt: a new random scenario and a new attempt number.

    The attempt number is folded into every widget key and embedded-tool
    instance_id for this attempt (see _render_tool_selector), so a "New
    Scenario" click can never inherit a stale tool selection or a stale
    DNS/TCP/TLS/HTTP sub-instance - including the edge case where the
    random pick happens to repeat the same scenario as before.
    """
    counters = st.session_state.setdefault("website_diagnostic_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    return {
        "scenario_id": random.choice(SCENARIOS)["id"],
        "tools_used": set(),
        "submitted": False,
        "selected_category": None,
        "correct": None,
        "score": None,
        "score_breakdown": None,
        "attempt": counters[instance_id],
    }


def _compute_score(
    scenario: dict[str, Any], tools_used: set[str], selected_category: str,
) -> tuple[int, list[str]]:
    """Return (score, breakdown_lines). Mirrors the same transparent point
    model as components.computer_networks.diagnostic_challenge, shown to the student rather
    than a hidden number.
    """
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

    extra_tools = max(0, len(tools_used) - 4)
    if extra_tools:
        penalty = 5 * extra_tools
        score -= penalty
        breakdown.append(f"-{penalty} - broad, unfocused exploration ({len(tools_used)} tools checked)")

    return score, breakdown


def is_complete(instance_id: str) -> bool:
    """Whether this instance has a submitted diagnosis. Used by the Mission
    Engine to gate stage progression.
    """
    state = st.session_state.get("website_diagnostic_instances", {}).get(instance_id)
    return bool(state and state["submitted"])


# --- Rendering ----------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the website-request diagnostic challenge.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.markdown("#### 🕵️ Diagnose the Website Request")
    st.info(scenario["incident"])
    st.caption(
        "Use any of the tools below, in any order, to gather evidence before diagnosing. "
        "All six tools are always available, regardless of what's actually wrong."
    )

    _render_tool_selector(instance_id, state, scenario)
    st.divider()
    _render_diagnosis_panel(instance_id, state, scenario)


def _render_tool_selector(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🔧 Investigation")
    options = [_PLACEHOLDER_TOOL] + [label for _, label in TOOLS]
    chosen_label = st.selectbox(
        "Choose a tool to use", options, key=f"webdiag_{instance_id}_{state['attempt']}_tool_select"
    )

    if chosen_label == _PLACEHOLDER_TOOL:
        st.caption("Pick a tool above to start gathering evidence.")
        return

    tool_id = next(tid for tid, label in TOOLS if label == chosen_label)
    state["tools_used"].add(tool_id)

    tool_instance_id = f"{instance_id}_{state['attempt']}_{tool_id}"
    with st.container(border=True):
        if tool_id == "url":
            url_explorer.render({"instance_id": tool_instance_id, "url": _URL})
        elif tool_id == "network_graph":
            network_graph.render({**scenario["network"], "instance_id": tool_instance_id, "guided": True})
        elif tool_id == "dns":
            dns_explorer.render({
                "instance_id": tool_instance_id,
                "domain": "www.example.com",
                "record_type": "A",
                "simulate_mode": scenario["dns_simulate_mode"],
            })
        elif tool_id == "tcp":
            tcp_simulator.render({
                "instance_id": tool_instance_id,
                "source": "client",
                "destination": "server",
                "network": scenario["network"],
                "client_port": "53124",
            })
        elif tool_id == "tls":
            tls_visualizer.render({
                "instance_id": tool_instance_id,
                "source": "client",
                "destination": "server",
                "network": scenario["network"],
                "domain": "www.example.com",
            })
        elif tool_id == "http":
            http_explorer.render({
                "instance_id": tool_instance_id,
                "host": "www.example.com",
                "path": scenario["http_path"],
                "query": "?id=42" if scenario["http_path"] == "/products" else "",
            })

    st.caption(f"Tools checked so far: {', '.join(_TOOL_LABELS[t] for t in sorted(state['tools_used']))}")


def _render_diagnosis_panel(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🩺 Submit a Diagnosis")

    if state["submitted"]:
        _render_result(state, scenario)
        if st.button("🔄 New Scenario", key=f"webdiag_{instance_id}_{state['attempt']}_new_scenario"):
            st.session_state["website_diagnostic_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["tools_used"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"webdiag_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diagnosis_choice")

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        score, breakdown = _compute_score(scenario, state["tools_used"], selected_category)
        state["submitted"] = True
        state["selected_category"] = selected_category
        state["correct"] = selected_category == scenario["category"]
        state["score"] = score
        state["score_breakdown"] = breakdown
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
    for observation, is_problem in scenario["evidence"]:
        marker = "✗" if is_problem else "✓"
        st.markdown(f"{marker} {observation}")

    st.markdown("**Concept review**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    st.markdown("**Score**")
    for line in state["score_breakdown"]:
        st.caption(line)
    st.markdown(f"Total: **{state['score']}**")