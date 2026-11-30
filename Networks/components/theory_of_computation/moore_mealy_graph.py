"""Moore and Mealy graph rendering (spec S29, S35): the same networkx-
layout + Plotly-figure technology dfa_graph.py established, reused (not
duplicated as a new "automaton editor", CLAUDE.md's own non-negotiable)
for finite-state machines that produce OUTPUT rather than accept/reject.

The one deliberate structural difference from dfa_graph.py: Moore state
circles always show their output alongside the state name (spec S29 -
"state-output information must be visible without requiring hover", and
"do not confuse Moore output with accepting status", so there is no
accept-ring concept here at all), while Mealy edge labels always show
`symbol / output` (spec S35 - "do not hide output inside state nodes").

Applies the same layer="below" / label-aware node-radius fixes the Arc 3/4
graph-clarity audit established for dfa_graph.py/nfa_graph.py.
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from components.theory_of_computation import toc_mealy_model as me
from components.theory_of_computation import toc_moore_model as mo

_ACTIVE_COLOR = "#d97706"
_NORMAL_NODE_COLOR = "#e5e7eb"
_EDGE_COLOR = "#6b7280"
_MAX_DISPLAY_CHARS = 12


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(0.16 + 0.016 * max(0, longest - 3), 0.28)


def _layout_radius(count: int, node_radius: float) -> float:
    if count <= 1:
        return 0.01
    count_based = 1.0 if count <= 5 else 1.0 + 0.22 * (count - 5)
    label_based = (node_radius * 2.6) / (2 * math.sin(math.pi / count))
    return max(count_based, label_based, 1.0)


def _positions(states: list[str], layout_radius: float) -> dict[str, tuple[float, float]]:
    n = max(len(states), 1)
    return {
        s: (layout_radius * math.cos(2 * math.pi * i / n - math.pi / 2), layout_radius * math.sin(2 * math.pi * i / n - math.pi / 2))
        for i, s in enumerate(states)
    }


def _merged_edges(states: list[str], transitions: dict[tuple[str, str], str], edge_label_fn) -> dict[tuple[str, str], list[str]]:
    merged: dict[tuple[str, str], list[str]] = {}
    for (s, a), t in transitions.items():
        merged.setdefault((s, t), []).append(edge_label_fn(s, a))
    for key in merged:
        merged[key].sort()
    return merged


def _base_figure(
    states: list[str], transitions: dict[tuple[str, str], str], start: str, edge_label_fn,
    node_text_fn, active_state: str | None, height: int,
) -> go.Figure:
    node_labels = [node_text_fn(s) for s in states]
    node_radius = _node_radius(node_labels)
    layout_radius = _layout_radius(len(states), node_radius)
    positions = _positions(states, layout_radius)
    merged = _merged_edges(states, transitions, edge_label_fn)

    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    for (s, t), labels in merged.items():
        label = ", ".join(labels)
        color = _EDGE_COLOR
        width = 2

        if s == t:
            cx, cy = positions[s]
            loop_cx, loop_cy = cx, cy + node_radius * 2.1
            loop_r = node_radius * 0.9
            arc_angles = [math.radians(a) for a in range(200, -21, -4)]
            xs = [loop_cx + loop_r * math.cos(a) for a in arc_angles]
            ys = [loop_cy + loop_r * math.sin(a) * 0.8 for a in arc_angles]
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=color, width=width), hoverinfo="skip", showlegend=False))
            annotations.append(dict(x=xs[-1], y=ys[-1], ax=xs[-3], ay=ys[-3], xref="x", yref="y", axref="x", ayref="y",
                                     showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text=""))
            annotations.append(dict(x=loop_cx, y=loop_cy + loop_r * 0.9, xref="x", yref="y", showarrow=False,
                                     text=f"<b>{label}</b>", font=dict(size=13, color=color), bgcolor="rgba(255,255,255,0.85)"))
            continue

        (x0, y0), (x1, y1) = positions[s], positions[t]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        perp_x, perp_y = -uy, ux
        offset = 0.05 if (t, s) in merged else 0.0
        sx, sy = x0 + ux * node_radius + perp_x * offset, y0 + uy * node_radius + perp_y * offset
        ex, ey = x1 - ux * node_radius * 1.4 + perp_x * offset, y1 - uy * node_radius * 1.4 + perp_y * offset

        fig.add_trace(go.Scatter(x=[sx, ex], y=[sy, ey], mode="lines", line=dict(color=color, width=width), hoverinfo="skip", showlegend=False))
        annotations.append(dict(x=ex, y=ey, ax=sx, ay=sy, xref="x", yref="y", axref="x", ayref="y",
                                 showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text=""))
        mx, my = (sx + ex) / 2 + perp_x * 0.08, (sy + ey) / 2 + perp_y * 0.08
        annotations.append(dict(x=mx, y=my, xref="x", yref="y", showarrow=False, text=f"<b>{label}</b>",
                                 font=dict(size=13, color=color), bgcolor="rgba(255,255,255,0.85)"))

    if start in positions:
        sx, sy = positions[start]
        stub_x, stub_y = sx - node_radius * 3.2, sy
        annotations.append(dict(x=sx - node_radius * 1.05, y=sy, ax=stub_x, ay=stub_y, xref="x", yref="y", axref="x", ayref="y",
                                 showarrow=True, arrowhead=3, arrowsize=1.1, arrowwidth=2.5, arrowcolor="#111827", text=""))
        annotations.append(dict(x=stub_x - 0.05, y=stub_y, xref="x", yref="y", showarrow=False,
                                 text="start", font=dict(size=12, color="#111827")))

    for s in states:
        x, y = positions[s]
        is_active = s == active_state
        fill = _ACTIVE_COLOR if is_active else _NORMAL_NODE_COLOR
        if is_active:
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - node_radius * 1.6, y0=y - node_radius * 1.6, x1=x + node_radius * 1.6, y1=y + node_radius * 1.6,
                                fillcolor="rgba(217,119,6,0.18)", line=dict(width=0), layer="below"))
        shapes.append(dict(type="circle", xref="x", yref="y",
                            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
                            fillcolor=fill, line=dict(color="#111827", width=2), layer="below"))
        full_label = node_text_fn(s)
        label = _display_label(full_label)
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="text", text=[label.replace("\n", "<br>")], textposition="middle center",
                                  textfont=dict(size=11, color="#111827"), hoverinfo="text", hovertext=[full_label.replace("\n", " ")],
                                  showlegend=False))

    half_range = layout_radius + node_radius + 0.6
    fig.update_layout(
        shapes=shapes, annotations=annotations, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-half_range, half_range], scaleanchor="y", scaleratio=1),
        yaxis=dict(visible=False, range=[-half_range, half_range]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def render_moore_figure(moore: "mo.Moore", *, active_state: str | None = None, height: int = 420) -> go.Figure:
    return _base_figure(
        states=moore.states, transitions=moore.transitions, start=moore.start,
        edge_label_fn=lambda s, a: a,
        node_text_fn=lambda s: f"{s}\nout={moore.state_output.get(s, '?')}",
        active_state=active_state, height=height,
    )


def render_mealy_figure(mealy: "me.Mealy", *, active_state: str | None = None, height: int = 420) -> go.Figure:
    return _base_figure(
        states=mealy.states, transitions=mealy.transitions, start=mealy.start,
        edge_label_fn=lambda s, a: f"{a}/{mealy.transition_output.get((s, a), '?')}",
        node_text_fn=lambda s: s,
        active_state=active_state, height=height,
    )
