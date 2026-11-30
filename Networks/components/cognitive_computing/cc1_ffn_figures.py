"""Plotly figure factories for Cognitive Computing Arc 1. Every figure is built from values returned by the pure engine
(cc1_ffn_model) - nothing here computes a model quantity of its own - and each factory has a `*_data` twin returning the plain values
that the figure draws, so tests can assert on the numbers and labels rather than on a Plotly object's existence.

No decision is encoded by colour alone: signs use dashed/solid lines, classes use marker symbols and text, steps use labels.
"""

from __future__ import annotations

from typing import Any, Iterable, Sequence

import plotly.graph_objects as go

from components.cognitive_computing import cc1_ffn_model as m

_INK, _MUTED, _ACCENT, _WARN, _OK = "#495057", "#868e96", "#0b7285", "#e67700", "#2b8a3e"
_LAYOUT = dict(margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(size=12))
CAVEAT = "Illustrative teaching model: hand-set parameters, synthetic normalised features."


def _fmt(v: float) -> str:
    return f"{v:.2f}".replace("-0.00", "0.00")


# --- 1. single-neuron number-flow circuit -----------------------------------------------------------------------------------------------------------

def neuron_data(x: Sequence[float], w: Sequence[float], b: float, activation: str, highlight: str = "all", hide: Iterable[str] = ()) -> dict:
    """Nodes/edges of the number-flow circuit. highlight: 'x1' | 'x2' | 'bias' | 'all'. hide: node ids whose value is withheld ('?')."""
    n = m.neuron(x, w, b, activation)
    hide = set(hide)
    c = n["contributions"]
    val = lambda key, v: "?" if key in hide else _fmt(v)           # noqa: E731
    nodes = [
        {"id": "x1", "x": 0.0, "y": 0.80, "label": f"x₁ = {_fmt(x[0])}", "kind": "input"},
        {"id": "x2", "x": 0.0, "y": 0.35, "label": f"x₂ = {_fmt(x[1])}", "kind": "input"},
        {"id": "p1", "x": 1.0, "y": 0.80, "label": f"w₁x₁ = {val('p1', c[0])}", "kind": "product"},
        {"id": "p2", "x": 1.0, "y": 0.35, "label": f"w₂x₂ = {val('p2', c[1])}", "kind": "product"},
        {"id": "bias", "x": 1.0, "y": 0.0, "label": "b = ?" if "b" in hide else f"b = {_fmt(b)}", "kind": "bias"},
        {"id": "sum", "x": 2.0, "y": 0.5, "label": f"Σ + b\nz = {val('z', n['z'])}", "kind": "sum"},
        {"id": "act", "x": 3.0, "y": 0.5, "label": f"{activation}(z)\na = {val('a', n['a'])}", "kind": "activation"},
    ]
    edges = [
        {"id": "x1", "from": "x1", "to": "p1", "label": "w₁ = ?" if "w1" in hide else f"w₁ = {_fmt(w[0])}", "dash": "solid" if w[0] >= 0 else "dash", "highlight": highlight in ("x1", "all")},
        {"id": "x2", "from": "x2", "to": "p2", "label": "w₂ = ?" if "w2" in hide else f"w₂ = {_fmt(w[1])}", "dash": "solid" if w[1] >= 0 else "dash", "highlight": highlight in ("x2", "all")},
        {"id": "p1s", "from": "p1", "to": "sum", "label": "", "dash": "solid", "highlight": highlight in ("x1", "all")},
        {"id": "p2s", "from": "p2", "to": "sum", "label": "", "dash": "solid", "highlight": highlight in ("x2", "all")},
        {"id": "bias", "from": "bias", "to": "sum", "label": "+ b", "dash": "solid", "highlight": highlight in ("bias", "all")},
        {"id": "sa", "from": "sum", "to": "act", "label": "φ", "dash": "solid", "highlight": highlight == "all"},
    ]
    return {"nodes": nodes, "edges": edges, "neuron": n}


