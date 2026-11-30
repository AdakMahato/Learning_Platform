"""Inter-VLAN routing: the L3 boundary, gateways, router-on-a-stick, and Layer-3 switching/SVI.

    Lab / Sandbox
          v
    components.computer_networks.vlan_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.vlan_model import inter_vlan_path, requires_l3_routing, resolve_gateway

_VLAN_CONFIGS: dict[int, dict[str, Any]] = {
    10: {"subnet": "192.168.10.0/24", "gateway": "192.168.10.1"},
    20: {"subnet": "192.168.20.0/24", "gateway": "192.168.20.1"},
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "l3_boundary")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown inter_vlan_routing section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("inter_vlan_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("inter_vlan_instances", {})[instance_id] = True


# --- Section 1: The Layer-3 Boundary --------------------------------


def _render_l3_boundary(instance_id: str) -> None:
    st.markdown("#### 🚧 What Happens Between Different VLANs?")
    guidance_panel.render_task_intro(
        "Think through whether a plain Layer-2 switch can forward this traffic.",
        why="This is the exact question that motivates everything in the rest of this section.",
    )
    _mark_interacted(instance_id)

    st.markdown("**PC A:** VLAN 10, `192.168.10.20`  •  **PC B:** VLAN 20, `192.168.20.20`")
    answer = st.radio("Can a Layer-2 switch simply forward this between VLANs?", ["Yes, switches can forward anything", "No", "Depends on the switch brand"],
                       key=f"inter_vlan_{instance_id}_boundary", index=None)
    if answer == "No":
        st.success("Correct.")
    elif answer:
        st.error("Not quite - see the explanation below.")

    guidance_panel.render_explanation(
        "**Traffic between different VLANs requires Layer-3 routing.** A Layer-2 switch operates on "
        "MAC addresses and VLAN membership - it has no mechanism to move traffic between two "
        "different broadcast domains on its own. Something has to make a routing decision."
    )
    guidance_panel.render_next_step("See what every VLAN actually needs before it can reach anything beyond itself.")


# --- Section 2: Default Gateway Per VLAN --------------------------------


def _render_gateway_per_vlan(instance_id: str) -> None:
    st.markdown("#### 🚪 Default Gateway Per VLAN")
    guidance_panel.render_task_intro(
        "Look up the configured gateway for each VLAN.",
        why="Connects directly to the DHCP Puzzle - DHCP is exactly how hosts normally learn this gateway address automatically.",
    )
    _mark_interacted(instance_id)

    for vlan_id, config in _VLAN_CONFIGS.items():
        gateway = resolve_gateway(_VLAN_CONFIGS, vlan_id)
        st.code(f"VLAN {vlan_id}: {config['subnet']}\nGateway: {gateway}", language=None)

    guidance_panel.render_explanation(
        "Each IP subnet needs an appropriate Layer-3 gateway for communication beyond the local "
        "subnet - exactly the same default-gateway concept from the DHCP Puzzle, now applied per "
        "VLAN. These specific addresses (`.1` on each subnet) are just examples, not a requirement."
    )
    guidance_panel.render_next_step("Put the pieces together: the actual mechanism that moves traffic across this boundary.")


# --- Section 3: Inter-VLAN Routing Concept -------------------------------


def _render_inter_vlan_concept(instance_id: str) -> None:
    st.markdown("#### 🧭 Inter-VLAN Routing")
    guidance_panel.render_task_intro(
        "See the high-level path traffic takes crossing from one VLAN to another.",
        why="This is the concept name for the mechanism you just reasoned your way to.",
    )
    _mark_interacted(instance_id)

    st.code("PC A (VLAN 10)\n  ↓\nGateway\n  ↓\nRouter (Layer-3 device)\n  ↓\nGateway\n  ↓\nPC B (VLAN 20)", language=None)
    st.info("**Inter-VLAN routing:** traffic from one VLAN passes through a Layer-3 device before reaching a different VLAN.")

    guidance_panel.render_next_step("Follow one specific packet through this entire journey, field by field.")


# --- Section 4: Packet Journey (generic) ---------------------------------


def _render_packet_journey(instance_id: str) -> None:
    st.markdown("#### 📦 Packet Journey: VLAN 10 → VLAN 20")
    key = f"inter_vlan_{instance_id}_journey"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through every stage of this packet's journey from VLAN 10 to VLAN 20.",
            why="Seeing the full path - not just 'it gets routed' - connects VLANs, MAC addresses, IP addresses, and routing into one coherent picture.",
            look_for="Exactly where the Ethernet frame gets rebuilt for the new destination network.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    steps = [
        "PC A determines 192.168.20.30 is remote, based on its own subnet.",
        "PC A sends the Ethernet frame to its default gateway (192.168.10.1).",
        "The switch forwards the frame within VLAN 10.",
        "The Layer-3 device receives the frame.",
        "The Layer-3 device performs a routing lookup for 192.168.20.30.",
        "The Layer-3 device forwards toward VLAN 20.",
        "A new Ethernet frame is created, addressed for the destination network.",
        "PC B (192.168.20.30) receives the frame.",
    ]
    step_index = st.session_state.get(f"{key}_step", 0)
    if st.button("▶ Next step", key=f"{key}_next", disabled=step_index >= len(steps)):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if st.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, step in enumerate(steps[:step_index]):
        st.markdown(f"**{i + 1}.** {step}")

    if step_index >= len(steps):
        st.success("Notice: the source/destination MAC addresses change at the router, but the source/destination IP addresses stay the same throughout - the exact same MAC-vs-IP behavior from the routing story.")

    guidance_panel.render_next_step("Learn the first of two real architectures that actually implement this Layer-3 device.")


# --- Section 5: Router-on-a-Stick -----------------------------------------


def _render_router_on_a_stick(instance_id: str) -> None:
    st.markdown("#### 🖥️ Router-on-a-Stick")
    guidance_panel.render_task_intro(
        "Read through how one physical router interface can serve multiple VLANs at once.",
        why="This is the first of two real ways inter-VLAN routing actually gets implemented.",
    )
    _mark_interacted(instance_id)

    st.info("One physical router interface can use multiple logical **subinterfaces**, each associated with a different VLAN, to perform inter-VLAN routing.")
    st.code("Switch\n  |\nTRUNK\n  |\nRouter\n\nSubinterfaces:\n  G0/0.10 - VLAN 10 - 192.168.10.1\n  G0/0.20 - VLAN 20 - 192.168.20.1", language=None)
    st.caption("This is example configuration syntax - not universal across every vendor.")

    guidance_panel.render_next_step("Trace an actual packet through this exact architecture.")


# --- Section 6: Router-on-a-Stick Packet Journey --------------------------


def _render_router_stick_journey(instance_id: str) -> None:
    st.markdown("#### 📦 Router-on-a-Stick: Full Packet Journey")
    guidance_panel.render_task_intro(
        "See every hop of the same VLAN 10 → VLAN 20 journey, specifically through router-on-a-stick.",
        why="This makes the trunk's role concrete - the packet crosses it twice, once each direction.",
    )
    _mark_interacted(instance_id)

    path = inter_vlan_path(10, 20, "router_on_a_stick")
    for i, step in enumerate(path, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_explanation(
        "Notice the packet crosses the 802.1Q trunk **twice** - once arriving at the router tagged "
        "for VLAN 10, once leaving tagged for VLAN 20. The router's two subinterfaces are what make "
        "this single physical link able to serve as the gateway for both VLANs at once."
    )
    guidance_panel.render_next_step("See the second architecture: doing this without a separate router at all.")


# --- Section 7: Layer-3 Switching / SVI ------------------------------------


def _render_l3_switching_svi(instance_id: str) -> None:
    st.markdown("#### 🔀 Layer-3 Switching / SVI")
    guidance_panel.render_task_intro(
        "Read through how a Layer-3 switch performs the same job without a separate router.",
        why="A genuinely different architecture, with real trade-offs against router-on-a-stick.",
    )
    _mark_interacted(instance_id)

    st.info("A **Layer-3 switch** can perform inter-VLAN routing directly using **Switched Virtual Interfaces (SVIs)**.")
    st.code("VLAN 10 SVI: 192.168.10.1\nVLAN 20 SVI: 192.168.20.1", language=None)

    path = inter_vlan_path(10, 20, "svi")
    st.markdown("**Packet journey via SVI:**")
    for i, step in enumerate(path, start=1):
        st.markdown(f"**{i}.** {step}")

    st.markdown("**Router-on-a-stick vs. Layer-3 switch/SVI:**")
    st.table({
        "": ["Extra hardware", "Trunk traversal", "Typical use"],
        "Router-on-a-stick": ["Separate router required", "Twice (both directions)", "Smaller networks, existing router"],
        "Layer-3 switch / SVI": ["Built into the switch", "Not needed - routing happens inside the switch", "Larger/faster campus networks"],
    })
    st.caption("Neither is universally better - the right choice depends on scale, topology, hardware capabilities, performance needs, and operational considerations.")

    guidance_panel.render_next_step("With inter-VLAN routing understood, connect it to the DHCP and firewall systems you already know.")


_SECTION_RENDERERS = {
    "l3_boundary": _render_l3_boundary,
    "gateway_per_vlan": _render_gateway_per_vlan,
    "inter_vlan_concept": _render_inter_vlan_concept,
    "packet_journey": _render_packet_journey,
    "router_on_a_stick": _render_router_on_a_stick,
    "router_stick_journey": _render_router_stick_journey,
    "l3_switching_svi": _render_l3_switching_svi,
}