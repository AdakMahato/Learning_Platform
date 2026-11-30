"""Firewall and load-balancer traffic demonstrations.

Two small, related "send some traffic and observe what a device does with
it" demos, kept in one module because they share the same shape (a list of
traffic items, a device policy, a resulting outcome per item) even though
the policies themselves are unrelated. Neither needs NetworkX/Plotly - a
firewall rule table and a round-robin counter are both simple enough for
plain Streamlit state.
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def render(config: dict[str, Any] | None = None) -> None:
    """Render a traffic demo.

    config:
        instance_id: namespaces state (default "default").
        mode: "firewall" or "load_balancer" (required).
        traffic_types: for mode="firewall", list of {"id","label","default_allowed"}.
        servers: for mode="load_balancer", list of {"id","label"} (default 3 generic servers).
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "firewall")

    if mode == "load_balancer":
        _render_load_balancer(instance_id, config.get("servers"))
    else:
        _render_firewall(instance_id, config.get("traffic_types"))


# --- Firewall --------------------------------------------------------------


def _default_traffic_types() -> list[dict[str, Any]]:
    return [
        {"id": "web", "label": "Web traffic (HTTPS)", "default_allowed": True},
        {"id": "email", "label": "Email traffic", "default_allowed": True},
        {"id": "unsolicited_inbound", "label": "Unsolicited inbound connection", "default_allowed": False},
        {"id": "file_share", "label": "Unknown file-sharing traffic", "default_allowed": False},
    ]


def _render_firewall(instance_id: str, traffic_types: list[dict[str, Any]] | None) -> None:
    traffic_types = traffic_types or _default_traffic_types()
    st.markdown("#### 🔥 Firewall demo")
    st.caption("Toggle each rule, then send test traffic to see what gets through.")

    rules = st.session_state.setdefault(f"firewall_{instance_id}_rules", {
        t["id"]: t["default_allowed"] for t in traffic_types
    })

    for traffic in traffic_types:
        rules[traffic["id"]] = st.toggle(
            traffic["label"], value=rules.get(traffic["id"], traffic["default_allowed"]),
            key=f"firewall_{instance_id}_{traffic['id']}_toggle",
        )

    st.divider()
    if st.button("📨 Send test traffic", key=f"firewall_{instance_id}_send"):
        st.session_state[f"firewall_{instance_id}_results"] = [
            {"label": t["label"], "allowed": rules[t["id"]]} for t in traffic_types
        ]
        st.rerun()

    results = st.session_state.get(f"firewall_{instance_id}_results")
    if not results:
        return

    st.markdown("###### Result")
    for result in results:
        if result["allowed"]:
            st.success(f"✓ {result['label']} — allowed through")
        else:
            st.error(f"✗ {result['label']} — blocked")

    st.caption(
        "A firewall applies a policy - a set of rules - to decide which "
        "traffic is allowed and which is blocked, based on characteristics "
        "like traffic type, source, or destination."
    )


# --- Load balancer -----------------------------------------------------


def _default_servers() -> list[dict[str, str]]:
    return [
        {"id": "server1", "label": "Server 1"},
        {"id": "server2", "label": "Server 2"},
        {"id": "server3", "label": "Server 3"},
    ]


def _render_load_balancer(instance_id: str, servers: list[dict[str, str]] | None) -> None:
    servers = servers or _default_servers()
    st.markdown("#### ⚖️ Load balancer demo")
    st.caption("Send several requests and watch how they're distributed across servers.")

    counts = st.session_state.setdefault(f"lb_{instance_id}_counts", {s["id"]: 0 for s in servers})
    next_index = st.session_state.setdefault(f"lb_{instance_id}_next_index", 0)
    history = st.session_state.setdefault(f"lb_{instance_id}_history", [])

    if st.button("📨 Send request", key=f"lb_{instance_id}_send_one"):
        _route_one_request(instance_id, servers, counts, history)
        st.rerun()
    if st.button("📨📨📨 Send 6 requests", key=f"lb_{instance_id}_send_six"):
        for _ in range(6):
            _route_one_request(instance_id, servers, counts, history)
        st.rerun()

    st.divider()
    columns = st.columns(len(servers))
    for column, server in zip(columns, servers):
        with column:
            with st.container(border=True):
                st.markdown(f"**{server['label']}**")
                st.metric("Requests handled", counts[server["id"]])

    if history:
        st.caption("Most recent: " + " → ".join(history[-8:]))

    if st.button("↺ Reset", key=f"lb_{instance_id}_reset"):
        st.session_state[f"lb_{instance_id}_counts"] = {s["id"]: 0 for s in servers}
        st.session_state[f"lb_{instance_id}_next_index"] = 0
        st.session_state[f"lb_{instance_id}_history"] = []
        st.rerun()

    st.caption(
        "This demo uses round-robin: each new request goes to the next "
        "server in turn, spreading load evenly. Real load balancers can "
        "also account for server health or current load."
    )


def _route_one_request(
    instance_id: str, servers: list[dict[str, str]], counts: dict[str, int], history: list[str],
) -> None:
    index_key = f"lb_{instance_id}_next_index"
    index = st.session_state[index_key] % len(servers)
    server = servers[index]
    counts[server["id"]] += 1
    history.append(server["label"])
    st.session_state[index_key] = index + 1