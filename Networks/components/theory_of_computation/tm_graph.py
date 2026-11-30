"""Real TM finite-control graph rendering: the same networkx-circular-
layout + Plotly-figure technology `pda_graph.py`/`dfa_graph.py` established
(deterministic layout, directed edges with arrowheads, self-loops, a
double-ring for both accept AND reject states, a start arrow, current-
state/current-edge highlighting) - adapted for a TM transition's edge data
(read symbol, write symbol, direction) instead of a PDA's (input symbol,
stack top, replacement).
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx
import plotly.graph_objects as go

from components.theory_of_computation import toc_tm_model as t

_BASE_NODE_RADIUS = 0.15
_CURRENT_COLOR = "#d97706"
_NORMAL_NODE_COLOR = "#e5e7eb"
_ACCEPT_RING_COLOR = "#15803d"
_REJECT_RING_COLOR = "#b91c1c"
_EDGE_COLOR = "#6b7280"

_MAX_DISPLAY_CHARS = 12


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.016 * max(0, longest - 3), 0.27)


def _layout_radius(n: int, node_radius: float) -> float:
    if n <= 1:
        return 0.01
    min_radius = (node_radius * 2.8) / (2 * math.sin(math.pi / n))
    return max(1.1, min_radius)


def _positions(machine: t.TM, layout_radius: float) -> dict[str, tuple[float, float]]:
    n = max(len(machine.states), 1)
    positions = {}
    for i, s in enumerate(machine.states):
        angle = 2 * math.pi * i / n - math.pi / 2
        positions[s] = (layout_radius * math.cos(angle), layout_radius * math.sin(angle))
    return positions


def transition_label(tr: t.TMTransition) -> str:
    return f"{tr.read_symbol}→{tr.write_symbol},{tr.direction}"


def _merged_edges(machine: t.TM) -> dict[tuple[str, str], list[t.TMTransition]]:
    merged: dict[tuple[str, str], list[t.TMTransition]] = {}
    for tr in machine.transitions:
        merged.setdefault((tr.from_state, tr.to_state), []).append(tr)
    return merged


def build_networkx_graph(machine: t.TM) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_nodes_from(machine.states)
    for (s, dst), transitions in _merged_edges(machine).items():
        g.add_edge(s, dst, label="; ".join(transition_label(tr) for tr in transitions))
    return g


def render_figure(
    machine: t.TM,
    *,
    current_state: str | None = None,
    current_edge: tuple[str, str] | None = None,
    height: int = 460,
) -> go.Figure:
    display_labels = list(machine.states)
    node_radius = _node_radius(display_labels)
    layout_radius = _layout_radius(max(len(machine.states), 1), node_radius)
    positions = _positions(machine, layout_radius)
    merged = _merged_edges(machine)
    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    for (s, dst), transitions in merged.items():
        label = "<br>".join(transition_label(tr) for tr in transitions)
        is_current = current_edge is not None and (s, dst) == current_edge
        color = _CURRENT_COLOR if is_current else _EDGE_COLOR
        width = 3.5 if is_current else 2

        if s == dst:
            cx, cy = positions[s]
            loop_cx, loop_cy = cx, cy + node_radius * 2.2
            loop_r = node_radius * 0.9
            arc_angles = [math.radians(a) for a in range(200, -21, -4)]
            xs = [loop_cx + loop_r * math.cos(a) for a in arc_angles]
            ys = [loop_cy + loop_r * math.sin(a) * 0.8 for a in arc_angles]
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=color, width=width),
                                      hoverinfo="skip", showlegend=False))
            annotations.append(dict(
                x=xs[-1], y=ys[-1], ax=xs[-3], ay=ys[-3], xref="x", yref="y", axref="x", ayref="y",
                showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text="",
            ))
            annotations.append(dict(
                x=loop_cx, y=loop_cy + loop_r * 0.95, xref="x", yref="y", showarrow=False,
                text=f"<b>{label}</b>", font=dict(size=11, color=color), bgcolor="rgba(255,255,255,0.9)",
            ))
            continue

        (x0, y0), (x1, y1) = positions[s], positions[dst]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        perp_x, perp_y = -uy, ux
        offset = 0.06 if (dst, s) in merged else 0.0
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
        mx, my = (sx + ex) / 2 + perp_x * 0.09, (sy + ey) / 2 + perp_y * 0.09
        annotations.append(dict(
            x=mx, y=my, xref="x", yref="y", showarrow=False, text=f"<b>{label}</b>",
            font=dict(size=10, color=color), bgcolor="rgba(255,255,255,0.9)",
        ))

    if machine.start is not None and machine.start in positions:
        sx, sy = positions[machine.start]
        stub_x, stub_y = sx - node_radius * 3.2, sy
        annotations.append(dict(
            x=sx - node_radius * 1.05, y=sy, ax=stub_x, ay=stub_y, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1.1, arrowwidth=2.5, arrowcolor="#111827", text="",
        ))
        annotations.append(dict(x=stub_x - 0.05, y=stub_y, xref="x", yref="y", showarrow=False,
                                 text="start", font=dict(size=12, color="#111827")))

    for s, full_label in zip(machine.states, display_labels):
        x, y = positions[s]
        is_current = s == current_state
        is_accept = s == machine.accept_state
        is_reject = s == machine.reject_state
        fill = _CURRENT_COLOR if is_current else _NORMAL_NODE_COLOR
        if is_current:
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.6, y0=y - node_radius * 1.6,
                                x1=x + node_radius * 1.6, y1=y + node_radius * 1.6,
                                fillcolor="rgba(217,119,6,0.18)", line=dict(width=0)))
        if is_accept:
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.22, y0=y - node_radius * 1.22,
                                x1=x + node_radius * 1.22, y1=y + node_radius * 1.22,
                                line=dict(color=_ACCEPT_RING_COLOR, width=2), fillcolor="rgba(0,0,0,0)"))
        if is_reject:
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.22, y0=y - node_radius * 1.22,
                                x1=x + node_radius * 1.22, y1=y + node_radius * 1.22,
                                line=dict(color=_REJECT_RING_COLOR, width=2, dash="dot"), fillcolor="rgba(0,0,0,0)"))
        shapes.append(dict(type="circle", xref="x", yref="y",
                            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
                            fillcolor=fill, line=dict(color="#111827", width=2)))
        label = _display_label(full_label)
        meaning = machine.meanings.get(s, "")
        hovertext = f"{full_label}: {meaning}" if meaning else full_label
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=11, color="#111827"), hoverinfo="text",
            hovertext=[hovertext], showlegend=False,
        ))

    max_self_loop_lines = max((len(transitions) for (s, dst), transitions in merged.items() if s == dst), default=1)
    half_range = layout_radius + node_radius + 0.5 + 0.16 * max(0, max_self_loop_lines - 2)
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
