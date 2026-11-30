"""Autonomous systems and BGP path selection.

    Story / Sandbox
          v
    Pure path-selection function (this module) - a genuinely simplified
    but real ordered-rule selection over LOCAL_PREF, AS_PATH length, and
    MED, explicitly labeled as a simplification of real BGP
          v
    Streamlit rendering - AS concept, BGP intro, and an interactive
    path-selection simulator
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel


def select_bgp_path(paths: list[dict[str, Any]]) -> dict[str, Any]:
    """Select the best path from a simplified BGP decision process.

    Each path dict needs: "label", "as_path" (list of AS numbers),
    "local_pref" (int), "med" (int). Applies, in order: highest
    LOCAL_PREF wins; if tied, shortest AS_PATH wins; if still tied,
    lowest MED wins. This is a deliberately simplified subset of the real
    BGP best-path algorithm (see the module's rendered "not a complete
    implementation" note) - not the full ordered rule list real
    implementations use.
    """
    if not paths:
        raise ValueError("No candidate paths given.")
    remaining = list(paths)

    max_local_pref = max(p["local_pref"] for p in remaining)
    remaining = [p for p in remaining if p["local_pref"] == max_local_pref]
    if len(remaining) == 1:
        return remaining[0]

    min_as_path_len = min(len(p["as_path"]) for p in remaining)
    remaining = [p for p in remaining if len(p["as_path"]) == min_as_path_len]
    if len(remaining) == 1:
        return remaining[0]

    min_med = min(p["med"] for p in remaining)
    remaining = [p for p in remaining if p["med"] == min_med]
    return remaining[0]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "as_intro")
    renderer = {
        "as_intro": _render_as_intro,
        "bgp_intro": _render_bgp_intro,
        "path_selector": _render_path_selector,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown bgp_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("bgp_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("bgp_instances", {})[instance_id] = True


# --- Section 1: Autonomous Systems ------------------------------------


def _render_as_intro(instance_id: str) -> None:
    st.markdown("#### 🌐 Autonomous Systems")
    guidance_panel.render_task_intro(
        "Trace a path from the university's network all the way to a destination website, one AS at a time.",
        why="Everything so far (RIP, OSPF) routes *within* one organization's network. The Internet itself is really a network of separately-managed networks - this is the next level up.",
    )
    _mark_interacted(instance_id)

    st.code("University AS\n   ↓\nISP AS\n   ↓\nTransit AS\n   ↓\nCloud Provider AS\n   ↓\nWebsite AS", language=None)

    guidance_panel.render_explanation(
        "An **Autonomous System (AS)** is a network or collection of networks under common routing "
        "administration and policy - the university's whole campus network (everything you've built "
        "so far in this course) is one single AS from the outside world's point of view. Routing "
        "*within* one AS (what RIP and OSPF do) is called **intra-domain routing**. Routing "
        "*between* autonomous systems - deciding how traffic crosses from the university's AS to the "
        "ISP's AS to eventually reach a website's AS - is **inter-domain routing**, and it needs a "
        "fundamentally different protocol."
    )
    guidance_panel.render_next_step("Meet that protocol: BGP.")


# --- Section 2: BGP Intro --------------------------------------------------


def _render_bgp_intro(instance_id: str) -> None:
    st.markdown("#### 🌍 BGP: Border Gateway Protocol")
    guidance_panel.render_task_intro(
        "Read through what BGP actually optimizes for, before touching the simulator.",
        why="It's tempting to assume BGP just finds the shortest path, the way OSPF does - it doesn't, and that difference matters.",
    )
    _mark_interacted(instance_id)

    st.info(
        "**BGP is the primary inter-domain routing protocol used to exchange reachability "
        "information between autonomous systems on the Internet.**"
    )
    st.warning(
        "BGP is **strongly policy-driven** - it is *not* simply \"the protocol that finds the "
        "shortest route.\" Business relationships, cost, and administrative preference all "
        "influence which path actually gets chosen, sometimes overriding what would otherwise "
        "look like the \"shorter\" path."
    )

    with st.expander("📖 Learn more: the attributes BGP actually considers"):
        st.markdown(
            "- **AS_PATH** - the sequence of AS numbers a route has passed through, roughly playing "
            "the role RIP's hop count plays, but for AS-level paths instead of router-level hops.\n"
            "- **NEXT_HOP** - the IP address to actually send traffic to, to follow this route.\n"
            "- **LOCAL_PREF** - a locally-configured preference value; higher is generally more "
            "preferred, and it's considered *before* AS_PATH length in typical BGP path selection.\n"
            "- **MED (Multi-Exit Discriminator)** - a hint one AS gives another about which of "
            "several entry points it prefers traffic to use, generally only compared as a "
            "lower-priority tiebreaker.\n"
            "- **Route policy / filtering** - administrators can explicitly permit, deny, or "
            "otherwise influence which routes are advertised or accepted at all, entirely "
            "independent of any of the above."
        )
    guidance_panel.render_next_step("See these attributes actually decide a path selection, interactively.")


# --- Section 3: Path Selector ----------------------------------------------

_DEFAULT_PATHS = [
    {"label": "Path via AS 200", "as_path": [100, 200, 400], "local_pref": 100, "med": 0},
    {"label": "Path via AS 300", "as_path": [100, 300, 400], "local_pref": 100, "med": 0},
]


def _render_path_selector(instance_id: str) -> None:
    st.markdown("#### 🧮 BGP Path Selection Simulator")
    key = f"bgp_{instance_id}_selector"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Adjust LOCAL_PREF and MED for each path below, and watch which one BGP actually selects.",
            why="Reading about policy attributes is one thing - watching a shorter AS_PATH lose to a higher-LOCAL_PREF alternative makes the point concrete.",
            look_for="A case where the path with more AS hops still wins.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.code("            AS 100\n           /      \\\n      AS 200        AS 300\n           \\      /\n            AS 400", language=None)

    paths = []
    cols = st.columns(2)
    for column, default in zip(cols, _DEFAULT_PATHS):
        with column:
            st.markdown(f"**{default['label']}**")
            st.caption(f"AS_PATH: {' → '.join(str(a) for a in default['as_path'])}")
            local_pref = st.slider("LOCAL_PREF", 50, 200, default["local_pref"], key=f"{key}_{default['label']}_lp")
            med = st.slider("MED", 0, 50, default["med"], key=f"{key}_{default['label']}_med")
            paths.append({**default, "local_pref": local_pref, "med": med})

    best = select_bgp_path(paths)
    st.success(f"**Selected: {best['label']}**")

    st.markdown("**Why this path won**")
    max_lp = max(p["local_pref"] for p in paths)
    if best["local_pref"] == max_lp and len({p["local_pref"] for p in paths}) > 1:
        st.markdown(f"Highest LOCAL_PREF ({best['local_pref']}) decided it - AS_PATH length wasn't even considered.")
    else:
        shortest = min(len(p["as_path"]) for p in paths)
        if len(best["as_path"]) == shortest and len({len(p["as_path"]) for p in paths}) > 1:
            st.markdown(f"LOCAL_PREF was tied, so the shorter AS_PATH ({len(best['as_path'])} hops) decided it.")
        else:
            st.markdown(f"LOCAL_PREF and AS_PATH length were both tied, so the lower MED ({best['med']}) decided it.")

    guidance_panel.render_explanation(
        "Try setting one path's LOCAL_PREF meaningfully higher than the other's, even though both "
        "AS_PATHs are the same length - notice that path wins regardless of AS_PATH. LOCAL_PREF is "
        "checked *before* AS_PATH length in this simplified model, exactly mirroring real BGP's "
        "actual priority ordering."
    )
    with st.expander("⚠️ This is a simplified educational model"):
        st.markdown(
            "Production BGP implementations evaluate a longer, more detailed ordered list of "
            "criteria (including things like origin type, eBGP-vs-iBGP preference, and "
            "router/neighbor IDs as final tiebreakers) that this simulator doesn't attempt to model. "
            "The three-step ordering shown here (LOCAL_PREF, then AS_PATH length, then MED) captures "
            "the general shape of real BGP path selection without being a complete implementation."
        )
    guidance_panel.render_next_step("With BGP covered, the last addressing tool worth understanding is route summarization - already covered earlier, so let's connect everything together.")