"""Small plotly figure helpers shared by the Arc 9-16 labs (pure figure construction; no Streamlit). Every figure carries a title, labelled axes, text on the marks (never colour
alone) and a bounded size, so it stays readable at narrow widths. Large data is downsampled only for display by the callers."""

from __future__ import annotations

import math
from typing import Iterable, Sequence

import plotly.graph_objects as go

PALETTE = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#8c564b", "#17becf", "#7f7f7f", "#bcbd22"]


def _layout(fig: go.Figure, title: str, xtitle: str = "", ytitle: str = "", height: int = 320) -> go.Figure:
    fig.update_layout(title={"text": title, "font": {"size": 15}}, xaxis_title=xtitle, yaxis_title=ytitle, height=height, margin={"l": 50, "r": 15, "t": 50, "b": 45},
                      legend={"orientation": "h", "yanchor": "bottom", "y": -0.35, "x": 0}, font={"size": 12})
    return fig


def bars(labels: Sequence[str], values: Sequence[float], title: str, ytitle: str = "", fmt: str = ".4f", ymax: float | None = None, hline: float | None = None,
         hline_label: str = "", patterns: Sequence[str] | None = None, height: int = 300) -> go.Figure:
    fig = go.Figure(go.Bar(x=list(labels), y=list(values), text=[format(v, fmt) for v in values], textposition="outside",
                           marker={"color": [PALETTE[i % len(PALETTE)] for i in range(len(values))], "pattern": {"shape": list(patterns) if patterns else [""] * len(values)}}))
    if hline is not None:
        fig.add_hline(y=hline, line_dash="dash", annotation_text=hline_label or f"{hline:g}", annotation_position="top left")
    top = max([abs(v) for v in values] + [hline or 0.0, 1e-9])
    fig.update_yaxes(range=[min(0.0, min(values, default=0.0)) * 1.2, (ymax if ymax is not None else top * 1.25)])
    return _layout(fig, title, "", ytitle, height=height)


def stacked(labels: Sequence[str], parts: dict[str, Sequence[float]], title: str, ytitle: str = "", height: int = 300) -> go.Figure:
    fig = go.Figure()
    for i, (name, vals) in enumerate(parts.items()):
        fig.add_bar(name=name, x=list(labels), y=list(vals), text=[f"{v:.4g}" for v in vals], textposition="inside", marker={"color": PALETTE[i % len(PALETTE)], "pattern": {"shape": ["", "/", "x", "."][i % 4]}})
    fig.update_layout(barmode="stack")
    return _layout(fig, title, "", ytitle, height=height)


def lines(series: dict[str, tuple[Sequence[float], Sequence[float]]], title: str, xtitle: str, ytitle: str, markers: Iterable[tuple[float, float, str]] = (), height: int = 320,
          log_y: bool = False) -> go.Figure:
    fig = go.Figure()
    dashes = ["solid", "dash", "dot", "dashdot"]
    for i, (name, (xs, ys)) in enumerate(series.items()):
        fig.add_scatter(x=list(xs), y=list(ys), mode="lines+markers", name=name, line={"color": PALETTE[i % len(PALETTE)], "dash": dashes[i % 4]}, marker={"size": 5})
    for x, y, label in markers:
        fig.add_scatter(x=[x], y=[y], mode="markers+text", text=[label], textposition="top center", marker={"size": 11, "symbol": "diamond", "color": "#000"}, showlegend=False)
    if log_y:
        fig.update_yaxes(type="log")
    return _layout(fig, title, xtitle, ytitle, height=height)


def graph(nodes: Sequence[str], edges: Sequence[tuple[str, str]], title: str, positions: dict[str, tuple[float, float]] | None = None, dashed: Sequence[tuple[str, str]] = (),
          highlight: Sequence[str] = (), labels: dict[str, str] | None = None, height: int = 300) -> go.Figure:
    """Directed graph with arrowheads; solid edges are `edges`, dashed are `dashed`; highlighted nodes are drawn with a thick outline and a star in the label."""
    n = len(nodes)
    pos = positions or {v: (math.cos(2 * math.pi * i / max(n, 1)), math.sin(2 * math.pi * i / max(n, 1))) for i, v in enumerate(nodes)}
    fig = go.Figure()
    for (u, v), dash in [(e, "solid") for e in edges] + [(e, "dash") for e in dashed]:
        if u not in pos or v not in pos:
            continue
        (x0, y0), (x1, y1) = pos[u], pos[v]
        fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowsize=1.3, arrowwidth=2, standoff=14, startstandoff=14,
                           arrowcolor="#333" if dash == "solid" else "#888")
    fig.add_scatter(x=[pos[v][0] for v in nodes], y=[pos[v][1] for v in nodes], mode="markers+text", text=[("★ " if v in highlight else "") + (labels or {}).get(v, v) for v in nodes],
                    textposition="middle center", marker={"size": 38, "color": "#e8f0fe", "line": {"width": [4 if v in highlight else 1.5 for v in nodes], "color": "#1f77b4"}}, hoverinfo="text", showlegend=False)
    xs = [pos[v][0] for v in nodes] or [0]
    ys = [pos[v][1] for v in nodes] or [0]
    fig.update_xaxes(visible=False, range=[min(xs) - 0.6, max(xs) + 0.6])
    fig.update_yaxes(visible=False, range=[min(ys) - 0.6, max(ys) + 0.6], scaleanchor="x")
    return _layout(fig, title, height=height)


def heat(z: Sequence[Sequence[float]], x: Sequence, y: Sequence, title: str, xtitle: str = "", ytitle: str = "", fmt: str = ".2f", height: int = 340) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=[list(r) for r in z], x=list(x), y=list(y), colorscale="Blues", texttemplate="%{z:" + fmt + "}", showscale=True))
    return _layout(fig, title, xtitle, ytitle, height=height)


def scatter(xs: Sequence[float], ys: Sequence[float], texts: Sequence[str], title: str, xtitle: str, ytitle: str, height: int = 320) -> go.Figure:
    fig = go.Figure(go.Scatter(x=list(xs), y=list(ys), mode="markers+text", text=list(texts), textposition="top center", marker={"size": 11}))
    return _layout(fig, title, xtitle, ytitle, height=height)
