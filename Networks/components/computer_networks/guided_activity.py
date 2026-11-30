"""Generic guided-activity wrapper for teaching-oriented mission stages.

Wraps an existing tool (ICMP, ARP, DNS, IP Configuration, Network Graph)
with the platform's standard guided-learning framing:

    🧭 task + 💡 why + 🔎 what to look for   (before)
              v
    the actual existing component, completely unmodified
              v
    ✅ what happened + ➡️ what's next          (after, once the underlying
                                                 tool reports itself complete)

This module never builds a new simulation or duplicates any tool's
rendering logic - it only orchestrates existing ones through their public
render()/is_complete() APIs, generalizing the same before/action/after
pattern components.computer_networks.guided_network_task already applies specifically to
network_graph. Deliberately NOT used for the final troubleshooting
challenge (components.computer_networks.diagnostic_challenge), which is the one place in a
mission where guidance should be intentionally reduced.

Imports the underlying tool modules directly (not through
visualization_registry) to avoid a circular import, matching the same
pattern already used by components.computer_networks.diagnostic_challenge.
"""

from __future__ import annotations

from typing import Any, Callable

import streamlit as st

from components import guidance_panel
from components.computer_networks import arp_simulator, dns_explorer, icmp_simulator, ip_configuration, network_graph

# identifier -> (render function, is_complete function or None).
# None means the wrapped tool has no notion of "done" (e.g. IP Configuration
# is an open-ended inspector, not a step-by-step simulation) - the "after"
# panel is then shown unconditionally, right after the tool.
_TOOLS: dict[str, tuple[Callable[[dict[str, Any]], None], Callable[[str], bool] | None]] = {
    "icmp": (icmp_simulator.render, icmp_simulator.is_complete),
    "arp": (arp_simulator.render, arp_simulator.is_complete),
    "dns": (dns_explorer.render, dns_explorer.is_complete),
    "ip_configuration": (ip_configuration.render, None),
    "network_graph": (network_graph.render, None),
}


def render(config: dict[str, Any] | None = None) -> None:
    """Render a guided activity wrapping one existing tool.

    config:
        instance_id: namespaces this wrapper's own state (default "default").
        component: which tool to wrap - one of _TOOLS' keys.
        component_config: config passed straight through to that tool. Its
            own instance_id defaults to f"{instance_id}_tool" if not given.
        task: {"instruction": str, "why": str (optional), "look_for": str (optional)}
            shown before the tool.
        result: {"success": str, "next_hint": str (optional)} shown after
            the tool, once it's complete (or immediately, for tools with
            no completion concept).
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    component = config.get("component")
    task = config.get("task", {})
    result = config.get("result", {})

    if component not in _TOOLS:
        st.error(f"Guided activity references unknown component '{component}'.")
        return
    render_fn, is_complete_fn = _TOOLS[component]

    component_config = dict(config.get("component_config", {}))
    component_config.setdefault("instance_id", f"{instance_id}_tool")

    guidance_panel.render_task_intro(
        task.get("instruction", ""), task.get("why"), task.get("look_for")
    )
    st.divider()
    render_fn(component_config)
    st.divider()

    completed = is_complete_fn(component_config["instance_id"]) if is_complete_fn else True
    _record_completion(instance_id, completed)

    if completed and result:
        guidance_panel.render_success(result.get("success", ""), result.get("next_hint"))


def _record_completion(instance_id: str, completed: bool) -> None:
    all_instances = st.session_state.setdefault("guided_activity_instances", {})
    all_instances[instance_id] = {"completed": completed}


def is_complete(instance_id: str) -> bool:
    """Whether this guided activity's wrapped tool has reported completion.

    Used by the Mission Engine to gate stage progression when a stage sets
    require_completion: true.
    """
    state = st.session_state.get("guided_activity_instances", {}).get(instance_id)
    return bool(state and state["completed"])