def neuron_figure(x: Sequence[float], w: Sequence[float], b: float, activation: str = "relu", highlight: str = "all", hide: Iterable[str] = ()) -> go.Figure:
    d = neuron_data(x, w, b, activation, highlight, hide)
    pos = {n["id"]: (n["x"], n["y"]) for n in d["nodes"]}
    fig = go.Figure()
    for e in d["edges"]:
        (x0, y0), (x1, y1) = pos[e["from"]], pos[e["to"]]
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", showlegend=False, hoverinfo="skip",
                                 line=dict(color=_ACCENT if e["highlight"] else _MUTED, width=4 if e["highlight"] else 1.5, dash=e["dash"])))
        if e["label"]:
            fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2 + 0.07, text=e["label"], showarrow=False, font=dict(size=12), bgcolor="rgba(128,128,128,.22)")
    sym = {"input": "circle", "product": "square", "bias": "diamond", "sum": "hexagon", "activation": "star-square"}
    fig.add_trace(go.Scatter(x=[n["x"] for n in d["nodes"]], y=[n["y"] for n in d["nodes"]], mode="markers+text", showlegend=False,
                             text=[n["label"].replace("\n", "<br>") for n in d["nodes"]], textposition="bottom center",
                             marker=dict(size=26, symbol=[sym[n["kind"]] for n in d["nodes"]], color="rgba(11,114,133,.15)", line=dict(color=_INK, width=1.5)),
                             hovertext=[n["label"] for n in d["nodes"]], hoverinfo="text"))
    fig.update_xaxes(visible=False, range=[-0.5, 3.5]); fig.update_yaxes(visible=False, range=[-0.35, 1.05])
    fig.update_layout(title="One artificial neuron: inputs → weighted products → sum + bias → activation", height=330, **_LAYOUT)
    return fig


# --- 2. single-unit decision line ----------------------------------------------------------------------------------------------------------------------

def boundary_data(w1: float, w2: float, b: float, points: dict[str, tuple[float, float]] | None = None, n: int = 21) -> dict:
    points = points if points is not None else m.CANONICAL_POINTS
    axis = m.grid_axis(n)
    region = tuple(tuple(m.linear_class(x1, x2, w1, w2, b) for x1 in axis) for x2 in axis)
    pts = [{"id": k, "x": p[0], "y": p[1], "z": w1 * p[0] + w2 * p[1] + b, "class": m.linear_class(p[0], p[1], w1, w2, b)} for k, p in points.items()]
    return {"axis": axis, "region": region, "line": m.boundary_segment(w1, w2, b), "descriptor": m.boundary(w1, w2, b), "points": pts}


def boundary_figure(w1: float, w2: float, b: float, points: dict | None = None, selected: str | None = None) -> go.Figure:
    d = boundary_data(w1, w2, b, points)
    fig = go.Figure()
    fig.add_trace(go.Heatmap(x=d["axis"], y=d["axis"], z=d["region"], showscale=False, hoverinfo="skip", zmin=0, zmax=1,
                             colorscale=[[0, "rgba(134,142,150,.20)"], [1, "rgba(11,114,133,.20)"]]))
    if d["line"]:
        fig.add_trace(go.Scatter(x=[p[0] for p in d["line"]], y=[p[1] for p in d["line"]], mode="lines", name="z = 0", line=dict(color=_INK, width=3)))
    fig.add_trace(go.Scatter(x=[p["x"] for p in d["points"]], y=[p["y"] for p in d["points"]], mode="markers+text", name="sample points",
                             text=[p["id"][-2:] for p in d["points"]], textposition="top center",
                             marker=dict(size=[16 if p["id"] == selected else 10 for p in d["points"]],
                                         symbol=["circle" if p["class"] else "x" for p in d["points"]], color=_INK,
                                         line=dict(width=2 if selected else 0, color=_WARN)),
                             hovertext=[f"{p['id']}: z = {p['z']:.2f} → class {p['class']}" for p in d["points"]], hoverinfo="text"))
    fig.add_annotation(x=0.98, y=0.04, text="shaded: class 1 (z ≥ 0)  ·  unshaded: class 0", showarrow=False, xanchor="right", font=dict(size=11))
    fig.update_xaxes(title="x₁ (rise cue)", range=[-0.02, 1.02]); fig.update_yaxes(title="x₂ (corroboration cue)", range=[-0.02, 1.02], scaleanchor="x")
    fig.update_layout(title=f"Zero-score line of z = {w1:g}x₁ + ({w2:g})x₂ + ({b:g})   (○ class 1, ✕ class 0)", height=420, legend=dict(orientation="h"), **_LAYOUT)
    return fig


# --- 3. activation switchboard -----------------------------------------------------------------------------------------------------------------------

_DASH = {"identity": "dot", "relu": "solid", "sigmoid": "dash", "tanh": "dashdot"}


