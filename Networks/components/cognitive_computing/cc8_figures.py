"""Plotly figure factories for Arc 8 (no Streamlit). Every figure is drawn FROM its `*_data` twin, so a test can assert on the twin (and on the traces) against the engine. Retained and expired
history, the window edge, estimates and actual values differ by shading, dash pattern, marker shape and direct label, never by colour alone. All chart text is at least 12 px. A figure shown
before its gate is solved passes `hover=False` (hover text would read numbers off for the learner)."""

from __future__ import annotations

import textwrap
from typing import Any

import plotly.graph_objects as go

from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_scenarios as S

TEAL, ORANGE, GREY, RED, BLUE, PURPLE = "#0b7285", "#e8590c", "#868e96", "#c92a2a", "#1c7ed6", "#7048e8"
FONT = 12
_H = 340
TITLE_WRAP = 42                                                                                                   # characters per title line: a long title must not be cut off in a narrow (about 400 px) chart
TITLE_LINE_PX = 18


def _layout(fig: go.Figure, title: str, height: int = _H, xt: str | None = None, yt: str | None = None) -> go.Figure:
    lines = textwrap.wrap(title, TITLE_WRAP, break_long_words=False, break_on_hyphens=False) or [title]
    fig.update_layout(title=dict(text="<br>".join(lines), x=0.01, font=dict(size=14)), height=height + TITLE_LINE_PX * (len(lines) - 1), margin=dict(l=52, r=16, t=48 + TITLE_LINE_PX * (len(lines) - 1), b=48), legend=dict(orientation="h", y=-0.26, font=dict(size=FONT)),
                      template="plotly_white", hovermode="closest", font=dict(size=FONT))
    if xt:
        fig.update_xaxes(title_text=xt)
    if yt:
        fig.update_yaxes(title_text=yt)
    return fig


def _h(hover: bool) -> dict:
    return {} if hover else {"hoverinfo": "skip"}


# =================================================================================== signals and windows ======================================================================
def signal_data(sig_id: str, now: float | None = None, theta: float | None = None, dt: float | None = None, cues: dict[str, float] | None = None) -> dict[str, Any]:
    t = [round(0.01 * k, 2) for k in range(1, round(S.DURATION / 0.01) + 1)]
    out = {"t": t, "u": [S.signal(sig_id, x) for x in t], "now": now, "theta": theta, "window": None if now is None or theta is None else (round(now - theta, 6), now), "dt": dt, "cues": dict(cues or {})}
    if dt:
        n = round(S.DURATION / dt)
        out["samples_t"] = [round((k + 1) * dt, 9) for k in range(n)]
    return out


def signal_figure(sig_id: str, now: float | None = None, theta: float | None = None, dt: float | None = None, cues: dict[str, float] | None = None, title: str = "Signal and sliding window",
                  hover: bool = True) -> go.Figure:
    d = signal_data(sig_id, now, theta, dt, cues)
    fig = go.Figure()
    if d["window"]:
        fig.add_vrect(x0=d["window"][0], x1=d["window"][1], fillcolor=TEAL, opacity=0.12, line_width=0, annotation_text=f"window θ = {theta:g} s", annotation_font_size=FONT, annotation_position="top left")
        fig.add_vline(x=now, line=dict(color=RED, dash="dot"), annotation_text="now", annotation_font_size=FONT)
    fig.add_trace(go.Scatter(x=d["t"], y=d["u"], mode="lines", name="signal u(t)", line=dict(color=GREY, width=2), **_h(hover)))
    if d.get("samples_t") and len(d["samples_t"]) <= 130:
        fig.add_trace(go.Scatter(x=d["samples_t"], y=[S.signal(sig_id, x) for x in d["samples_t"]], mode="markers", name=f"samples (Δt = {dt:g} s)", marker=dict(size=5, symbol="circle-open", color=ORANGE), **_h(hover)))
    for k, (name, tv) in enumerate(d["cues"].items()):
        fig.add_trace(go.Scatter(x=[tv], y=[S.signal(sig_id, tv)], mode="markers+text", text=[name], textposition="top center", textfont=dict(size=FONT), name=name, marker=dict(size=13, symbol=("star", "diamond")[k % 2], color=RED), **_h(hover)))
    return _layout(fig, title, xt="time (seconds)", yt="signal value")


def curve_data(series: dict[str, tuple[list[float], list[float]]]) -> dict[str, Any]:
    return {k: {"x": list(x), "y": list(y)} for k, (x, y) in series.items()}


def curve_figure(series: dict[str, tuple[list[float], list[float]]], title: str, xt: str, yt: str, hover: bool = True, mark: float | None = None, log_y: bool = False, text: dict[str, list] | None = None) -> go.Figure:
    d = curve_data(series)
    fig = go.Figure()
    for k, (name, c) in enumerate(d.items()):
        fig.add_trace(go.Scatter(x=c["x"], y=c["y"], mode="lines+markers", name=name, line=dict(width=3, dash=("solid", "dash", "dot", "dashdot")[k % 4], color=(TEAL, ORANGE, PURPLE, BLUE)[k % 4]),
                                 marker=dict(size=7, symbol=("circle", "square", "diamond", "triangle-up")[k % 4]), **_h(hover)))
    if mark is not None:
        fig.add_vline(x=mark, line=dict(color=RED, dash="dot"), annotation_text=f"{mark:g}", annotation_font_size=FONT)
    if log_y:
        fig.update_yaxes(type="log")
    return _layout(fig, title, xt=xt, yt=yt)


