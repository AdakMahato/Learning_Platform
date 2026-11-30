"""Real PDA graph rendering: the same networkx-circular-layout +
Plotly-figure technology Arc 3/4's dfa_graph.py/nfa_graph.py established
(deterministic layout, directed edges with arrowheads, self-loops,
double-ring accepting states, a start arrow, current-state/current-edge
highlighting) - extended for PDA's genuinely different edge data: every
transition carries THREE pieces of information (input symbol or epsilon,
required stack top, stack replacement), never crammed into an
unreadable single-line label (spec S30) but shown as one line per
transition inside a multi-line edge label, with full detail always also
available via hover text and the separate edge-details panel the calling
component renders alongside the graph.
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx
import plotly.graph_objects as go

from components.theory_of_computation import toc_pda_model as p

_BASE_NODE_RADIUS = 0.15
_CURRENT_COLOR = "#d97706"      # amber - current state/edge
_NORMAL_NODE_COLOR = "#e5e7eb"
_ACCEPT_RING_COLOR = "#1f2937"
_EDGE_COLOR = "#6b7280"
_EPSILON_COLOR = "#7c3aed"      # violet - epsilon transitions, same convention as nfa_graph.py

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


def _axis_half_range(layout_radius: float, node_radius: float, max_self_loop_lines: int = 1) -> float:
    """Extra headroom for self-loop labels: a self-loop's merged label
    stacks one line per transition sharing that (state, top) obligation
    (e.g. a CFG->NPDA-constructed loop state can merge many productions'
    epsilon transitions plus every terminal-matching transition onto one
    self-loop) - without this, a loop with more than ~2 merged lines gets
    its top clipped by the figure's fixed axis range, since the range
    previously never accounted for label height at all."""
    extra_for_labels = 0.16 * max(0, max_self_loop_lines - 2)
    return layout_radius + node_radius + 0.5 + extra_for_labels


def _positions(pda: p.PDA, layout_radius: float) -> dict[str, tuple[float, float]]:
    n = max(len(pda.states), 1)
    positions = {}
    for i, s in enumerate(pda.states):
        angle = 2 * math.pi * i / n - math.pi / 2
        positions[s] = (layout_radius * math.cos(angle), layout_radius * math.sin(angle))
    return positions


def transition_label(t: p.PDATransition) -> str:
    sym = "ε" if t.input_symbol is None else t.input_symbol
    repl = "ε" if not t.replacement else "".join(t.replacement)
    return f"{sym}, {t.required_top}→{repl}"


def _merged_edges(pda: p.PDA) -> dict[tuple[str, str], list[p.PDATransition]]:
    merged: dict[tuple[str, str], list[p.PDATransition]] = {}
    for t in pda.transitions:
        merged.setdefault((t.from_state, t.to_state), []).append(t)
    return merged


def build_networkx_graph(pda: p.PDA) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_nodes_from(pda.states)
    for (s, t), transitions in _merged_edges(pda).items():
        g.add_edge(s, t, label="; ".join(transition_label(tr) for tr in transitions))
    return g


def render_figure(
    pda: p.PDA,
    *,
    current_state: str | None = None,
    current_edge: tuple[str, str] | None = None,
    show_formal_labels: bool = False,
    height: int = 460,
) -> go.Figure:
    """`current_edge` is a (from_state, to_state) pair - every transition
    merged onto that edge is highlighted together, matching the DFA/NFA
    graphs' own granularity (a click naturally selects a state pair, not
    one of possibly several transitions between them - full per-transition
    detail belongs in a separate details panel, not squeezed into the
    graph itself)."""
    display_labels = [pda.formal_label(s) if show_formal_labels else s for s in pda.states]
    node_radius = _node_radius(display_labels)
    layout_radius = _layout_radius(max(len(pda.states), 1), node_radius)
    positions = _positions(pda, layout_radius)
    merged = _merged_edges(pda)
    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    for (s, t), transitions in merged.items():
        label = "<br>".join(transition_label(tr) for tr in transitions)
        has_epsilon = any(tr.input_symbol is None for tr in transitions)
        is_current = current_edge is not None and (s, t) == current_edge
        color = _CURRENT_COLOR if is_current else (_EPSILON_COLOR if has_epsilon else _EDGE_COLOR)
        width = 3.5 if is_current else 2

        if s == t:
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

        (x0, y0), (x1, y1) = positions[s], positions[t]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        perp_x, perp_y = -uy, ux
        offset = 0.06 if (t, s) in merged else 0.0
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

    if pda.start is not None and pda.start in positions:
        sx, sy = positions[pda.start]
        stub_x, stub_y = sx - node_radius * 3.2, sy
        annotations.append(dict(
            x=sx - node_radius * 1.05, y=sy, ax=stub_x, ay=stub_y, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1.1, arrowwidth=2.5, arrowcolor="#111827", text="",
        ))
        annotations.append(dict(x=stub_x - 0.05, y=stub_y, xref="x", yref="y", showarrow=False,
                                 text="start", font=dict(size=12, color="#111827")))

    for s, full_label in zip(pda.states, display_labels):
        x, y = positions[s]
        is_current = s == current_state
        is_accept = s in pda.accept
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
        shapes.append(dict(type="circle", xref="x", yref="y",
                            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
                            fillcolor=fill, line=dict(color="#111827", width=2)))
        label = _display_label(full_label)
        meaning = pda.meanings.get(s, "")
        hovertext = f"{full_label}: {meaning}" if meaning else full_label
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=12, color="#111827"), hoverinfo="text",
            hovertext=[hovertext], showlegend=False,
        ))

    max_self_loop_lines = max((len(transitions) for (s, t), transitions in merged.items() if s == t), default=1)
    half_range = _axis_half_range(layout_radius, node_radius, max_self_loop_lines)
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
