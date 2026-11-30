"""A genuine graphical regex syntax tree (spec S10) - never plain text as
the primary visualization. Built with the same Plotly technology as
dfa_graph.py/nfa_graph.py/computation_tree_graph.py, and deliberately
applying the two hard lessons the Arc 3/4 graph-clarity audit surfaced by
actual browser inspection (not assumed):

1. Node circles must be drawn with `layer="below"` - Plotly's default
   shape layer paints in a SEPARATE overlay SVG stacked on top of the
   trace layer that node-label text lives in, which silently hides label
   text behind an opaque circle regardless of circle size.
2. Node radius/label text must be sized to the label actually being
   shown, with a truncation safety net, rather than a single fixed
   constant tuned only for the shortest expected label.

Operator nodes are colored by kind (union/concat/star vs literal/ε/∅) so
the tree's structure is visible at a glance, matching spec S10's "each
operator node should clearly identify its role."
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from components.theory_of_computation import toc_regex_model as r

_LEAF_COLOR = "#e5e7eb"
_UNION_COLOR = "#fde68a"
_CONCAT_COLOR = "#bfdbfe"
_STAR_COLOR = "#c7d2fe"
_HIGHLIGHT_COLOR = "#d97706"
_EDGE_COLOR = "#6b7280"
_BASE_NODE_RADIUS = 0.32
_MAX_DISPLAY_CHARS = 10


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.014 * max(0, longest - 6), 0.5)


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


def _color_for(kind: str) -> str:
    return {"union": _UNION_COLOR, "concat": _CONCAT_COLOR, "star": _STAR_COLOR}.get(kind, _LEAF_COLOR)


def ast_to_tree(node: r.Node, path: tuple[int, ...] = ()) -> dict[str, Any]:
    """Convert a regex AST into the plain-dict tree shape this renderer
    (and the synchronized-selection UI) both use, tagging each node with a
    stable `path` (tuple of child-indices from the root) so a click can
    identify exactly which subexpression was selected."""
    if isinstance(node, r.Literal):
        return {"label": node.symbol, "kind": "literal", "path": path, "children": [], "node": node}
    if isinstance(node, r.Epsilon):
        return {"label": r.EPSILON, "kind": "literal", "path": path, "children": [], "node": node}
    if isinstance(node, r.EmptyLanguage):
        return {"label": r.EMPTY_SET, "kind": "literal", "path": path, "children": [], "node": node}
    if isinstance(node, r.Union):
        return {"label": "| union", "kind": "union", "path": path, "node": node,
                "children": [ast_to_tree(node.left, path + (0,)), ast_to_tree(node.right, path + (1,))]}
    if isinstance(node, r.Concat):
        return {"label": "• concat", "kind": "concat", "path": path, "node": node,
                "children": [ast_to_tree(node.left, path + (0,)), ast_to_tree(node.right, path + (1,))]}
    if isinstance(node, r.Star):
        return {"label": "* star", "kind": "star", "path": path, "node": node,
                "children": [ast_to_tree(node.inner, path + (0,))]}
    raise TypeError(f"unknown node type: {node!r}")


def flatten_tree(node: dict[str, Any]) -> list[dict[str, Any]]:
    out = [node]
    for c in node.get("children", []):
        out.extend(flatten_tree(c))
    return out


_flatten = flatten_tree


def render_regex_tree_figure(tree: dict[str, Any], *, selected_path: tuple[int, ...] | None = None, height: int = 420) -> go.Figure:
    counter = [0]
    _assign_positions(tree, 0, counter)
    all_nodes = _flatten(tree)
    node_radius = _node_radius([n["label"] for n in all_nodes])

    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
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
        is_selected = selected_path is not None and node["path"] == selected_path
        fill = _HIGHLIGHT_COLOR if is_selected else _color_for(node["kind"])
        shapes.append(dict(
            type="circle", xref="x", yref="y",
            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
            fillcolor=fill, line=dict(color="#111827", width=2 if is_selected else 1.5), layer="below",
        ))
        label = _display_label(node["label"])
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=12, color="#111827"), hoverinfo="text", hovertext=[node["label"]],
            showlegend=False,
        ))
        for c in node.get("children", []):
            paint(c)

    paint(tree)

    max_x = counter[0]
    max_depth = max((-n["_y"] for n in all_nodes), default=0)
    fig.update_layout(
        shapes=shapes, annotations=annotations, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-0.75, max(max_x - 0.25, 0.75)]),
        yaxis=dict(visible=False, range=[-max_depth - 0.75, 0.75]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def node_at_path(tree: dict[str, Any], path: tuple[int, ...]) -> dict[str, Any] | None:
    for n in _flatten(tree):
        if n["path"] == path:
            return n
    return None
