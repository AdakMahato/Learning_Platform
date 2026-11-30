"""Reusable interactive network graph component.

Three concerns are kept deliberately separate:

  - NetworkModel: pure NetworkX graph state (nodes, links, attributes,
    failures, reachability). No Streamlit or Plotly code, so it can be
    tested and reused independently of rendering.
  - Figure building (_build_figure and friends): turns a NetworkModel plus
    UI selection state into a Plotly figure. Never mutates state.
  - render() + controls: Streamlit widgets that mutate a NetworkModel held
    in session state, then redraw. This is the only layer aware of Streamlit.

Any mission (or the Sandbox page) can call render(config) to embed this
graph. It owns its own simulation and visual state; the caller never reaches
into NetworkX or Plotly directly.
"""

from __future__ import annotations

from typing import Any

import networkx as nx
import plotly.graph_objects as go
import streamlit as st

NODE_TYPES = ("host", "router", "switch", "server", "access_point", "internet")

# Distinct marker shape per node type so device type never relies on color
# alone to be legible.
NODE_SYMBOLS: dict[str, str] = {
    "host": "circle",
    "router": "diamond",
    "switch": "square",
    "server": "hexagon",
    "access_point": "triangle-up",
    "internet": "hexagram",
}

NODE_ICONS: dict[str, str] = {
    "host": "💻",
    "router": "📡",
    "switch": "🔀",
    "server": "🖥️",
    "access_point": "📶",
    "internet": "☁️",
}

STATUS_COLORS = {"up": "#2ecc71", "failed": "#e74c3c"}


class NetworkConfigError(Exception):
    """Raised when a network configuration dict is invalid.

    Covers: missing/duplicate node ids, unknown node types, links that
    reference nonexistent nodes, self-loop links, and duplicate links.
    """


# --- Network model -----------------------------------------------------