def activation_data(z: float, names: Sequence[str] = m.ACTIVATIONS, lo: float = -4.0, hi: float = 4.0) -> dict:
    curves = {n: m.activation_curve(n, lo, hi) for n in names}
    return {"z": z, "curves": curves, "values": {n: m.activate(n, z) for n in names}}


def activation_figure(z: float, names: Sequence[str] = m.ACTIVATIONS) -> go.Figure:
    d = activation_data(z, names)
    fig = go.Figure()
    for n in names:
        xs, ys = d["curves"][n]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=n, line=dict(dash=_DASH[n], width=2.5)))
    fig.add_trace(go.Scatter(x=[z] * len(names), y=[d["values"][n] for n in names], mode="markers+text", name=f"z = {z:g}", showlegend=False,
                             text=[f"{n}: {d['values'][n]:.3f}" for n in names], textposition="middle right",
                             marker=dict(size=10, color=_INK), hoverinfo="text"))
    fig.add_vline(x=z, line=dict(color=_MUTED, width=1, dash="dot"))
    fig.update_xaxes(title="pre-activation z", range=[-4, 4]); fig.update_yaxes(title="activation φ(z)", range=[-4.2, 4.2])
    fig.update_layout(title=f"Same z = {z:g}, different activations", height=400, legend=dict(orientation="h"), **_LAYOUT)
    return fig


# --- 4/5. layered network inspector and step-through forward pass ------------------------------------------------------------------------------------

def network_data(net: m.Network, trace: dict, known: Iterable[str] = ("hidden_z", "hidden_a", "out_z", "out_s"),
                 highlight_unit: tuple[int, int] | None = None, selected_edge: tuple[int, int, int] | None = None,
                 only_row: tuple[int, int] | None = None) -> dict:
    """Nodes/edges for the layered diagram. `known` controls which computed values are shown (others show '?'), so a gate stage can
    withhold values the learner has yet to calculate. only_row=(layer, unit) emphasises that unit's incoming edges."""
    known = set(known)
    widths = net.widths
    nodes, edges = [], []
    for li, width in enumerate(widths):
        for ui in range(width):
            y = 0.5 if width == 1 else 1.0 - ui / (width - 1)
            if li == 0:
                label, kind = f"x{ui + 1} = {_fmt(trace['input'][ui])}", "input"
            else:
                L = trace["layers"][li - 1]
                last = li == len(widths) - 1
                zshow = ("out_z" in known) if last else ("hidden_z" in known or ("z", li, ui) in known)
                ashow = ("out_s" in known) if last else ("hidden_a" in known or ("a", li, ui) in known)
                zs = _fmt(L["z"][ui]) if zshow else "?"
                as_ = (f"{L['a'][ui]:.3f}" if last else _fmt(L["a"][ui])) if ashow else "?"
                name = "s" if last else f"a{ui + 1}"
                label = f"z = {zs}<br>{name} = {as_}"
                kind = "output" if last else "hidden"
            nodes.append({"id": (li, ui), "x": float(li), "y": y, "label": label, "kind": kind,
                          "z": None if li == 0 else trace["layers"][li - 1]["z"][ui], "a": trace["input"][ui] if li == 0 else trace["layers"][li - 1]["a"][ui],
                          "highlight": highlight_unit == (li, ui)})
    for li, layer in enumerate(net.layers, start=1):
        for r, row in enumerate(layer.W):
            for c, w in enumerate(row):
                active = (only_row is None or only_row == (li, r)) and (selected_edge is None or selected_edge == (li, r, c))
                edges.append({"id": (li, r, c), "from": (li - 1, c), "to": (li, r), "weight": w, "label": f"{w:g}", "dash": "solid" if w >= 0 else "dash",
                              "width": 1 + 2.0 * abs(w), "emphasis": active and (only_row is not None or selected_edge is not None)})
    return {"nodes": nodes, "edges": edges, "widths": widths}


