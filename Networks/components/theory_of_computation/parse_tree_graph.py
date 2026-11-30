"""A genuine graphical CFG parse-tree renderer for Arc 10, mirroring the
same Plotly technique `grammar_tree_graph.py` uses for Arc 5's derivation
trees (layer="below" shapes + label-aware node sizing) - the same
relationship Arc 9's `pda_graph.py` had to `dfa_graph.py`: same rendering
CONVENTIONS, a fresh module, because the underlying tree shape differs
(Arc 10's `toc_cfg_engine.ParseNode` is a general n-ary CFG parse tree
with stable path-based node ids for cross-view synchronization, not Arc
5's simplified two-children-max derivation-tree dict).

Terminal and nonterminal nodes are visually distinguished by both color
and shape (never by color alone). `highlight_node_ids` lets a caller
synchronize this tree with another view (the final string, the
derivation timeline, the production list) via the SAME stable node ids
`toc_cfg_engine.build_parse_tree` assigns - never by text-matching.
"""

from __future__ import annotations

import plotly.graph_objects as go

from components.theory_of_computation.toc_cfg_engine import ParseNode, ParseTree

_TERMINAL_COLOR = "#bbf7d0"
_NONTERMINAL_COLOR = "#bfdbfe"
_EPSILON_COLOR = "#e5e7eb"
_ACTIVE_COLOR = "#d97706"
_EDGE_COLOR = "#6b7280"
_BASE_NODE_RADIUS = 0.32
_MAX_DISPLAY_CHARS = 10


def _display_label(label: str) -> str:
    if len(label) <= _MAX_DISPLAY_CHARS:
        return label
    return label[: _MAX_DISPLAY_CHARS - 1] + "…"


def _node_radius(labels: list[str]) -> float:
    longest = max((len(_display_label(s)) for s in labels), default=1)
    return min(_BASE_NODE_RADIUS + 0.014 * max(0, longest - 6), 0.48)


def _assign_positions(node: ParseNode, depth: int, counter: list[int], positions: dict[str, tuple[float, float]]) -> float:
    if not node.children:
        x = float(counter[0])
        counter[0] += 1
        positions[node.node_id] = (x, -depth)
        return x
    xs = [_assign_positions(c, depth + 1, counter, positions) for c in node.children]
    x = sum(xs) / len(xs)
    positions[node.node_id] = (x, -depth)
    return x


def _flatten(node: ParseNode) -> list[ParseNode]:
    out = [node]
    for c in node.children:
        out.extend(_flatten(c))
    return out


def render_parse_tree_figure(
    tree: ParseTree, *, highlight_node_ids: frozenset[str] | None = None, height: int = 420,
) -> go.Figure:
    """Render the actual semantic `ParseTree` object - never a
    hand-drawn/independent diagram. `highlight_node_ids` (a set of the
    tree's own stable `node_id` strings) is the ONLY synchronization
    mechanism: a caller wanting to highlight "the leaf for the terminal
    the learner just clicked" or "the node the current derivation step
    just expanded" passes that node's real `node_id` here, never a
    text/label match."""
    highlight_node_ids = highlight_node_ids or frozenset()
    all_nodes = _flatten(tree.root)
    positions: dict[str, tuple[float, float]] = {}
    counter = [0]
    _assign_positions(tree.root, 0, counter, positions)
    node_radius = _node_radius([n.symbol for n in all_nodes])

    fig = go.Figure()
    shapes: list[dict] = []

    def walk_edges(node: ParseNode) -> None:
        x0, y0 = positions[node.node_id]
        for child in node.children:
            x1, y1 = positions[child.node_id]
            fig.add_trace(go.Scatter(
                x=[x0, x1], y=[y0 - node_radius * 0.5, y1 + node_radius * 0.5], mode="lines",
                line=dict(color=_EDGE_COLOR, width=2), hoverinfo="skip", showlegend=False,
            ))
            walk_edges(child)

    walk_edges(tree.root)

    for node in all_nodes:
        x, y = positions[node.node_id]
        is_active = node.node_id in highlight_node_ids
        if node.is_epsilon_leaf:
            base_color = _EPSILON_COLOR
        elif node.is_terminal:
            base_color = _TERMINAL_COLOR
        else:
            base_color = _NONTERMINAL_COLOR
        fill = _ACTIVE_COLOR if is_active else base_color
        shapes.append(dict(
            type="circle" if not node.is_terminal else "rect", xref="x", yref="y",
            x0=x - node_radius, y0=y - node_radius, x1=x + node_radius, y1=y + node_radius,
            fillcolor=fill, line=dict(color="#111827", width=2.5 if is_active else 1.5), layer="below",
        ))
        label = _display_label(node.symbol)
        hover_kind = "epsilon leaf" if node.is_epsilon_leaf else ("terminal" if node.is_terminal else "nonterminal")
        hover = f"{node.symbol} ({hover_kind})"
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode="text", text=[label], textposition="middle center",
            textfont=dict(size=12, color="#111827"), hoverinfo="text", hovertext=[hover],
            showlegend=False,
        ))

    max_x = counter[0]
    max_depth = max((-positions[n.node_id][1] for n in all_nodes), default=0)
    fig.update_layout(
        shapes=shapes, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-0.75, max(max_x - 0.25, 0.75)]),
        yaxis=dict(visible=False, range=[-max_depth - 0.75, 0.75]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def leaves_left_to_right(tree: ParseTree) -> list[ParseNode]:
    """Every leaf of `tree`, in left-to-right order - the same order the
    yield string is built from. Lets a caller build a stable mapping from
    "position in the final string" to "node_id", for terminal-click
    synchronization, without introducing a second traversal convention."""
    def rec(node: ParseNode) -> list[ParseNode]:
        if not node.children:
            return [node]
        out: list[ParseNode] = []
        for c in node.children:
            out.extend(rec(c))
        return out
    return rec(tree.root)
