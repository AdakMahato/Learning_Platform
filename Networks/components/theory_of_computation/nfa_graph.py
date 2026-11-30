"""Real NFA / epsilon-NFA graph rendering: the same networkx-layout +
Plotly-figure technology Arc 3's dfa_graph.py established (deterministic
circular layout, directed edges with arrowheads, self-loops, accepting
double-rings, a start arrow), extended for data that DFA never had to
represent - multiple destinations for one (state, symbol), and a wholly
separate epsilon-transition kind that must never be visually or textually
confused with a real input symbol (Arc 4 spec S6-S7, S99).

This is a NEW module, not a modification of dfa_graph.py - Arc 3's DFA
figure code is untouched and still only ever sees single-destination
data. The layout constants/geometry below are deliberately parallel to
dfa_graph.py's (same node radius, same colors for the shared conventions)
so a learner's visual vocabulary carries over, but the edge-construction
logic is genuinely new: an NFA can have TWO separate rendered edges
between the same ordered pair of states (a real symbol edge and an
epsilon edge) that must stay visually distinguishable rather than merging
into one ambiguous label (spec S7).
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx
import plotly.graph_objects as go

from components.theory_of_computation import toc_nfa_model as n

_BASE_NODE_RADIUS = 0.14
_ACTIVE_COLOR = "#d97706"       # amber - active state(s) / current edge
_NORMAL_NODE_COLOR = "#e5e7eb"
_ACCEPT_RING_COLOR = "#1f2937"
_EDGE_COLOR = "#6b7280"
_EPSILON_COLOR = "#7c3aed"      # violet - visually distinct from symbol edges
_EPSILON_LABEL = "ε"

# Learner-typed state names (the Free NFA Builder lets a learner name
# states anything) are unbounded in length, and even reference names like
# "SEARCH_01"/"SEARCH_101" are long enough that the old fixed 0.14 node
# radius let the label spill out past its own circle - confirmed by direct
# visual inspection, not assumed. Display text truncates past this length
# (the full name still reaches the learner via hover text, which is never
# truncated) so no pathological free-typed name can blow up the layout.
_MAX_DISPLAY_CHARS = 12


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.016 * max(0, longest - 3), 0.26)


def _layout_radius(count: int, node_radius: float) -> float:
    """Node centers must stay far enough apart that two grown circles
    (plus room for the edge and its label between them) never touch.
    Also keeps the existing count-based growth (a fixed radius packs an
    NFA's longer state names too close together once there are 6+ states,
    since the angular gap between neighbors shrinks - a real readability
    defect found via actual browser inspection, Arc 4 spec S57/S92): the
    two requirements are combined by taking whichever demands more room,
    so the already-verified 6+-state spacing never regresses."""
    if count <= 1:
        return 0.01
    count_based = 1.0 if count <= 5 else 1.0 + 0.22 * (count - 5)
    label_based = (node_radius * 2.6) / (2 * math.sin(math.pi / count))
    return max(count_based, label_based, 1.0)


def _axis_half_range(layout_radius: float, node_radius: float) -> float:
    """The +/- extent needed on both axes so a larger machine's bigger
    layout radius is never clipped by a fixed viewport. Padding scales
    with the node radius too now, so a long-labeled machine's bigger
    circles are never clipped at the edge of the view either."""
    return layout_radius + node_radius + 0.6


def _positions(nfa: n.NFA, layout_radius: float) -> dict[str, tuple[float, float]]:
    count = max(len(nfa.states), 1)
    positions = {}
    for i, s in enumerate(nfa.states):
        angle = 2 * math.pi * i / count - math.pi / 2
        positions[s] = (layout_radius * math.cos(angle), layout_radius * math.sin(angle))
    return positions


def _label_font_size() -> int:
    """Fixed at Arc 3's own proven size - an earlier attempt to shrink this
    further for larger machines was reverted after real-browser inspection
    showed it made labels render blank rather than merely small (see the
    Arc 4 report's Bugs Found and Fixed / Remaining Limitations sections).
    Node-label overlap is now mitigated by node radius scaling with label
    length (see `_node_radius`), not by font size."""
    return 12


def _symbol_edges(nfa: n.NFA) -> dict[tuple[str, str], list[str]]:
    """(source, dest) -> sorted list of symbols - multiple DESTINATIONS
    for the same source+symbol remain separate (s,dest) keys automatically
    (nondeterminism stays visible); only multiple SYMBOLS landing on the
    same destination merge into one label, exactly like Arc 3's DFA
    convention (spec S6's explicit exception for same-meaning merges)."""
    merged: dict[tuple[str, str], list[str]] = {}
    for (s, a), dests in nfa.transitions.items():
        for t in dests:
            merged.setdefault((s, t), []).append(a)
    for key in merged:
        merged[key].sort()
    return merged


def _epsilon_edges(nfa: n.NFA) -> set[tuple[str, str]]:
    return {(s, t) for s, dests in nfa.epsilon_transitions.items() for t in dests}


def build_networkx_graph(nfa: n.NFA) -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    g.add_nodes_from(nfa.states)
    for (s, t), symbols in _symbol_edges(nfa).items():
        g.add_edge(s, t, label=",".join(symbols), kind="symbol")
    for (s, t) in _epsilon_edges(nfa):
        g.add_edge(s, t, label=_EPSILON_LABEL, kind="epsilon")
    return g


def _self_loop_trace(cx: float, cy: float, color: str, width: float, dashed: bool, label: str,
                      loop_index: int, node_radius: float) -> tuple[go.Scatter, dict[str, Any], dict[str, Any]]:
    loop_cx, loop_cy = cx, cy + node_radius * (2.1 + loop_index * 0.9)
    loop_r = node_radius * 0.9
    arc_angles = [math.radians(a) for a in range(200, -21, -4)]
    xs = [loop_cx + loop_r * math.cos(a) for a in arc_angles]
    ys = [loop_cy + loop_r * math.sin(a) * 0.8 for a in arc_angles]
    line = dict(color=color, width=width)
    if dashed:
        line["dash"] = "dash"
    scatter = go.Scatter(x=xs, y=ys, mode="lines", line=line, hoverinfo="skip", showlegend=False)
    arrow = dict(x=xs[-1], y=ys[-1], ax=xs[-3], ay=ys[-3], xref="x", yref="y", axref="x", ayref="y",
                 showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text="")
    text = dict(x=loop_cx, y=loop_cy + loop_r * 0.9, xref="x", yref="y", showarrow=False,
                text=f"<b>{label}</b>", font=dict(size=13, color=color), bgcolor="rgba(255,255,255,0.85)")
    return scatter, arrow, text


def render_figure(
    nfa: n.NFA,
    *,
    active_states: set[str] | None = None,
    current_edge: tuple[str, str] | None = None,
    show_formal_labels: bool = False,
    height: int = 460,
) -> go.Figure:
    """One Plotly Figure for `nfa`. `active_states` highlights EVERY
    currently-possible state at once (spec S8) - never just one, which is
    the core visual difference from Arc 3's single-current-state DFA
    figure. `current_edge` highlights one specific (source, dest) pair
    (both its symbol edge and its epsilon edge, if both exist between that
    pair) - the granularity a learner's own state-selection UI naturally
    produces."""
    active_states = active_states or set()
    display_labels = [nfa.formal_label(s) if show_formal_labels else s for s in nfa.states]
    node_radius = _node_radius(display_labels)
    layout_radius = _layout_radius(max(len(nfa.states), 1), node_radius)
    positions = _positions(nfa, layout_radius)
    symbol_edges = _symbol_edges(nfa)
    epsilon_edges = _epsilon_edges(nfa)
    all_pairs = set(symbol_edges) | epsilon_edges

    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    for (s, t) in all_pairs:
        has_symbol = (s, t) in symbol_edges
        has_epsilon = (s, t) in epsilon_edges
        is_current = current_edge is not None and (s, t) == current_edge
        both = has_symbol and has_epsilon

        if s == t:
            loop_idx = 0
            if has_symbol:
                label = ",".join(symbol_edges[(s, t)])
                color = _ACTIVE_COLOR if is_current else _EDGE_COLOR
                width = 3.5 if is_current else 2
                scatter, arrow, text = _self_loop_trace(*positions[s], color, width, False, label, loop_idx, node_radius)
                fig.add_trace(scatter)
                annotations.append(arrow)
                annotations.append(text)
                loop_idx += 1
            if has_epsilon:
                color = _ACTIVE_COLOR if is_current else _EPSILON_COLOR
                width = 3.5 if is_current else 2
                scatter, arrow, text = _self_loop_trace(*positions[s], color, width, True, _EPSILON_LABEL, loop_idx, node_radius)
                fig.add_trace(scatter)
                annotations.append(arrow)
                annotations.append(text)
            continue

        (x0, y0), (x1, y1) = positions[s], positions[t]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        perp_x, perp_y = -uy, ux
        # Offset perpendicular whenever the reverse pair exists (A<->B) or
        # both a symbol edge AND an epsilon edge exist between this exact
        # pair - in either case, two lines must never sit on top of each
        # other (spec S7's core visual requirement).
        base_offset = 0.05 if (t, s) in all_pairs else 0.0

        def _draw(color: str, width: float, dashed: bool, label: str, extra_offset: float) -> None:
            offset = base_offset + extra_offset
            sx = x0 + ux * node_radius + perp_x * offset
            sy = y0 + uy * node_radius + perp_y * offset
            ex = x1 - ux * node_radius * 1.4 + perp_x * offset
            ey = y1 - uy * node_radius * 1.4 + perp_y * offset
            line = dict(color=color, width=width)
            if dashed:
                line["dash"] = "dash"
            fig.add_trace(go.Scatter(x=[sx, ex], y=[sy, ey], mode="lines", line=line,
                                      hoverinfo="skip", showlegend=False))
            annotations.append(dict(
                x=ex, y=ey, ax=sx, ay=sy, xref="x", yref="y", axref="x", ayref="y",
                showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=width, arrowcolor=color, text="",
            ))
            mx, my = (sx + ex) / 2 + perp_x * 0.08, (sy + ey) / 2 + perp_y * 0.08
            annotations.append(dict(
                x=mx, y=my, xref="x", yref="y", showarrow=False, text=f"<b>{label}</b>",
                font=dict(size=13, color=color), bgcolor="rgba(255,255,255,0.85)",
            ))

        if has_symbol:
            color = _ACTIVE_COLOR if is_current else _EDGE_COLOR
            width = 3.5 if is_current else 2
            _draw(color, width, False, ",".join(symbol_edges[(s, t)]), extra_offset=-0.06 if both else 0.0)
        if has_epsilon:
            color = _ACTIVE_COLOR if is_current else _EPSILON_COLOR
            width = 3.5 if is_current else 2
            _draw(color, width, True, _EPSILON_LABEL, extra_offset=0.06 if both else 0.0)

    # --- Start arrow ---------------------------------------------------------
    if nfa.start is not None and nfa.start in positions:
        sx, sy = positions[nfa.start]
        stub_x, stub_y = sx - node_radius * 3.2, sy
        annotations.append(dict(
            x=sx - node_radius * 1.05, y=sy, ax=stub_x, ay=stub_y, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=3, arrowsize=1.1, arrowwidth=2.5, arrowcolor="#111827", text="",
        ))
        annotations.append(dict(x=stub_x - 0.05, y=stub_y, xref="x", yref="y", showarrow=False,
                                 text="start", font=dict(size=12, color="#111827")))

    # --- Nodes ---------------------------------------------------------------
    for s, full_label in zip(nfa.states, display_labels):
        x, y = positions[s]
        is_active = s in active_states
        is_accept = s in nfa.accept
        fill = _ACTIVE_COLOR if is_active else _NORMAL_NODE_COLOR
        if is_active:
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
        truncated = f"{full_label}: " if label != full_label else ""
        meaning = nfa.meanings.get(s, "")
        base_hover = f"{s}: {meaning}" if show_formal_labels else meaning
        hover = f"{truncated}{base_hover}" if truncated else base_hover
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=_label_font_size(), color="#111827"), hoverinfo="text",
            hovertext=[hover], showlegend=False,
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