class NetworkModel:
    """Pure NetworkX-backed network state: nodes, links, and failures.

    This class never touches Streamlit or Plotly, so it can be unit tested
    and reused by any future visualization or simulation that needs the
    same underlying network representation.
    """

    def __init__(self) -> None:
        self.graph: nx.Graph = nx.Graph()

    def add_node(
        self,
        node_id: str,
        node_type: str,
        label: str | None = None,
        ip: str | None = None,
        mac: str | None = None,
    ) -> None:
        if node_type not in NODE_TYPES:
            raise ValueError(f"Unknown node type '{node_type}'")
        self.graph.add_node(
            node_id,
            node_type=node_type,
            label=label or node_id,
            ip=ip,
            mac=mac,
            status="up",
        )

    def add_link(
        self,
        source: str,
        target: str,
        link_type: str = "ethernet",
        cost: float = 1.0,
        bandwidth: str | None = None,
    ) -> None:
        self.graph.add_edge(
            source,
            target,
            link_type=link_type,
            cost=cost,
            bandwidth=bandwidth,
            status="up",
        )

    def fail_node(self, node_id: str) -> None:
        self.graph.nodes[node_id]["status"] = "failed"

    def restore_node(self, node_id: str) -> None:
        self.graph.nodes[node_id]["status"] = "up"

    def fail_link(self, source: str, target: str) -> None:
        self.graph.edges[source, target]["status"] = "failed"

    def restore_link(self, source: str, target: str) -> None:
        self.graph.edges[source, target]["status"] = "up"

    def reset(self) -> None:
        """Restore every node and link to 'up', undoing all failures."""
        for _, data in self.graph.nodes(data=True):
            data["status"] = "up"
        for _, _, data in self.graph.edges(data=True):
            data["status"] = "up"

    def is_node_up(self, node_id: str) -> bool:
        return self.graph.nodes[node_id]["status"] == "up"

    def is_link_up(self, source: str, target: str) -> bool:
        return self.graph.edges[source, target]["status"] == "up"

    def _operational_subgraph(self) -> nx.Graph:
        """Return a view containing only up nodes and the up links between them."""
        up_nodes = [n for n, d in self.graph.nodes(data=True) if d["status"] == "up"]
        sub = self.graph.subgraph(up_nodes).copy()
        failed_edges = [(u, v) for u, v, d in sub.edges(data=True) if d["status"] == "failed"]
        sub.remove_edges_from(failed_edges)
        return sub

    def is_reachable(self, source: str, target: str) -> bool:
        """Whether target is reachable from source given current failures.

        A failed source or destination is always unreachable, even from/to
        itself. Two different up nodes are reachable only if an operational
        path connects them.
        """
        if source not in self.graph or target not in self.graph:
            return False
        if not self.is_node_up(source) or not self.is_node_up(target):
            return False
        if source == target:
            return True
        return nx.has_path(self._operational_subgraph(), source, target)

    def shortest_path(self, source: str, target: str) -> list[str] | None:
        """Return the operational shortest path as a list of node ids, or None."""
        if not self.is_reachable(source, target):
            return None
        if source == target:
            return [source]
        return nx.shortest_path(self._operational_subgraph(), source, target)

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "NetworkModel":
        """Build a NetworkModel from a config dict with "nodes" and "links" lists.

        Expected shape::

            {
              "nodes": [{"id": ..., "type": ..., "label": ..., "ip": ..., "mac": ..., "status": ...}, ...],
              "links": [{"source": ..., "target": ..., "type": ..., "cost": ..., "bandwidth": ..., "status": ...}, ...],
            }

        "links" is optional (an isolated set of nodes is valid). Every other
        field beyond "id"/"type" and "source"/"target" is optional. "status"
        defaults to "up"; set it to "failed" to have a mission/challenge
        start with a device or link already down, instead of requiring the
        student to break it themselves first.

        Raises:
            NetworkConfigError: If the configuration is invalid - missing or
                duplicate node ids, an unknown node type, a link referencing
                a nonexistent node, a self-loop link, or a duplicate link.
        """
        nodes = config.get("nodes", [])
        links = config.get("links", [])

        if not isinstance(nodes, list) or not nodes:
            raise NetworkConfigError("Network configuration must include a non-empty 'nodes' list.")
        if not isinstance(links, list):
            raise NetworkConfigError("Network configuration field 'links' must be a list.")

        model = cls()
        seen_node_ids: set[str] = set()

        for position, node in enumerate(nodes):
            if not isinstance(node, dict):
                raise NetworkConfigError(
                    f"Node {position} must be a mapping, got {type(node).__name__}."
                )
            node_id = node.get("id")
            node_type = node.get("type")
            if not node_id:
                raise NetworkConfigError(f"Node {position} is missing required field 'id'.")
            if node_id in seen_node_ids:
                raise NetworkConfigError(f"Duplicate node id '{node_id}'.")
            if node_type not in NODE_TYPES:
                raise NetworkConfigError(
                    f"Node '{node_id}' has unknown type '{node_type}'. "
                    f"Known types: {', '.join(NODE_TYPES)}"
                )
            seen_node_ids.add(node_id)
            model.add_node(
                node_id,
                node_type,
                label=node.get("label"),
                ip=node.get("ip"),
                mac=node.get("mac"),
            )
            if node.get("status") == "failed":
                model.fail_node(node_id)

        seen_links: set[frozenset[str]] = set()
        for position, link in enumerate(links):
            if not isinstance(link, dict):
                raise NetworkConfigError(
                    f"Link {position} must be a mapping, got {type(link).__name__}."
                )
            source = link.get("source")
            target = link.get("target")
            if not source or not target:
                raise NetworkConfigError(f"Link {position} is missing 'source' and/or 'target'.")
            if source == target:
                raise NetworkConfigError(
                    f"Link {position} connects '{source}' to itself, which isn't allowed."
                )
            if source not in seen_node_ids:
                raise NetworkConfigError(f"Link {position} references unknown node '{source}'.")
            if target not in seen_node_ids:
                raise NetworkConfigError(f"Link {position} references unknown node '{target}'.")
            link_key = frozenset((source, target))
            if link_key in seen_links:
                raise NetworkConfigError(f"Duplicate link between '{source}' and '{target}'.")
            seen_links.add(link_key)
            model.add_link(
                source,
                target,
                link_type=link.get("type", "ethernet"),
                cost=link.get("cost", 1.0),
                bandwidth=link.get("bandwidth"),
            )
            if link.get("status") == "failed":
                model.fail_link(source, target)

        return model


