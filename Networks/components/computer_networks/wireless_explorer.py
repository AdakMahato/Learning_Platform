"""Educational fiber optic explorer.

A guided comparison of single-mode and multimode fiber, reusing
components.computer_networks.term_browser for the actual detail rendering.

Explicitly conceptual, not a physical/electromagnetic simulation: the
"single beam" vs. "multiple bouncing paths" diagram is a simplified
illustration of *why* multimode fiber has shorter practical reach
(dispersion from multiple light paths arriving at slightly different
times), not a ray-tracing simulation.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import term_browser

FIBER_TYPES: list[dict[str, Any]] = [
    {
        "id": "single_mode", "icon": "➖", "name": "Single-Mode Fiber",
        "tagline": "A very narrow core carrying one light path - built for long distance.",
        "role": "Long-distance optical transmission", "scope": "Kilometers to tens of kilometers+",
        "example": "Long-haul internet backbone links, metro/regional fiber",
        "details": (
            "Single-mode fiber has a very narrow core, narrow enough that light essentially travels "
            "as a single, direct path straight down the fiber. Because there's only one path, there's "
            "very little **dispersion** (light energy arriving at different times via different paths), "
            "which is exactly why single-mode fiber supports much longer distances than multimode "
            "before the signal needs regenerating. It typically requires more precise (and more "
            "expensive) laser-based transmitters, matching its role in long-distance backbone links "
            "rather than everyday in-building cabling."
        ),
    },
    {
        "id": "multimode", "icon": "➰", "name": "Multimode Fiber",
        "tagline": "A wider core allowing light to bounce along several paths - built for shorter, cheaper runs.",
        "role": "Short-distance optical transmission", "scope": "Up to a few hundred meters, typically",
        "example": "Data-center and in-building backbone links",
        "details": (
            "Multimode fiber has a noticeably wider core, wide enough that light can travel along "
            "several slightly different paths (\"modes\") at once, bouncing at different angles. "
            "Those different paths cause more dispersion than single-mode's one direct path, which is "
            "why multimode fiber's practical reach is shorter - but it can use cheaper, simpler "
            "transmitters (LEDs or simpler lasers), making it more cost-effective for the shorter runs "
            "typical inside a data center or building."
        ),
    },
]


def render(config: dict[str, Any] | None = None) -> None:
    """Render the fiber optic explorer.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 💡 Fiber Optic")
    guidance_panel.render_task_intro(
        "Fiber carries information completely differently from copper: as pulses of light, not "
        "electricity. Let's see what that changes.",
        why="Fiber's optical signaling is exactly why it resists electromagnetic interference and "
            "reaches much further than copper - a genuinely different set of trade-offs, not just "
            "\"a faster cable.\"",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Electrical signaling (copper)**")
        st.caption("Voltage changes on a copper conductor represent the signal.")
    with col2:
        st.markdown("**Optical signaling (fiber)**")
        st.caption("Pulses of light through glass or plastic represent the signal.")

    st.markdown("###### Conceptual comparison (not a physical simulation)")
    st.code("Single-mode:\n──────────────>\n\nMultimode:\n↘ → ↗ → ↘ →", language=None)

    guidance_panel.render_observation(
        "Single-mode's light travels essentially one direct path; multimode's light bounces along "
        "several paths at once."
    )
    guidance_panel.render_explanation(
        "Those extra bouncing paths in multimode fiber are the direct cause of its shorter practical "
        "reach - light traveling different paths arrives at slightly different times, blurring the "
        "signal over distance. Single-mode avoids this by only having one path."
    )

    term_browser.render({"instance_id": f"{instance_id}_types", "mode": "cards", "terms": FIBER_TYPES})

    with st.expander("📖 Learn more: core, cladding, attenuation, dispersion"):
        st.markdown(
            "- **Core** - the central strand of glass or plastic the light actually travels through.\n"
            "- **Cladding** - a surrounding layer with different optical properties that keeps light "
            "reflecting back into the core instead of escaping.\n"
            "- **Attenuation** - gradual loss of signal strength over distance, present in fiber just "
            "as in copper, though fiber's attenuation per kilometer is far lower.\n"
            "- **Dispersion** - the spreading/blurring of a signal over distance and time, the direct "
            "cause of multimode's shorter reach discussed above.\n\n"
            "**Why fiber is useful for backbone links**: high capacity, very low attenuation over long "
            "distances, and complete immunity to electromagnetic interference make it the standard "
            "choice for links that need to move large amounts of data over long distances reliably - "
            "exactly the role of a backbone connecting buildings or connecting to the wider internet."
        )
    guidance_panel.render_next_step("Compare fiber's reach and interference resistance against wireless options next.")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("fiber_explorer_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("fiber_explorer_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True