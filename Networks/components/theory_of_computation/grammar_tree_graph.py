"""A genuine graphical grammar derivation tree (spec S20) - the same
Plotly technology and the same layer="below" / label-aware-sizing fixes
regex_tree_graph.py and the Arc 3/4 automata renderers apply. Terminal and
nonterminal nodes are visually distinguished (spec S68's "terminal/
nonterminal distinguishable") by both color and shape.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

_TERMINAL_COLOR = "#bbf7d0"
_NONTERMINAL_COLOR = "#bfdbfe"
_ACTIVE_COLOR = "#d97706"
_EDGE_COLOR = "#6b7280"
_BASE_NODE_RADIUS = 0.3
_MAX_DISPLAY_CHARS = 10


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.014 * max(0, longest - 6), 0.46)


def _assign_positions(node: dict[str, Any], depth: int, counter: list[int]) -> float:
    children = node.get("children", [])
    if not children:
        x = float(counter[0])
        counter[0] += 1
        node["_x"], node["_y"] = x, -depth
        return x
    xs = [_assign_positions(c, depth + 1, counter) for c in children]
    node["_x"], node["_y"] = sum(xs) / len(xs), -depth
    return node["_x"]


def _flatten(node: dict[str, Any]) -> list[dict[str, Any]]:
    out = [node]
    for c in node.get("children", []):
        out.extend(_flatten(c))
    return out


def render_derivation_tree_figure(tree: dict[str, Any], *, active_symbol_path: tuple[int, ...] | None = None, height: int = 400) -> go.Figure:
    """`tree` is the plain-dict shape from toc_grammar_model.build_derivation_tree
    ({"symbol","kind","children","production_used"}). Each node is tagged
    with a `_path` (child-index tuple from root) for optional highlighting
    of the currently-active expansion point."""

    def tag_paths(node: dict[str, Any], path: tuple[int, ...]) -> None:
        node["_path"] = path
        for i, c in enumerate(node.get("children", [])):
            tag_paths(c, path + (i,))

    tag_paths(tree, ())
    counter = [0]
    _assign_positions(tree, 0, counter)
    all_nodes = _flatten(tree)
    node_radius = _node_radius([n["symbol"] for n in all_nodes])

    fig = go.Figure()
    shapes: list[dict[str, Any]] = []

    def walk(node: dict[str, Any]) -> None:
        x0, y0 = node["_x"], node["_y"]
        for child in node.get("children", []):
            x1, y1 = child["_x"], child["_y"]
            fig.add_trace(go.Scatter(
                x=[x0, x1], y=[y0 - node_radius * 0.5, y1 + node_radius * 0.5], mode="lines",
                line=dict(color=_EDGE_COLOR, width=2), hoverinfo="skip", showlegend=False,
            ))
            walk(child)

    walk(tree)

    def paint(node: dict[str, Any]) -> None:
        x, y = node["_x"], node["_y"]
        is_active = active_symbol_path is not None and node["_path"] == active_symbol_path
        base_color = _TERMINAL_COLOR if node["kind"] == "terminal" else _NONTERMINAL_COLOR
        fill = _ACTIVE_COLOR if is_active else base_color
        shapes.append(dict(
            type="circle" if node["kind"] == "nonterminal" else "rect", xref="x", yref="y",
            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
            fillcolor=fill, line=dict(color="#111827", width=2 if is_active else 1.5), layer="below",
        ))
        label = _display_label(node["symbol"])
        hover = node["symbol"] if label != node["symbol"] else node["kind"]
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=12, color="#111827"), hoverinfo="text", hovertext=[hover],
            showlegend=False,
        ))
        for c in node.get("children", []):
            paint(c)

    paint(tree)

    max_x = counter[0]
    max_depth = max((-n["_y"] for n in all_nodes), default=0)
    fig.update_layout(
        shapes=shapes, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-0.75, max(max_x - 0.25, 0.75)]),
        yaxis=dict(visible=False, range=[-max_depth - 0.75, 0.75]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
