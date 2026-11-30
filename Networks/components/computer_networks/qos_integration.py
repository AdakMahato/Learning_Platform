"""QoS integration: capacity limits, end-to-end scope, Wi-Fi, VoIP/video, TCP/UDP,
DSCP+IP version, and QoS's relationship to VLANs/firewall/routing.

    Workshop / Sandbox
          v
    components.computer_networks.qos_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.qos_model import offered_load_summary


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "qos_not_capacity")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown qos_integration section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("qos_integ_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("qos_integ_instances", {})[instance_id] = True


# --- Section 1: QoS Doesn't Create Capacity -----------------------------


def _render_qos_not_capacity(instance_id: str) -> None:
    st.markdown("#### 🚧 QoS Does Not Create Capacity")
    guidance_panel.render_task_intro(
        "Return to the 100 Mbps link with 137 Mbps offered and ask whether QoS can make it all fit.",
        why="This is the single most important idea in this entire Workshop - worth returning to explicitly.",
    )
    _mark_interacted(instance_id)

    result = offered_load_summary({"voice": 2, "video": 35, "interactive": 10, "bulk": 60, "backup": 30}, 100)
    st.markdown(f"**Can QoS make all {result['total_offered_mbps']:.0f} Mbps pass instantly through a {result['capacity_mbps']:.0f} Mbps link?**")
    st.error("No. QoS manages contention - it cannot violate physical/link capacity.")
    st.markdown("**Real solutions when capacity is genuinely insufficient:** increase capacity, reduce demand, optimize traffic, prioritize traffic, shape/police, or redesign the architecture.")

    guidance_panel.render_next_step("Understand exactly where a QoS policy's authority actually ends.")


# --- Section 2: End-to-End Nature ----------------------------------------


def _render_end_to_end(instance_id: str) -> None:
    st.markdown("#### 🌐 The End-to-End Nature of QoS")
    guidance_panel.render_task_intro(
        "Trace a packet's full path and think about how much of it your local QoS policy actually controls.",
        why="A common and costly assumption is that local QoS guarantees end-to-end service.",
    )
    _mark_interacted(instance_id)

    st.code("Host → Wi-Fi → Switch → Router → ISP → Internet → Server", language=None)
    st.warning("Local QoS policy controls only the part of the path where it's actually applied. Your policy on your own network provides no guarantee across networks you don't control, like the ISP or the broader Internet.")

    guidance_panel.render_next_step("See how this same layered contention shows up specifically on Wi-Fi.")


# --- Section 3: QoS and Wi-Fi ---------------------------------------------


def _render_qos_wifi(instance_id: str) -> None:
    st.markdown("#### 📶 QoS and Wi-Fi")
    guidance_panel.render_task_intro(
        "Connect this to the Wi-Fi concepts from earlier in the course.",
        why="Wireless networks have their own contention mechanisms, genuinely distinct from wired QoS.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Wi-Fi Multimedia (WMM)** categorizes traffic into access categories: Voice, Video, Best Effort, Background.")
    st.caption("This Workshop doesn't cover full 802.11e internals - the key idea is that Wi-Fi QoS mechanisms can prioritize traffic differently from wired QoS, operating within the wireless medium's own contention rules.")

    guidance_panel.render_next_step("Apply everything so far to a realistic voice scenario.")


# --- Section 4: VoIP and Video Scenarios ----------------------------------


def _render_voip_video(instance_id: str) -> None:
    st.markdown("#### 📞🎥 QoS, VoIP, and Video")
    guidance_panel.render_task_intro(
        "See how voice traffic's needs are actually served, with and without QoS.",
        why="These realistic targets connect every mechanism you've learned to real application requirements.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Voice targets:** low latency, low jitter, low loss, relatively modest bandwidth.")
    col1, col2 = st.columns(2)
    with col1:
        st.error("**Without QoS:** voice waits behind bulk traffic in a plain FIFO queue.")
    with col2:
        st.success("**With QoS:** voice receives preferential treatment via classification + priority/weighted scheduling.")
    st.warning("But even prioritized voice can eventually overload the system if voice traffic itself grows without limit - QoS is not magic.")

    st.markdown("**Video** adds a high-bandwidth requirement on top of similar latency/loss/jitter sensitivity - competing directly with file downloads for the same link.")

    guidance_panel.render_next_step("Connect QoS to the transport-layer concepts from the gaming performance story.")


# --- Section 5: QoS and TCP vs. UDP ---------------------------------------


def _render_qos_tcp_udp(instance_id: str) -> None:
    st.markdown("#### 🔀 QoS and TCP vs. UDP")
    guidance_panel.render_task_intro(
        "Recall TCP and UDP's fundamental behavior from the gaming performance story, and see what QoS actually changes about it.",
        why="QoS affects how packets are treated - it does not change transport-layer semantics.",
    )
    _mark_interacted(instance_id)

    st.markdown("**UDP:** no built-in retransmission mechanism.")
    st.markdown("**TCP:** reliable, ordered delivery with its own congestion control.")
    st.error("QoS does **not** make UDP reliable, and does **not** eliminate TCP's own congestion control - it only affects how packets are treated in transit, not what the transport protocol itself guarantees.")

    guidance_panel.render_next_step("See how the DSCP marking you learned earlier fits into both IP versions.")


# --- Section 6: DSCP + IP Version -----------------------------------------


def _render_dscp_ip_version(instance_id: str) -> None:
    st.markdown("#### 🏷️ DSCP Across IPv4 and IPv6")
    guidance_panel.render_task_intro(
        "Connect DSCP marking to both IP versions from the earlier IPv4/IPv6 material.",
        why="The same conceptual marking model applies across both, even though the field lives in a slightly different place.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**IPv4**")
        st.caption("DS field (differentiated services field).")
    with col2:
        st.markdown("**IPv6**")
        st.caption("Traffic Class field includes the DSCP bits.")
    st.caption("Neither field is *only* DSCP - other bits exist in each, not covered in depth here.")

    guidance_panel.render_next_step("See how QoS relates to VLANs, firewalls, and routing - three systems you've already built.")


# --- Section 7: QoS + VLAN/Firewall/Routing -------------------------------


def _render_vlan_firewall_routing(instance_id: str) -> None:
    st.markdown("#### 🔗 QoS + VLANs, Firewall, and Routing")
    guidance_panel.render_task_intro(
        "Connect QoS to three systems you've already built in this course.",
        why="These are genuinely separate mechanisms that a real device performs together, not competing alternatives.",
    )
    _mark_interacted(instance_id)

    st.markdown("**QoS + VLAN:** a VLAN provides logical segmentation (e.g. a dedicated Voice VLAN); QoS provides traffic treatment/resource management. They solve different problems and are commonly used together.")
    st.markdown("**QoS + Firewall:** a packet can be **allowed** and then QoS-classified, or **denied** and never reach the queue at all. There's no single universal processing order across every implementation.")
    st.markdown("**QoS + Routing:** routing decides *where* a packet should go; QoS decides *how* it competes for the outgoing resource. A single router commonly performs both, as genuinely distinct functions.")

    guidance_panel.render_next_step("See one more real-world scenario that motivates QoS at scale: oversubscription.")


# --- Section 8: Oversubscription ------------------------------------------


def _render_oversubscription(instance_id: str) -> None:
    st.markdown("#### 📊 Oversubscription")
    guidance_panel.render_task_intro(
        "Look at a realistic case where an aggregation link is deliberately smaller than the sum of what it serves.",
        why="This is exactly why enterprise networks often need QoS specifically at bottleneck points, not everywhere.",
    )
    _mark_interacted(instance_id)

    st.code("Uplink: 1 Gbps\n\nDownstream links: 500 + 500 + 500 = 1500 Mbps potential aggregate\n\n1.5 Gbps > 1 Gbps → contention", language=None)
    st.info("This kind of deliberate oversubscription is common and economically reasonable - not every downstream link needs full simultaneous throughput. It's exactly why enterprise networks often need QoS specifically at these bottleneck points.")

    guidance_panel.render_next_step("Apply everything from this Workshop to a hands-on troubleshooting and policy-design challenge.")


_SECTION_RENDERERS = {
    "qos_not_capacity": _render_qos_not_capacity,
    "end_to_end": _render_end_to_end,
    "qos_wifi": _render_qos_wifi,
    "voip_video": _render_voip_video,
    "qos_tcp_udp": _render_qos_tcp_udp,
    "dscp_ip_version": _render_dscp_ip_version,
    "vlan_firewall_routing": _render_vlan_firewall_routing,
    "oversubscription": _render_oversubscription,
}