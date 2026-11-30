"""Real, graphical computation-tree rendering for nondeterministic PDA
execution (Arc 9 Mission 9.5's signature experience), built directly over
toc_pda_model.TreeNode - mirroring computation_tree_graph.py's (Arc 4)
established visual vocabulary (Plotly circles/edges, dashed violet
epsilon edges, green/red/grey leaf coloring) but for a genuinely
different node shape: every node here is a full PDA CONFIGURATION
(state, remaining input, stack), never just a bare state label, because
two branches can be in the identical state with completely different
stacks - collapsing that distinction would silently misrepresent the
central lesson of this mission.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from components.theory_of_computation import toc_pda_model as p

_ACCEPT_COLOR = "#15803d"
_REJECT_COLOR = "#b91c1c"
_DEAD_COLOR = "#9ca3af"
_TRUNCATED_COLOR = "#6b7280"
_INTERNAL_COLOR = "#e5e7eb"
_SYMBOL_EDGE_COLOR = "#6b7280"
_EPSILON_EDGE_COLOR = "#7c3aed"
_EPSILON_LABEL = "ε"
_NODE_RADIUS = 0.30


def _assign_positions(node: p.TreeNode, depth: int, counter: list[int], xs_out: dict[int, float]) -> float:
    if not node.children:
        x = float(counter[0])
        counter[0] += 1
        xs_out[node.node_id] = x
        return x
    child_xs = [_assign_positions(c, depth + 1, counter, xs_out) for c in node.children]
    xs_out[node.node_id] = sum(child_xs) / len(child_xs)
    return xs_out[node.node_id]


def _depth_of(node: p.TreeNode, node_id: int, depth: int = 0) -> int | None:
    if node.node_id == node_id:
        return depth
    for c in node.children:
        d = _depth_of(c, node_id, depth + 1)
        if d is not None:
            return d
    return None


def _flatten(node: p.TreeNode) -> list[p.TreeNode]:
    out = [node]
    for c in node.children:
        out.extend(_flatten(c))
    return out


def _stack_display(config: p.Configuration) -> str:
    return "".join(config.stack.display_top_to_bottom())


def render_tree_figure(
    tree: p.TreeNode, pda: p.PDA, mode: str, *, height: int = 520,
) -> go.Figure:
    xs: dict[int, float] = {}
    counter = [0]
    _assign_positions(tree, 0, counter, xs)
    all_nodes = _flatten(tree)
    depths = {n.node_id: _depth_of(tree, n.node_id) for n in all_nodes}
    verdicts = {v.node_id: v.verdict for v in p.tree_leaf_verdicts(pda, tree, mode)}

    fig = go.Figure()
    annotations: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []

    def pos(node_id: int) -> tuple[float, float]:
        return xs[node_id], -depths[node_id]

    def walk_edges(node: p.TreeNode) -> None:
        x0, y0 = pos(node.node_id)
        for child in node.children:
            x1, y1 = pos(child.node_id)
            is_epsilon = child.via is not None and child.via.input_symbol is None
            color = _EPSILON_EDGE_COLOR if is_epsilon else _SYMBOL_EDGE_COLOR
            line = dict(color=color, width=2)
            if is_epsilon:
                line["dash"] = "dash"
            fig.add_trace(go.Scatter(x=[x0, x1], y=[y0 - 0.14, y1 + 0.14], mode="lines",
                                      line=line, hoverinfo="skip", showlegend=False))
            annotations.append(dict(
                x=x1, y=y1 + 0.15, ax=x0, ay=y0 - 0.15, xref="x", yref="y", axref="x", ayref="y",
                showarrow=True, arrowhead=3, arrowsize=1, arrowwidth=2, arrowcolor=color, text="",
            ))
            label = _EPSILON_LABEL if is_epsilon else (child.via.input_symbol if child.via else "?")
            annotations.append(dict(
                x=(x0 + x1) / 2, y=(y0 + y1) / 2, xref="x", yref="y", showarrow=False,
                text=f"<b>{label}</b>", font=dict(size=11, color=color), bgcolor="rgba(255,255,255,0.85)",
            ))
            walk_edges(child)

    walk_edges(tree)

    def paint(node: p.TreeNode) -> None:
        x, y = pos(node.node_id)
        verdict = verdicts.get(node.node_id) if not node.children else None
        fill = {
            "accept": _ACCEPT_COLOR, "reject": _REJECT_COLOR,
            "dead_end": _DEAD_COLOR, "truncated": _TRUNCATED_COLOR,
        }.get(verdict, _INTERNAL_COLOR)
        text_color = "#ffffff" if verdict else "#111827"
        if verdict == "accept":
            shapes.append(dict(type="circle", xref="x", yref="y",
                                x0=x - _NODE_RADIUS * 1.25, y0=y - _NODE_RADIUS * 1.25,
                                x1=x + _NODE_RADIUS * 1.25, y1=y + _NODE_RADIUS * 1.25,
                                line=dict(color=_ACCEPT_COLOR, width=2), fillcolor="rgba(0,0,0,0)"))
        shapes.append(dict(type="circle", xref="x", yref="y",
                            x0=x - _NODE_RADIUS, y0=y - _NODE_RADIUS, x1=x + _NODE_RADIUS, y1=y + _NODE_RADIUS,
                            fillcolor=fill, line=dict(color="#111827", width=1.5)))
        state_label = pda.formal_label(node.configuration.state) if len(pda.states) > 4 else node.configuration.state
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="text", text=[state_label],
                                  textposition="middle center", textfont=dict(size=10, color=text_color),
                                  hoverinfo="text",
                                  hovertext=[f"state={node.configuration.state}  "
                                             f"remaining={node.configuration.remaining_input or 'ε'}  "
                                             f"stack(top→bottom)={_stack_display(node.configuration)}  "
                                             f"verdict={verdict or 'in progress'}"],
                                  showlegend=False))
        for c in node.children:
            paint(c)

    paint(tree)

    max_x = counter[0]
    max_depth = max(depths.values(), default=0)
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


def node_by_id(tree: p.TreeNode, node_id: int) -> p.TreeNode | None:
    if tree.node_id == node_id:
        return tree
    for c in tree.children:
        found = node_by_id(c, node_id)
        if found is not None:
            return found
    return None
