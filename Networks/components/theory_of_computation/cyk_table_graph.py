"""A genuine graphical CYK table renderer for Arc 11, mirroring the same
Plotly technique `parse_tree_graph.py`/`grammar_tree_graph.py` use
(shapes + text traces, layer="below", deterministic layout) - the same
CONVENTIONS, a fresh module, because a triangular DP table is a
different shape from a tree.

Layout: row 0 (bottom) holds every length-1 cell, aligned under the
input symbol it covers; each row above holds the next span length, up
to the single full-span cell at the top. This directly mirrors how the
algorithm actually fills the table (spec section 30's learning
progression: length-1 spans first, then larger spans built on top of
them) - never a decorative triangular image (spec section 23).

Every cell shows its actual nonterminal set (or an explicit empty-set
symbol) - the real semantic `CYKCell.nonterminals`, never a hardcoded
display string. `highlighted_cell` lets a caller synchronize this table
with a separate "inspect this cell" control, the same node-id-style
synchronization discipline `parse_tree_graph.py` uses for parse trees.
"""

from __future__ import annotations

import plotly.graph_objects as go

from components.theory_of_computation.toc_cyk_model import CYKTable

_EMPTY_COLOR = "#f3f4f6"
_NONEMPTY_COLOR = "#bfdbfe"
_ACCEPT_COLOR = "#86efac"
_ACTIVE_COLOR = "#d97706"
_MAX_LABEL_CHARS = 10


def _cell_label(nonterminals: frozenset[str]) -> str:
    if not nonterminals:
        return "∅"  # ∅
    label = ",".join(sorted(nonterminals))
    if len(label) > _MAX_LABEL_CHARS:
        return label[: _MAX_LABEL_CHARS - 1] + "…"
    return label


def render_cyk_table_figure(
    table: CYKTable, *, highlighted_cell: tuple[int, int] | None = None, height: int = 460,
) -> go.Figure:
    """Render the actual semantic `CYKTable` - never an independently
    drawn diagram. `highlighted_cell` is `(start, end)` in this arc's
    half-open-interval convention."""
    n = len(table.input_symbols)
    fig = go.Figure()
    shapes: list[dict] = []

    if n == 0:
        fig.update_layout(height=120, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(visible=False), yaxis=dict(visible=False))
        return fig

    for length in range(1, n + 1):
        y = length - 1
        for start in range(0, n - length + 1):
            end = start + length
            cell = table.cell(start, end)
            nts = cell.nonterminals if cell else frozenset()
            is_full_span = start == 0 and end == n
            if is_full_span and table.grammar.start in nts:
                base_color = _ACCEPT_COLOR
            elif nts:
                base_color = _NONEMPTY_COLOR
            else:
                base_color = _EMPTY_COLOR
            fill = _ACTIVE_COLOR if highlighted_cell == (start, end) else base_color

            shapes.append(dict(
                type="rect", xref="x", yref="y",
                x0=start, y0=y, x1=start + 1, y1=y + 1,
                fillcolor=fill, line=dict(color="#111827", width=2 if highlighted_cell == (start, end) else 1),
                layer="below",
            ))
            substring = "".join(table.input_symbols[start:end])
            hover = f"[{start},{end}): \"{substring}\" → {{{', '.join(sorted(nts)) or '(none)'}}}"
            fig.add_trace(go.Scatter(
                x=[start + 0.5], y=[y + 0.5], mode="text", text=[_cell_label(nts)],
                textfont=dict(size=12, color="#111827"), hoverinfo="text", hovertext=hover, showlegend=False,
            ))

    for i, sym in enumerate(table.input_symbols):
        fig.add_trace(go.Scatter(
            x=[i + 0.5], y=[-0.55], mode="text", text=[sym], textfont=dict(size=13, color="#6b7280"),
            hoverinfo="skip", showlegend=False,
        ))

    fig.update_layout(
        shapes=shapes, height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-0.5, n + 0.5]),
        yaxis=dict(visible=False, range=[-1.1, n + 0.5]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig
