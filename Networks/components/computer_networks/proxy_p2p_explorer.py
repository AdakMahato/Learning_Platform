"""Proxy servers (forward/reverse), caching calculations, and peer-to-peer networking.

    Workshop / Sandbox
          v
    components.computer_networks.application_services_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.application_services_model import (
    cache_bandwidth_savings_mb, cache_hit_rate, client_server_distribution_total_mb, p2p_server_seed_mb,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "proxy_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown proxy_p2p_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("proxy_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("proxy_instances", {})[instance_id] = True


# --- Section 1: Proxy Intro ---------------------------------------------


def _render_proxy_intro(instance_id: str) -> None:
    st.markdown("#### 🔁 Proxy Servers")
    guidance_panel.render_task_intro(
        "A client doesn't necessarily connect directly to the destination service.",
        why="Proxies sit between client and server for real reasons - not just as an extra hop.",
    )
    _mark_interacted(instance_id)

    st.code("Client\n  ↓\nProxy\n  ↓\nServer", language=None)
    st.markdown("**Possible uses:** caching, access control, content filtering, visibility, policy enforcement.")
    st.caption("Not every proxy performs every one of these functions.")

    guidance_panel.render_next_step("Learn the two fundamentally different directions a proxy can face.")


# --- Section 2: Forward vs. Reverse Proxy -----------------------------


def _render_forward_vs_reverse(instance_id: str) -> None:
    st.markdown("#### ↔️ Forward vs. Reverse Proxy")
    guidance_panel.render_task_intro(
        "Compare which side of the connection each proxy type actually represents.",
        why="This distinction genuinely matters - the two serve opposite purposes.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Forward proxy:** represents/proxies *clients*.")
    st.code("CLIENT → FORWARD PROXY → INTERNET", language=None)
    st.markdown("**Reverse proxy:** sits in front of *servers*.")
    st.code("CLIENT → REVERSE PROXY → WEB SERVER", language=None)

    guidance_panel.render_next_step("See a genuinely important thing a reverse proxy can do beyond simple forwarding.")


# --- Section 3: Reverse Proxy and Load Balancing ---------------------------


def _render_reverse_proxy_lb(instance_id: str) -> None:
    st.markdown("#### ⚖️ Reverse Proxy and Load Balancing")
    guidance_panel.render_task_intro(
        "Look at a reverse proxy distributing requests across multiple backend servers.",
        why="This connects directly to DNS, HTTP, TLS, and availability concepts from earlier in the course.",
    )
    _mark_interacted(instance_id)

    st.code("Client\n  ↓\nReverse proxy / load balancer\n  ↓\nServer A    Server B    Server C", language=None)
    st.info("The reverse proxy can distribute client requests across backend servers - improving availability and scalability, without the client needing to know which specific server actually handled the request.")

    guidance_panel.render_next_step("Learn a specific, very common proxy function in more depth: caching.")


# --- Section 4: Proxy Caching --------------------------------------------


def _render_proxy_caching(instance_id: str) -> None:
    st.markdown("#### 💾 Proxy Caching")
    guidance_panel.render_task_intro(
        "Watch what happens when two different clients request the same resource through a caching proxy.",
        why="This connects directly to DNS caching and browser caching, concepts you've already seen elsewhere in this course.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Client A requests a resource:**")
    st.code("Client A → Proxy cache → Internet (fetches and caches)", language=None)
    st.markdown("**Client B requests the same resource:**")
    st.success("Cache HIT - no upstream fetch needed.")
    st.markdown("**Later, the resource changes or expires:**")
    st.error("Cache MISS - the proxy fetches again.")

    guidance_panel.render_next_step("Calculate exactly how much bandwidth caching actually saves.")


# --- Section 5: Cache Hit/Miss Calculation ---------------------------------


def _render_cache_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 Cache Hit Rate and Bandwidth Savings")
    key = f"proxy_{instance_id}_cache_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different hit counts and watch hit rate and bandwidth savings calculated live.",
            why="This is real arithmetic behind a genuinely important operational metric.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    total = 100
    hits = st.slider("Cache hits (out of 100 requests)", 0, 100, 80, key=f"{key}_hits")
    hit_rate = cache_hit_rate(hits, total)
    savings = cache_bandwidth_savings_mb(total, hits, 1)
    st.code(
        f"Hit rate = {hits} / {total} = {hit_rate:.0%}\n\n"
        f"Misses = {total} - {hits} = {savings['misses']}\n"
        f"Upstream data needed = {savings['misses']} × 1 MB = {savings['upstream_mb']:.0f} MB\n"
        f"(vs. {savings['no_cache_mb']:.0f} MB with no caching at all)\n\n"
        f"Bandwidth savings = {savings['savings_mb']:.0f} MB",
        language=None,
    )
    st.caption("Assumes each object is 1 MB, for a clean illustrative calculation.")

    guidance_panel.render_next_step("Meet a fundamentally different architecture: peer-to-peer networking.")


# --- Section 6: P2P Intro --------------------------------------------------


def _render_p2p_intro(instance_id: str) -> None:
    st.markdown("#### 🌐 Peer-to-Peer (P2P)")
    guidance_panel.render_task_intro(
        "Compare P2P's structure against everything you've learned so far in this Workshop.",
        why="Every service so far has had a clear client/server division - P2P genuinely breaks that pattern.",
    )
    _mark_interacted(instance_id)

    st.code("A ↔ B\nA ↔ C\nB ↔ D\nC ↔ D", language=None)
    st.info("Unlike classic client/server, **peers can act as both clients and providers of resources** simultaneously.")
    st.markdown("**Advantages:** distributed resource sharing, scalability potential, redundancy.")
    st.markdown("**Challenges:** NAT traversal, peer availability, security, coordination.")

    guidance_panel.render_next_step("Compare P2P directly against client/server architecture.")


# --- Section 7: P2P vs. Client/Server ---------------------------------


def _render_p2p_vs_client_server(instance_id: str) -> None:
    st.markdown("#### 🆚 P2P vs. Client/Server")
    guidance_panel.render_task_intro(
        "Compare the two architectural models directly.",
        why="Neither is universally better - they make genuinely different trade-offs.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Structure", "Examples"],
        "Client/server": ["Central service", "Traditional web service"],
        "P2P": ["Distributed participation", "P2P file distribution, VoIP/RTC-style peer connectivity concepts"],
    })
    st.caption("Not every decentralized application uses pure P2P - many use hybrid architectures.")

    guidance_panel.render_next_step("Calculate exactly how P2P changes the origin server's distribution burden.")


# --- Section 8: P2P Traffic Estimation --------------------------------------


def _render_p2p_traffic_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 P2P Traffic Estimation")
    key = f"proxy_{instance_id}_p2p_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare a central-server distribution model against a simplified P2P model for the same file and user count.",
            why="This illustrates why P2P can reduce the load on any single origin server - a real architectural benefit, with real limitations.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    file_size = st.number_input("File size (MB)", min_value=100, value=1000, step=100, key=f"{key}_size")
    users = st.slider("Number of users", 10, 200, 100, key=f"{key}_users")
    central = client_server_distribution_total_mb(file_size, users)
    p2p_seed = p2p_server_seed_mb(file_size, 3)
    st.code(
        f"Central server model: {file_size} MB × {users} users = {central:,.0f} MB sent by the server\n\n"
        f"Simplified P2P model: server seeds only ~3 times = {p2p_seed:,.0f} MB from the server\n"
        f"(peers redistribute the rest among themselves)",
        language=None,
    )
    st.error("This is a simplified architectural illustration - P2P does NOT automatically reduce total Internet-wide traffic, only the direct burden on a single origin server.")

    guidance_panel.render_next_step("Connect everything so far to a concept you already know well: sockets.")


_SECTION_RENDERERS = {
    "proxy_intro": _render_proxy_intro,
    "forward_vs_reverse": _render_forward_vs_reverse,
    "reverse_proxy_lb": _render_reverse_proxy_lb,
    "proxy_caching": _render_proxy_caching,
    "cache_calc": _render_cache_calc,
    "p2p_intro": _render_p2p_intro,
    "p2p_vs_client_server": _render_p2p_vs_client_server,
    "p2p_traffic_calc": _render_p2p_traffic_calc,
}