def network_figure(net: m.Network, trace: dict, known: Iterable[str] = ("hidden_z", "hidden_a", "out_z", "out_s"), highlight_unit=None,
                   selected_edge=None, only_row=None, title: str | None = None) -> go.Figure:
    d = network_data(net, trace, known, highlight_unit, selected_edge, only_row)
    pos = {n["id"]: (n["x"], n["y"]) for n in d["nodes"]}
    fig = go.Figure()
    dim = only_row is not None or selected_edge is not None
    for e in d["edges"]:
        (x0, y0), (x1, y1) = pos[e["from"]], pos[e["to"]]
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", showlegend=False, hoverinfo="skip",
                                 line=dict(color=_ACCENT if (e["emphasis"] or not dim) else "rgba(134,142,150,.35)", width=e["width"] if (e["emphasis"] or not dim) else 1,
                                           dash=e["dash"])))
        t = 0.32
        fig.add_annotation(x=x0 + (x1 - x0) * t, y=y0 + (y1 - y0) * t, text=("−" if e["weight"] < 0 else "+") + f"{abs(e['weight']):g}", showarrow=False,
                           font=dict(size=12 if (e["emphasis"] or not dim) else 10), bgcolor="rgba(128,128,128,.28)" if (e["emphasis"] or not dim) else "rgba(128,128,128,.12)")
    fig.add_trace(go.Scatter(x=[n["x"] for n in d["nodes"]], y=[n["y"] for n in d["nodes"]], mode="markers+text", showlegend=False,
                             text=[n["label"] for n in d["nodes"]], textposition="top center",
                             marker=dict(size=[34 if n["highlight"] else 26 for n in d["nodes"]], symbol=[{"input": "circle", "hidden": "square", "output": "diamond"}[n["kind"]] for n in d["nodes"]],
                                         color="rgba(11,114,133,.15)", line=dict(color=[_WARN if n["highlight"] else _INK for n in d["nodes"]], width=2)),
                             hovertext=[n["label"].replace("<br>", "; ") for n in d["nodes"]], hoverinfo="text"))
    for li, name in enumerate(["Input layer"] + ["Hidden layer"] * (len(d["widths"]) - 2) + ["Output layer"]):
        fig.add_annotation(x=li, y=-0.12, text=f"{name} ({d['widths'][li]})", showarrow=False, font=dict(size=12))
    fig.update_xaxes(visible=False, range=[-0.4, len(d["widths"]) - 0.6]); fig.update_yaxes(visible=False, range=[-0.2, 1.2])
    fig.update_layout(title=title or "2 – 2 – 1 feedforward network (dashed edge = negative weight; label shows the signed weight)", height=380, **_LAYOUT)
    return fig


def inputs_figure(x: Sequence[float], title: str = "Input layer (2)") -> go.Figure:
    """Just the input nodes, for stages that introduce the feature vector before any layer exists."""
    fig = go.Figure(go.Scatter(x=[0, 0], y=[0.75, 0.25], mode="markers+text", text=[f"x1 = {_fmt(x[0])}", f"x2 = {_fmt(x[1])}"], textposition="middle right",
                               marker=dict(size=30, symbol="circle", color="rgba(11,114,133,.15)", line=dict(color=_INK, width=2)), showlegend=False))
    fig.update_xaxes(visible=False, range=[-0.4, 1.4]); fig.update_yaxes(visible=False, range=[0, 1])
    fig.update_layout(title=title, height=220, **_LAYOUT)
    return fig


def forward_table(net: m.Network, trace: dict) -> list[dict]:
    """One row per unit: layer, unit, pre-activation z, activation a, with the activation name."""
    rows = [{"layer": "input", "unit": f"x{i + 1}", "z": None, "a": v, "activation": "-"} for i, v in enumerate(trace["input"])]
    for li, L in enumerate(trace["layers"], start=1):
        for ui in range(len(L["z"])):
            rows.append({"layer": "output" if li == len(trace["layers"]) else f"hidden {li}", "unit": f"{li}.{ui + 1}", "z": L["z"][ui], "a": L["a"][ui], "activation": L["activation"]})
    return rows


# --- 6. decision surface ----------------------------------------------------------------------------------------------------------------------------------

def surface_data(net: m.Network, point: tuple[float, float] | None = None, n: int = m.GRID_N) -> dict:
    z, axis = m.score_surface(net, n)
    return {"z": z, "axis": axis, "point": point, "point_score": m.forward(net, point)["score"] if point else None,
            "samples": {k: {"xy": p, "score": m.forward(net, p)["score"]} for k, p in m.CANONICAL_POINTS.items()}}


