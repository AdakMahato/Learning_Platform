"""Plotly figure factories for Arc 6 (no Streamlit). Every figure is drawn FROM its `*_data` twin, so a test can assert on the twin (and on the traces) against the engine. Cue, distractor and
readout steps differ by marker shape and direct label, forward and backward flow by arrow direction and dash pattern, never by colour alone. All chart text is at least 12 px."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go

from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_scenarios as S

TEAL, ORANGE, GREY, RED, BLUE, PURPLE = "#0b7285", "#e8590c", "#868e96", "#c92a2a", "#1c7ed6", "#7048e8"
FONT = 12
_H = 360


def _layout(fig: go.Figure, title: str, height: int = _H, xt: str | None = None, yt: str | None = None) -> go.Figure:
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=14)), height=height, margin=dict(l=52, r=16, t=48, b=48), legend=dict(orientation="h", y=-0.24, font=dict(size=FONT)),
                      template="plotly_white", hovermode="closest", font=dict(size=FONT))
    if xt:
        fig.update_xaxes(title_text=xt)
    if yt:
        fig.update_yaxes(title_text=yt)
    return fig


# =================================================================================== sequences and recall =====================================================================
def timeline_data(seq: dict, readout: int | None = None, y: float | None = None) -> dict[str, Any]:
    T = len(seq["x"]) - 1
    return {"steps": list(range(T + 1)), "x": list(seq["x"]), "cue": seq["x"][0], "target": seq["target"], "readout": T if readout is None else readout, "y": y, "id": seq["id"]}


def timeline_figure(seq: dict, readout: int | None = None, y: float | None = None, title: str = "A delayed cue: the cue (t = 0), distractors, then the readout") -> go.Figure:
    d = timeline_data(seq, readout, y)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d["steps"][1:], y=d["x"][1:], name="distractors", marker=dict(color=GREY, pattern=dict(shape="/"))))
    fig.add_trace(go.Scatter(x=[0], y=[d["cue"]], mode="markers+text", name="cue", text=["cue"], textposition="top center", textfont=dict(size=FONT), marker=dict(size=16, symbol="star", color=TEAL)))
    fig.add_trace(go.Scatter(x=[d["readout"]], y=[d["target"]], mode="markers+text", name="target at readout", text=["target"], textposition="top center", textfont=dict(size=FONT), marker=dict(size=14, symbol="diamond", color=ORANGE)))
    if y is not None:
        fig.add_trace(go.Scatter(x=[d["readout"]], y=[y], mode="markers+text", name="model readout", text=[f"y = {y:.3f}"], textposition="bottom center", textfont=dict(size=FONT), marker=dict(size=12, symbol="x", color=RED, line=dict(width=2))))
    fig.add_vline(x=d["readout"], line=dict(color=RED, dash="dot"), annotation_text="readout", annotation_font_size=FONT)
    fig.update_yaxes(range=[-1.4, 1.4])
    return _layout(fig, title, xt="time step t", yt="input value")


def ladder_data(rows: list[dict], selected: int | None = None, supported: int | None = None) -> dict[str, Any]:
    return {"delay": [r["delay"] for r in rows], "val_recall": [r["val_recall"] for r in rows], "train_recall": [r["train_recall"] for r in rows], "selected": selected, "supported": supported, "chance": 0.5}


def ladder_figure(rows: list[dict], selected: int | None = None, supported: int | None = None, title: str = "Validation recall by delay (one-unit Elman, identical settings)") -> go.Figure:
    d = ladder_data(rows, selected, supported)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["delay"], y=d["val_recall"], mode="lines+markers", name="validation recall", line=dict(color=TEAL, width=3), marker=dict(size=9, symbol="diamond")))
    fig.add_trace(go.Scatter(x=d["delay"], y=d["train_recall"], mode="lines+markers", name="training recall", line=dict(color=ORANGE, dash="dash"), marker=dict(size=7, symbol="circle")))
    fig.add_hline(y=0.5, line=dict(color=GREY, dash="dot"), annotation_text="chance = 0.5", annotation_font_size=FONT)
    if selected is not None:
        fig.add_vline(x=selected, line=dict(color=RED, dash="dot"), annotation_text=f"delay {selected}", annotation_font_size=FONT)
    if supported:
        fig.add_vrect(x0=0.5, x1=supported + 0.5, fillcolor=TEAL, opacity=0.08, line_width=0, annotation_text="tested and recalled perfectly", annotation_font_size=FONT, annotation_position="top left")
    fig.update_yaxes(range=[0, 1.08])
    return _layout(fig, title, xt="delay (steps between cue and readout)", yt="recall")


def trace_data(traces: dict[str, list[float]]) -> dict[str, Any]:
    return {"series": {k: list(v) for k, v in traces.items()}, "steps": list(range(max(len(v) for v in traces.values())))}


def trace_figure(traces: dict[str, list[float]], marker: int | None = None, title: str = "State over time", yt: str = "state", hover: bool = True) -> go.Figure:
    d = trace_data(traces)
    fig = go.Figure()
    for k, (name, ys) in enumerate(d["series"].items()):
        fig.add_trace(go.Scatter(x=list(range(len(ys))), y=ys, mode="lines+markers", name=name, line=dict(width=3, dash=("solid", "dash", "dot", "dashdot")[k % 4], color=(TEAL, ORANGE, PURPLE, RED)[k % 4]), marker=dict(size=8, symbol=("circle", "square", "diamond", "x")[k % 4]), **({} if hover else {"hoverinfo": "skip"})))
    if marker is not None:
        fig.add_vline(x=marker, line=dict(color=RED, dash="dot"), annotation_text=f"t = {marker}", annotation_font_size=FONT)
    return _layout(fig, title, xt="time step t", yt=yt)


def curves_data(run: dict) -> dict[str, Any]:
    h = run["history"]
    return {"epoch": [r["epoch"] for r in h], "train_loss": [r["train_loss"] for r in h], "val_loss": [r["val_loss"] for r in h], "train_recall": [r["train_recall"] for r in h], "val_recall": [r["val_recall"] for r in h]}


def curves_figure(run: dict, title: str = "Training: loss and recall by epoch") -> go.Figure:
    from plotly.subplots import make_subplots
    d = curves_data(run)
    fig = make_subplots(rows=1, cols=2, subplot_titles=("loss (log)", "recall"))
    fig.add_trace(go.Scatter(x=d["epoch"], y=d["train_loss"], mode="lines", name="training loss", line=dict(color=TEAL, width=2)), 1, 1)
    fig.add_trace(go.Scatter(x=d["epoch"], y=d["val_loss"], mode="lines", name="validation loss", line=dict(color=ORANGE, dash="dash", width=2)), 1, 1)
    fig.add_trace(go.Scatter(x=d["epoch"], y=d["train_recall"], mode="lines", name="training recall", line=dict(color=TEAL, width=2), showlegend=False), 1, 2)
    fig.add_trace(go.Scatter(x=d["epoch"], y=d["val_recall"], mode="lines", name="validation recall", line=dict(color=ORANGE, dash="dash", width=2), showlegend=False), 1, 2)
    fig.update_yaxes(type="log", row=1, col=1)
    fig.update_annotations(font_size=FONT)
    return _layout(fig, title)


def carry_data(p: dict, seqs: list[dict]) -> dict[str, Any]:
    """The hidden state of two consecutive independent sequences with a reset and with the state carried over."""
    out = {}
    for name, reset in (("reset", True), ("carry", False)):
        carry, series = None, []
        for s in seqs:
            f = M.forward(p, s["x"], None if reset else carry)
            series.append([float(h[0]) for h in f["h"]])
            carry = f["h"][-1]
        out[name] = series
    return out


POLICIES = {"reset to 0": "reset", "carry over": "carry"}


def carry_readout(p: dict, seqs: list[dict], policy: str) -> dict[str, Any]:
    """What the selected boundary policy does to the second sequence: the state it starts from and its first hidden state (the recall is asked in the gate, so it is not shown here)."""
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {sorted(POLICIES)}")
    if len(seqs) < 2:
        raise ValueError("the boundary needs two sequences")
    reset = policy == "reset to 0"
    h_in = np.zeros_like(M.forward(p, seqs[0]["x"])["h"][-1]) if reset else M.forward(p, seqs[0]["x"])["h"][-1]
    f = M.forward(p, seqs[1]["x"], None if reset else h_in)
    return {"policy": policy, "start_state": float(h_in[0]), "first_state": float(f["h"][0][0]), "leaks": bool(np.any(h_in != 0))}


def carry_figure(p: dict, seqs: list[dict], title: str = "Two independent sequences: reset (solid) versus carried state (dashed)", policy: str | None = None) -> go.Figure:
    """Both policies are always drawn (the comparison is the point); `policy` emphasises the selected one and dims the other, so the selection visibly changes the view."""
    d = carry_data(p, seqs)
    fig = go.Figure()
    off = 0
    for i, s in enumerate(seqs):
        n = len(s["x"])
        for name, dash, col in (("reset", "solid", TEAL), ("carry", "dash", ORANGE)):
            picked = policy is None or POLICIES[policy] == name
            label = name + (" (selected)" if policy is not None and picked else "")
            fig.add_trace(go.Scatter(x=list(range(off, off + n)), y=d[name][i], mode="lines+markers", name=label if i == 0 else None, showlegend=i == 0, opacity=1.0 if picked else 0.3,
                                     line=dict(dash=dash, color=col, width=4 if policy is not None and picked else 3 if policy is None else 2), marker=dict(size=7)))
        if i:
            fig.add_vline(x=off - 0.5, line=dict(color=RED, dash="dot"), annotation_text="boundary", annotation_font_size=FONT)
        off += n
    return _layout(fig, title, xt="time step (concatenated)", yt="hidden state h")


# =================================================================================== unrolling and gradients ===================================================================
def unrolled_data(f: dict, deltas: list[float] | None = None) -> dict[str, Any]:
    return {"x": [float(v) for v in f["x"]], "a": [float(a[0]) for a in f["a"]], "h": [float(h[0]) for h in f["h"]], "y": f["y"], "delta": deltas}


def unrolled_figure(f: dict, deltas: list[float] | None = None, title: str = "The unrolled tape: one cell, many copies (forward →, backward ←)", show_values: bool = True) -> go.Figure:
    d = unrolled_data(f, deltas)
    T = len(d["h"]) - 1
    fig = go.Figure()
    for t in range(T + 1):
        fig.add_annotation(x=t, y=0, ax=t, ay=-0.9, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=2, arrowcolor=GREY, text="")
        if t < T:
            fig.add_annotation(x=t + 0.82, y=0, ax=t + 0.18, ay=0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=3, arrowcolor=TEAL, text="Wh" if t == 0 else "")
        if deltas is not None and t < T:
            fig.add_annotation(x=t + 0.18, y=-0.42, ax=t + 0.82, ay=-0.42, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=3, arrowcolor=ORANGE, text="")
    labels = [(f"h<sub>{t}</sub> = {d['h'][t]:.4f}" if show_values else f"h<sub>{t}</sub>") + (f"<br>δ<sub>{t}</sub> = {deltas[t]:+.4f}" if deltas is not None else "") for t in range(T + 1)]
    fig.add_trace(go.Scatter(x=list(range(T + 1)), y=[0] * (T + 1), mode="markers+text", text=labels, textposition="top center", textfont=dict(size=FONT), marker=dict(size=24, symbol="square", color=TEAL), name="cell copy (same weights)"))
    fig.add_trace(go.Scatter(x=list(range(T + 1)), y=[-1.0] * (T + 1), mode="markers+text", text=[f"x<sub>{t}</sub> = {d['x'][t]:+.2f}" for t in range(T + 1)], textposition="bottom center", textfont=dict(size=FONT), marker=dict(size=10, symbol=["star"] + ["circle"] * T, color=GREY),
                             name="inputs (★ = cue)"))
    if show_values:
        fig.add_annotation(x=T, y=0.9, text=f"readout y = {d['y']:.4f}", showarrow=False, font=dict(size=FONT + 1, color=RED))
    fig.update_xaxes(visible=False, range=[-0.6, T + 0.6])
    fig.update_yaxes(visible=False, range=[-1.7, 1.5])
    return _layout(fig, title, height=380)


def horizon_data(values: list[float], window: int | None = None) -> dict[str, Any]:
    T = len(values) - 1
    w = T + 1 if window is None else window
    return {"steps": list(range(T + 1)), "values": list(values), "kept": [t >= T - w + 1 for t in range(T + 1)], "window": w}


def horizon_figure(values: list[float], window: int | None = None, title: str = "Gradient horizon: ‖δ_t‖ at each time step (log scale)") -> go.Figure:
    d = horizon_data(values, window)
    fig = go.Figure(go.Bar(x=d["steps"], y=[max(v, 1e-12) for v in d["values"]], marker=dict(color=[TEAL if k else GREY for k in d["kept"]], pattern=dict(shape=["" if k else "/" for k in d["kept"]])),
                           text=[f"{v:.1e}" for v in d["values"]], textposition="outside", textfont=dict(size=FONT), name="contribution"))
    fig.update_yaxes(type="log")
    if window is not None and window <= len(values) - 1:
        fig.add_vline(x=len(values) - 1 - window + 0.5, line=dict(color=RED, dash="dash"), annotation_text="truncation boundary (hatched = omitted)", annotation_font_size=FONT)
    return _layout(fig, title, xt="time step t (readout at the right)", yt="‖δ_t‖")


def path_data(factors: tuple[float, ...], steps: int = 12) -> dict[str, Any]:
    return {"steps": list(range(steps + 1)), "series": {f: M.path_series(f, steps) for f in factors}}


def path_figure(factors: tuple[float, ...], steps: int = 12, title: str = "Gradient path magnitude |factor|^k (log scale, clamped for display)", names: tuple[str, ...] | None = None) -> go.Figure:
    d = path_data(factors, steps)
    fig = go.Figure()
    for k, (f, ys) in enumerate(d["series"].items()):
        fig.add_trace(go.Scatter(x=d["steps"], y=ys, mode="lines+markers", name=(names[k] if names else f"factor {f:g}"), line=dict(dash=("solid", "dash", "dot", "dashdot", "longdash")[k % 5], width=2), marker=dict(size=6), hoverinfo="skip"))
    fig.update_yaxes(type="log")
    return _layout(fig, title, xt="transitions k", yt="|factor|^k")


def saturation_data(z: float) -> dict[str, Any]:
    zs = [round(-4 + 0.2 * i, 2) for i in range(41)]
    return {"z": zs, "tanh": [math.tanh(v) for v in zs], "prime": [1 - math.tanh(v) ** 2 for v in zs], "at": M.saturation_row(z)}


def saturation_figure(z: float, title: str = "tanh and its derivative: the derivative collapses when |z| is large") -> go.Figure:
    d = saturation_data(z)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["z"], y=d["tanh"], mode="lines", name="tanh(z)", line=dict(color=TEAL, width=3)))
    fig.add_trace(go.Scatter(x=d["z"], y=d["prime"], mode="lines", name="tanh′(z) = 1 − tanh²", line=dict(color=ORANGE, dash="dash", width=3), hoverinfo="skip"))
    fig.add_vline(x=z, line=dict(color=RED, dash="dot"), annotation_text=f"z = {z:g}", annotation_font_size=FONT)
    return _layout(fig, title, xt="pre-activation z", yt="value")


def audit_data(analytic: float, fd: float, observed: dict[str, float]) -> dict[str, Any]:
    return {"analytic": analytic, "fd": fd, "observed": dict(observed)}


def audit_figure(analytic: float, fd: float, observed: dict[str, float], title: str = "Gradient audit for Wh: analytic, numerical and two observed values", reveal: bool = True) -> go.Figure:
    d = audit_data(analytic, fd, observed)
    names = (["analytic (BPTT)", "central difference"] if reveal else []) + [f"observed {k}" for k in d["observed"]]
    vals = ([d["analytic"], d["fd"]] if reveal else []) + list(d["observed"].values())
    k0 = 2 if reveal else 0
    fig = go.Figure(go.Bar(x=names, y=vals, text=[f"{v:+.4f}" for v in vals], textposition="outside", textfont=dict(size=FONT), marker=dict(color=[TEAL] * k0 + [ORANGE] * len(d["observed"]), pattern=dict(shape=[""] * k0 + ["/"] * len(d["observed"])))))
    fig.add_hline(y=0, line=dict(color=GREY))
    return _layout(fig, title, yt="∂L/∂Wh")


def clip_data(v: tuple[float, float], thr: float) -> dict[str, Any]:
    c, norm = M.clip_norm(v, thr)
    return {"raw": v, "norm": norm, "clipped": tuple(c), "threshold": thr}


def clip_figure(v: tuple[float, float], thr: float, show_clipped: bool = True, title: str = "Gradient before and after clipping") -> go.Figure:
    d = clip_data(v, thr)
    fig = go.Figure()
    vecs = [(d["raw"], "raw g" + (f", norm {d['norm']:.2f}" if show_clipped else ""), RED, "solid")] + ([(d["clipped"], f"clipped, norm {math.hypot(*d['clipped']):.2f}", TEAL, "dash")] if show_clipped else [])
    for (vx, vy), name, col, dash in vecs:
        fig.add_trace(go.Scatter(x=[0, vx], y=[0, vy], mode="lines+markers+text", text=["", f"({vx:.2f}, {vy:.2f})"], textposition="top right", textfont=dict(size=FONT), line=dict(color=col, dash=dash, width=3), name=name, marker=dict(size=9)))
    t = np.linspace(0, 2 * math.pi, 61)
    fig.add_trace(go.Scatter(x=list(thr * np.cos(t)), y=list(thr * np.sin(t)), mode="lines", line=dict(color=GREY, dash="dot"), name=f"threshold {thr:g}"))
    fig.update_yaxes(scaleanchor="x", scaleratio=1)
    return _layout(fig, title, height=380, xt="g₁", yt="g₂")


# =================================================================================== gates =====================================================================================
def ledger_data(rows: list[dict], cols: tuple[str, ...]) -> dict[str, Any]:
    return {"cols": list(cols), "steps": [r["t"] for r in rows], "z": [[r[c] for c in cols] for r in rows]}


def ledger_figure(rows: list[dict], cols: tuple[str, ...], title: str = "Gate ledger: one row per time step") -> go.Figure:
    d = ledger_data(rows, cols)
    fig = go.Figure(go.Heatmap(z=d["z"], x=d["cols"], y=[f"t = {t}" for t in d["steps"]], text=[[f"{v:+.3f}" for v in r] for r in d["z"]], texttemplate="%{text}", textfont=dict(size=FONT), colorscale="RdBu", zmid=0, showscale=True))
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, title, height=60 + 40 * len(rows), xt="quantity")


def schedule_data(profile: dict[str, tuple[float, ...]]) -> dict[str, Any]:
    keys = list(profile)
    return {"gates": keys, "z": [[M.sigmoid(v) for v in profile[k]] for k in keys], "steps": list(range(len(profile[keys[0]])))}


def schedule_figure(profile: dict[str, tuple[float, ...]], title: str = "Gate schedule: σ(bias) at each step (the same numbers, as a heatmap)") -> go.Figure:
    d = schedule_data(profile)
    fig = go.Figure(go.Heatmap(z=d["z"], x=[f"t = {t}" for t in d["steps"]], y=[f"{g}-gate" for g in d["gates"]], zmin=0, zmax=1, colorscale="Blues", text=[[f"{v:.2f}" for v in r] for r in d["z"]], texttemplate="%{text}", textfont=dict(size=FONT)))
    return _layout(fig, title, height=220 + 20 * len(d["gates"]))


def cellhidden_data(rows: list[dict]) -> dict[str, Any]:
    return {"steps": [r["t"] for r in rows], "c": [r["c"] for r in rows], "h": [r["h"] for r in rows], "keep": [r["keep"] for r in rows], "write": [r["write"] for r in rows]}


def cellhidden_figure(rows: list[dict], title: str = "Cell state c (internal) versus hidden state h (exposed)") -> go.Figure:
    d = cellhidden_data(rows)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["steps"], y=d["c"], mode="lines+markers", name="cell state c", line=dict(color=TEAL, width=3), marker=dict(size=8, symbol="circle")))
    fig.add_trace(go.Scatter(x=d["steps"], y=d["h"], mode="lines+markers", name="hidden state h", line=dict(color=ORANGE, dash="dash", width=3), marker=dict(size=8, symbol="square")))
    fig.add_trace(go.Bar(x=d["steps"], y=d["write"], name="written this step (i·g)", marker=dict(color=PURPLE, pattern=dict(shape="/")), opacity=0.4))
    return _layout(fig, title, xt="time step t", yt="value")


def contribution_figure(keep: float, write: float, title: str = "Cell update: kept part + written part", show_values: bool = True) -> go.Figure:
    fig = go.Figure(go.Bar(x=["f·c_prev (kept)", "i·g (written)", "c_t (sum)"], y=[keep, write, keep + write], marker=dict(color=[TEAL, ORANGE, PURPLE], pattern=dict(shape=["", "/", "x"])), **({"text": [f"{v:.3f}" for v in (keep, write, keep + write)], "textposition": "outside", "textfont": dict(size=FONT)} if show_values else {"hoverinfo": "skip"})))
    return _layout(fig, title, height=300, yt="value")


def mixture_figure(h_prev: float, n: float, z: float, title: str = "GRU update: h = (1 − z)·n + z·h_prev") -> go.Figure:
    zs = [i / 20 for i in range(21)]
    fig = go.Figure(go.Scatter(x=zs, y=[(1 - v) * n + v * h_prev for v in zs], mode="lines", name="h(z)", line=dict(color=TEAL, width=3), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[z], y=[(1 - z) * n + z * h_prev], mode="markers+text", text=[f"z = {z:g}"], textposition="top center", textfont=dict(size=FONT), marker=dict(size=13, symbol="diamond", color=ORANGE), name="your z", hoverinfo="skip"))
    fig.add_hline(y=n, line=dict(color=GREY, dash="dot"), annotation_text="candidate n", annotation_font_size=FONT)
    fig.add_hline(y=h_prev, line=dict(color=GREY, dash="dash"), annotation_text="old state", annotation_font_size=FONT)
    return _layout(fig, title, height=300, xt="update gate z", yt="new state h")


def compare_data(series: dict[str, list[float]]) -> dict[str, Any]:
    return trace_data(series)


def inventory_data(hidden: int) -> dict[str, Any]:
    inv = M.inventory(hidden)
    return {"cells": list(inv), "params": [inv[k]["params"] for k in inv], "mac": [inv[k]["mac_per_step"] for k in inv], "hidden": hidden}


def inventory_figure(hidden: int, title: str = "Parameter and multiply-add inventory (an operations proxy, not wall-clock time)") -> go.Figure:
    d = inventory_data(hidden)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d["cells"], y=d["params"], name="parameters", marker=dict(color=TEAL), text=d["params"], textposition="outside", textfont=dict(size=FONT)))
    fig.add_trace(go.Bar(x=d["cells"], y=d["mac"], name="multiply-adds per step", marker=dict(color=ORANGE, pattern=dict(shape="/")), text=d["mac"], textposition="outside", textfont=dict(size=FONT)))
    fig.update_layout(barmode="group")
    return _layout(fig, title, height=320, xt=f"cell type (hidden size {hidden})", yt="count")


def confusion_data(c: dict[str, int]) -> dict[str, Any]:
    return {"z": [[c["tp"], c["fn"]], [c["fp"], c["tn"]]], "x": ["readout > 0", "readout ≤ 0"], "y": ["cue +1", "cue −1"]}


def confusion_figure(c: dict[str, int], title: str = "Confusion counts (sign of the readout against the cue)") -> go.Figure:
    d = confusion_data(c)
    fig = go.Figure(go.Heatmap(z=d["z"], x=d["x"], y=d["y"], text=d["z"], texttemplate="%{text}", textfont=dict(size=FONT + 4), colorscale="Blues", showscale=False))
    return _layout(fig, title, height=280)


def board_data(items: dict[str, float]) -> dict[str, Any]:
    return {"names": list(items), "values": list(items.values())}


def board_figure(items: dict[str, float], title: str = "Failure comparison board", yt: str = "validation recall") -> go.Figure:
    d = board_data(items)
    fig = go.Figure(go.Bar(x=d["names"], y=d["values"], text=[f"{v:.3f}" for v in d["values"]], textposition="outside", textfont=dict(size=FONT), marker=dict(color=TEAL, pattern=dict(shape="/"))))
    fig.add_hline(y=0.5, line=dict(color=GREY, dash="dot"), annotation_text="chance", annotation_font_size=FONT)
    fig.update_yaxes(range=[0, 1.1])
    return _layout(fig, title, height=320, yt=yt)
