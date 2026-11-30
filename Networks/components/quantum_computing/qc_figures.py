"""Reusable Plotly figures for UCS619 (consumed by QC0-M3 now; QC1 complex-plane stages next). Figures read the same
AmplitudeSummary / Budget objects as the numeric text twins - there is no separate rendering calculation."""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st

from components.quantum_computing import qc_amplitudes as qa

PALETTE = ["#4C78A8", "#E45756", "#54A24B"]


def phasor_fig(amps: dict[str, complex], title: str = "Amplitude in the complex plane", height: int = 360) -> go.Figure:
    """Arrows from the origin to each amplitude. Equal axis scale (1 unit looks the same on both axes); unit circle for reference.
    A zero amplitude is drawn as a marker on the origin with no direction (no division by zero)."""
    summ = {k: qa.summarise(v) for k, v in amps.items()}
    reach = max([1.0] + [s.modulus for s in summ.values()])
    lim = 1.2 * reach
    fig = go.Figure()
    t = [i * 2 * math.pi / 200 for i in range(201)]
    fig.add_scatter(x=[math.cos(a) for a in t], y=[math.sin(a) for a in t], mode="lines", line=dict(color="lightgray", dash="dot"), name="unit circle", hoverinfo="skip")
    for i, (name, s) in enumerate(summ.items()):
        col = PALETTE[i % len(PALETTE)]
        if s.is_zero:
            fig.add_scatter(x=[0], y=[0], mode="markers", marker=dict(size=10, color=col), name=f"{name} (zero amplitude: no direction)")
        else:
            fig.add_scatter(x=[0, s.real], y=[0, s.imag], mode="lines+markers",
                            line=dict(color=col, width=4 if i == 0 else 3, dash=None if i == 0 else "dash"), marker=dict(size=[1, 9], color=col), name=f"{name}: modulus {s.modulus:.4g}")
    fig.update_layout(title=title, xaxis=dict(title="Real part (Re)", range=[-lim, lim], zeroline=True, constrain="domain"), yaxis=dict(title="Imaginary part (Im)", range=[-lim, lim], scaleanchor="x", scaleratio=1, constrain="domain", zeroline=True),
                      height=height, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.25))
    return fig


def budget_fig(b: qa.Budget, labels: list[str]) -> go.Figure:
    """Stacked horizontal bar of the probability contributions against a reference line at total = 1. Status is also written in the title (not colour alone)."""
    fig = go.Figure()
    for i, (lab, p) in enumerate(zip(labels, b.contributions)):
        fig.add_bar(y=["budget"], x=[p], orientation="h", name=f"{lab} = {p:.4f}", marker_color=PALETTE[i % len(PALETTE)])
    fig.add_vline(x=1.0, line_dash="dash", line_color="black", annotation_text="1 = full budget", annotation_position="top")
    status = {"under": f"UNDER budget (deficit {-b.delta:.4f})", "normalized": "NORMALIZED (total = 1)", "over": f"OVER budget (excess {b.delta:.4f})"}[b.status]
    fig.update_layout(barmode="stack", title=f"Probability budget: total {b.total:.4f} - {status}", xaxis=dict(title="Sum of squared magnitudes", range=[0, max(1.1, b.total * 1.1)]),
                      yaxis=dict(title="", showticklabels=False), height=230, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.5))
    return fig


def sum_fig(a1: complex, a2: complex, height: int = 380, title: str = "Add the amplitudes first (head to tail), then square the length of A", names=("a1", "a2", "A"), real_plane: bool = False) -> go.Figure:
    """Head-to-tail amplitude addition: a1 from the origin, a2 from the tip of a1, resultant A = a1 + a2 from the origin. Equal axis scale."""
    a1, a2 = complex(a1), complex(a2)
    A = a1 + a2
    fmt = (lambda z: f"({z.real + 0.0:g}, {z.imag + 0.0:g})") if real_plane else (lambda z: qa.format_complex(z, 4))
    pts = [a1, a2, A, a1 + a2]
    lim = 1.2 * max([1.0] + [abs(z) for z in pts])
    fig = go.Figure()
    def arrow(x0, y0, x1, y1, name, col, dash=None, width=4):
        if x0 == x1 and y0 == y1:
            fig.add_scatter(x=[x0], y=[y0], mode="markers", marker=dict(size=9, color=col), name=f"{name} (zero)")
        else:
            fig.add_scatter(x=[x0, x1], y=[y0, y1], mode="lines+markers", line=dict(color=col, width=width, dash=dash), marker=dict(size=[1, 9], color=col), name=name)
    arrow(0, 0, a1.real, a1.imag, f"{names[0]} = {fmt(a1)}", PALETTE[0])
    arrow(a1.real, a1.imag, A.real, A.imag, f"{names[1]} = {fmt(a2)} (from tip of {names[0]})", PALETTE[1], "dash")
    arrow(0, 0, A.real, A.imag, f"{names[2]} = {names[0]} + {names[1]} = {fmt(A)}", PALETTE[2], None, 6)
    fig.update_layout(title=title, xaxis=dict(title=("x (first coordinate)" if real_plane else "Real part (Re)"), range=[-lim, lim], constrain="domain"),
                      yaxis=dict(title=("y (second coordinate)" if real_plane else "Imaginary part (Im)"), range=[-lim, lim], scaleanchor="x", scaleratio=1, constrain="domain"), height=height, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.3))
    return fig



def _wrap_title(text: str, width: int = 50) -> str:
    """Plotly cannot wrap titles: break long ones at spaces so they fit a phone-width chart (no text is removed)."""
    if not text or "<br>" in text or len(text) <= width:
        return text
    out, line = [], ""
    for w in text.split(" "):
        if line and len(line) + 1 + len(w) > width:
            out.append(line)
            line = w
        else:
            line = (line + " " + w) if line else w
    out.append(line)
    return "<br>".join(out)


def show(fig: go.Figure, key: str, **kw) -> None:
    """Course-wide chart presentation (one place, so every figure gets it): categorical x for string categories (no fractional ticks), integer 1-based
    ticks on matrix heatmaps, left-aligned wrapped titles, no modebar (it overprinted titles on tablet/phone and offers nothing the lesson needs)."""
    for tr in fig.data:
        if tr.type == "bar" and tr.x is not None and len(tr.x) and all(isinstance(v, str) for v in tr.x):
            fig.update_xaxes(type="category")
        if tr.type == "heatmap" and tr.z is not None:
            nr, nc = len(tr.z), len(tr.z[0])
            fig.update_xaxes(tickmode="array", tickvals=list(range(nc)), ticktext=[str(i + 1) for i in range(nc)])
            fig.update_yaxes(tickmode="array", tickvals=list(range(nr)), ticktext=[str(i + 1) for i in range(nr)])
    t = fig.layout.title.text if fig.layout.title and fig.layout.title.text else None
    if t:
        fig.update_layout(title=dict(text=_wrap_title(t), x=0.0, xanchor="left", font=dict(size=14)), margin=dict(t=max(60, 28 + 18 * (_wrap_title(t).count("<br>") + 1))))
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False}, **kw)
