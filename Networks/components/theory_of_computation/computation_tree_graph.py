"""Real, graphical computation-tree rendering for NFA/epsilon-NFA execution
(Arc 4 spec S9-S10) - a genuine branching diagram built with Plotly, never
ASCII art and never a hand-drawn box-and-line approximation.

Deliberately a SEPARATE rendering target from nfa_graph.py's machine
diagram: the machine diagram shows the NFA itself (states/transitions),
while this module shows one INPUT's actual space of computation paths -
two different objects that happen to share a visual vocabulary (colors,
node style) but not a data shape (see toc_nfa_model.build_computation_tree
for why the tree is never merged into active-state sets the way execution
is).
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

_BASE_NODE_RADIUS = 0.28
_ACCEPT_COLOR = "#15803d"     # green - a complete, accepting leaf
_REJECT_COLOR = "#b91c1c"     # red - a complete, rejecting leaf
_DEAD_COLOR = "#9ca3af"       # grey - a dead end (no transition, input not yet finished)
_INTERNAL_COLOR = "#e5e7eb"
_SYMBOL_EDGE_COLOR = "#6b7280"
_EPSILON_EDGE_COLOR = "#7c3aed"
_EPSILON_LABEL = "ε"

# Leaves sit exactly 1.0 unit apart (see `_assign_positions`), so node
# radius must stay well under 0.5 to guarantee two adjacent leaves' circles
# never touch regardless of state-name length - this caps growth safely
# below that ceiling even for the longest reference names (e.g.
# "SEARCH_101") while still letting short names (SEARCH, SAW_AB) keep
# today's frozen 0.28 baseline exactly as before.
_MAX_DISPLAY_CHARS = 10


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.012 * max(0, longest - 3), 0.36)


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


def _leaf_verdict(node: dict[str, Any], accept: set[str], input_length: int) -> str | None:
    """None for an internal (non-leaf) node; otherwise "accept"/"reject"/
    "dead_end" - mirrors toc_nfa_model.tree_leaf_verdicts' own logic so
    the two never silently disagree."""
    if node.get("children"):
        return None
    if node["position"] == input_length:
        return "accept" if node["state"] in accept else "reject"
    return "dead_end"


def render_tree_figure(
    tree: dict[str, Any],
    accept: set[str],
    input_length: int,
    *,
    height: int = 480,
) -> go.Figure:
    counter = [0]
    _assign_positions(tree, 0, counter)
    node_radius = _node_radius([n["state"] for n in _flatten(tree)])

    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    def walk(node: dict[str, Any]) -> None:
        x0, y0 = node["_x"], node["_y"]
        for child in node.get("children", []):
            x1, y1 = child["_x"], child["_y"]
            is_epsilon = child.get("via") == "ε"
            color = _EPSILON_EDGE_COLOR if is_epsilon else _SYMBOL_EDGE_COLOR
            line = dict(color=color, width=2)
            if is_epsilon:
                line["dash"] = "dash"
            fig.add_trace(go.Scatter(x=[x0, x1], y=[y0 - 0.12, y1 + 0.12], mode="lines",
                                      line=line, hoverinfo="skip", showlegend=False))
            annotations.append(dict(
                x=x1, y=y1 + 0.13, ax=x0, ay=y0 - 0.13, xref="x", yref="y", axref="x", ayref="y",
                showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=2, arrowcolor=color, text="",
            ))
            label = _EPSILON_LABEL if is_epsilon else str(child.get("via"))
            annotations.append(dict(
                x=(x0 + x1) / 2, y=(y0 + y1) / 2, xref="x", yref="y", showarrow=False,
                text=f"<b>{label}</b>", font=dict(size=12, color=color), bgcolor="rgba(255,255,255,0.85)",
            ))
            walk(child)

    walk(tree)

    def paint_node(node: dict[str, Any]) -> None:
        x, y = node["_x"], node["_y"]
        verdict = _leaf_verdict(node, accept, input_length)
        fill = {
            "accept": _ACCEPT_COLOR, "reject": _REJECT_COLOR, "dead_end": _DEAD_COLOR,
        }.get(verdict, _INTERNAL_COLOR)
        text_color = "#ffffff" if verdict in ("accept", "reject", "dead_end") else "#111827"
        if verdict == "accept":
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.25, y0=y - node_radius * 1.25,
                                x1=x + node_radius * 1.25, y1=y + node_radius * 1.25,
                                line=dict(color=_ACCEPT_COLOR, width=2), fillcolor="rgba(0,0,0,0)"))
        shapes.append(dict(type="circle", xref="x", yref="y",
                            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
                            fillcolor=fill, line=dict(color="#111827", width=1.5)))
        full_label = node["state"]
        label = _display_label(full_label)
        hover = f"{full_label} (position {node['position']})" if label != full_label else f"position {node['position']}"
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="text", text=[label],
                                  textposition="middle center", textfont=dict(size=11, color=text_color),
                                  hoverinfo="text", hovertext=[hover], showlegend=False))
        for child in node.get("children", []):
            paint_node(child)

    paint_node(tree)

    max_x = counter[0]
    max_depth = max((-n["_y"] for n in _flatten(tree)), default=0)
    # Plotly's default shape layer ("above") paints in a separate overlay
    # SVG stacked on top of the trace layer the node-label text lives in -
    # confirmed by direct DOM inspection of a real render, not assumed -
    # which was silently hiding every leaf/state label behind its own
    # filled circle regardless of verdict color. Forcing shapes below the
    # trace layer is what actually makes `text_color`'s white-on-dark-fill
    # vs dark-on-light-fill choice above visible at all.
    for shape in shapes:
        shape.setdefault("layer", "below")
    fig.update_layout(
        shapes=shapes, annotations=annotations, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-1, max(max_x, 1)]),
        yaxis=dict(visible=False, range=[-max_depth - 1, 1]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _flatten(node: dict[str, Any]) -> list[dict[str, Any]]:
    out = [node]
    for c in node.get("children", []):
        out.extend(_flatten(c))
    return out