def surface_figure(net: m.Network, point: tuple[float, float] | None = None, n: int = m.GRID_N, title: str = "Pattern score over the input square") -> go.Figure:
    d = surface_data(net, point, n)
    fig = go.Figure()
    fig.add_trace(go.Heatmap(x=d["axis"], y=d["axis"], z=d["z"], zmin=0, zmax=1, colorscale="Blues", colorbar=dict(title="score s"), hovertemplate="x₁=%{x:.2f}, x₂=%{y:.2f}<br>s=%{z:.3f}<extra></extra>"))
    fig.add_trace(go.Contour(x=d["axis"], y=d["axis"], z=d["z"], contours=dict(start=m.THRESHOLD, end=m.THRESHOLD, size=1, coloring="none", showlabels=True),
                             line=dict(color=_INK, width=3, dash="dash"), showscale=False, name="s = 0.5", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[v["xy"][0] for v in d["samples"].values()], y=[v["xy"][1] for v in d["samples"].values()], mode="markers+text",
                             text=[k[-2:] for k in d["samples"]], textposition="top center", name="illustrative points", marker=dict(size=9, symbol="circle-open", color=_INK, line=dict(width=2))))
    if point:
        fig.add_trace(go.Scatter(x=[point[0]], y=[point[1]], mode="markers", name=f"current input (s = {d['point_score']:.3f})", marker=dict(size=16, symbol="star", color=_WARN, line=dict(width=1, color=_INK))))
    fig.update_xaxes(title="x₁ (rise cue)", range=[0, 1]); fig.update_yaxes(title="x₂ (corroboration cue)", range=[0, 1], scaleanchor="x")
    fig.update_layout(title=title + "  (dashed line: s = 0.5)", height=500, legend=dict(orientation="h", y=-0.28, yanchor="top"), **{**_LAYOUT, "margin": dict(l=10, r=10, t=40, b=70)})
    return fig


# --- 7. XOR explorer ------------------------------------------------------------------------------------------------------------------------------------------

def xor_line_data(w1: float, w2: float, b: float) -> dict:
    e = m.linear_xor_errors(w1, w2, b)
    return {**e, "line": m.boundary_segment(w1, w2, b, -0.25, 1.25), "conditions": m.xor_linear_conditions(w1, w2, b)}


def xor_line_figure(w1: float, w2: float, b: float, selected: tuple[int, int] | None = None) -> go.Figure:
    d = xor_line_data(w1, w2, b)
    fig = go.Figure()
    if d["line"]:
        fig.add_trace(go.Scatter(x=[p[0] for p in d["line"]], y=[p[1] for p in d["line"]], mode="lines", name="z = 0", line=dict(color=_INK, width=3)))
    for target, sym, nm in ((1, "circle", "target 1"), (0, "square", "target 0")):
        pts = [(x, p) for x, t, p in d["predictions"] if t == target]
        fig.add_trace(go.Scatter(x=[x[0] for x, _ in pts], y=[x[1] for x, _ in pts], mode="markers+text", name=nm,
                                 text=[("✓ " if p == target else "✗ ") + f"pred {p}" for _, p in pts], textposition="top center",
                                 marker=dict(size=[24 if x == selected else 18 for x, _ in pts], symbol=sym, color="rgba(11,114,133,.25)",
                                             line=dict(color=[_WARN if p != target else _INK for _, p in pts], width=3))))
    fig.update_xaxes(title="x₁", range=[-0.25, 1.25], dtick=1); fig.update_yaxes(title="x₂", range=[-0.25, 1.25], dtick=1, scaleanchor="x")
    fig.update_layout(title=f"One linear threshold unit on XOR: {d['correct']} of 4 correct (○ target 1, □ target 0; ✗ = error)", height=420, legend=dict(orientation="h"), **_LAYOUT)
    return fig


def xor_hidden_data() -> list[dict]:
    return m.hidden_space_points()


def xor_hidden_figure() -> go.Figure:
    pts = xor_hidden_data()
    fig = go.Figure()
    for target, sym, nm in ((1, "circle", "target 1"), (0, "square", "target 0")):
        sel = [p for p in pts if p["target"] == target]
        fig.add_trace(go.Scatter(x=[p["h"][0] for p in sel], y=[p["h"][1] for p in sel], mode="markers+text", name=nm,
                                 text=[f"({p['input'][0]},{p['input'][1]})" for p in sel], textposition="top center", marker=dict(size=20, symbol=sym, color="rgba(11,114,133,.25)", line=dict(color=_INK, width=2))))
    xs = [-0.3, 2.3]
    fig.add_trace(go.Scatter(x=xs, y=[(x - 0.5) / 2 for x in xs], mode="lines", name="output unit's z = 0", line=dict(color=_INK, dash="dash", width=2)))
    fig.update_xaxes(title="h₁ = ReLU(x₁ + x₂)", range=[-0.3, 2.3]); fig.update_yaxes(title="h₂ = ReLU(x₁ + x₂ − 1)", range=[-0.4, 1.6])
    fig.update_layout(title="Hidden representation: the four XOR points become separable by one line", height=400, legend=dict(orientation="h"), **_LAYOUT)
    return fig


