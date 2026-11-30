"""Guided, single-task exploration of a network graph.

Wraps the existing Network Graph in guided mode (see
components.computer_networks.network_graph's `guided` config flag) with one specific,
config-driven task - "find the switch", "send a message from A to B" -
and drives the reusable guidance panel through:

    Instruction -> student action -> network state -> explanation -> next step

This module owns none of the graph rendering, model logic, or Plotly
figure-building itself; it only reads back what the student selected via
network_graph's public getters and decides whether the task is complete.
Reusable for any future mission wanting the same "find/select/send, then
explain" pattern - the task text and target are entirely config-driven, so
nothing about a specific device or scenario is hard-coded here.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import network_graph


def render(config: dict[str, Any] | None = None) -> None:
    """Render one guided task around an embedded Network Graph.

    config:
        instance_id: namespaces state (default "default").
        network: {"nodes": [...], "links": [...]} for the embedded graph
            (same shape network_graph.NetworkModel.from_config expects).
        task: a dict describing the task. One of two shapes:
            {"kind": "select_node", "target": <node id>,
             "instruction": str, "why": str (optional),
             "success": str, "next_hint": str (optional)}
            {"kind": "send", "source": <node id>, "destination": <node id>,
             "instruction": str, "why": str (optional),
             "success": str, "next_hint": str (optional)}
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    task = config.get("task", {})
    graph_instance_id = f"{instance_id}_graph"

    network_config = dict(config.get("network", {}))
    network_config["instance_id"] = graph_instance_id
    network_config["guided"] = True

    # The guidance panel needs to reflect state *after* the student's latest
    # selection, but that selection is only written into network_graph's
    # state while it renders below. A placeholder lets the panel appear
    # first visually while still being filled in after the graph runs.
    guidance_placeholder = st.empty()
    st.divider()
    network_graph.render(network_config)

    completed = _is_task_done(graph_instance_id, task)
    _record_completion(instance_id, completed)

    with guidance_placeholder.container():
        if completed:
            guidance_panel.render_success(task.get("success", "Well done."), task.get("next_hint"))
        else:
            guidance_panel.render_instruction(task.get("instruction", ""), task.get("why"))


def _is_task_done(graph_instance_id: str, task: dict[str, Any]) -> bool:
    kind = task.get("kind")
    if kind == "select_node":
        return network_graph.get_selected_node(graph_instance_id) == task.get("target")
    if kind == "send":
        source, destination = network_graph.get_source_destination(graph_instance_id)
        return source == task.get("source") and destination == task.get("destination")
    return False


def _record_completion(instance_id: str, completed: bool) -> None:
    all_instances = st.session_state.setdefault("guided_network_task_instances", {})
    all_instances[instance_id] = {"completed": completed}


def is_complete(instance_id: str) -> bool:
    """Whether this guided task has been completed. Used by the Mission
    Engine to gate stage progression when a stage sets require_completion: true.
    """
    state = st.session_state.get("guided_network_task_instances", {}).get(instance_id)
    return bool(state and state["completed"])