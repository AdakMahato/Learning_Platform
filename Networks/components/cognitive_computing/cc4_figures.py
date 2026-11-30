"""Plotly figure factories for Arc 4 (no Streamlit). Every figure is drawn FROM its `*_data` twin, so a test can assert on the twin (and on the traces) against the
engine. Row IDs, candidate IDs and column names are plotted on categorical axes. Train rows are circles, validation rows are diamonds; target classes differ by
fill and by text, never by colour alone; frozen / trainable / refittable connections differ by line pattern and by label."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_scenarios as S

TEAL, ORANGE, GREY, RED, BLUE, PURPLE = "#0b7285", "#e8590c", "#868e96", "#c92a2a", "#1c7ed6", "#7048e8"
_H = 360
GRID = [round(-1 + 0.05 * i, 2) for i in range(41)]


def _layout(fig: go.Figure, title: str, height: int = _H, xt: str | None = None, yt: str | None = None) -> go.Figure:
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=14)), height=height, margin=dict(l=48, r=16, t=48, b=44), legend=dict(orientation="h", y=-0.22, font=dict(size=12)),
                      template="plotly_white", hovermode="closest")
    if xt:
        fig.update_xaxes(title_text=xt)
    if yt:
        fig.update_yaxes(title_text=yt)
    return fig


def _fmt(v: float, n: int = 4) -> str:
    return f"{v:.{n}f}"


# =============================================================================== dataset and baseline =====================================================================

def bench_data(data: dict, model: dict | None = None, reveal: bool = True, selected: str | None = None, highlight: str | None = None) -> dict[str, Any]:
    rws = M.rows(model, data) if model else None
    pts = []
    for i, rid in enumerate(data["ids"]):
        p = {"id": rid, "x": data["x"][i], "split": data["split"][i], "t": data["t"][i] if reveal else None}
        if rws:
            p.update(score=rws[i]["score"], residual=rws[i]["residual"], cls=rws[i]["class"])
        pts.append(p)
    line = None
    if model:
        line = {"x": GRID, "y": M.predict(model, GRID).tolist(), "units": model["units"]}
    return {"dataset": data["id"], "reveal": reveal, "points": pts, "line": line, "selected": selected, "highlight": highlight, "bands": data["bands"]}


def bench_figure(data: dict, model: dict | None = None, reveal: bool = True, selected: str | None = None, show_threshold: bool = False, highlight: str | None = None,
                 title: str = "Two-Band Signature Bench", extra_models: list[tuple[str, dict]] | None = None) -> go.Figure:
    d = bench_data(data, model, reveal, selected, highlight)
    fig = go.Figure()
    if reveal:
        for lo, hi in d["bands"]:
            fig.add_vrect(x0=lo / 10, x1=hi / 10, fillcolor=TEAL, opacity=0.09, line_width=0, annotation_text="positive window", annotation_position="top left", annotation_font_size=12)
    for split, sym in (("train", "circle"), ("val", "diamond")):
        for t, fill in ((1, TEAL), (0, "white")):
            pts = [p for p in d["points"] if p["split"] == split and (p["t"] == t if reveal else t == 0)]
            if not pts:
                continue
            name = f"{'training' if split == 'train' else 'validation'} · {'target 1' if t else 'target 0'}" if reveal else f"{'training' if split == 'train' else 'validation'} · target hidden"
            fig.add_trace(go.Scatter(x=[p["x"] for p in pts], y=[p["t"] if reveal else 0.0 for p in pts], mode="markers", name=name, customdata=[p["id"] for p in pts],
                                     marker=dict(symbol=sym, size=11, color=fill, line=dict(color=TEAL if reveal else GREY, width=2)),
                                     hovertemplate="%{customdata}  x=%{x:.1f}<extra>" + name + "</extra>"))
    if d["line"]:
        fig.add_trace(go.Scatter(x=d["line"]["x"], y=d["line"]["y"], mode="lines", name=f"score ({d['line']['units']} hidden unit{'s' if d['line']['units'] != 1 else ''})", line=dict(color=ORANGE, width=3)))
    for nm, mdl in (extra_models or []):
        fig.add_trace(go.Scatter(x=GRID, y=M.predict(mdl, GRID).tolist(), mode="lines", name=nm, line=dict(color=PURPLE, width=2.5, dash="dash")))
    if show_threshold:
        fig.add_hline(y=0.5, line=dict(color=GREY, dash="dot"), annotation_text="class = 1 if score ≥ 0.5 (a convention, not a probability)", annotation_font_size=12)
    if selected:
        p = next((q for q in d["points"] if q["id"] == selected), None)
        if p:
            fig.add_trace(go.Scatter(x=[p["x"]], y=[p["t"] if reveal and p["t"] is not None else 0.0], mode="markers", name=f"selected {selected}", marker=dict(symbol="circle-open", size=22, color=RED, line=dict(width=3))))
    if highlight:
        p = next((q for q in d["points"] if q["id"] == highlight), None)
        if p:
            fig.add_annotation(x=p["x"], y=p["t"], text=f"{highlight}: corrupted label", showarrow=True, arrowhead=2, ax=0, ay=-46, font=dict(color=RED, size=12))
    fig.update_yaxes(range=[-0.35, 1.35], tickvals=[0, 0.5, 1])
    return _layout(fig, title, xt="x (normalised signature coordinate)", yt="target / score")


def residual_data(data: dict, model: dict, selected: str | None = None, region: tuple[float, float] | None = None) -> dict[str, Any]:
    rws = M.rows(model, data)
    return {"rows": rws, "selected": selected, "region": region, "snapshot": model["units"],
            "in_region": [r["id"] for r in rws if region and region[0] - 1e-9 <= r["x"] <= region[1] + 1e-9]}


def residual_figure(data: dict, model: dict, selected: str | None = None, region: tuple[float, float] | None = None, muted: bool = False, title: str = "Residuals  e = target − score") -> go.Figure:
    d = residual_data(data, model, selected, region)
    fig = go.Figure()
    fig.add_hline(y=0, line=dict(color=GREY, width=1))
    if region:
        fig.add_vrect(x0=region[0], x1=region[1], fillcolor=ORANGE, opacity=0.12, line_width=0, annotation_text="selected region", annotation_position="top left", annotation_font_size=12)
    for split, sym in (("train", "circle"), ("val", "diamond")):
        rs = [r for r in d["rows"] if r["split"] == split]
        xs, ys = [], []
        for r in rs:
            xs += [r["x"], r["x"], None]
            ys += [0, 0 if muted else r["residual"], None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=TEAL if split == "train" else BLUE, width=2), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=[r["x"] for r in rs], y=[0 if muted else r["residual"] for r in rs], mode="markers", name=("training" if split == "train" else "validation") + (" (hidden)" if muted else ""),
                                 customdata=[r["id"] for r in rs], marker=dict(symbol=sym, size=10, color=TEAL if split == "train" else BLUE),
                                 hovertemplate="%{customdata}  x=%{x:.1f}  e=%{y:.4f}<extra></extra>"))
    if selected and not muted:
        r = next((q for q in d["rows"] if q["id"] == selected), None)
        if r:
            fig.add_trace(go.Scatter(x=[r["x"]], y=[r["residual"]], mode="markers", name=f"selected {selected}", marker=dict(symbol="circle-open", size=22, color=RED, line=dict(width=3))))
    fig.add_annotation(x=0.99, y=1.0, xref="paper", yref="paper", text="e > 0: score below target · e < 0: score above target", showarrow=False, font=dict(size=12), xanchor="right", yanchor="bottom")
    return _layout(fig, title, xt="x", yt="residual e")


def squares_data(data: dict, model: dict, ids: list[str]) -> dict[str, Any]:
    by = {r["id"]: r for r in M.rows(model, data)}
    rs = [by[i] for i in ids]
    return {"ids": ids, "residuals": [r["residual"] for r in rs], "squares": [r["residual"] ** 2 for r in rs], "mse": float(np.mean([r["residual"] ** 2 for r in rs])) if rs else None}


def squares_figure(data: dict, model: dict, ids: list[str], title: str = "Squared errors and their mean") -> go.Figure:
    d = squares_data(data, model, ids)
    fig = go.Figure(go.Bar(x=d["ids"], y=d["squares"], marker_color=TEAL, name="e²", text=[_fmt(v) for v in d["squares"]], textposition="outside"))
    fig.update_xaxes(type="category")
    if d["mse"] is not None:
        fig.add_hline(y=d["mse"], line=dict(color=ORANGE, dash="dash"), annotation_text=f"mean = {_fmt(d['mse'])}", annotation_font_size=12)
    return _layout(fig, title, height=300, xt="row", yt="e²")


# =============================================================================== candidates ===============================================================================

def alignment_data(cand: dict, pool: dict) -> dict[str, Any]:
    tr_idx = [int(i[1:]) for i in pool["train_ids"]]
    v = [cand["activation"][i] for i in tr_idx]
    return {"ids": list(pool["train_ids"]), "v": v, "e": list(pool["residual_train"]), "candidate": cand["id"], "score": cand["score"]}


def alignment_figure(cand: dict, pool: dict, title: str | None = None) -> go.Figure:
    d = alignment_data(cand, pool)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1, subplot_titles=(f"{d['candidate']} activation v (training rows)", "current residual e (same rows, same order)"))
    fig.add_trace(go.Bar(x=d["ids"], y=d["v"], marker_color=TEAL, name="v"), row=1, col=1)
    fig.add_trace(go.Bar(x=d["ids"], y=d["e"], marker_color=ORANGE, name="e"), row=2, col=1)
    fig.update_xaxes(type="category")
    fig.update_layout(showlegend=False)
    return _layout(fig, title or f"{d['candidate']} against the residuals · covariance score {_fmt(d['score'])}", height=420)


def cov_data(table: dict, labels: list[str] | None = None) -> dict[str, Any]:
    n = len(table["v"])
    return {"labels": labels or [f"row {i + 1}" for i in range(n)], **{k: table[k] for k in ("v", "e", "v_centred", "e_centred", "products", "sum", "score", "v_mean", "e_mean")}}


def cov_figure(table: dict, labels: list[str] | None = None, title: str = "Centred products (v − v̄)(e − ē)") -> go.Figure:
    d = cov_data(table, labels)
    fig = go.Figure(go.Bar(x=d["labels"], y=d["products"], marker_color=[TEAL if p >= 0 else RED for p in d["products"]], text=[f"{p:+.3f}" for p in d["products"]], textposition="outside", name="product"))
    fig.update_xaxes(type="category")
    fig.add_annotation(x=0.99, y=1.0, xref="paper", yref="paper", xanchor="right", yanchor="bottom", showarrow=False, font=dict(size=12),
                       text=f"sum = {d['sum']:+.4f}  →  score S = |sum| = {d['score']:.4f}")
    return _layout(fig, title, height=300, xt="row", yt="product")


def arena_data(pool: dict, selected: str | None = None) -> dict[str, Any]:
    cards = []
    for c in sorted(pool["candidates"], key=lambda c: c["rank"]):
        status = "constant" if c["flat"] else ("below threshold" if c["below_threshold"] else ("near-duplicate of " + c["duplicate_of"] if c["duplicate_of"] else "viable"))
        cards.append({"id": c["id"], "rank": c["rank"], "score": c["score"], "w": c["w"], "b": c["b"], "status": status, "activation": c["activation"]})
    return {"stage": pool["stage"], "cards": cards, "winner": pool["winner"], "selected": selected, "unchanged": pool["predictions_unchanged"]}


def arena_figure(pool: dict, data: dict, selected: str | None = None, title: str | None = None, hide_scores: bool = False) -> go.Figure:
    d = arena_data(pool, selected)
    n = len(d["cards"])
    cols = min(4, n)
    rows_n = math.ceil(n / cols)
    if hide_scores:
        d["cards"] = sorted(d["cards"], key=lambda c: c["id"])
        titles = [c["id"] for c in d["cards"]]
    else:
        titles = [f"{c['id']} · rank {c['rank']} · S={c['score']:.3f}" + ("" if c["status"] == "viable" else f" ({c['status']})") for c in d["cards"]]
    fig = make_subplots(rows=rows_n, cols=cols, subplot_titles=titles, vertical_spacing=0.2, horizontal_spacing=0.05)
    for k, c in enumerate(d["cards"]):
        r, col = divmod(k, cols)
        sel = c["id"] == d["selected"]
        fig.add_trace(go.Scatter(x=data["x"], y=c["activation"], mode="lines+markers", line=dict(color=RED if sel else TEAL, width=3 if sel else 2), marker=dict(size=5), name=c["id"], showlegend=False,
                                 hovertemplate=c["id"] + "  x=%{x:.1f}  v=%{y:.3f}<extra></extra>"), row=r + 1, col=col + 1)
    fig.update_yaxes(range=[-1.1, 1.1])
    fig.update_annotations(font_size=12)
    return _layout(fig, title or f"Candidate pool · stage {d['stage']} (activation v against x; none is connected to the output yet)", height=250 * rows_n + 70)


def score_bars_data(pool: dict) -> dict[str, Any]:
    cs = sorted(pool["candidates"], key=lambda c: c["rank"])
    return {"ids": [c["id"] for c in cs], "scores": [c["score"] for c in cs], "ranks": [c["rank"] for c in cs], "threshold": pool["config"]["score_threshold"], "winner": pool["winner"]}


def score_bars_figure(pool: dict, title: str = "Candidate covariance scores (ranked)") -> go.Figure:
    d = score_bars_data(pool)
    fig = go.Figure(go.Bar(y=d["ids"], x=d["scores"], orientation="h", marker_color=[TEAL if i == d["winner"] else GREY for i in d["ids"]], text=[f"#{r}  {s:.3f}" for r, s in zip(d["ranks"], d["scores"])], textposition="outside"))
    fig.update_yaxes(type="category", autorange="reversed")
    fig.add_vline(x=d["threshold"], line=dict(color=RED, dash="dot"), annotation_text="score threshold", annotation_font_size=12)
    return _layout(fig, title, height=60 + 38 * len(d["ids"]) + 60, xt="candidate covariance score S (not a correlation, not a probability)")


def overlay_data(cands: list[dict], data: dict) -> dict[str, Any]:
    return {"x": list(data["x"]), "series": [{"id": c["id"], "v": list(c["activation"]), "score": c["score"], "flat": c["flat"]} for c in cands]}


def overlay_figure(cands: list[dict], data: dict, title: str = "Candidate activations over x") -> go.Figure:
    d = overlay_data(cands, data)
    fig = go.Figure()
    dashes = ["solid", "dash", "dot", "dashdot"]
    cols = [TEAL, ORANGE, PURPLE, BLUE]
    for k, s in enumerate(d["series"]):
        fig.add_trace(go.Scatter(x=d["x"], y=s["v"], mode="lines+markers", name=f"{s['id']} (S={s['score']:.3f}{', constant' if s['flat'] else ''})", line=dict(color=cols[k % 4], dash=dashes[k % 4], width=2.5), marker=dict(size=5)))
    fig.update_yaxes(range=[-1.1, 1.1])
    return _layout(fig, title, xt="x", yt="activation v")


# =============================================================================== cascade graph ============================================================================

def cascade_data(model: dict, data: dict, candidate: dict | None = None, row: str | None = None, roles: dict | None = None) -> dict[str, Any]:
    """Exact topology from the model: nodes (input, installed hidden units, optional candidate, output) and edges typed frozen_incoming / candidate_incoming / output_refit."""
    k = model["units"]
    ridx = data["ids"].index(row) if row in data["ids"] else None
    sig = None
    if ridx is not None:
        sig = M.signals(model["hidden"], np.asarray([data["x"][ridx]]))[0].tolist()
    names = ["x"] + [u["id"] for u in model["hidden"]]
    nodes = [{"id": "x", "kind": "input", "pos": (0.0, 0.0), "value": sig[0] if sig else None, "frozen": None}]
    for j, u in enumerate(model["hidden"], start=1):
        nodes.append({"id": u["id"], "kind": "hidden", "pos": (float(j), 1.0 if j % 2 else -1.0), "value": sig[j] if sig else None, "frozen": True, "bias": u["b"]})
    out_x = k + 1.6
    if candidate is not None:
        nodes.append({"id": candidate["id"], "kind": "candidate", "pos": (k + 0.8, 1.0 if (k + 1) % 2 else -1.0), "value": None, "frozen": False, "bias": candidate["b"]})
    yhat = float(np.dot(model["beta"], [1.0] + sig)) if sig else None
    nodes.append({"id": "output", "kind": "output", "pos": (out_x, 0.0), "value": yhat, "frozen": None})
    edges = []
    for j, u in enumerate(model["hidden"], start=1):
        for src, w in zip(names[:j], u["w"]):
            edges.append({"source": src, "target": u["id"], "kind": "frozen_incoming", "weight": w, "contribution": (w * sig[names.index(src)]) if sig else None})
    if candidate is not None:
        for src, w in zip(names, candidate["w"]):
            edges.append({"source": src, "target": candidate["id"], "kind": "candidate_incoming", "weight": w, "contribution": (w * sig[names.index(src)]) if sig else None})
    for src, b in zip(names, model["beta"][1:]):
        edges.append({"source": src, "target": "output", "kind": "output_refit", "weight": b, "contribution": (b * sig[names.index(src)]) if sig else None})
    return {"units": k, "nodes": nodes, "edges": edges, "intercept": model["beta"][0], "row": row, "candidate": candidate["id"] if candidate else None, "roles": roles or {}}


_EDGE_STYLE = {"frozen_incoming": ("solid", 3.2, TEAL, "frozen incoming (solid, thick)"), "candidate_incoming": ("dash", 2.2, ORANGE, "candidate incoming, trainable (dashed)"),
               "output_refit": ("dot", 2.0, PURPLE, "output connection, refittable (dotted)")}


def cascade_figure(model: dict, data: dict, candidate: dict | None = None, row: str | None = None, title: str | None = None, roles: dict | None = None, neutral: bool = False) -> go.Figure:
    d = cascade_data(model, data, candidate, row, roles)
    pos = {n["id"]: n["pos"] for n in d["nodes"]}
    fig = go.Figure()
    seen = set()
    for e in d["edges"]:
        dash, width, color, label = _EDGE_STYLE[e["kind"]]
        if neutral:
            dash, width, color, label = "solid", 1.6, GREY, "connection (role not yet marked)"
        (x0, y0), (x1, y1) = pos[e["source"]], pos[e["target"]]
        if e["kind"] == "output_refit":                                                   # bow output edges so they do not overlap the hidden-to-hidden edges
            y0 += 0.0
        hover = f"{e['source']} → {e['target']}: weight {e['weight']:+.4f}" + (f" · signal×weight {e['contribution']:+.4f} on {d['row']}" if e["contribution"] is not None else "")
        fig.add_trace(go.Scatter(x=[x0, (x0 + x1) / 2, x1], y=[y0, (y0 + y1) / 2 + (0.0 if e["kind"] != "output_refit" else 0.0), y1], mode="lines+text", line=dict(color=color, width=width, dash=dash),
                                 text=["", "" if neutral else f"{e['weight']:+.2f}", ""], textposition="top center", textfont=dict(size=13, color=color), name=label, showlegend=label not in seen, legendgroup=e["kind"],
                                 hovertext=hover, hoverinfo="text"))
        seen.add(label)
    sym = {"input": "square", "hidden": "circle", "candidate": "circle-open", "output": "diamond"}
    for n in d["nodes"]:
        txt = n["id"] + ("\n(frozen)" if n["kind"] == "hidden" else "\n(candidate)" if n["kind"] == "candidate" else "")
        if n["value"] is not None:
            txt += f"\n{n['value']:+.3f}"
        sel = d["roles"].get(n["id"])
        fig.add_trace(go.Scatter(x=[n["pos"][0]], y=[n["pos"][1]], mode="markers+text", text=[txt], textposition="top center" if n["pos"][1] >= 0 else "bottom center", showlegend=False,
                                 marker=dict(symbol=sym[n["kind"]], size=26, color="white" if n["kind"] == "candidate" else (ORANGE if n["kind"] == "output" else TEAL), line=dict(color=RED if sel else TEAL, width=3)),
                                 hovertext=f"{n['id']} ({n['kind']})", hoverinfo="text"))
    fig.update_xaxes(visible=False, range=[-0.5, d["units"] + 2.4])
    fig.update_yaxes(visible=False, range=[-1.9, 1.9])
    suffix = f" · values for row {d['row']}" if d["row"] else ""
    return _layout(fig, title or f"Cascade with {d['units']} hidden unit{'s' if d['units'] != 1 else ''}{suffix}", height=380)


# =============================================================================== growth ====================================================================================

def growth_data(run: dict, selected: int | None = None) -> dict[str, Any]:
    sn = run["snapshots"]
    return {"units": [s["units"] for s in sn], "train_mse": [s["train_mse"] for s in sn], "val_mse": [s["val_mse"] for s in sn], "complexity": [s["complexity"] for s in sn],
            "best": run["best_index"], "stop_reason": run["stop_reason"], "selected": selected, "installed": [s["installed"] for s in sn],
            "auditions": [p["stage"] for p in run["pools"]], "rejected": [p["stage"] for p in run["pools"] if not p["viable"]], "dataset": run["dataset_id"]}


def growth_figure(run: dict, selected: int | None = None, title: str = "Growth dashboard: training and validation MSE") -> go.Figure:
    d = growth_data(run, selected)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["units"], y=d["train_mse"], mode="lines+markers", name="training MSE", line=dict(color=TEAL, width=3), marker=dict(symbol="circle", size=9)))
    fig.add_trace(go.Scatter(x=d["units"], y=d["val_mse"], mode="lines+markers", name="validation MSE", line=dict(color=BLUE, width=3, dash="dash"), marker=dict(symbol="diamond", size=10)))
    b = d["best"]
    fig.add_trace(go.Scatter(x=[d["units"][b]], y=[d["val_mse"][b]], mode="markers+text", name="best validation checkpoint", text=["best"], textposition="bottom center",
                             marker=dict(symbol="star", size=18, color=ORANGE, line=dict(color="black", width=1))))
    ymin = min(d["train_mse"] + d["val_mse"])
    if d["auditions"]:
        fig.add_trace(go.Scatter(x=d["auditions"], y=[ymin * 0.5] * len(d["auditions"]), mode="markers", name="candidate audition before this stage", marker=dict(symbol="triangle-up", size=9, color=GREY)))
    if d["rejected"]:
        fig.add_trace(go.Scatter(x=d["rejected"], y=[ymin * 0.5] * len(d["rejected"]), mode="markers", name="no viable candidate", marker=dict(symbol="x", size=11, color=RED)))
    if selected is not None and 0 <= selected < len(d["units"]):
        fig.add_vline(x=d["units"][selected], line=dict(color=RED, dash="dot"), annotation_text=f"snapshot {selected}", annotation_font_size=12)
    fig.add_annotation(x=d["units"][-1], y=max(d["train_mse"] + d["val_mse"]), text=f"stopped: {d['stop_reason'].replace('_', ' ')}", showarrow=True, ax=-60, ay=-8, font=dict(size=12), xanchor="right")
    fig.update_xaxes(dtick=1)
    return _layout(fig, title, xt="installed hidden units", yt="mean squared error")


def complexity_data(run: dict) -> dict[str, Any]:
    sn = run["snapshots"]
    return {"complexity": [s["complexity"] for s in sn], "train_mse": [s["train_mse"] for s in sn], "val_mse": [s["val_mse"] for s in sn], "units": [s["units"] for s in sn], "best": run["best_index"]}


def complexity_figure(run: dict, title: str = "Complexity versus error") -> go.Figure:
    d = complexity_data(run)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["complexity"], y=d["train_mse"], mode="lines+markers+text", text=[f"{u}u" for u in d["units"]], textposition="top center", name="training MSE", line=dict(color=TEAL), marker=dict(symbol="circle", size=9)))
    fig.add_trace(go.Scatter(x=d["complexity"], y=d["val_mse"], mode="lines+markers", name="validation MSE", line=dict(color=BLUE, dash="dash"), marker=dict(symbol="diamond", size=10)))
    fig.add_trace(go.Scatter(x=[d["complexity"][d["best"]]], y=[d["val_mse"][d["best"]]], mode="markers", name="best validation checkpoint", marker=dict(symbol="star", size=16, color=ORANGE, line=dict(color="black", width=1))))
    return _layout(fig, title, xt="complexity = output coefficients + frozen incoming parameters", yt="MSE")


def stopping_data(runs: dict[str, dict]) -> dict[str, Any]:
    return {name: growth_data(r) for name, r in runs.items()}


def stopping_figure(runs: dict[str, dict], title: str = "Stopping settings compared") -> go.Figure:
    d = stopping_data(runs)
    n = len(d)
    fig = make_subplots(rows=1, cols=n, subplot_titles=[f"{k} · stops: {v['stop_reason'].replace('_', ' ')}" for k, v in d.items()], shared_yaxes=True)
    for c, (name, g) in enumerate(d.items(), start=1):
        fig.add_trace(go.Scatter(x=g["units"], y=g["train_mse"], mode="lines+markers", name="training MSE", line=dict(color=TEAL), marker=dict(symbol="circle"), showlegend=c == 1, legendgroup="t"), row=1, col=c)
        fig.add_trace(go.Scatter(x=g["units"], y=g["val_mse"], mode="lines+markers", name="validation MSE", line=dict(color=BLUE, dash="dash"), marker=dict(symbol="diamond"), showlegend=c == 1, legendgroup="v"), row=1, col=c)
        fig.add_trace(go.Scatter(x=[g["units"][g["best"]]], y=[g["val_mse"][g["best"]]], mode="markers", name="best checkpoint", marker=dict(symbol="star", size=15, color=ORANGE, line=dict(color="black", width=1)), showlegend=c == 1, legendgroup="b"), row=1, col=c)
    fig.update_xaxes(dtick=1, title_text="installed hidden units")
    fig.update_annotations(font_size=12)
    return _layout(fig, title, height=340)


def coef_data(models: list[tuple[str, dict]]) -> dict[str, Any]:
    cols = max((m["columns"] for _, m in models), key=len)
    return {"columns": list(cols), "series": [{"name": n, "values": [m["beta"][m["columns"].index(c)] if c in m["columns"] else None for c in cols]} for n, m in models]}


def coef_figure(models: list[tuple[str, dict]], title: str = "Output coefficients (refittable)") -> go.Figure:
    d = coef_data(models)
    fig = go.Figure()
    for s, col in zip(d["series"], (TEAL, ORANGE, PURPLE, BLUE)):
        fig.add_trace(go.Bar(x=d["columns"], y=s["values"], name=s["name"], marker_color=col))
    fig.update_xaxes(type="category")
    fig.update_layout(barmode="group")
    return _layout(fig, title, height=320, xt="design-matrix column", yt="coefficient")


# =============================================================================== failure workbench ========================================================================

def gains_data(trials: list[dict]) -> dict[str, Any]:
    return {"ids": [t["candidate"] for t in trials], "score": [t["score"] for t in trials], "train_improvement": [t["train_improvement"] for t in trials], "val_change": [t["val_change"] for t in trials]}


def gains_figure(trials: list[dict], title: str = "Score is not the same as improvement") -> go.Figure:
    d = gains_data(trials)
    fig = make_subplots(rows=1, cols=3, subplot_titles=("covariance score S", "training MSE improvement (before − after)", "validation MSE change (after − before; > 0 is worse)"))
    fig.add_trace(go.Bar(x=d["ids"], y=d["score"], marker_color=TEAL, name="score", showlegend=False, text=[f"{v:.3f}" for v in d["score"]], textposition="outside"), row=1, col=1)
    fig.add_trace(go.Bar(x=d["ids"], y=d["train_improvement"], marker_color=BLUE, name="training improvement", showlegend=False, text=[f"{v:+.4f}" for v in d["train_improvement"]], textposition="outside"), row=1, col=2)
    fig.add_trace(go.Bar(x=d["ids"], y=d["val_change"], marker_color=[RED if v > 0 else GREY for v in d["val_change"]], name="validation change", showlegend=False, text=[f"{v:+.4f}" for v in d["val_change"]], textposition="outside"), row=1, col=3)
    fig.update_xaxes(type="category")
    fig.update_annotations(font_size=12)
    return _layout(fig, title, height=330)


def final_data(data: dict, base: dict, final: dict) -> dict[str, Any]:
    return {"x": list(data["x"]), "t": list(data["t"]), "split": list(data["split"]), "baseline": M.predict(base, data["x"]).tolist(), "final": M.predict(final, data["x"]).tolist(),
            "units": final["units"], "grid": GRID, "baseline_grid": M.predict(base, GRID).tolist(), "final_grid": M.predict(final, GRID).tolist()}


def final_figure(data: dict, base: dict, final: dict, title: str = "Baseline versus chosen model") -> go.Figure:
    fig = bench_figure(data, base, title=title, extra_models=[(f"chosen model ({final['units']} hidden units)", final)])
    return fig


def fixed_layer_data(n: int) -> dict[str, Any]:
    """A fixed hidden layer of n units, each reading only the raw input (for comparison with the cascade)."""
    nodes = [{"id": "x", "pos": (0.0, 0.0)}] + [{"id": f"U{j}", "pos": (1.0, (j - (n + 1) / 2) * 0.9)} for j in range(1, n + 1)] + [{"id": "output", "pos": (2.0, 0.0)}]
    edges = [{"source": "x", "target": f"U{j}"} for j in range(1, n + 1)] + [{"source": f"U{j}", "target": "output"} for j in range(1, n + 1)] + [{"source": "x", "target": "output"}]
    return {"n": n, "nodes": nodes, "edges": edges, "fan_in": {f"U{j}": 1 for j in range(1, n + 1)}}


def fixed_layer_figure(n: int, title: str | None = None) -> go.Figure:
    d = fixed_layer_data(n)
    pos = {nd["id"]: nd["pos"] for nd in d["nodes"]}
    fig = go.Figure()
    for e in d["edges"]:
        (x0, y0), (x1, y1) = pos[e["source"]], pos[e["target"]]
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", line=dict(color=GREY, width=1.8), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[v[0] for v in pos.values()], y=[v[1] for v in pos.values()], mode="markers+text", text=list(pos), textposition="top center", showlegend=False,
                             marker=dict(size=24, color=TEAL, symbol="circle")))
    fig.update_xaxes(visible=False, range=[-0.4, 2.4])
    fig.update_yaxes(visible=False, range=[-2.2, 2.2])
    return _layout(fig, title or f"Fixed hidden layer of {n} units (every unit reads only x)", height=320)
