"""Plotly figure factories for Arc 5 (no Streamlit). Every figure is drawn FROM its `*_data` twin, so a test can assert on the twin (and on the traces) against the engine.
Train rows are circles and validation rows are diamonds; signs, curves and roles differ by shape, dash pattern and direct label, never by colour alone. All chart text is at least 12 px."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go

from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_scenarios as S

TEAL, ORANGE, GREY, RED, BLUE, PURPLE = "#0b7285", "#e8590c", "#868e96", "#c92a2a", "#1c7ed6", "#7048e8"
_H = 360
FONT = 12


def _layout(fig: go.Figure, title: str, height: int = _H, xt: str | None = None, yt: str | None = None) -> go.Figure:
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=14)), height=height, margin=dict(l=52, r=16, t=48, b=48), legend=dict(orientation="h", y=-0.24, font=dict(size=FONT)),
                      template="plotly_white", hovermode="closest", font=dict(size=FONT))
    if xt:
        fig.update_xaxes(title_text=xt)
    if yt:
        fig.update_yaxes(title_text=yt)
    return fig


# =================================================================================== Mission 1 ================================================================================
def lollipop_data(data: dict, pred: list[float], selected: str | None = None, reveal_loss: bool = True) -> dict[str, Any]:
    rows = []
    for i, rid in enumerate(data["ids"]):
        e = pred[i] - data["t"][i]
        rows.append({"id": rid, "x": data["x"][i], "t": data["t"][i], "yhat": pred[i], "e": e, "loss": 0.5 * e * e if reveal_loss else None, "split": data["split"][i]})
    return {"rows": rows, "selected": selected}


def lollipop_figure(data: dict, pred: list[float], selected: str | None = None, title: str = "Target and prediction per row", reveal_loss: bool = True) -> go.Figure:
    d = lollipop_data(data, pred, selected, reveal_loss)
    fig = go.Figure()
    for r in d["rows"]:
        fig.add_trace(go.Scatter(x=[r["x"], r["x"]], y=[r["t"], r["yhat"]], mode="lines", line=dict(color=ORANGE if r["id"] == selected else GREY, width=3 if r["id"] == selected else 1.5, dash="solid"), showlegend=False, hoverinfo="skip"))
    for split, sym in (("train", "circle"), ("val", "diamond")):
        rs = [r for r in d["rows"] if r["split"] == split]
        fig.add_trace(go.Scatter(x=[r["x"] for r in rs], y=[r["t"] for r in rs], mode="markers", name=f"target t ({'training' if split == 'train' else 'validation'})", marker=dict(symbol=sym, size=11, color=TEAL), text=[r["id"] for r in rs],
                                 hovertemplate="%{text}: t = %{y:.4f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[r["x"] for r in d["rows"]], y=[r["yhat"] for r in d["rows"]], mode="markers", name="prediction ŷ", marker=dict(symbol="x", size=10, color=RED, line=dict(width=2)),
                             text=[r["id"] for r in d["rows"]], hovertemplate="%{text}: ŷ = %{y:.4f}<extra></extra>"))
    return _layout(fig, title, xt="x", yt="value")


def lossbars_data(rows: list[dict], ids: list[str]) -> dict[str, Any]:
    sel = [r for r in rows if r["id"] in ids]
    losses = [0.5 * r["e"] ** 2 for r in sel]
    return {"ids": [r["id"] for r in sel], "losses": losses, "mean": sum(losses) / len(losses) if losses else None}


def lossbars_figure(rows: list[dict], ids: list[str], title: str = "Per-row loss ½e² and the batch mean") -> go.Figure:
    d = lossbars_data(rows, ids)
    fig = go.Figure(go.Bar(x=d["ids"], y=d["losses"], marker=dict(color=TEAL, pattern=dict(shape="/")), text=[f"{v:.4f}" for v in d["losses"]], textposition="outside", textfont=dict(size=FONT), name="per-row loss"))
    if d["mean"] is not None:
        fig.add_hline(y=d["mean"], line=dict(color=ORANGE, dash="dash"), annotation_text=f"mean = {d['mean']:.4f}", annotation_font_size=FONT, annotation_position="top left")
    return _layout(fig, title, xt="row", yt="½ e²")


def shape_data(e: float) -> dict[str, Any]:
    es = [round(-1 + 0.05 * i, 3) for i in range(41)]
    return {"e": es, "squared": [0.5 * v * v for v in es], "absolute": [abs(v) for v in es], "marker": {"e": e, "squared": 0.5 * e * e, "absolute": abs(e)}}


def shape_figure(e: float, title: str = "Squared versus absolute loss") -> go.Figure:
    d = shape_data(e)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["e"], y=d["squared"], mode="lines", name="squared ½e²", line=dict(color=TEAL, width=3)))
    fig.add_trace(go.Scatter(x=d["e"], y=d["absolute"], mode="lines", name="absolute |e|", line=dict(color=ORANGE, width=3, dash="dash")))
    m = d["marker"]
    fig.add_trace(go.Scatter(x=[m["e"], m["e"]], y=[m["squared"], m["absolute"]], mode="markers+text", text=[f"½e² = {m['squared']:.3f}", f"|e| = {m['absolute']:.3f}"], textposition="top center", textfont=dict(size=FONT),
                             marker=dict(size=11, symbol=["circle", "square"], color=[TEAL, ORANGE]), name="your residual"))
    return _layout(fig, title, xt="residual e = ŷ − t", yt="loss")


def line_figure(data: dict, w: float, b: float, title: str = "Prediction line ŷ = w·x + b") -> go.Figure:
    xs = [-1 + 0.05 * i for i in range(41)]
    fig = go.Figure(go.Scatter(x=xs, y=[w * x + b for x in xs], mode="lines", name=f"ŷ = {w:.2f}x + {b:.2f}", line=dict(color=RED, width=3)))
    for split, sym in (("train", "circle"), ("val", "diamond")):
        idx = [i for i in range(len(data["x"])) if data["split"][i] == split]
        fig.add_trace(go.Scatter(x=[data["x"][i] for i in idx], y=[data["t"][i] for i in idx], mode="markers", name=f"target ({'training' if split == 'train' else 'validation'})", marker=dict(symbol=sym, size=11, color=TEAL)))
    return _layout(fig, title, xt="x", yt="value")


# =================================================================================== Mission 2 ================================================================================
def curve_data(b: float, xs, ts, lo: float = -0.6, hi: float = 1.0, n: int = 81, probes: tuple[float, ...] = (), h: float | None = None) -> dict[str, Any]:
    c = M.loss_curve_w(b, xs, ts, lo, hi, n)
    pts = [{"w": w, "loss": M.linear_loss(w, b, xs, ts), "grad": M.linear_gradient(w, b, xs, ts)[0]} for w in probes]
    return {"w": c["w"], "loss": c["loss"], "points": pts, "h": h}


def curve_figure(b: float, xs, ts, probes: tuple[float, ...] = (), secant: tuple[float, float] | None = None, tangent: float | None = None, arrow: bool = False,
                 title: str = "Training loss L(w) with the bias fixed", reveal: bool = True) -> go.Figure:
    d = curve_data(b, xs, ts, probes=probes)
    fig = go.Figure(go.Scatter(x=d["w"], y=d["loss"], mode="lines", name="L(w)", line=dict(color=TEAL, width=3)))
    if secant:
        w1, w2 = secant
        l1, l2 = M.linear_loss(w1, b, xs, ts), M.linear_loss(w2, b, xs, ts)
        fig.add_trace(go.Scatter(x=[w1, w2], y=[l1, l2], mode="lines+markers+text", name=f"secant, slope {(l2 - l1) / (w2 - w1):.3f}" if reveal else "secant", line=dict(color=ORANGE, dash="dash", width=2), marker=dict(size=9, symbol="square"),
                                 text=[f"w = {w1:g}", f"w = {w2:g}"], textposition="top center", textfont=dict(size=FONT)))
    if tangent is not None:
        g = M.linear_gradient(tangent, b, xs, ts)[0]
        l0 = M.linear_loss(tangent, b, xs, ts)
        fig.add_trace(go.Scatter(x=[tangent - 0.3, tangent + 0.3], y=[l0 - 0.3 * g, l0 + 0.3 * g], mode="lines", name=f"tangent, slope {g:.3f}" if reveal else "tangent", line=dict(color=PURPLE, width=2)))
    for p in d["points"]:
        fig.add_trace(go.Scatter(x=[p["w"]], y=[p["loss"]], mode="markers+text", text=[f"slope {p['grad']:+.3f}" if reveal else f"w = {p['w']:g}"], textposition="bottom center", textfont=dict(size=FONT), marker=dict(size=11, symbol="diamond", color=RED),
                                 name=f"probe w = {p['w']:g}", showlegend=False))
        if arrow:
            fig.add_annotation(x=p["w"] - 0.25 * np.sign(p["grad"]), y=p["loss"], ax=p["w"], ay=p["loss"], xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=2, arrowcolor=ORANGE, text="downhill",
                               font=dict(size=FONT))
    return _layout(fig, title, xt="weight w", yt="mean half-squared loss")


def contour_data(xs, ts, path: list[dict] | None = None, grad_at: tuple[float, float] | None = None) -> dict[str, Any]:
    g = M.loss_grid(xs, ts)
    arrow = None
    if grad_at is not None:
        gw, gb = M.linear_gradient(grad_at[0], grad_at[1], xs, ts)
        arrow = {"at": grad_at, "grad": (gw, gb)}
    return {"w": g["w"], "b": g["b"], "loss": g["loss"], "path": path or [], "arrow": arrow}


def contour_figure(xs, ts, path: list[dict] | None = None, grad_at: tuple[float, float] | None = None, title: str = "Loss surface over (w, b)") -> go.Figure:
    d = contour_data(xs, ts, path, grad_at)
    fig = go.Figure(go.Contour(x=d["w"], y=d["b"], z=d["loss"], contours=dict(coloring="lines", showlabels=True, labelfont=dict(size=FONT)), line=dict(width=1.5), colorscale="Blues", showscale=False, name="loss"))
    if d["path"]:
        fig.add_trace(go.Scatter(x=[p["w"] for p in d["path"]], y=[p["b"] for p in d["path"]], mode="lines+markers+text", text=[str(p["step"]) for p in d["path"]], textposition="top right", textfont=dict(size=FONT),
                                 line=dict(color=ORANGE, width=2), marker=dict(size=8, symbol="circle"), name="path (step number)"))
    if d["arrow"]:
        (w, b), (gw, gb) = d["arrow"]["at"], d["arrow"]["grad"]
        s = 0.3 / max(math.hypot(gw, gb), 1e-9)
        fig.add_annotation(x=w - gw * s, y=b - gb * s, ax=w, ay=b, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=3, arrowcolor=RED, text="descent −g", font=dict(size=FONT))
        fig.add_trace(go.Scatter(x=[w], y=[b], mode="markers", marker=dict(size=12, symbol="x", color=RED), name="current point"))
    return _layout(fig, title, height=400, xt="weight w", yt="bias b")


def precision_data(table: dict) -> dict[str, Any]:
    hs = sorted(table["errors"])
    return {"h": hs, "central": [max(table["errors"][h]["central"], 1e-18) for h in hs], "forward": [max(table["errors"][h]["forward"], 1e-18) for h in hs]}


def precision_figure(table: dict, title: str = "Finite-difference error against step size h") -> go.Figure:
    d = precision_data(table)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["h"], y=d["forward"], mode="lines+markers", name="forward difference", line=dict(color=ORANGE, dash="dash"), marker=dict(symbol="square", size=8)))
    fig.add_trace(go.Scatter(x=d["h"], y=d["central"], mode="lines+markers", name="central difference", line=dict(color=TEAL), marker=dict(symbol="circle", size=8)))
    fig.update_xaxes(type="log")
    fig.update_yaxes(type="log")
    return _layout(fig, title, xt="step h", yt="|estimate − analytic|")


# =================================================================================== Mission 3 and 5 ===========================================================================
NODES = {"x": (0.0, 0.0), "z": (1.0, 0.0), "h": (2.0, 0.0), "yhat": (3.0, 0.0), "L": (4.0, 0.0), "W": (1.0, 1.0), "b": (1.0, -1.0), "V": (3.0, 1.0), "c": (3.0, -1.0)}
EDGES = (("x", "z"), ("W", "z"), ("b", "z"), ("z", "h"), ("h", "yhat"), ("V", "yhat"), ("c", "yhat"), ("yhat", "L"))
LABEL = {"x": "x", "z": "z", "h": "h = tanh z", "yhat": "ŷ", "L": "L", "W": "W", "b": "b", "V": "V", "c": "c"}


def graph_data(values: dict[str, float | None], local: dict[tuple[str, str], float | None] | None = None, backward: dict[str, float | None] | None = None, highlight: str | None = None) -> dict[str, Any]:
    return {"values": values, "local": local or {}, "backward": backward or {}, "highlight": highlight}


def graph_figure(values: dict, local: dict | None = None, backward: dict | None = None, highlight: str | None = None, title: str = "Computation graph: forward values and backward sensitivities") -> go.Figure:
    d = graph_data(values, local, backward, highlight)
    fig = go.Figure()
    for a, b in EDGES:
        (x0, y0), (x1, y1) = NODES[a], NODES[b]
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", line=dict(color=GREY, width=2), hoverinfo="skip", showlegend=False))
        lv = d["local"].get((a, b))
        if lv is not None:
            fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2 + 0.12, text=f"∂{LABEL[b].split()[0]}/∂{LABEL[a].split()[0]} = {lv:.4f}", showarrow=False, font=dict(size=FONT, color=PURPLE))
    for n, (x, y) in NODES.items():
        v = d["values"].get(n)
        txt = LABEL[n] + (f"<br>{v:.4f}" if v is not None else "")
        bw = d["backward"].get(n)
        if bw is not None:
            txt += f"<br>∂L/∂ = {bw:.4f}"
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers+text", text=[txt], textposition="top center" if y >= 0 else "bottom center", textfont=dict(size=FONT),
                                 marker=dict(size=26 if n == d["highlight"] else 18, symbol="square" if n in "WbVc" else "circle", color=ORANGE if n == d["highlight"] else TEAL, line=dict(width=2, color="#333")), showlegend=False,
                                 hovertemplate=f"{LABEL[n]}<extra></extra>"))
    fig.update_xaxes(visible=False, range=[-0.5, 4.6])
    fig.update_yaxes(visible=False, range=[-1.9, 1.9])
    fig.add_annotation(x=2.0, y=-1.75, text="squares = parameters · circles = computed values · purple = local derivatives", showarrow=False, font=dict(size=FONT))
    return _layout(fig, title, height=380)


def activation_data(z: float) -> dict[str, Any]:
    zs = [round(-6 + 0.2 * i, 2) for i in range(61)]
    th = [math.tanh(v) for v in zs]
    sg = [M.sigmoid(v) for v in zs]
    return {"z": zs, "tanh": th, "tanh_prime": [1 - t * t for t in th], "sigmoid": sg, "sigmoid_prime": [M.sigmoid_deriv(v) for v in zs],
            "at": {"z": z, "tanh_prime": 1 - math.tanh(z) ** 2, "sigmoid_prime": M.sigmoid_deriv(z)}}


def activation_figure(z: float, title: str = "Activations (top) and their derivatives (bottom)") -> go.Figure:
    from plotly.subplots import make_subplots
    d = activation_data(z)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, subplot_titles=("function", "derivative"))
    fig.add_trace(go.Scatter(x=d["z"], y=d["tanh"], mode="lines", name="tanh", line=dict(color=TEAL, width=3)), 1, 1)
    fig.add_trace(go.Scatter(x=d["z"], y=d["sigmoid"], mode="lines", name="sigmoid", line=dict(color=ORANGE, width=3, dash="dash")), 1, 1)
    fig.add_trace(go.Scatter(x=d["z"], y=d["tanh_prime"], mode="lines", name="tanh′", line=dict(color=TEAL, width=3), showlegend=False), 2, 1)
    fig.add_trace(go.Scatter(x=d["z"], y=d["sigmoid_prime"], mode="lines", name="sigmoid′", line=dict(color=ORANGE, width=3, dash="dash"), showlegend=False), 2, 1)
    fig.add_vline(x=z, line=dict(color=RED, dash="dot"), annotation_text=f"z = {z:g}", annotation_font_size=FONT)
    fig.update_annotations(font_size=FONT)
    return _layout(fig, title, height=420, xt=None)


def branch_figure(u: float, p: float, q: float, show_sum: bool, title: str = "A shared value feeding two paths") -> go.Figure:
    fig = go.Figure()
    pos = {"u": (0, 0), "a": (1, 0.8), "b": (1, -0.8), "s": (2, 0)}
    for a, b, lab in (("u", "a", f"×{p:g}"), ("u", "b", f"×{q:g}"), ("a", "s", "+"), ("b", "s", "+")):
        fig.add_trace(go.Scatter(x=[pos[a][0], pos[b][0]], y=[pos[a][1], pos[b][1]], mode="lines+text", text=["", lab], textposition="top center", textfont=dict(size=FONT), line=dict(color=GREY, width=2), showlegend=False, hoverinfo="skip"))
    names = {"u": f"u = {u:g}", "a": f"u·p = {u * p:g}", "b": f"u·q = {u * q:g}", "s": f"s = {u * p + u * q:g}"}
    fig.add_trace(go.Scatter(x=[v[0] for v in pos.values()], y=[v[1] for v in pos.values()], mode="markers+text", text=[names[k] for k in pos], textposition="top center", textfont=dict(size=FONT), marker=dict(size=18, color=TEAL), showlegend=False))
    if show_sum:
        fig.add_annotation(x=1, y=0, text=f"∂s/∂u = {p:g} + ({q:g}) = {p + q:g}", showarrow=False, font=dict(size=FONT + 1, color=RED))
    fig.update_xaxes(visible=False, range=[-0.4, 2.4])
    fig.update_yaxes(visible=False, range=[-1.5, 1.5])
    return _layout(fig, title, height=300)


# =================================================================================== Mission 4 ================================================================================
def sandbox_data(etas: tuple[float, ...], steps: int) -> dict[str, Any]:
    return {"runs": {eta: [p["e"] for p in M.sandbox_path(eta, steps)] for eta in etas}, "factors": {eta: M.contraction_factor(eta) for eta in etas}}


def sandbox_figure(etas: tuple[float, ...], steps: int = S.SANDBOX_STEPS, title: str = "Error e = ŷ − t at each step (single-sample problem)", clamp: float = 6.0, show_factor: bool = False) -> go.Figure:
    d = sandbox_data(etas, steps)
    fig = go.Figure()
    dashes = ["solid", "dash", "dot", "dashdot", "longdash"]
    for k, eta in enumerate(etas):
        ys = [max(-clamp, min(clamp, v)) for v in d["runs"][eta]]
        fig.add_trace(go.Scatter(x=list(range(len(ys))), y=ys, mode="lines+markers", name=f"η = {eta:g}" + (f" (×{d['factors'][eta]:+.2f}/step)" if show_factor else ""), line=dict(dash=dashes[k % 5], width=2), marker=dict(size=7), hoverinfo="skip"))
    fig.add_hline(y=0, line=dict(color=GREY, width=1))
    fig.add_annotation(text=f"values beyond ±{clamp:g} are clipped for display", xref="paper", yref="paper", x=0.99, y=0.02, showarrow=False, font=dict(size=FONT), xanchor="right")
    return _layout(fig, title, xt="step", yt="error")


def momentum_figure(xs, ts, plain: list[dict], mom: list[dict], title: str = "Plain descent versus momentum") -> go.Figure:
    fig = contour_figure(xs, ts, None, None, title)
    fig.add_trace(go.Scatter(x=[p["w"] for p in plain], y=[p["b"] for p in plain], mode="lines+markers", name="plain descent", line=dict(color=ORANGE, width=2), marker=dict(size=7, symbol="circle")))
    fig.add_trace(go.Scatter(x=[p["w"] for p in mom], y=[p["b"] for p in mom], mode="lines+markers", name="momentum", line=dict(color=PURPLE, width=2, dash="dash"), marker=dict(size=7, symbol="diamond")))
    return fig


def clip_data(v: tuple[float, float], thr: float) -> dict[str, Any]:
    norm = math.hypot(*v)
    s = min(1.0, thr / norm) if norm else 1.0
    return {"raw": v, "norm": norm, "clipped": (v[0] * s, v[1] * s), "scale": s, "threshold": thr}


def clip_figure(v: tuple[float, float], thr: float, title: str = "Gradient before and after clipping", show_clipped: bool = True) -> go.Figure:
    d = clip_data(v, thr)
    fig = go.Figure()
    vecs = [(d["raw"], "raw g" + (f", norm {d['norm']:.2f}" if show_clipped else ""), RED, "solid")] + ([(d["clipped"], f"clipped, norm {math.hypot(*d['clipped']):.2f}", TEAL, "dash")] if show_clipped else [])
    for (vx, vy), name, col, dash in vecs:
        fig.add_trace(go.Scatter(x=[0, vx], y=[0, vy], mode="lines+markers+text", text=["", f"({vx:.2f}, {vy:.2f})"], textposition="top right", textfont=dict(size=FONT), line=dict(color=col, dash=dash, width=3), name=name, marker=dict(size=9)))
    t = np.linspace(0, 2 * math.pi, 61)
    fig.add_trace(go.Scatter(x=list(thr * np.cos(t)), y=list(thr * np.sin(t)), mode="lines", line=dict(color=GREY, dash="dot"), name=f"threshold {thr:g}"))
    fig.update_yaxes(scaleanchor="x", scaleratio=1)
    return _layout(fig, title, height=380, xt="g₁", yt="g₂")


# =================================================================================== Missions 5-8 ==============================================================================
def heat_data(g: dict) -> dict[str, Any]:
    names = [f"W{j}" for j in range(len(g["W"]))] + [f"b{j}" for j in range(len(g["bh"]))] + [f"V{j}" for j in range(len(g["V"]))] + ["c"]
    vals = list(g["W"]) + list(g["bh"]) + list(g["V"]) + [g["c"]]
    return {"names": names, "values": vals}


def heat_figure(g: dict, title: str = "Per-parameter gradient (signed)") -> go.Figure:
    d = heat_data(g)
    fig = go.Figure(go.Bar(x=d["names"], y=d["values"], marker=dict(color=[TEAL if v >= 0 else ORANGE for v in d["values"]], pattern=dict(shape=["" if v >= 0 else "/" for v in d["values"]])),
                           text=[f"{v:+.4f}" for v in d["values"]], textposition="outside", textfont=dict(size=FONT), name="gradient"))
    fig.add_hline(y=0, line=dict(color=GREY))
    return _layout(fig, title, xt="parameter", yt="∂L/∂θ (positive = solid, negative = hatched)")


def curves_data(runs: dict[str, dict], marker: int | None = None) -> dict[str, Any]:
    out = {}
    for name, r in runs.items():
        out[name] = {"epoch": [h["epoch"] for h in r["history"]], "train": [h["train_loss"] for h in r["history"]], "val": [h["val_loss"] for h in r["history"]], "best": r["best_epoch"], "stop": r["stop_epoch"]}
    return {"runs": out, "marker": marker}


def curves_figure(runs: dict[str, dict], marker: int | None = None, title: str = "Training (solid) and validation (dashed) loss", log: bool = True, show_best: bool = True) -> go.Figure:
    d = curves_data(runs, marker)
    fig = go.Figure()
    for k, (name, c) in enumerate(d["runs"].items()):
        col = (TEAL, ORANGE, PURPLE, BLUE)[k % 4]
        fig.add_trace(go.Scatter(x=c["epoch"], y=c["train"], mode="lines", name=f"{name}: training", line=dict(color=col, width=2)))
        fig.add_trace(go.Scatter(x=c["epoch"], y=c["val"], mode="lines", name=f"{name}: validation", line=dict(color=col, width=2, dash="dash")))
        if show_best:
            fig.add_trace(go.Scatter(x=[c["best"]], y=[c["val"][c["best"]]], mode="markers+text", text=[f"best {c['best']}"], textposition="top center", textfont=dict(size=FONT), marker=dict(size=12, symbol="star", color=col), showlegend=False))
    if marker is not None:
        fig.add_vline(x=marker, line=dict(color=RED, dash="dot"), annotation_text=f"epoch {marker}", annotation_font_size=FONT)
    if log:
        fig.update_yaxes(type="log")
    return _layout(fig, title, xt="epoch", yt="mean half-squared loss" + (" (log)" if log else ""))


def fit_data(data: dict, models: dict[str, dict]) -> dict[str, Any]:
    xs = [-1 + 0.05 * i for i in range(41)]
    return {"x": xs, "curves": {name: (M.predict(p, xs) if isinstance(p, dict) else [p[0] * x + p[1] for x in xs]) for name, p in models.items()}, "rows": [{"id": data["ids"][i], "x": data["x"][i], "t": data["t"][i], "split": data["split"][i]} for i in range(len(data["x"]))]}


def fit_figure(data: dict, models: dict[str, dict], title: str = "Fit over the bench") -> go.Figure:
    d = fit_data(data, models)
    fig = go.Figure()
    for split, sym in (("train", "circle"), ("val", "diamond")):
        rs = [r for r in d["rows"] if r["split"] == split]
        fig.add_trace(go.Scatter(x=[r["x"] for r in rs], y=[r["t"] for r in rs], mode="markers", name=f"target ({'training' if split == 'train' else 'validation'})", marker=dict(symbol=sym, size=11, color=GREY, line=dict(width=1, color="#333"))))
    for k, (name, ys) in enumerate(d["curves"].items()):
        fig.add_trace(go.Scatter(x=d["x"], y=ys, mode="lines", name=name, line=dict(width=3, dash=("solid", "dash", "dot", "dashdot")[k % 4], color=(TEAL, ORANGE, PURPLE, RED)[k % 4])))
    return _layout(fig, title, xt="x", yt="signal")


def residual_bars_data(data: dict, preds: dict[str, list[float]]) -> dict[str, Any]:
    return {"ids": data["ids"], "split": data["split"], "series": {name: [p[i] - data["t"][i] for i in range(len(data["t"]))] for name, p in preds.items()}}


def residual_bars_figure(data: dict, preds: dict[str, list[float]], title: str = "Residuals e = ŷ − t per row") -> go.Figure:
    d = residual_bars_data(data, preds)
    fig = go.Figure()
    for k, (name, es) in enumerate(d["series"].items()):
        fig.add_trace(go.Bar(x=[f"{i} ({'T' if s == 'train' else 'V'})" for i, s in zip(d["ids"], d["split"])], y=es, name=name, marker=dict(pattern=dict(shape=("", "/", "x")[k % 3]), color=(TEAL, ORANGE, PURPLE)[k % 3])))
    fig.add_hline(y=0, line=dict(color=GREY))
    fig.update_layout(barmode="group")
    return _layout(fig, title, xt="row (T = training, V = validation)", yt="residual")


def flow_data(edges: tuple[tuple[str, str], ...], invalid: str | None = None) -> dict[str, Any]:
    return {"edges": [{"id": i, "text": t, "invalid": i == invalid} for i, t in edges]}


_FLOW_POS = {"train": (0, 1), "val": (0, -1), "grad": (2, 1), "eval": (2, -1), "ckpt": (4, 0)}
_FLOW_EDGE = {"e1": ("train", "grad"), "e2": ("val", "grad"), "e3": ("val", "eval"), "e4": ("eval", "ckpt")}
_FLOW_LABEL = {"train": "training rows", "val": "validation rows", "grad": "gradient step", "eval": "evaluation", "ckpt": "checkpoint choice"}


def flow_figure(show_invalid: str | None = None, title: str = "Data-flow diagram (pipeline under audit)") -> go.Figure:
    fig = go.Figure()
    for eid, (a, b) in _FLOW_EDGE.items():
        (x0, y0), (x1, y1) = _FLOW_POS[a], _FLOW_POS[b]
        bad = show_invalid == eid
        fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=3 if bad else 2, arrowcolor=RED if bad else GREY, standoff=14, startstandoff=14)
        fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2 + 0.15, text=f"<b>{eid}</b>" + (" ✗" if bad else ""), showarrow=False, font=dict(size=FONT + 1, color=RED if bad else "#333"))
    fig.add_trace(go.Scatter(x=[v[0] for v in _FLOW_POS.values()], y=[v[1] for v in _FLOW_POS.values()], mode="markers+text", text=[_FLOW_LABEL[k] for k in _FLOW_POS], textposition="top center", textfont=dict(size=FONT),
                             marker=dict(size=22, symbol=["circle", "diamond", "square", "square", "star"], color=TEAL), showlegend=False))
    fig.update_xaxes(visible=False, range=[-0.8, 4.8])
    fig.update_yaxes(visible=False, range=[-1.8, 1.8])
    return _layout(fig, title, height=320)


def magnitude_data(mags: dict[str, float]) -> dict[str, Any]:
    return {"layers": list(mags), "values": list(mags.values())}


def magnitude_figure(mags: dict[str, float], title: str = "Gradient magnitude by layer (log scale)") -> go.Figure:
    d = magnitude_data(mags)
    fig = go.Figure(go.Bar(x=d["layers"], y=[max(v, 1e-12) for v in d["values"]], text=[f"{v:.2e}" for v in d["values"]], textposition="outside", textfont=dict(size=FONT), marker=dict(color=TEAL, pattern=dict(shape="/"))))
    fig.update_yaxes(type="log")
    return _layout(fig, title, xt="layer", yt="‖gradient‖")


def arrows_data(exact: dict, corrupt: dict) -> dict[str, Any]:
    a, b = heat_data(exact), heat_data(corrupt)
    return {"names": a["names"], "exact": a["values"], "observed": b["values"]}


def arrows_figure(exact: dict, corrupt: dict, title: str = "Expected (oracle) versus observed gradient") -> go.Figure:
    d = arrows_data(exact, corrupt)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d["names"], y=d["exact"], name="expected", marker=dict(color=TEAL)))
    fig.add_trace(go.Bar(x=d["names"], y=d["observed"], name="observed", marker=dict(color=ORANGE, pattern=dict(shape="/"))))
    fig.add_hline(y=0, line=dict(color=GREY))
    fig.update_layout(barmode="group")
    return _layout(fig, title, xt="parameter", yt="∂L/∂θ")
