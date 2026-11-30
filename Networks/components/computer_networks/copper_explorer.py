"""Educational copper / twisted-pair explorer.

Two sections: an interactive twisted-pair signal-quality experiment (pure
logic separated from rendering, like the rest of this project), and a
cable-category comparison that reuses components.computer_networks.term_browser rather than
building a second comparison table renderer.

    Mission / Sandbox / Story
          v
    Copper model (this module) - owns a small, explicitly simplified
    signal-quality formula as a pure function, and per-section widget
    state only
          v
    components.computer_networks.term_browser - the only Streamlit-aware rendering this
    module drives for the cable-category comparison
          v
    components.guidance_panel - framing throughout

The twisted-pair experiment is an EDUCATIONAL MODEL, explicitly not a
real cabling-performance calculator: it combines length, interference,
and data-rate demand into a single illustrative "signal quality" score
using simple, clearly-documented arithmetic, not real electromagnetic or
information-theoretic calculations. Cable-category figures (frequency,
speed, distance) are the standard-defined values from the relevant
TIA/ISO cabling standards, not invented.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import term_browser

# --- Pure model: twisted-pair experiment (no Streamlit) --------------------
# Simplified educational model - see module docstring. "Quality" is a
# 0-100 illustrative score, not a real measurement of any kind.

_STANDARD_RATES_MBPS: dict[str, int] = {
    "10BASE-T (10 Mbps)": 10,
    "100BASE-TX (100 Mbps)": 100,
    "1000BASE-T (1 Gbps)": 1000,
    "10GBASE-T (10 Gbps)": 10000,
}


def estimate_signal_quality(length_m: float, interference_level: int, standard_mbps: int) -> float:
    """Return an illustrative 0-100 signal quality score.

    Simplified educational model: quality drops as length increases,
    drops as interference increases, and drops faster at a given length
    when the demanded data rate is higher (higher rates are more
    sensitive to both distance and interference in real cabling too, but
    this specific formula is illustrative, not a real calculation).
    """
    rate_sensitivity = min(1.0, standard_mbps / 10000)  # 0 (10BASE-T) to 1 (10GBASE-T)
    length_penalty = min(70.0, (length_m / 100) * (30 + 40 * rate_sensitivity))
    interference_penalty = min(30.0, interference_level * (3 + 2 * rate_sensitivity))
    return max(0.0, 100.0 - length_penalty - interference_penalty)


def quality_label(quality: float) -> str:
    if quality >= 80:
        return "Excellent"
    if quality >= 55:
        return "Usable, some errors likely"
    if quality >= 30:
        return "Degraded - frequent errors likely"
    return "Link likely to fail"


# --- Section registry --------------------------------------------------

def render(config: dict[str, Any] | None = None) -> None:
    """Render one section of the copper explorer.

    config:
        instance_id: namespaces state (default "default").
        section: "twisted_pair" (default) or "cable_categories".
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "twisted_pair")

    if section == "cable_categories":
        _render_cable_categories(instance_id)
    else:
        _render_twisted_pair(instance_id)


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("copper_explorer_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("copper_explorer_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True


# --- Section 1: Twisted Pair --------------------------------------------


def _render_twisted_pair(instance_id: str) -> None:
    st.markdown("#### 🧵 Twisted-Pair Copper")
    key = f"copper_{instance_id}_tp"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Twisted-pair copper carries an electrical signal over pairs of insulated copper wires, "
            "twisted together. Let's see why the twisting matters, then experiment with what "
            "degrades the signal.",
            why="Understanding what weakens a copper link is the foundation for understanding cable "
                "categories, Ethernet standards, and eventually choosing a medium for a real link.",
        )
        with st.expander("📖 Learn more: why twist the pairs at all?"):
            st.markdown(
                "An electrical signal on a wire radiates a small amount of **electromagnetic "
                "interference (EMI)** - unwanted electrical noise - and can also pick up interference "
                "from nearby sources. If two wires run perfectly parallel, interference tends to affect "
                "one wire more than the other, corrupting the signal. Twisting each pair together "
                "means both wires in the pair pick up nearly identical interference, which the "
                "receiving end can largely cancel out by comparing the two wires against each other.\n\n"
                "**Crosstalk** is a related, separate problem: interference from *one pair* in the same "
                "cable leaking into a *neighboring pair*. Different pairs are twisted at different "
                "rates specifically to reduce how much they interfere with each other."
            )

    st.session_state[key] = True

    col1, col2 = st.columns(2)
    with col1:
        length = st.slider("Cable length (meters)", 1, 150, 50, key=f"{key}_length")
        interference = st.slider("Interference level (0 = none, 10 = severe)", 0, 10, 2, key=f"{key}_interference")
    with col2:
        standard_label = st.selectbox("Data rate / standard", list(_STANDARD_RATES_MBPS.keys()), index=2, key=f"{key}_standard")

    _mark_interacted(instance_id)

    standard_mbps = _STANDARD_RATES_MBPS[standard_label]
    quality = estimate_signal_quality(length, interference, standard_mbps)
    label = quality_label(quality)

    st.progress(quality / 100, text=f"Signal quality: {quality:.0f}/100 - {label}")
    if length > 100:
        st.warning(
            f"⚠️ {length} m exceeds the standard 100 m maximum run length most Ethernet-over-copper "
            "standards are specified for - a real installation would need a repeater or a different medium."
        )

    guidance_panel.render_observation(
        f"At {length} m with interference level {interference}, requesting {standard_label}, "
        f"the signal quality is **{label.lower()}**."
    )
    guidance_panel.render_explanation(
        "Higher data rates are more sensitive to both distance and interference than lower ones - "
        "10BASE-T tolerates conditions that would make 10GBASE-T unreliable at the same length. This "
        "is exactly why higher-speed standards generally need better cable categories and shorter "
        "practical runs, which the next section covers."
    )
    with st.expander("📖 Learn more: this is a simplified model"):
        st.markdown(
            "This experiment uses an illustrative 0-100 score combining length, interference, and "
            "demanded rate - it is **not** a real electromagnetic or information-theoretic "
            "calculation. Real cabling performance depends on the specific cable's construction, "
            "connector quality, installation practices, and the exact standard's signal-processing "
            "techniques."
        )
    guidance_panel.render_next_step("See how cable categories relate to what data rates and distances they support.")


