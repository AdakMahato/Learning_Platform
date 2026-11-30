"""Port roles: root port, path cost, designated port, and building the full spanning tree.

    Story / Sandbox
          v
    components.computer_networks.stp_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.stp_model import has_loop, select_best_path, spanning_tree_edges, total_path_cost


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "root_port")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown stp_port_roles section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("stp_ports_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("stp_ports_instances", {})[instance_id] = True


# --- Section 1: Root Port ------------------------------------------


def _render_root_port(instance_id: str) -> None:
    st.markdown("#### 🎯 Root Port")
    guidance_panel.render_task_intro(
        "Read through what every non-root switch needs to figure out.",
        why="Root bridge selection was step one - now each other switch needs its own path toward it.",
    )
    _mark_interacted(instance_id)

    st.code("A = Root\n  |\n  B\n  |\n  C", language=None)
    st.info("**Root port:** the port providing the best path toward the root bridge, on a non-root switch.")

    guidance_panel.render_next_step("See exactly how 'best path' gets calculated - with real numbers.")


# --- Section 2: Path Cost Calculations -----------------------------


def _render_path_cost_calculations(instance_id: str) -> None:
    st.markdown("#### 🧮 Path Cost Calculations")
    guidance_panel.render_task_intro(
        "Compare two possible paths from switch C toward the root, and see which one STP prefers.",
        why="This is a real calculation, not a narrated conclusion - you can reproduce it by hand.",
        look_for="That the lower total cost wins, even though it might not be the path with fewer hops.",
    )
    _mark_interacted(instance_id)

    paths = [{"name": "C → B → A", "costs": [4, 4]}, {"name": "C → D → A", "costs": [2, 10]}]
    for p in paths:
        st.code(f"{p['name']}:\n" + " + ".join(str(c) for c in p["costs"]) + f" = {total_path_cost(p['costs'])}", language=None)

    best = select_best_path(paths)
    st.success(f"**Preferred path:** {best['name']} (total cost {best['total']})")

    guidance_panel.render_explanation(
        "The lower-cost path is preferred under this simplified STP model - `C → B → A` totals 8, "
        "beating `C → D → A` at 12, even though both are two hops. Cost, not hop count, is what "
        "actually drives this decision."
    )
    with st.expander("📖 Learn more: where do these costs come from?"):
        st.caption("STP path cost is associated with the cost assigned to links. Real STP path-cost values depend on the protocol/implementation and configured standards - not one universal historical table. These specific numbers are educational simulation values.")
    guidance_panel.render_next_step("Try changing the costs yourself and watch the preferred path change.")


# --- Section 3: Interactive Cost Comparison -----------------------------


def _render_interactive_cost(instance_id: str) -> None:
    st.markdown("#### ✍️ Change the Costs Yourself")
    key = f"stp_ports_{instance_id}_interactive_cost"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Adjust the link costs below and watch which path STP prefers.",
            why="Seeing the preferred path actually flip as you change costs makes the calculation feel real, not memorized.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        cb = st.slider("C → B cost", 1, 20, 4, key=f"{key}_cb")
        ba = st.slider("B → A cost", 1, 20, 4, key=f"{key}_ba")
    with col2:
        cd = st.slider("C → D cost", 1, 20, 2, key=f"{key}_cd")
        da = st.slider("D → A cost", 1, 20, 10, key=f"{key}_da")

    paths = [{"name": "C → B → A", "costs": [cb, ba]}, {"name": "C → D → A", "costs": [cd, da]}]
    best = select_best_path(paths)
    for p in paths:
        marker = "✅" if p["name"] == best["name"] else "  "
        st.code(f"{marker} {p['name']}: {' + '.join(str(c) for c in p['costs'])} = {total_path_cost(p['costs'])}", language=None)

    guidance_panel.render_next_step("Learn the counterpart to the root port: the port responsible for a segment, not a switch.")


# --- Section 4: Designated Port -----------------------------------------


def _render_designated_port(instance_id: str) -> None:
    st.markdown("#### 🔵 Designated Port")
    guidance_panel.render_task_intro(
        "Read through what a designated port is responsible for.",
        why="Root ports look toward the root; designated ports look toward everything else.",
    )
    _mark_interacted(instance_id)

    st.code("Switch A\n   |\n Segment\n   |\nSwitch B", language=None)
    st.info("**Designated port:** for a given network segment, the port STP selects to be responsible for forwarding traffic toward that segment.")

    guidance_panel.render_next_step("See all three roles together on one clear topology.")


# --- Section 5: Root / Designated / Alternate --------------------------


def _render_root_designated_alternate(instance_id: str) -> None:
    st.markdown("#### 🎨 Root, Designated, and Alternate Ports")
    guidance_panel.render_task_intro(
        "Look at a topology with all three port roles labeled at once.",
        why="Seeing them together, not one at a time, is what makes the full picture click.",
    )
    _mark_interacted(instance_id)

    st.markdown("🟢 **Root Port** - best path toward the root, on a non-root switch")
    st.markdown("🔵 **Designated Port** - responsible for forwarding toward its segment")
    st.markdown("🟡 **Alternate / Non-forwarding Port** - a redundant path, kept available but not currently used")

    st.code("Root bridge: no root port (it IS the reference point)\nNon-root switch: has exactly one root port\nRedundant path: can become an alternate/non-forwarding path", language=None)
    with st.expander("📖 Learn more: terminology across STP versions"):
        st.caption("This story uses RSTP-era terminology (\"alternate\" port) where appropriate, since it's the more modern and commonly deployed model - classic STP originally used slightly different port-state terminology, covered in the RSTP comparison section.")

    guidance_panel.render_next_step("Build a complete spanning tree yourself, guided through every decision.")


# --- Section 6: Build the STP Tree (guided) ------------------------------

_TREE_TOPOLOGY = {
    "nodes": ["A", "B", "C", "D"],
    "edges": [
        {"a": "A", "b": "B", "cost": 4}, {"a": "A", "b": "C", "cost": 4},
        {"a": "B", "b": "D", "cost": 4}, {"a": "C", "b": "D", "cost": 4},
    ],
    "switches": [
        {"name": "A", "priority": 24576, "mac": "AA:AA:AA:AA:AA:AA"},
        {"name": "B", "priority": 32768, "mac": "BB:BB:BB:BB:BB:BB"},
        {"name": "C", "priority": 32768, "mac": "CC:CC:CC:CC:CC:CC"},
        {"name": "D", "priority": 32768, "mac": "DD:DD:DD:DD:DD:DD"},
    ],
}


def _render_build_tree(instance_id: str) -> None:
    st.markdown("#### 🏗️ Build the STP Tree")
    key = f"stp_ports_{instance_id}_build"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Answer each guided question about this four-switch topology, one decision at a time.",
            why="This combines every skill from this story so far: root selection, path cost, and loop-free tree construction.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    from components.computer_networks.stp_model import select_root_bridge
    st.code("      A\n     / \\\n    B   C\n     \\ /\n      D\n\n(all link costs: 4)", language=None)

    st.markdown("**Q1: Which switch should be root?**")
    root_answer = st.radio("Root bridge", ["A", "B", "C", "D"], key=f"{key}_root", index=None)
    root = select_root_bridge(_TREE_TOPOLOGY["switches"])
    if root_answer:
        st.success(f"Correct - {root['name']} has the lowest priority (24576).") if root_answer == root["name"] else st.error(f"Actually {root['name']} - lowest priority wins.")

    st.markdown("**Q2: Should D's link go through B or C?**")
    d_answer = st.radio("D's forwarding link", ["Through B", "Through C", "Both"], key=f"{key}_d", index=None)
    if d_answer:
        if d_answer == "Both":
            st.error("That would create a loop - D → B → A and D → C → A would both be active simultaneously.")
        else:
            st.success("Either single path works - both cost the same (8), so this is a legitimate tie the actual protocol would resolve using additional tie-breaking rules not covered in depth here.")

    if root_answer and d_answer:
        tree = spanning_tree_edges(_TREE_TOPOLOGY["nodes"], _TREE_TOPOLOGY["edges"])
        st.markdown("**Resulting spanning tree (computed):**")
        for e in tree:
            st.code(f"{e['a']} - {e['b']} (cost {e['cost']}) - FORWARDING", language=None)
        no_loop = not has_loop(_TREE_TOPOLOGY["nodes"], [(e["a"], e["b"]) for e in tree])
        st.success(f"Loop-free: {no_loop}")

    guidance_panel.render_next_step("See this exact idea applied back to the original two-switch campus scenario: blocking the redundant path.")


_SECTION_RENDERERS = {
    "root_port": _render_root_port,
    "path_cost_calculations": _render_path_cost_calculations,
    "interactive_cost": _render_interactive_cost,
    "designated_port": _render_designated_port,
    "root_designated_alternate": _render_root_designated_alternate,
    "build_tree": _render_build_tree,
}