def build_default_network() -> NetworkModel:
    """Build the small default educational network: laptop - switch - router - server."""
    model = NetworkModel()
    model.add_node("laptop", "host", label="Laptop", ip="192.168.1.10", mac="AA:BB:CC:00:00:01")
    model.add_node("switch", "switch", label="Switch", mac="AA:BB:CC:00:00:02")
    model.add_node("router", "router", label="Router", ip="192.168.1.1", mac="AA:BB:CC:00:00:FF")
    model.add_node("server", "server", label="Server", ip="203.0.113.5", mac="AA:BB:CC:00:00:03")

    model.add_link("laptop", "switch", link_type="ethernet")
    model.add_link("switch", "router", link_type="ethernet")
    model.add_link("router", "server", link_type="wan")
    return model


# --- Streamlit state ----------------------------------------------------


def _build_network_model(config: dict[str, Any]) -> NetworkModel:
    """Build the NetworkModel this instance should start with.

    If config supplies a "nodes" list, the network is built from it via
    NetworkModel.from_config(). Otherwise the existing default educational
    network (laptop - switch - router - server) is used, so any caller that
    doesn't pass a custom topology keeps working exactly as before.
    """
    if "nodes" in config:
        return NetworkModel.from_config(config)
    return build_default_network()


def _get_instance_state(instance_id: str, config: dict[str, Any]) -> dict[str, Any]:
    """Return this graph instance's session-state slice, creating it if needed.

    instance_id namespaces state so the same component can be embedded more
    than once (e.g. by different missions) without the instances colliding.
    The network is only ever built once per instance_id - if the same
    instance_id is later called with different config, this cached model
    is what's used (config changes don't retroactively rebuild a running
    instance; use a different instance_id for a different network).
    """
    all_instances = st.session_state.setdefault("network_graph_instances", {})
    if instance_id not in all_instances:
        model = _build_network_model(config)
        # Layout is computed once from the full graph (failures never remove
        # nodes/edges, only mark status) so node positions stay stable across
        # reruns and failures.
        positions = nx.spring_layout(model.graph, seed=42)
        all_instances[instance_id] = {
            "model": model,
            "positions": positions,
            "selected_node": None,
            "selected_edge": None,
            "source": None,
            "destination": None,
        }
    return all_instances[instance_id]


# --- Public entry point --------------------------------------------------


def get_model(instance_id: str, config: dict[str, Any] | None = None) -> NetworkModel:
    """Return the NetworkModel backing a graph instance, creating it if needed.

    Lets another component (e.g. a protocol simulator) inspect or drive the
    same NetworkModel a network_graph instance displays - checking device
    status, resolving IPs to node ids, etc. - without duplicating any
    NetworkX construction logic. config is only used the first time this
    instance_id is seen; see _get_instance_state.
    """
    state = _get_instance_state(instance_id, config or {})
    return state["model"]