def bars_data(items: dict[str, float]) -> dict[str, Any]:
    return {"labels": list(items), "values": list(items.values())}


def bars_figure(items: dict[str, float], title: str, yt: str, hover: bool = True, labels: bool = False) -> go.Figure:
    d = bars_data(items)
    fig = go.Figure(go.Bar(x=d["labels"], y=d["values"], name=yt, marker=dict(color=TEAL, pattern=dict(shape="/")), text=[f"{v:.4g}" for v in d["values"]] if labels else None, textfont=dict(size=FONT), **_h(hover)))
    return _layout(fig, title, height=280, yt=yt)


# =================================================================================== basis and matrices =======================================================================
def basis_data(orders: tuple[int, ...], r: float | None = None) -> dict[str, Any]:
    grid = [k / 100 for k in range(101)]
    return {"r": grid, "P": {i: [M.legendre(i, x) for x in grid] for i in orders}, "mark": None if r is None else {"r": r, "values": {i: M.legendre(i, r) for i in orders}}}


def basis_figure(orders: tuple[int, ...], r: float | None = None, title: str = "Shifted Legendre basis P_i(r) on the normalized look-back r = τ/θ", hover: bool = True) -> go.Figure:
    d = basis_data(orders, r)
    fig = go.Figure()
    for k, i in enumerate(orders):
        fig.add_trace(go.Scatter(x=d["r"], y=d["P"][i], mode="lines", name=f"P{i}", line=dict(width=3, dash=("solid", "dash", "dot", "dashdot", "longdash", "longdashdot")[k % 6], color=(TEAL, ORANGE, PURPLE, BLUE, RED, GREY)[k % 6]), **_h(hover)))
    if d["mark"]:
        fig.add_vline(x=r, line=dict(color=RED, dash="dot"), annotation_text=f"r = {r:g}", annotation_font_size=FONT)
        fig.add_trace(go.Scatter(x=[r] * len(orders), y=[d["mark"]["values"][i] for i in orders], mode="markers", name="values at the marker", marker=dict(size=11, symbol="diamond", color=RED), **_h(hover)))
    return _layout(fig, title, xt="r = τ/θ (0 = now, 1 = window edge)", yt="P_i(r)")


def matrix_data(d: int) -> dict[str, Any]:
    return {"d": d, "A": M.a_matrix(d), "B": M.b_vector(d)}


def matrix_figure(d: int, mark: tuple[int, int] | None = None, title: str = "The A matrix (row i, column j; zero-based)", values: bool = True) -> go.Figure:
    md = matrix_data(d)
    fig = go.Figure(go.Heatmap(z=md["A"], x=[f"j={j}" for j in range(d)], y=[f"i={i}" for i in range(d)], text=[[str(v) if values else "" for v in row] for row in md["A"]], texttemplate="%{text}", textfont=dict(size=FONT), colorscale="RdBu", zmid=0, showscale=False, hoverinfo="skip"))
    if mark is not None:
        fig.add_shape(type="rect", x0=mark[1] - 0.5, x1=mark[1] + 0.5, y0=mark[0] - 0.5, y1=mark[0] + 0.5, line=dict(color=RED, width=3, dash="dot"))
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, title + (f" - B = {tuple(md['B'])}" if values else ""), height=max(260, 70 * d + 120))


# =================================================================================== states and reconstruction ================================================================
def state_data(states: list[list[float]], dt: float) -> dict[str, Any]:
    return {"t": [round((k + 1) * dt, 9) for k in range(len(states))], "m": {i: [s[i] for s in states] for i in range(len(states[0]))}}


def state_figure(states: list[list[float]], dt: float, title: str = "State coefficients over physical time", hover: bool = False, mark: float | None = None) -> go.Figure:
    d = state_data(states, dt)
    fig = go.Figure()
    for k, i in enumerate(d["m"]):
        fig.add_trace(go.Scatter(x=d["t"], y=d["m"][i], mode="lines", name=f"m{i}", line=dict(width=2.5, dash=("solid", "dash", "dot", "dashdot", "longdash", "longdashdot")[k % 6], color=(TEAL, ORANGE, PURPLE, BLUE, RED, GREY)[k % 6]), **_h(hover)))
    if mark is not None:
        fig.add_vline(x=mark, line=dict(color=RED, dash="dot"), annotation_text=f"t = {mark:g} s", annotation_font_size=FONT)
    return _layout(fig, title, xt="time (seconds)", yt="state m_i")


