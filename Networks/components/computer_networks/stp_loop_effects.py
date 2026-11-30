"""The consequences of the loop: duplicate frames, TTL doesn't help, broadcast storms, MAC flapping.

    Story / Sandbox
          v
    components.computer_networks.stp_model + components.computer_networks.vlan_model (MAC learning reuse)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.stp_model import broadcast_storm_load
from components.computer_networks.vlan_model import learn_mac


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "duplicate_frames")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown stp_loop_effects section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("stp_effects_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("stp_effects_instances", {})[instance_id] = True


# --- Section 1: Duplicate Frames --------------------------------------


def _render_duplicate_frames(instance_id: str) -> None:
    st.markdown("#### 👥 Duplicate Frames")
    guidance_panel.render_task_intro(
        "Watch the same original frame get duplicated as it circulates.",
        why="This is one of the most concrete, visible symptoms of a Layer-2 loop.",
    )
    _mark_interacted(instance_id)

    st.code("Original: Frame #101\n\nFrame #101 → path 1 (Link 1)\nFrame #101 → path 2 (Link 2)\n\nBoth copies keep finding new paths to circulate through.", language=None)

    guidance_panel.render_explanation(
        "**Ethernet switching does not have the same hop-limiting TTL mechanism used by IP routing.** "
        "There's nothing at Layer 2 automatically decrementing a counter and discarding the frame - so "
        "a Layer-2 frame can, in principle, circulate within a loop far longer than any IP packet ever could."
    )
    guidance_panel.render_next_step("You already know a mechanism that limits circulation at Layer 3 - test whether it applies here.")


# --- Section 2: Why TTL Doesn't Save Us ------------------------------


def _render_ttl_doesnt_save_us(instance_id: str) -> None:
    st.markdown("#### 🤔 Could IP TTL Solve This?")
    guidance_panel.render_task_intro(
        "Think through whether the TTL field you learned in Inside the Router applies here.",
        why="This is one of the strongest conceptual connections in this story - worth reasoning through carefully.",
    )
    _mark_interacted(instance_id)

    st.code("IP packet:\nTTL = 64", language=None)
    answer = st.radio("Could IP TTL solve the Layer-2 loop problem?", ["Yes, TTL limits hops for any traffic", "No", "Only for some traffic types"],
                       key=f"stp_effects_{instance_id}_ttl", index=None)
    if answer == "No":
        st.success("Correct.")
    elif answer:
        st.error("Not quite - see the explanation below.")
    _mark_interacted(instance_id)

    guidance_panel.render_explanation(
        "The problem begins at the **Layer-2 Ethernet switching level**, before normal Layer-3 routing "
        "behavior ever gets involved. **IPv4 TTL is a Layer-3 field** - Ethernet switching does not "
        "decrement it, or apply anything equivalent, for each switch forwarding decision. A pure "
        "Layer-2 loop can therefore create persistent frame circulation that IP's own hop-limiting "
        "mechanism has no visibility into at all."
    )
    guidance_panel.render_next_step("See how this circulation actually affects the amount of traffic on the network.")


# --- Section 3: Broadcast Storm --------------------------------------


def _render_broadcast_storm(instance_id: str) -> None:
    st.markdown("#### 🌪️ Broadcast Storm")
    key = f"stp_effects_{instance_id}_storm"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Increase the broadcast rate and watch the effect a loop has on total traffic.",
            why="This makes 'a loop can amplify traffic' concrete with actual numbers, not just a warning.",
            look_for="How dramatically the total changes once the loop is active, compared to the same rate with no loop.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    base_rate = st.select_slider("Broadcast rate (frames/sec)", options=[100, 500, 1000, 5000], value=100, key=f"{key}_rate")
    loop_active = st.toggle("Loop active", value=True, key=f"{key}_loop")

    result = broadcast_storm_load(base_rate, loop_active, amplification=10)
    st.code(f"Base rate: {base_rate} frames/sec\nLoop active: {loop_active}\n\nEffective total: {result['total']} frames/sec", language=None)
    st.error("🌪️ Broadcast storm - traffic level is overwhelming normal network capacity.") if result["storm"] else st.success("Traffic within normal range.")

    st.info("**Broadcast storm:** excessive broadcast/Layer-2 traffic that can overwhelm network resources.")
    with st.expander("⚠️ Educational simplification"):
        st.caption("This amplification factor is a simplified educational model, not a measurement of any real switch's actual behavior. Not every Layer-2 loop immediately becomes a broadcast storm - but loops can cause them.")

    guidance_panel.render_next_step("See a second, equally important symptom: the switch's own MAC table becoming unstable.")


# --- Section 4: MAC-Table Instability ----------------------------------


def _render_mac_instability(instance_id: str) -> None:
    st.markdown("#### 🔀 MAC-Table Instability (Flapping)")
    key = f"stp_effects_{instance_id}_flap"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch the same source MAC address get learned on different ports, in quick succession.",
            why="This directly extends the MAC learning you already know from the VLAN Lab - now showing what happens when it breaks down.",
            look_for="How the recorded port for this MAC keeps changing, even though the device itself hasn't moved.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    table = st.session_state.setdefault(f"{key}_table", [])
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Frame arrives via Port 1", key=f"{key}_p1"):
            st.session_state[f"{key}_table"] = learn_mac(table, "AA:AA:AA:AA:AA:01", "Port 1", 10)
    with col2:
        if st.button("Frame arrives via Port 2", key=f"{key}_p2"):
            st.session_state[f"{key}_table"] = learn_mac(table, "AA:AA:AA:AA:AA:01", "Port 2", 10)

    current = st.session_state.get(f"{key}_table", [])
    if current:
        st.table({"VLAN": [e["vlan"] for e in current], "MAC": [e["mac"] for e in current], "Current port": [e["port"] for e in current]})
        st.markdown("**Why does the switch keep changing where it thinks this MAC address is?**")

    guidance_panel.render_explanation(
        "The same source MAC appears to arrive through different ports, in rapid succession - this is "
        "**MAC flapping**. Because the loop lets the same frame's copies circulate and reach the "
        "switch from multiple directions, the switch keeps re-learning the same address on whichever "
        "port the most recent copy happened to arrive on. This can be a symptom of a Layer-2 loop - "
        "though it isn't automatic proof of one, since other causes can produce similar symptoms."
    )
    guidance_panel.render_next_step("Put every symptom together and see the full picture the network administrator is facing.")


# --- Section 5: The Network Is Breaking ---------------------------------


def _render_network_breaking(instance_id: str) -> None:
    st.markdown("#### 🚨 The Network Is Breaking")
    guidance_panel.render_task_intro(
        "Read through the full incident report.",
        why="This is the moment the story's central question becomes unavoidable.",
    )
    _mark_interacted(instance_id)

    st.error("🚨 Users report network instability.")
    st.error("🚨 Broadcast traffic is exploding.")
    st.error("🚨 Duplicate frames are appearing.")
    st.error("🚨 MAC addresses seem to be moving between ports.")
    st.error("🚨 Devices intermittently lose connectivity.")

    st.markdown("**The network administrator asks:**")
    st.info("\"How did adding redundancy make the network less reliable?\"")

    st.markdown("You now understand enough to ask the real question back:")
    st.success("**\"Can we keep the backup link without forwarding traffic over both paths at the same time?\"**")

    guidance_panel.render_next_step("Meet the mechanism that answers exactly that question.")


_SECTION_RENDERERS = {
    "duplicate_frames": _render_duplicate_frames,
    "ttl_doesnt_save_us": _render_ttl_doesnt_save_us,
    "broadcast_storm": _render_broadcast_storm,
    "mac_instability": _render_mac_instability,
    "network_breaking": _render_network_breaking,
}