# --- Section 2: Cable Categories (reuses term_browser) -----------------

CABLE_CATEGORY_TERMS: list[dict[str, Any]] = [
    {
        "id": "cat5", "icon": "🔌", "name": "Cat5",
        "tagline": "The original Category 5 cable - largely superseded by Cat5e today.",
        "role": "Up to 100 Mbps (100BASE-TX) reliably; not specified for Gigabit", "scope": "100 MHz rated bandwidth",
        "example": "Historical - effectively obsolete for new installations",
        "details": (
            "Plain Cat5 (not Cat5e) was standardized for 100 MHz and 100BASE-TX (100 Mbps). It was "
            "sometimes used for Gigabit in practice, but was never formally specified for it the way "
            "Cat5e was - Cat5e's stricter crosstalk requirements are exactly what made reliable Gigabit "
            "over twisted-pair copper practical. New installations use Cat5e or better today."
        ),
    },
    {
        "id": "cat5e", "icon": "🔌", "name": "Cat5e",
        "tagline": "Enhanced Cat5 - the long-standing baseline for Gigabit Ethernet.",
        "role": "Up to 1 Gbps (1000BASE-T) at 100 m", "scope": "100 MHz rated bandwidth",
        "example": "Common in older office and home installations, still widely deployed",
        "details": (
            "Cat5e (\"enhanced Category 5\") is rated for 100 MHz and supports 1000BASE-T "
            "(1 Gbps) over the standard 100 m maximum run. It does *not* reliably support "
            "10GBASE-T except over much shorter runs than 100 m - \"it's a Gigabit cable\" is a "
            "simplification, not a hard limit that never changes with distance."
        ),
    },
    {
        "id": "cat6", "icon": "🔌", "name": "Cat6",
        "tagline": "Higher-bandwidth cable supporting 10 Gbps at reduced distance.",
        "role": "1 Gbps at 100 m, or 10 Gbps at up to ~55 m", "scope": "250 MHz rated bandwidth",
        "example": "Common in newer office installations wanting headroom for future upgrades",
        "details": (
            "Cat6 is rated for 250 MHz and reliably supports 1000BASE-T over the full 100 m. It can "
            "support 10GBASE-T, but typically only over a **reduced distance (roughly up to 55 m)** "
            "due to crosstalk between pairs at that speed - a clear example of \"higher category\" "
            "not automatically meaning \"full speed at full distance.\""
        ),
    },
    {
        "id": "cat6a", "icon": "🔌", "name": "Cat6a",
        "tagline": "Augmented Cat6 - full 10 Gbps at the full 100 m run.",
        "role": "10 Gbps (10GBASE-T) at the full 100 m", "scope": "500 MHz rated bandwidth",
        "example": "Standard choice for new installations wanting reliable 10 Gbps",
        "details": (
            "Cat6a (\"augmented Category 6\") is rated for 500 MHz with improved shielding and "
            "construction that reduces crosstalk enough to support the full 10GBASE-T standard over "
            "the complete 100 m run - unlike plain Cat6."
        ),
    },
    {
        "id": "cat7", "icon": "🔌", "name": "Cat7",
        "tagline": "Individually shielded pairs, rated for very high frequency - but non-standard connectors limit Ethernet use.",
        "role": "10 Gbps and beyond in lab/industrial contexts", "scope": "600 MHz rated bandwidth",
        "example": "More common in specialized/industrial contexts than typical office Ethernet",
        "details": (
            "Cat7 is rated for 600 MHz with individually shielded pairs for excellent crosstalk "
            "resistance. It's less common for standard office Ethernet deployments than Cat6a, partly "
            "because Cat7 was standardized with a different connector (GG45/TERA) rather than the "
            "familiar RJ45 used throughout mainstream Ethernet cabling."
        ),
    },
    {
        "id": "cat8", "icon": "🔌", "name": "Cat8",
        "tagline": "Very high bandwidth for short, high-speed runs - built for data centers, not typical office cabling.",
        "role": "25/40 Gbps over short runs (up to 30 m)", "scope": "2000 MHz rated bandwidth",
        "example": "Data-center switch-to-switch or switch-to-server connections",
        "details": (
            "Cat8 is rated for 2000 MHz and supports 25GBASE-T/40GBASE-T, but only over short runs "
            "(around 30 m) - it's designed for data-center equipment interconnects, not for cabling "
            "an entire office floor the way Cat5e/Cat6/Cat6a typically are."
        ),
    },
]


def _render_cable_categories(instance_id: str) -> None:
    st.markdown("#### 🏷️ Copper Cable Categories")
    guidance_panel.render_task_intro(
        "Compare Cat5e through Cat8 - what each is actually rated for, not just its name.",
        why="\"Higher category = automatically faster in every situation\" is an oversimplification - "
            "distance, and what standard you're actually trying to run, both matter just as much.",
        look_for="How supported speed changes with distance, not just with category name.",
    )
    _mark_interacted(instance_id)
    term_browser.render({
        "instance_id": f"{instance_id}_categories", "mode": "cards", "terms": CABLE_CATEGORY_TERMS,
    })
    with st.expander("📖 Learn more: standard-defined vs. typical deployment"):
        st.markdown(
            "The frequency ratings and Ethernet-standard support above come from the relevant "
            "TIA/ISO cabling standards - they're the officially defined capabilities. Actual "
            "real-world performance can vary with cable quality, connector quality, and installation "
            "practices (bend radius, untwisting at connectors, proximity to interference sources), "
            "so a poorly-installed Cat6a run can underperform a well-installed Cat6 run in practice, "
            "even though Cat6a is rated higher on paper."
        )
    guidance_panel.render_next_step("See how these cable categories map onto actual Ethernet standards over time.")