def xor_regions_figure(net: m.Network | None = None, n: int = 41) -> go.Figure:
    net = net or m.xor_network()
    z, axis = m.score_surface(net, n)
    fig = go.Figure(go.Heatmap(x=axis, y=axis, z=z, zmin=0, zmax=1, colorscale="Blues", colorbar=dict(title="score s")))
    fig.add_trace(go.Contour(x=axis, y=axis, z=z, contours=dict(start=0.5, end=0.5, size=1, coloring="none"), line=dict(color=_INK, width=3, dash="dash"), showscale=False, hoverinfo="skip", name="s = 0.5"))
    fig.add_trace(go.Scatter(x=[r["input"][0] for r in m.xor_rows()], y=[r["input"][1] for r in m.xor_rows()], mode="markers+text", name="XOR points",
                             text=[f"target {r['target']}" for r in m.xor_rows()], textposition="top center", marker=dict(size=14, color="white", line=dict(color=_INK, width=3))))
    fig.update_xaxes(title="x₁", range=[0, 1]); fig.update_yaxes(title="x₂", range=[0, 1], scaleanchor="x")
    fig.update_layout(title="The nonlinear network's score over the unit square (dashed: s = 0.5)", height=420, legend=dict(orientation="h"), **_LAYOUT)
    return fig


# --- feature scaling ----------------------------------------------------------------------------------------------------------------------------------------

def scaling_data(raw: float, lo: float = 0.0, hi: float = 6.0) -> dict:
    return {"raw": raw, "lo": lo, "hi": hi, "scaled": m.min_max_scale(raw, lo, hi)}


def scaling_figure(raw: float, lo: float = 0.0, hi: float = 6.0) -> go.Figure:
    d = scaling_data(raw, lo, hi)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[lo, hi], y=[1, 1], mode="lines", line=dict(color=_MUTED, width=6), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[raw], y=[1], mode="markers+text", text=[f"{raw:g} °C → x' = {d['scaled']:.2f}"], textposition="top center", marker=dict(size=18, symbol="diamond", color=_ACCENT), showlegend=False))
    fig.update_xaxes(title="raw temperature rise (°C)  - illustrative range", range=[lo - 0.3, hi + 0.3]); fig.update_yaxes(visible=False, range=[0.5, 1.6])
    fig.update_layout(title="Min–max scaling onto [0, 1]", height=240, **_LAYOUT)
    return fig


# --- shape tiles (text) -------------------------------------------------------------------------------------------------------------------------------------

def shape_tiles(net: m.Network = m.CANONICAL) -> list[dict]:
    rows = [{"object": "x", "symbol": "x", "shape": f"({net.n_inputs}, 1)"}]
    for li, layer in enumerate(net.layers, start=1):
        r, c = m.matrix_shape(layer.W)
        rows += [{"object": f"W⁽{li}⁾", "symbol": f"W{li}", "shape": f"({r}, {c})"}, {"object": f"b⁽{li}⁾", "symbol": f"b{li}", "shape": f"({len(layer.b)}, 1)"},
                 {"object": f"z⁽{li}⁾ and a⁽{li}⁾", "symbol": f"z{li}", "shape": f"({r}, 1)"}]
    return rows


def comparison_rows(base: dict, exp: dict) -> list[dict]:
    """Baseline vs experiment values for one input: z and a of every unit, plus the score."""
    rows = []
    for li, (lb, le) in enumerate(zip(base["layers"], exp["layers"]), start=1):
        for ui in range(len(lb["z"])):
            rows.append({"quantity": f"z{li}.{ui + 1}", "baseline": lb["z"][ui], "experiment": le["z"][ui], "changed": abs(lb["z"][ui] - le["z"][ui]) > 1e-12})
            rows.append({"quantity": f"a{li}.{ui + 1}", "baseline": lb["a"][ui], "experiment": le["a"][ui], "changed": abs(lb["a"][ui] - le["a"][ui]) > 1e-12})
    return rows