def recon_data(e: dict, t: float) -> dict[str, Any]:
    ti = e["times"].index(round(t, 9))
    return {"t": t, "lags": list(e["lags"]), "estimate": list(e["estimates"][ti]), "truth": list(e["truths"][ti]), "error": [x for x in e["errors"][ti]]}


def recon_figure(e: dict, t: float, show_truth: bool = True, show_estimate: bool = True, buffer: bool = False, title: str = "The window at the chosen time: estimate versus actual", hover: bool = False) -> go.Figure:
    d = recon_data(e, t)
    fig = go.Figure()
    if show_truth:
        fig.add_trace(go.Scatter(x=d["lags"], y=d["truth"], mode="lines+markers", name="actual u(t − τ)", line=dict(color=GREY, width=3), marker=dict(size=6, symbol="circle"), **_h(hover)))
    if buffer:
        fig.add_trace(go.Scatter(x=d["lags"], y=d["truth"], mode="markers", name="exact ring buffer", marker=dict(size=10, symbol="square-open", color=BLUE, line=dict(width=2)), **_h(hover)))
    if show_estimate:
        fig.add_trace(go.Scatter(x=d["lags"], y=d["estimate"], mode="lines+markers", name=f"state estimate (d = {e['d']})", line=dict(color=ORANGE, width=3, dash="dash"), marker=dict(size=7, symbol="diamond"), **_h(hover)))
    return _layout(fig, title, xt="look-back τ (seconds before now)", yt="signal value")


def errlag_data(e: dict) -> dict[str, Any]:
    return {"lags": list(e["lags"]), "mae": list(e["by_lag"]), "d": e["d"], "overall": e["mae"]}


def errlag_figure(e: dict, title: str = "Mean absolute error by look-back", hover: bool = False, mark: float | None = None) -> go.Figure:
    d = errlag_data(e)
    fig = go.Figure(go.Scatter(x=d["lags"], y=d["mae"], mode="lines+markers", name="MAE at each lag", line=dict(color=TEAL, width=3), marker=dict(size=7, symbol="circle"), **_h(hover)))
    if mark is not None:
        fig.add_vline(x=mark, line=dict(color=RED, dash="dot"), annotation_text=f"τ = {mark:g}", annotation_font_size=FONT)
    fig.update_yaxes(rangemode="tozero")
    return _layout(fig, title, xt="look-back τ (seconds)", yt="MAE")


def heat_data(e: dict) -> dict[str, Any]:
    return {"times": list(e["times"]), "lags": list(e["lags"]), "z": [[x for x in row] for row in e["errors"]]}


def heat_figure(e: dict, title: str = "Absolute error |û − u| by evaluation time (rows) and look-back (columns)") -> go.Figure:
    d = heat_data(e)
    fig = go.Figure(go.Heatmap(z=d["z"], x=d["lags"], y=d["times"], colorscale="Blues", colorbar=dict(title=dict(text="|error|", font=dict(size=FONT)), tickfont=dict(size=FONT)), hoverinfo="skip"))
    return _layout(fig, title, height=380, xt="look-back τ (seconds)", yt="evaluation time (seconds)")


def tradeoff_data(xs: list, maes: list[float], costs: list[float]) -> dict[str, Any]:
    return {"x": list(xs), "mae": list(maes), "cost": list(costs)}


def tradeoff_figure(xs: list, maes: list[float], costs: list[float], xt: str, title: str = "Error and cost", hover: bool = False) -> go.Figure:
    d = tradeoff_data(xs, maes, costs)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[str(x) for x in d["x"]], y=d["cost"], name="operations per update (right axis)", marker=dict(color=GREY, pattern=dict(shape="/")), yaxis="y2", opacity=0.45, **_h(hover)))
    fig.add_trace(go.Scatter(x=[str(x) for x in d["x"]], y=d["mae"], mode="lines+markers", name="MAE (left axis)", line=dict(color=TEAL, width=3), marker=dict(size=9, symbol="diamond"), **_h(hover)))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", title=dict(text="operations", font=dict(size=FONT)), tickfont=dict(size=FONT), rangemode="tozero"))
    fig.update_yaxes(rangemode="tozero")
    return _layout(fig, title, xt=xt, yt="MAE")


def norm_data(norms: list[float], bound: float) -> dict[str, Any]:
    return {"step": list(range(1, len(norms) + 1)), "norm": list(norms), "bound": bound}


def norm_figure(norms: list[float], bound: float = S.DIAG_BOUND, title: str = "Diagnostic only: largest state magnitude per step (log axis)", hover: bool = False) -> go.Figure:
    d = norm_data(norms, bound)
    fig = go.Figure(go.Scatter(x=d["step"], y=[max(v, 1e-12) for v in d["norm"]], mode="lines+markers", name="max |m_i|", line=dict(color=RED, width=3), marker=dict(size=6, symbol="x"), **_h(hover)))
    fig.add_hline(y=bound, line=dict(color=GREY, dash="dash"), annotation_text="diagnostic bound (run halts)", annotation_font_size=FONT)
    fig.update_yaxes(type="log")
    return _layout(fig, title, xt="step k", yt="state magnitude")
