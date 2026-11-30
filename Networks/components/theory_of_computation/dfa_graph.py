"""Real DFA graph rendering: networkx for a deterministic layout, Plotly
for an actual interactive-looking directed-graph figure (nodes, directed
edges with arrowheads, self-loops, double-ring accepting states, a start
arrow, and current-state/current-edge highlighting) - never ASCII art,
never hand-positioned boxes-and-lines (Arc 3 spec S6-S7).

State/edge SELECTION itself is deliberately driven by ordinary Streamlit
buttons elsewhere (see synchronized_machine_view.py), not by Plotly's own
click-selection API - this keeps every actual learner interaction on a
robust, natively AppTest-testable widget, while this module's job is
purely to make the CURRENT selection (passed in as parameters) visually
unmistakable in a real graph. This is a deliberate, documented scope
choice, not an oversight: Plotly click-selection on individual line
segments (edges) is fragile and not meaningfully more informative than a
clearly highlighted redraw driven by a button click.

No caching of the Figure object across reruns - these graphs have at most
a handful of states, so layout is cheap; `_positions` below simply reuses
a pure, deterministic function of `dfa.states`, so positions never jitter
between reruns even without caching.
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx
import plotly.graph_objects as go

from components.theory_of_computation import toc_dfa_model as d

_BASE_NODE_RADIUS = 0.14
_CURRENT_COLOR = "#d97706"  # amber - current state/edge
_NORMAL_NODE_COLOR = "#e5e7eb"
_ACCEPT_RING_COLOR = "#1f2937"
_EDGE_COLOR = "#6b7280"

# Learner-typed state names (Free-Build workbenches let a learner name
# states anything) are NOT bounded in length the way the small reference
# machines are, and even reference names like "EVEN_LAST0"/"MORE_THAN_TWO"
# are long enough that a fixed 0.14 node radius makes the label spill out
# past its own circle - confirmed by direct visual inspection, not assumed.
# Display text is truncated past this length (full name still reaches the
# learner via hover text and the surrounding table/meaning UI, which are
# never truncated) so no pathological free-typed name can blow up the
# layout, and node radius grows with the (possibly truncated) label length
# so short names keep exactly today's frozen circle size.
_MAX_DISPLAY_CHARS = 12


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.016 * max(0, longest - 3), 0.26)


def _layout_radius(n: int, node_radius: float) -> float:
    """Node centers must stay far enough apart that two grown circles
    (plus room for the edge and its label between them) never touch -
    this only pushes the radius past the frozen 1.0 baseline when a long
    label genuinely requires it; short-name machines get exactly 1.0,
    unchanged from before."""
    if n <= 1:
        return 0.01
    min_radius = (node_radius * 2.6) / (2 * math.sin(math.pi / n))
    return max(1.0, min_radius)


def _axis_half_range(layout_radius: float, node_radius: float) -> float:
    return layout_radius + node_radius + 0.35


def _positions(dfa: d.DFA, layout_radius: float) -> dict[str, tuple[float, float]]:
    """A deterministic circular layout in `dfa.states` order - the same
    machine always lays out identically, rerun after rerun, without
    needing to cache anything (spec S48)."""
    n = max(len(dfa.states), 1)
    positions = {}
    for i, s in enumerate(dfa.states):
        angle = 2 * math.pi * i / n - math.pi / 2  # start state near the top
        positions[s] = (layout_radius * math.cos(angle), layout_radius * math.sin(angle))
    return positions


def _merged_edges(dfa: d.DFA) -> dict[tuple[str, str], list[str]]:
    """Multiple symbols between the same ordered pair of states merge
    into one labeled edge (e.g. "0,1"), never overlapping duplicate
    arrows - matches the platform's established regular-language-web
    convention for parallel transitions."""
    merged: dict[tuple[str, str], list[str]] = {}
    for (s, a), t in dfa.transitions.items():
        merged.setdefault((s, t), []).append(a)
    for key in merged:
        merged[key].sort()
    return merged


def build_networkx_graph(dfa: d.DFA) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_nodes_from(dfa.states)
    for (s, t), symbols in _merged_edges(dfa).items():
        g.add_edge(s, t, label=",".join(symbols))
    return g


def _point_on_circle(cx: float, cy: float, r: float, angle: float) -> tuple[float, float]:
    return cx + r * math.cos(angle), cy + r * math.sin(angle)


def render_figure(
    dfa: d.DFA,
    *,
    current_state: str | None = None,
    current_edge: tuple[str, str] | None = None,
    show_formal_labels: bool = False,
    height: int = 420,
) -> go.Figure:
    """Build one Plotly Figure representing `dfa`. `current_edge` is a
    (source_state, dest_state) pair - the merged edge between them (all
    its symbols) is highlighted, since that is the granularity a click on
    one transition-table row/cell naturally selects."""
    display_labels = [dfa.formal_label(s) if show_formal_labels else s for s in dfa.states]
    node_radius = _node_radius(display_labels)
    layout_radius = _layout_radius(max(len(dfa.states), 1), node_radius)
    positions = _positions(dfa, layout_radius)
    merged = _merged_edges(dfa)
    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    # --- Edges (drawn first, so nodes render on top) ---------------------
    for (s, t), symbols in merged.items():
        label = ",".join(symbols)
        is_current = current_edge is not None and (s, t) == current_edge
        color = _CURRENT_COLOR if is_current else _EDGE_COLOR
        width = 3.5 if is_current else 2

        if s == t:
            # Self-loop: a small arc above the node.
            cx, cy = positions[s]
            loop_cx, loop_cy = cx, cy + node_radius * 2.1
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
                x=loop_cx, y=loop_cy + loop_r * 0.9, xref="x", yref="y", showarrow=False,
                text=f"<b>{label}</b>", font=dict(size=13, color=color), bgcolor="rgba(255,255,255,0.85)",
            ))
            continue

        (x0, y0), (x1, y1) = positions[s], positions[t]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        # Start/end the visible line just outside each node's circle, and
        # offset perpendicular a little so A->B and B->A (if both exist)
        # don't sit exactly on top of one another.
        perp_x, perp_y = -uy, ux
        offset = 0.05 if (t, s) in merged else 0.0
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
            font=dict(size=13, color=color), bgcolor="rgba(255,255,255,0.85)",
        ))

    # --- Start arrow (from outside the layout, into the start node) ------
    if dfa.start is not None and dfa.start in positions:
        sx, sy = positions[dfa.start]
        stub_x, stub_y = sx - node_radius * 3.2, sy
        annotations.append(dict(
            x=sx - node_radius * 1.05, y=sy, ax=stub_x, ay=stub_y, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1.1, arrowwidth=2.5, arrowcolor="#111827", text="",
        ))
        annotations.append(dict(x=stub_x - 0.05, y=stub_y, xref="x", yref="y", showarrow=False,
                                 text="start", font=dict(size=12, color="#111827")))

    # --- Nodes -------------------------------------------------------------
    for s, full_label in zip(dfa.states, display_labels):
        x, y = positions[s]
        is_current = s == current_state
        is_accept = s in dfa.accept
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
        hover = full_label if label != full_label else ""
        meaning = dfa.meanings.get(s, "")
        hovertext = f"{full_label}: {meaning}" if hover and meaning else (hover or meaning)
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=12, color="#111827"), hoverinfo="text",
            hovertext=[hovertext], showlegend=False,
        ))

    half_range = _axis_half_range(layout_radius, node_radius)
    # Plotly's default shape layer ("above") paints in a separate overlay
    # SVG stacked on top of the trace layer that the node-label text lives
    # in - confirmed by direct DOM inspection of a real render, not assumed
    # - so a node circle wide enough to fully contain its own label was
    # actually painting OVER that label and hiding it completely. Forcing
    # every node circle below the trace layer is what makes the label
    # visible regardless of how the circle is sized.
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
