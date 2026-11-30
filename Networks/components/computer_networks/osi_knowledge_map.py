"""The "you already know most of this" knowledge map, and an interactive
layer -> concept -> existing resource navigator.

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
    section = config.get("section", "what_have_i_learned")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown osi_knowledge_map section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("osikm_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("osikm_instances", {})[instance_id] = True


# --- Section 1: "What Have I Already Learned?" -----------------------


def _render_what_have_i_learned(instance_id: str) -> None:
    st.markdown("#### ✅ You Already Know Most of This")
    guidance_panel.render_task_intro(
        "Look at how much of the OSI model you've already covered, layer by layer.",
        why="This Workshop is consolidation, not a new mountain to climb - the checkmarks below prove it.",
    )
    _mark_interacted(instance_id)

    for layer in osi_model.OSI_LAYERS:
        if not layer["concepts"]:
            continue
        concept_names = sorted({c["name"].split(",")[0].split(" (")[0] for c in layer["concepts"]})
        st.markdown(f"**Layer {layer['number']} — {layer['name']}:**")
        st.markdown("  " + "  ".join(f"✅ {name}" for name in concept_names))

    st.success("That's nearly every layer of the model, already covered by activities you've completed or can revisit.")

    guidance_panel.render_next_step("Use this same map interactively - click straight through to any concept's detailed lesson.")


# --- Section 2: Interactive Knowledge Map ------------------------------


def _render_interactive_map(instance_id: str) -> None:
    st.markdown("#### 🗺️ Interactive Knowledge Map")
    key = f"osikm_{instance_id}_interactive"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a layer, then jump directly to any concept's real, detailed activity.",
            why="This is the core feature of this entire Workshop: layer → concept → the actual lesson.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    layer_names = [f"Layer {l['number']} — {l['name']}" for l in osi_model.OSI_LAYERS]
    chosen = st.selectbox("Choose a layer", layer_names, key=f"{key}_layer_select")
    layer_number = int(chosen.split(" ")[1])
    layer = next(l for l in osi_model.OSI_LAYERS if l["number"] == layer_number)

    if not layer["concepts"]:
        st.caption("This layer has no directly linked activity - see its layer detail page for why.")
    for i, concept in enumerate(layer["concepts"]):
        col1, col2 = st.columns([2, 1])
        with col1:
            st.markdown(f"**{concept['name']}**")
        with col2:
            render_resource_link(concept["activity_id"], label="→ Explore", key=f"{key}_{layer_number}_{i}_{concept['activity_id']}")

    guidance_panel.render_next_step("See exactly what happens to data as it travels down through every one of these layers.")


_SECTION_RENDERERS = {
    "what_have_i_learned": _render_what_have_i_learned,
    "interactive_map": _render_interactive_map,
}