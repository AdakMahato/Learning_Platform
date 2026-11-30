"""Real GNFA graph rendering - the same networkx-layout + Plotly-figure
technology dfa_graph.py/nfa_graph.py established (deterministic circular
layout, directed edges with arrowheads, self-loops, a start arrow, the
`layer="below"` shape fix that keeps node-label text visible), adapted for
GNFA's genuinely different edge semantics: every edge carries one regex
EXPRESSION, not a single input symbol, and expressions can be far too long
to place directly on a graph without destroying readability (spec 16).

Long-label handling (spec 16's explicit requirement): every edge shows a
short, TRUNCATED label directly on the graph; the full expression is never
lost - it is always available through the caller's own detail panel (see
gnfa_workbench.py), which reads the same `to_text()` string this module
truncates for display.
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx
import plotly.graph_objects as go

from components.theory_of_computation import toc_regex_model as rxm
from components.theory_of_computation.toc_gnfa_model import GNFA, GNFA_START, GNFA_FINAL

_BASE_NODE_RADIUS = 0.16
_ACTIVE_COLOR = "#d97706"
_NORMAL_NODE_COLOR = "#e5e7eb"
_START_FINAL_COLOR = "#dbeafe"
_ACCEPT_RING_COLOR = "#1f2937"
_EDGE_COLOR = "#6b7280"
_EMPTY_SET_TEXT = "∅"

_MAX_DISPLAY_CHARS = 10


def _display_label(text: str) -> str:
    if len(text) <= _MAX_DISPLAY_CHARS:
        return text
    return text[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_display(state: str) -> str:
    if state == GNFA_START:
        return "start"
    if state == GNFA_FINAL:
        return "final"
    return state


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.016 * max(0, longest - 3), 0.28)


def _layout_radius(count: int, node_radius: float) -> float:
    if count <= 1:
        return 0.01
    count_based = 1.0 if count <= 5 else 1.0 + 0.22 * (count - 5)
    label_based = (node_radius * 2.6) / (2 * math.sin(math.pi / count))
    return max(count_based, label_based, 1.0)


def _axis_half_range(layout_radius: float, node_radius: float) -> float:
    return layout_radius + node_radius + 0.6


def _positions(states: list[str], layout_radius: float) -> dict[str, tuple[float, float]]:
    count = max(len(states), 1)
    positions = {}
    for i, s in enumerate(states):
        angle = 2 * math.pi * i / count - math.pi / 2
        positions[s] = (layout_radius * math.cos(angle), layout_radius * math.sin(angle))
    return positions


def build_networkx_graph(g: GNFA) -> nx.DiGraph:
    graph = nx.DiGraph()
    graph.add_nodes_from(g.states)
    for (i, j), node in g.labels.items():
        if isinstance(node, rxm.EmptyLanguage):
            continue
        graph.add_edge(i, j, label=rxm.to_text(node))
    return graph


def _self_loop_trace(cx: float, cy: float, color: str, width: float, label: str,
                      node_radius: float) -> tuple[go.Scatter, dict[str, Any], dict[str, Any]]:
    loop_cx, loop_cy = cx, cy + node_radius * 2.1
    loop_r = node_radius * 0.9
    arc_angles = [math.radians(a) for a in range(200, -21, -4)]
    xs = [loop_cx + loop_r * math.cos(a) for a in arc_angles]
    ys = [loop_cy + loop_r * math.sin(a) * 0.8 for a in arc_angles]
    scatter = go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=color, width=width),
                          hoverinfo="skip", showlegend=False)
    arrow = dict(x=xs[-1], y=ys[-1], ax=xs[-3], ay=ys[-3], xref="x", yref="y", axref="x", ayref="y",
                 showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text="")
    text = dict(x=loop_cx, y=loop_cy + loop_r * 0.9, xref="x", yref="y", showarrow=False,
                text=f"<b>{label}</b>", font=dict(size=12, color=color), bgcolor="rgba(255,255,255,0.85)")
    return scatter, arrow, text


def render_figure(
    g: GNFA,
    *,
    selected_state: str | None = None,
    highlighted_pairs: set[tuple[str, str]] | None = None,
    height: int = 460,
) -> go.Figure:
    """One Plotly Figure for GNFA `g`. `selected_state` highlights the
    state the learner is about to eliminate (or just eliminated) -
    context, never the answer (spec 53). `highlighted_pairs` highlights
    the (incoming, outgoing) edges relevant to that selection."""
    highlighted_pairs = highlighted_pairs or set()
    states = list(g.states)
    display_labels = [_node_display(s) for s in states]
    node_radius = _node_radius(display_labels)
    layout_radius = _layout_radius(max(len(states), 1), node_radius)
    positions = _positions(states, layout_radius)

    edges: dict[tuple[str, str], str] = {}
    for (i, j), node in g.labels.items():
        if isinstance(node, rxm.EmptyLanguage):
            continue
        edges[(i, j)] = rxm.to_text(node)
    all_pairs = set(edges)

    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    for (s, t), full_label in edges.items():
        is_highlighted = (s, t) in highlighted_pairs
        color = _ACTIVE_COLOR if is_highlighted else _EDGE_COLOR
        width = 3.5 if is_highlighted else 2
        label = _display_label(full_label)

        if s == t:
            scatter, arrow, text = _self_loop_trace(*positions[s], color, width, label, node_radius)
            fig.add_trace(scatter)
            annotations.append(arrow)
            annotations.append(text)
            continue

        (x0, y0), (x1, y1) = positions[s], positions[t]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        perp_x, perp_y = -uy, ux
        offset = 0.05 if (t, s) in all_pairs else 0.0

        sx = x0 + ux * node_radius + perp_x * offset
        sy = y0 + uy * node_radius + perp_y * offset
        ex = x1 - ux * node_radius * 1.4 + perp_x * offset
        ey = y1 - uy * node_radius * 1.4 + perp_y * offset
        fig.add_trace(go.Scatter(x=[sx, ex], y=[sy, ey], mode="lines",
                                  line=dict(color=color, width=width), hoverinfo="skip", showlegend=False))
        annotations.append(dict(
            x=ex, y=ey, ax=sx, ay=sy, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text="",
        ))
        mx, my = (sx + ex) / 2 + perp_x * 0.08, (sy + ey) / 2 + perp_y * 0.08
        annotations.append(dict(
            x=mx, y=my, xref="x", yref="y", showarrow=False, text=f"<b>{label}</b>",
            font=dict(size=12, color=color), bgcolor="rgba(255,255,255,0.85)",
        ))

    for s, full_label in zip(states, display_labels):
        x, y = positions[s]
        is_selected = s == selected_state
        is_final = s == GNFA_FINAL
        is_start_or_final = s in (GNFA_START, GNFA_FINAL)
        fill = _ACTIVE_COLOR if is_selected else (_START_FINAL_COLOR if is_start_or_final else _NORMAL_NODE_COLOR)
        if is_selected:
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.6, y0=y - node_radius * 1.6,
                                x1=x + node_radius * 1.6, y1=y + node_radius * 1.6,
                                fillcolor="rgba(217,119,6,0.18)", line=dict(width=0)))
        if is_final:
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.22, y0=y - node_radius * 1.22,
                                x1=x + node_radius * 1.22, y1=y + node_radius * 1.22,
                                line=dict(color=_ACCEPT_RING_COLOR, width=2), fillcolor="rgba(0,0,0,0)"))
        shapes.append(dict(type="circle", xref="x", yref="y",
                            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
                            fillcolor=fill, line=dict(color="#111827", width=2)))
        label = _display_label(full_label)
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=12, color="#111827"), hoverinfo="text", hovertext=[s], showlegend=False,
        ))

    if GNFA_START in positions:
        sx, sy = positions[GNFA_START]
        stub_x, stub_y = sx - node_radius * 3.2, sy
        annotations.append(dict(
            x=sx - node_radius * 1.05, y=sy, ax=stub_x, ay=stub_y, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1.1, arrowwidth=2.5, arrowcolor="#111827", text="",
        ))

    half_range = _axis_half_range(layout_radius, node_radius)
    for shape in shapes:
        shape.setdefault("layer", "below")
    fig.update_layout(
        shapes=shapes, annotations=annotations, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-half_range, half_range], scaleanchor="y", scaleratio=1),
        yaxis=dict(visible=False, range=[-half_range, half_range]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