def set_highlight(
    instance_id: str,
    *,
    selected_node: str | None = None,
    source: str | None = None,
    destination: str | None = None,
) -> None:
    """Programmatically drive what a graph instance highlights.

    Lets another component (e.g. a protocol simulator) reuse the existing
    selected-node and source/destination-path highlighting instead of
    duplicating any rendering logic. Values are also written into the
    underlying selectbox widgets' state so the visible controls stay in
    sync with what's highlighted. Does nothing if the instance hasn't been
    created yet (call get_model/render first).
    """
    all_instances = st.session_state.setdefault("network_graph_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        return
    if selected_node is not None:
        state["selected_node"] = selected_node
        st.session_state[f"network_graph_{instance_id}_node_select"] = selected_node
    if source is not None:
        state["source"] = source
        st.session_state[f"network_graph_{instance_id}_source_select"] = source
    if destination is not None:
        state["destination"] = destination
        st.session_state[f"network_graph_{instance_id}_destination_select"] = destination


def get_selected_node(instance_id: str) -> str | None:
    """Return whichever node is currently selected in this graph instance.

    Lets another component (e.g. a guided task orchestrator) check what the
    student has selected, without reaching into session_state directly.
    Returns None if the instance doesn't exist yet or nothing is selected.
    """
    all_instances = st.session_state.get("network_graph_instances", {})
    state = all_instances.get(instance_id)
    return state.get("selected_node") if state else None


def get_source_destination(instance_id: str) -> tuple[str | None, str | None]:
    """Return this graph instance's current (source, destination) pair.

    Lets another component check what "send" pairing the student has
    chosen, without reaching into session_state directly.
    """
    all_instances = st.session_state.get("network_graph_instances", {})
    state = all_instances.get(instance_id)
    if not state:
        return None, None
    return state.get("source"), state.get("destination")


def render(config: dict[str, Any] | None = None) -> None:
    """Render an interactive network graph with controls and connectivity check.

    config["instance_id"] namespaces state if this component is embedded
    more than once in the same session. Passing config["nodes"] (and
    optionally config["links"]) builds a custom network via
    NetworkModel.from_config(); with no "nodes" key, the default educational
    network is used.

    config["guided"] (default False): when True, hides the fail/restore/
    reset controls (which read like a network-engineer's simulation tool)
    and shows only device selection and a "send a message" source/
    destination picker - intended for guided beginner missions. The
    Sandbox and any activity that genuinely needs failure controls should
    leave this False (the default); nothing about the underlying model or
    connectivity logic changes either way.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    guided = bool(config.get("guided", False))

    try:
        state = _get_instance_state(instance_id, config)
    except NetworkConfigError as exc:
        st.error(f"Invalid network configuration: {exc}")
        return

    model: NetworkModel = state["model"]

    if model.graph.number_of_nodes() == 0:
        st.warning("This network has no devices to display.")
        return

    if guided:
        _render_guided_controls(instance_id, state, model)
    else:
        _render_controls(instance_id, state, model)
    fig = _build_figure(state, model)
    st.plotly_chart(fig, width="stretch", key=f"network_graph_{instance_id}_chart")
    _render_connectivity_panel(state, model)


# --- Controls -------------------------------------------------------------


def _render_guided_controls(instance_id: str, state: dict[str, Any], model: NetworkModel) -> None:
    """A pared-down control set for guided/beginner contexts.

    Keeps device selection and the source/destination "send a message"
    picker (both of which guided tasks and the connectivity panel rely on),
    but hides fail/restore/reset - those read like a network engineer's
    simulation tool, not a beginner exploration activity. The underlying
    model and connectivity logic are identical either way; see _render_controls
    for the full control set used by the Sandbox and other advanced contexts.
    """
    node_ids = list(model.graph.nodes)
    node_labels = {n: _node_display_label(model, n) for n in node_ids}

    st.markdown("#### 🖱️ Explore")
    selected_node = st.selectbox(
        "Select a device to inspect",
        options=node_ids,
        format_func=lambda n: node_labels[n],
        key=f"network_graph_{instance_id}_node_select",
    )
    state["selected_node"] = selected_node
    state["selected_edge"] = None

    st.markdown("#### 📨 Send a Message")
    source_col, destination_col = st.columns(2)
    with source_col:
        source = st.selectbox(
            "From", options=node_ids, format_func=lambda n: node_labels[n],
            key=f"network_graph_{instance_id}_source_select",
        )
    with destination_col:
        destination_key = f"network_graph_{instance_id}_destination_select"
        destination_kwargs: dict[str, Any] = {}
        if destination_key not in st.session_state:
            destination_kwargs["index"] = min(1, len(node_ids) - 1)
        destination = st.selectbox(
            "To", options=node_ids, format_func=lambda n: node_labels[n],
            key=destination_key, **destination_kwargs,
        )
    state["source"] = source
    state["destination"] = destination


def _render_controls(instance_id: str, state: dict[str, Any], model: NetworkModel) -> None:
    node_ids = list(model.graph.nodes)
    node_labels = {n: _node_display_label(model, n) for n in node_ids}

    st.markdown("#### Network Controls")
    device_col, link_col = st.columns(2)

    with device_col:
        selected_node = st.selectbox(
            "Select a device",
            options=node_ids,
            format_func=lambda n: node_labels[n],
            key=f"network_graph_{instance_id}_node_select",
        )
        state["selected_node"] = selected_node

        fail_col, restore_col = st.columns(2)
        with fail_col:
            if st.button("🔻 Fail device", key=f"network_graph_{instance_id}_fail_node"):
                model.fail_node(selected_node)
                st.rerun()
        with restore_col:
            if st.button("🔺 Restore device", key=f"network_graph_{instance_id}_restore_node"):
                model.restore_node(selected_node)
                st.rerun()

    with link_col:
        edge_ids = list(model.graph.edges)
        if edge_ids:
            selected_edge = st.selectbox(
                "Select a link",
                options=edge_ids,
                format_func=lambda e: _edge_display_label(model, e),
                key=f"network_graph_{instance_id}_edge_select",
            )
            state["selected_edge"] = selected_edge

            fail_col, restore_col = st.columns(2)
            with fail_col:
                if st.button("🔻 Fail link", key=f"network_graph_{instance_id}_fail_edge"):
                    model.fail_link(*selected_edge)
                    st.rerun()
            with restore_col:
                if st.button("🔺 Restore link", key=f"network_graph_{instance_id}_restore_edge"):
                    model.restore_link(*selected_edge)
                    st.rerun()
        else:
            state["selected_edge"] = None
            st.caption("No links in this network.")

    if st.button("↺ Reset network", key=f"network_graph_{instance_id}_reset"):
        model.reset()
        st.rerun()

    st.markdown("#### Check Connectivity")
    source_col, destination_col = st.columns(2)
    with source_col:
        source = st.selectbox(
            "Source",
            options=node_ids,
            format_func=lambda n: node_labels[n],
            key=f"network_graph_{instance_id}_source_select",
        )
    with destination_col:
        destination_key = f"network_graph_{instance_id}_destination_select"
        # index is only a *first-render* default; once anything (including
        # set_highlight) has written to this key, passing index alongside an
        # existing session_state value triggers a Streamlit widget-policy
        # warning, so it's only supplied the first time this key is seen.
        destination_kwargs: dict[str, Any] = {}
        if destination_key not in st.session_state:
            destination_kwargs["index"] = min(1, len(node_ids) - 1)
        destination = st.selectbox(
            "Destination",
            options=node_ids,
            format_func=lambda n: node_labels[n],
            key=destination_key,
            **destination_kwargs,
        )
    state["source"] = source
    state["destination"] = destination


def _render_connectivity_panel(state: dict[str, Any], model: NetworkModel) -> None:
    source = state.get("source")
    destination = state.get("destination")
    if not source or not destination:
        return

    if source == destination:
        if model.is_node_up(source):
            st.info(f"Source and destination are the same device ({_short_label(model, source)}).")
        else:
            st.error(f"Connection: Unavailable ❌ ({_short_label(model, source)} is failed.)")
        return

    if model.is_reachable(source, destination):
        path = model.shortest_path(source, destination)
        path_labels = " → ".join(_short_label(model, n) for n in path)
        st.success(f"Connection: Available ✅ — path: {path_labels}")
    else:
        reason = _unreachable_reason(model, source, destination)
        st.error(f"Connection: Unavailable ❌ {reason}")


def _unreachable_reason(model: NetworkModel, source: str, destination: str) -> str:
    if not model.is_node_up(source):
        return f"({_short_label(model, source)} is failed.)"
    if not model.is_node_up(destination):
        return f"({_short_label(model, destination)} is failed.)"
    return "(No operational path exists between these devices.)"


# --- Rendering --------------------------------------------------------


def _build_figure(state: dict[str, Any], model: NetworkModel) -> go.Figure:
    positions: dict[str, Any] = state["positions"]
    selected_edge = state.get("selected_edge")
    source = state.get("source")
    destination = state.get("destination")

    highlighted_path: set[tuple[str, str]] = set()
    path_nodes: set[str] = set()
    if source and destination and source != destination:
        path = model.shortest_path(source, destination)
        if path:
            path_nodes = set(path)
            highlighted_path = {tuple(sorted((path[i], path[i + 1]))) for i in range(len(path) - 1)}

    edge_traces = _build_edge_traces(model, positions, selected_edge, highlighted_path)
    node_trace = _build_node_trace(model, positions, state.get("selected_node"), source, destination, path_nodes)

    fig = go.Figure(data=[*edge_traces, node_trace])
    fig.update_layout(
        showlegend=False,
        margin=dict(l=20, r=20, t=20, b=20),
        xaxis=dict(visible=False, showgrid=False, zeroline=False),
        yaxis=dict(visible=False, showgrid=False, zeroline=False),
        height=420,
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _build_edge_traces(
    model: NetworkModel,
    positions: dict[str, Any],
    selected_edge: tuple[str, str] | None,
    highlighted_path: set[tuple[str, str]],
) -> list[go.Scatter]:
    normal_x: list[Any] = []
    normal_y: list[Any] = []
    selected_x: list[Any] = []
    selected_y: list[Any] = []
    path_x: list[Any] = []
    path_y: list[Any] = []
    failed_x: list[Any] = []
    failed_y: list[Any] = []
    hover_x: list[Any] = []
    hover_y: list[Any] = []
    hover_text: list[str] = []

    for u, v, data in model.graph.edges(data=True):
        x0, y0 = positions[u]
        x1, y1 = positions[v]
        is_selected = selected_edge is not None and set(selected_edge) == {u, v}
        is_on_path = tuple(sorted((u, v))) in highlighted_path

        if data["status"] == "failed":
            failed_x += [x0, x1, None]
            failed_y += [y0, y1, None]
        elif is_on_path:
            path_x += [x0, x1, None]
            path_y += [y0, y1, None]
        elif is_selected:
            selected_x += [x0, x1, None]
            selected_y += [y0, y1, None]
        else:
            normal_x += [x0, x1, None]
            normal_y += [y0, y1, None]

        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        hover_x.append(mx)
        hover_y.append(my)
        status_label = "FAILED" if data["status"] == "failed" else "up"
        selection_label = " (selected)" if is_selected else ""
        hover_text.append(
            f"{_short_label(model, u)} \u2194 {_short_label(model, v)}<br>"
            f"Type: {data['link_type']} \u2022 Status: {status_label}{selection_label}"
        )

    traces: list[go.Scatter] = []
    if normal_x:
        traces.append(
            go.Scatter(
                x=normal_x, y=normal_y, mode="lines",
                line=dict(color="#95a5a6", width=2, dash="solid"),
                hoverinfo="skip",
            )
        )
    if path_x:
        traces.append(
            go.Scatter(
                x=path_x, y=path_y, mode="lines",
                line=dict(color="#3498db", width=5, dash="solid"),
                hoverinfo="skip",
            )
        )
    if selected_x:
        traces.append(
            go.Scatter(
                x=selected_x, y=selected_y, mode="lines",
                line=dict(color="#f39c12", width=4, dash="dot"),
                hoverinfo="skip",
            )
        )
    if failed_x:
        traces.append(
            go.Scatter(
                x=failed_x, y=failed_y, mode="lines",
                line=dict(color="#e74c3c", width=2, dash="dash"),
                hoverinfo="skip",
            )
        )
    # Invisible markers at edge midpoints, purely to carry hover text - Plotly
    # doesn't support hover on line traces at arbitrary points otherwise.
    traces.append(
        go.Scatter(
            x=hover_x, y=hover_y, mode="markers",
            marker=dict(size=14, color="rgba(0,0,0,0)"),
            hovertext=hover_text, hoverinfo="text",
        )
    )
    return traces


def _build_node_trace(
    model: NetworkModel,
    positions: dict[str, Any],
    selected_node: str | None,
    source: str | None,
    destination: str | None,
    path_nodes: set[str],
) -> go.Scatter:
    xs: list[Any] = []
    ys: list[Any] = []
    symbols: list[str] = []
    colors: list[str] = []
    sizes: list[int] = []
    line_widths: list[int] = []
    line_colors: list[str] = []
    texts: list[str] = []
    hover_texts: list[str] = []

    for node_id, data in model.graph.nodes(data=True):
        x, y = positions[node_id]
        xs.append(x)
        ys.append(y)
        symbols.append(NODE_SYMBOLS[data["node_type"]])

        is_failed = data["status"] == "failed"
        colors.append(STATUS_COLORS["failed"] if is_failed else STATUS_COLORS["up"])

        size = 32
        if node_id in (source, destination):
            size += 10
        if node_id == selected_node:
            size += 6
        sizes.append(size)

        line_width = 2
        line_color = "#2c3e50"
        if node_id in path_nodes and not is_failed:
            line_width = 4
            line_color = "#3498db"
        if node_id == selected_node:
            line_width = 4
            line_color = "#f39c12"
        line_widths.append(line_width)
        line_colors.append(line_color)

        role_tags = []
        if node_id == source:
            role_tags.append("SRC")
        if node_id == destination:
            role_tags.append("DST")
        role_suffix = f" [{'/'.join(role_tags)}]" if role_tags else ""
        status_suffix = " \u274c" if is_failed else ""
        icon = NODE_ICONS[data["node_type"]]
        texts.append(f"{icon} {data['label']}{status_suffix}{role_suffix}")

        hover_lines = [f"<b>{data['label']}</b>", f"Type: {data['node_type']}"]
        if data.get("ip"):
            hover_lines.append(f"IP: {data['ip']}")
        if data.get("mac"):
            hover_lines.append(f"MAC: {data['mac']}")
        hover_lines.append(f"Status: {'FAILED' if is_failed else 'up'}")
        hover_texts.append("<br>".join(hover_lines))

    return go.Scatter(
        x=xs, y=ys, mode="markers+text",
        marker=dict(
            symbol=symbols, size=sizes, color=colors,
            line=dict(width=line_widths, color=line_colors),
        ),
        text=texts, textposition="bottom center",
        hovertext=hover_texts, hoverinfo="text",
    )


# --- Small label helpers ---------------------------------------------------


def _short_label(model: NetworkModel, node_id: str) -> str:
    return model.graph.nodes[node_id]["label"]


def _node_display_label(model: NetworkModel, node_id: str) -> str:
    data = model.graph.nodes[node_id]
    icon = NODE_ICONS[data["node_type"]]
    status = " (FAILED)" if data["status"] == "failed" else ""
    return f"{icon} {data['label']}{status}"


def _edge_display_label(model: NetworkModel, edge: tuple[str, str]) -> str:
    u, v = edge
    data = model.graph.edges[u, v]
    status = " (FAILED)" if data["status"] == "failed" else ""
    return f"{_short_label(model, u)} \u2194 {_short_label(model, v)}{status}"