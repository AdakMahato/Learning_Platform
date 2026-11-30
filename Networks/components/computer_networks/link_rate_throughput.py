"""Educational link rate vs. actual throughput bridge explorer.

A small guided experiment - deliberately not a deep dive - connecting the
"nominal link rate" idea from the Ethernet/Wi-Fi standards explorers to
the fuller performance material a later story covers. Built entirely on
plain Streamlit widgets and components.guidance_panel; no new simulation
model beyond simple, clearly-labeled illustrative overhead percentages.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_REASONS: list[dict[str, str]] = [
    {"name": "Protocol overhead", "explanation": "Every header (Ethernet, IP, TCP/UDP, etc.) takes up some of the link's capacity without carrying application data itself."},
    {"name": "Contention", "explanation": "Multiple devices sharing the same medium (a hub, or a Wi-Fi channel) have to take turns rather than each getting the full rated rate simultaneously."},
    {"name": "Errors/retransmissions", "explanation": "Lost or corrupted data has to be resent, consuming capacity that produced no net new delivered data."},
    {"name": "Congestion", "explanation": "When offered traffic approaches a link's capacity, queuing delay rises and some capacity effectively goes toward waiting, not delivering."},
    {"name": "Equipment limitations", "explanation": "Real network interface cards, switches, and routers have their own processing limits that can fall short of a link's theoretical rate."},
    {"name": "Traffic patterns", "explanation": "Bursty, uneven traffic rarely uses 100% of a link's capacity at every single instant, even when the long-run average looks high."},
]


def render(config: dict[str, Any] | None = None) -> None:
    """Render the link rate vs. throughput bridge explorer.

    config:
        instance_id: namespaces state (default "default").
        nominal_rate: display string for the nominal link rate (default "10 Gbit/s").
        observed_throughput: display string for observed throughput (default "6.4 Gbit/s").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    nominal_rate = config.get("nominal_rate", "10 Gbit/s")
    observed_throughput = config.get("observed_throughput", "6.4 Gbit/s")

    st.markdown("#### 🌉 Link Rate vs. Actual Throughput")
    guidance_panel.render_task_intro(
        f"A link is rated at {nominal_rate}. A real application only measures {observed_throughput} "
        "across it. Why aren't they the same number?",
        why="Every standard you've explored so far quotes a nominal rate - understanding why real "
            "throughput is always somewhat lower is the bridge into a much deeper look at network "
            "performance later.",
    )

    st.markdown(f"```\nNominal link rate:\n{nominal_rate}\n\nObserved application throughput:\n{observed_throughput}\n```")

    selected = st.multiselect(
        "Which of these do you think contribute to the gap? (select any that apply)",
        [r["name"] for r in _REASONS], key=f"lrt_{instance_id}_selected",
    )
    _mark_interacted(instance_id)

    if selected:
        guidance_panel.render_observation("All of these can genuinely contribute, to varying degrees, in real networks - there's no single cause.")
        for reason in _REASONS:
            marker = "✓" if reason["name"] in selected else "○"
            st.markdown(f"{marker} **{reason['name']}** - {reason['explanation']}")
        guidance_panel.render_explanation(
            "None of these gaps mean anything is broken - a nominal link rate is a ceiling, not a "
            "guarantee, and real networks essentially always run somewhat below it."
        )
        with st.expander("📖 Learn more: this comes back in much more depth later"):
            st.markdown(
                "Delay, queuing, congestion, and packet loss - the specific mechanics behind several "
                "of these reasons - are covered in far more depth in the Network Performance Simulator, "
                "which lets you experiment with each one individually."
            )
        guidance_panel.render_next_step("You now have every foundational piece needed for the Media Decision Tool.")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("link_rate_throughput_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("link_rate_throughput_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True