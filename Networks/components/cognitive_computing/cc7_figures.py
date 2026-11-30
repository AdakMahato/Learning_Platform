"""Plotly figure factories for Arc 7 (no Streamlit). Every figure is drawn FROM its `*_data` twin, so a test can assert on the twin (and on the traces) against the engine. Events, thresholds and
refractory steps differ by marker shape, line dash and direct label, never by colour alone. All chart text is at least 12 px. A figure shown before its gate is solved passes `hover=False`
(hover text would read the numbers off for the learner); the events and shapes stay visible because reading them IS the task."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from components.cognitive_computing import cc7_scenarios as S

TEAL, ORANGE, GREY, RED, BLUE, PURPLE = "#0b7285", "#e8590c", "#868e96", "#c92a2a", "#1c7ed6", "#7048e8"
FONT = 12
_H = 340


def _layout(fig: go.Figure, title: str, height: int = _H, xt: str | None = None, yt: str | None = None) -> go.Figure:
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=14)), height=height, margin=dict(l=52, r=16, t=48, b=48), legend=dict(orientation="h", y=-0.26, font=dict(size=FONT)),
                      template="plotly_white", hovermode="closest", font=dict(size=FONT))
    if xt:
        fig.update_xaxes(title_text=xt)
    if yt:
        fig.update_yaxes(title_text=yt)
    return fig


def _h(hover: bool) -> dict:
    return {} if hover else {"hoverinfo": "skip"}


# =================================================================================== membrane ==================================================================================
def current_data(cur: list[float]) -> dict[str, Any]:
    return {"steps": list(range(1, len(cur) + 1)), "current": list(cur)}


def current_figure(cur: list[float], title: str = "Input current I_t (normalised units)", mark: int | None = None, hover: bool = True) -> go.Figure:
    d = current_data(cur)
    fig = go.Figure(go.Bar(x=d["steps"], y=d["current"], name="input current", marker=dict(color=GREY, pattern=dict(shape="/")), **_h(hover)))
    if mark is not None:
        fig.add_vline(x=mark, line=dict(color=RED, dash="dot"), annotation_text=f"t = {mark}", annotation_font_size=FONT)
    return _layout(fig, title, xt="time step t", yt="current I")


def trace_data(run: dict, th: float, upto: int | None = None) -> dict[str, Any]:
    st = run["steps"] if upto is None else run["steps"][:upto]
    return {"steps": [s["t"] for s in st], "v": [s["v_post"] for s in st], "pre": [s["v_pre"] for s in st if s["spike"]], "pre_steps": [s["t"] for s in st if s["spike"]],
            "spikes": [s["t"] for s in st if s["spike"]], "refractory": [s["t"] for s in st if not s["integrated"]], "counter": [s["counter"] for s in st], "threshold": th}


def trace_figure(run: dict, th: float, upto: int | None = None, hover: bool = False, title: str = "Membrane voltage, threshold and events", show_pre: bool = True, show_counter: bool = False,
                 show_events: bool = True) -> go.Figure:
    d = trace_data(run, th, upto)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["steps"], y=d["v"], mode="lines+markers", name="stored voltage v_t", line=dict(color=TEAL, width=3), marker=dict(size=6, symbol="circle"), **_h(hover)))
    if show_pre and show_events and d["pre"]:
        fig.add_trace(go.Scatter(x=d["pre_steps"], y=d["pre"], mode="markers", name="voltage that crossed (before reset)", marker=dict(size=11, symbol="x", color=ORANGE, line=dict(width=2)), **_h(hover)))
    if show_events and d["spikes"]:
        fig.add_trace(go.Scatter(x=d["spikes"], y=[th] * len(d["spikes"]), mode="markers", name="spike event", marker=dict(size=14, symbol="star", color=RED), **_h(hover)))
    fig.add_hline(y=th, line=dict(color=GREY, dash="dash"), annotation_text="threshold", annotation_font_size=FONT)
    if d["refractory"]:
        fig.add_trace(go.Scatter(x=d["refractory"], y=[0] * len(d["refractory"]), mode="markers", name="refractory step (held)", marker=dict(size=9, symbol="square-open", color=PURPLE, line=dict(width=2)), **_h(hover)))
    return _layout(fig, title, xt="time step t", yt="voltage v (normalised)")


def counter_figure(run: dict, title: str = "Refractory counter at the end of each step") -> go.Figure:
    d = trace_data(run, run["config"]["v_th"])
    fig = go.Figure(go.Bar(x=d["steps"], y=d["counter"], name="steps of pause remaining", marker=dict(color=PURPLE, pattern=dict(shape="x"))))
    return _layout(fig, title, height=230, xt="time step t", yt="counter")


def multi_data(traces: dict[str, list[float]], th: float | None, spikes: dict[str, list[int]] | None = None) -> dict[str, Any]:
    return {"series": {k: list(v) for k, v in traces.items()}, "threshold": th, "spikes": {k: list(v) for k, v in (spikes or {}).items()}}


def multi_figure(traces: dict[str, list[float]], th: float | None = None, spikes: dict[str, list[int]] | None = None, title: str = "Voltage traces", hover: bool = False, yt: str = "voltage v (normalised)") -> go.Figure:
    d = multi_data(traces, th, spikes)
    fig = go.Figure()
    dash, sym, col = ("solid", "dash", "dot", "dashdot"), ("circle", "square", "diamond", "triangle-up"), (TEAL, ORANGE, PURPLE, BLUE)
    for k, (name, ys) in enumerate(d["series"].items()):
        fig.add_trace(go.Scatter(x=list(range(1, len(ys) + 1)), y=ys, mode="lines+markers", name=name, line=dict(width=3, dash=dash[k % 4], color=col[k % 4]), marker=dict(size=6, symbol=sym[k % 4]), **_h(hover)))
        if name in d["spikes"] and d["spikes"][name]:
            fig.add_trace(go.Scatter(x=d["spikes"][name], y=[th if th is not None else max(ys)] * len(d["spikes"][name]), mode="markers", name=f"{name}: spike", marker=dict(size=13, symbol="star", color=RED), **_h(hover)))
    if th is not None:
        fig.add_hline(y=th, line=dict(color=GREY, dash="dash"), annotation_text="threshold", annotation_font_size=FONT)
    return _layout(fig, title, xt="time step t", yt=yt)


# =================================================================================== rasters and intervals ======================================================================
def raster_data(trains: dict[str, list[int]], T: int, window: tuple[int, int] | None = None, onset: int | None = None) -> dict[str, Any]:
    return {"lanes": list(trains), "spikes": {k: list(v) for k, v in trains.items()}, "T": T, "window": window, "onset": onset,
            "counts": {k: (sum(1 for s in v if window[0] <= s <= window[1]) if window else len(v)) for k, v in trains.items()}}


def raster_figure(trains: dict[str, list[int]], T: int, window: tuple[int, int] | None = None, onset: int | None = None, title: str = "Raster: one lane per train", hover: bool = True) -> go.Figure:
    d = raster_data(trains, T, window, onset)
    fig = go.Figure()
    for k, name in enumerate(d["lanes"]):
        fig.add_trace(go.Scatter(x=d["spikes"][name], y=[k] * len(d["spikes"][name]), mode="markers", name=name, marker=dict(size=14, symbol="line-ns-open", line=dict(width=3), color=(TEAL, ORANGE, PURPLE, BLUE)[k % 4]), **_h(hover)))
    if window:
        fig.add_vrect(x0=window[0] - 0.5, x1=window[1] + 0.5, fillcolor=BLUE, opacity=0.1, line_width=0, annotation_text=f"window [{window[0]}, {window[1]}]", annotation_font_size=FONT, annotation_position="top left")
    if onset is not None:
        fig.add_vline(x=onset, line=dict(color=RED, dash="dot"), annotation_text="stimulus onset", annotation_font_size=FONT)
    fig.update_yaxes(tickmode="array", tickvals=list(range(len(d["lanes"]))), ticktext=d["lanes"], range=[-0.7, len(d["lanes"]) - 0.3])
    fig.update_xaxes(range=[0, T + 1])
    return _layout(fig, title, height=max(200, 90 + 55 * len(d["lanes"])), xt="time step t")


def isi_data(isis: list[int]) -> dict[str, Any]:
    return {"index": list(range(1, len(isis) + 1)), "isi": list(isis)}


def isi_figure(isis: list[int], title: str = "Inter-spike intervals (steps)", hover: bool = True) -> go.Figure:
    d = isi_data(isis)
    fig = go.Figure(go.Bar(x=d["index"], y=d["isi"], name="interval", marker=dict(color=ORANGE, pattern=dict(shape="/")), text=[str(v) if hover else "" for v in d["isi"]], textfont=dict(size=FONT), **_h(hover)))
    if not isis:
        fig.add_annotation(text="no intervals (fewer than two spikes)", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False, font=dict(size=FONT))
    return _layout(fig, title, height=240, xt="interval number k", yt="ISI_k (steps)")


# =================================================================================== curves, tuning, decoder ===================================================================
def curve_data(series: dict[str, tuple[list[float], list[float]]]) -> dict[str, Any]:
    return {k: {"x": list(x), "y": list(y)} for k, (x, y) in series.items()}


def curve_figure(series: dict[str, tuple[list[float], list[float]]], title: str, xt: str, yt: str, mark: float | None = None, hover: bool = True, ymax: float | None = None) -> go.Figure:
    d = curve_data(series)
    fig = go.Figure()
    for k, (name, c) in enumerate(d.items()):
        fig.add_trace(go.Scatter(x=c["x"], y=c["y"], mode="lines+markers", name=name, line=dict(width=3, dash=("solid", "dash", "dot", "dashdot")[k % 4], color=(TEAL, ORANGE, PURPLE, BLUE)[k % 4]),
                                 marker=dict(size=8, symbol=("circle", "square", "diamond", "triangle-up")[k % 4]), **_h(hover)))
    if mark is not None:
        fig.add_vline(x=mark, line=dict(color=RED, dash="dot"), annotation_text=f"{mark:g}", annotation_font_size=FONT)
    if ymax is not None:
        fig.update_yaxes(range=[0, ymax])
    return _layout(fig, title, xt=xt, yt=yt)


def tuning_data(rows: tuple | list, highlight: float | None = None) -> dict[str, Any]:
    return {"s": [r["s"] for r in rows], "count": [r["n"] for r in rows], "rate": [r["n"] / S.TUNING["steps"] for r in rows], "highlight": highlight, "trials_per_point": 1, "steps": S.TUNING["steps"]}


def tuning_figure(rows: tuple | list, highlight: float | None = None, title: str = "Tuning curve: measured rate at each tested stimulus value", hover: bool = True, extra: dict[str, tuple | list] | None = None) -> go.Figure:
    d = tuning_data(rows, highlight)
    fig = go.Figure(go.Scatter(x=d["s"], y=d["rate"], mode="lines+markers", name="measured rate", line=dict(color=TEAL, width=3), marker=dict(size=9, symbol="circle"), **_h(hover)))
    for k, (name, rr) in enumerate((extra or {}).items()):
        e = tuning_data(rr)
        fig.add_trace(go.Scatter(x=e["s"], y=e["rate"], mode="lines+markers", name=name, line=dict(color=(ORANGE, PURPLE)[k % 2], width=3, dash=("dash", "dot")[k % 2]), marker=dict(size=8, symbol=("square", "diamond")[k % 2]), **_h(hover)))
    if highlight is not None:
        fig.add_vline(x=highlight, line=dict(color=RED, dash="dot"), annotation_text=f"s = {highlight:g}", annotation_font_size=FONT)
    fig.update_yaxes(rangemode="tozero")
    return _layout(fig, title, xt="stimulus value s (tested values only)", yt=f"rate (spikes per step, {d['steps']} steps)")


def codebook_data(book: dict[str, tuple[float, float]], queries: dict[str, tuple[float, float]]) -> dict[str, Any]:
    return {"book": {k: list(v) for k, v in book.items()}, "queries": {k: list(v) for k, v in queries.items()}}


def codebook_figure(book: dict[str, tuple[float, float]], queries: dict[str, tuple[float, float]], title: str = "Reference signatures (calibration means) and the queries", hover: bool = False) -> go.Figure:
    d = codebook_data(book, queries)
    fig = go.Figure()
    for k, (name, p) in enumerate(d["book"].items()):
        fig.add_trace(go.Scatter(x=[p[0]], y=[p[1]], mode="markers+text", text=[name], textposition="top center", textfont=dict(size=FONT), name=f"class: {name}", marker=dict(size=14, symbol=("circle", "square", "diamond", "triangle-up")[k % 4], color=TEAL), **_h(hover)))
    for name, p in d["queries"].items():
        fig.add_trace(go.Scatter(x=[p[0]], y=[p[1]], mode="markers+text", text=[f"query {name}"], textposition="bottom center", textfont=dict(size=FONT), name=f"query {name}", marker=dict(size=14, symbol="x", color=RED, line=dict(width=2)), **_h(hover)))
    return _layout(fig, title, xt="spike count", yt="first interval (steps; 0 = none)")


def bars_data(items: dict[str, float]) -> dict[str, Any]:
    return {"labels": list(items), "values": list(items.values())}


def bars_figure(items: dict[str, float], title: str, yt: str, hover: bool = True) -> go.Figure:
    d = bars_data(items)
    fig = go.Figure(go.Bar(x=d["labels"], y=d["values"], name=yt, marker=dict(color=TEAL, pattern=dict(shape="/")), text=[f"{v:g}" if hover else "" for v in d["values"]], textfont=dict(size=FONT), **_h(hover)))
    return _layout(fig, title, height=280, yt=yt)


def confusion_data(conf: dict[str, dict[str, int]]) -> dict[str, Any]:
    cols = list(next(iter(conf.values())))
    return {"rows": list(conf), "cols": cols, "z": [[conf[r][c] for c in cols] for r in conf]}


def confusion_figure(conf: dict[str, dict[str, int]], title: str = "Held-out confusion counts (rows: true family, columns: decoded)") -> go.Figure:
    d = confusion_data(conf)
    fig = go.Figure(go.Heatmap(z=d["z"], x=d["cols"], y=d["rows"], text=[[str(v) for v in r] for r in d["z"]], texttemplate="%{text}", textfont=dict(size=FONT), colorscale="Blues", showscale=False))
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, title, height=300, xt="decoded as", yt="true family")
