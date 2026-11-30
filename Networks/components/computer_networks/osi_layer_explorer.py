"""OSI layer exploration: why we need a model, the 7-layer overview, and
a per-layer deep dive with embedded links to real, already-built activities.

    Workshop / Sandbox
          v
    components.computer_networks.osi_model (data) + components.computer_networks.osi_resource_links (navigation)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import osi_model
from components.computer_networks.osi_resource_links import render_resource_link


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "why_a_model")
    if section == "layer_detail":
        _render_layer_detail(instance_id, config.get("layer_number", 7))
        return
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown osi_layer_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("osile_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("osile_instances", {})[instance_id] = True


# --- Section 1: Why Do We Need a Model? ------------------------------


def _render_why_a_model(instance_id: str) -> None:
    st.markdown("#### 🧭 Why Do We Need a Model at All?")
    guidance_panel.render_task_intro(
        "You've now built and diagnosed real networks - Ethernet, Wi-Fi, VLANs, routing, TCP, DNS, TLS, and more. But have you ever stepped back and asked how all of these pieces actually fit together?",
        why="This Workshop isn't a new topic - it's the map connecting everything you've already learned.",
    )
    _mark_interacted(instance_id)

    st.info("The **OSI model** breaks networking into **seven conceptual layers**, each responsible for a genuinely different problem. It's a reference model for reasoning about networks - not a literal description of how the Internet is built.")
    st.warning("By the end of this Workshop, you should be able to look at a real network communication and say: *\"I know exactly which layer this concept belongs to, and I remember exactly where I learned it.\"*")

    guidance_panel.render_next_step("See all seven layers at once before diving into any single one.")


# --- Section 2: The Seven Layers (overview table) --------------------------


def _render_seven_layers_overview(instance_id: str) -> None:
    st.markdown("#### 🪜 The Seven Layers")
    guidance_panel.render_task_intro(
        "Look at all seven layers together, top to bottom.",
        why="Seeing the whole structure at once makes each individual layer's role easier to place.",
    )
    _mark_interacted(instance_id)

    st.table({
        "#": [layer["number"] for layer in osi_model.OSI_LAYERS],
        "Layer": [layer["name"] for layer in osi_model.OSI_LAYERS],
        "PDU": [layer["pdu"] for layer in osi_model.OSI_LAYERS],
    })
    st.caption("PDU = Protocol Data Unit - the name for \"a unit of data\" at that specific layer (a segment, a packet, a frame...).")

    guidance_panel.render_next_step("Explore each layer in depth, starting from the top - the layer closest to the application.")


# --- Section 3: Per-Layer Deep Dive (parameterized) ------------------------


def _render_layer_detail(instance_id: str, layer_number: int) -> None:
    layer = next(l for l in osi_model.OSI_LAYERS if l["number"] == layer_number)
    st.markdown(f"#### Layer {layer['number']} — {layer['name']}")
    key = f"osile_{instance_id}_layer{layer_number}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Learn what Layer {layer['number']} ({layer['name']}) is actually responsible for.",
            why=layer["problem_solved"],
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(f"**Responsibility:** {layer['responsibility']}")
    st.markdown(f"**Problem solved:** {layer['problem_solved']}")
    st.markdown(f"**PDU:** {layer['pdu']}")

    if layer["examples"]:
        st.markdown("**Examples:**")
        for ex in layer["examples"]:
            st.markdown(f"- {ex}")

    if layer["devices"]:
        st.markdown("**Related devices/functions:**")
        for d in layer["devices"]:
            st.markdown(f"- {d}")

    st.warning(f"**Common misconception:** {layer['misconception']}")

    if layer["concepts"]:
        st.markdown("**Concepts from this course that belong here:**")
        for i, concept in enumerate(layer["concepts"]):
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown(f"**{concept['name']}**")
            with col2:
                render_resource_link(concept["activity_id"], label="→ Explore", key=f"{key}_{i}_{concept['activity_id']}")

    guidance_panel.render_next_step(f"Continue to the next layer, or return to the full seven-layer overview when ready.")


_SECTION_RENDERERS = {
    "why_a_model": _render_why_a_model,
    "seven_layers_overview": _render_seven_layers_overview,
}