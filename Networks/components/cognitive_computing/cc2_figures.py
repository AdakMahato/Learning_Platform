"""Arc 2 figure factories (pure Plotly; no Streamlit). Every figure has a `*_data` twin returning the numbers it draws, so the tests assert on
the data (compared with the engines and the independent oracle) rather than on pixels. Meaning never rests on colour alone: cells carry
their value as text, damaged cells get an outline and a marker, stable states are marked with a symbol and a label."""

from __future__ import annotations

import math
from typing import Sequence

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_hopfield_model as hm

_POS, _NEG, _ACC = "#0b7285", "#c2410c", "#5f3dc4"


def _sgn(v: int) -> str:
    return "+1" if v > 0 else "−1"


def _base(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(title=dict(text=title, font=dict(size=15)), height=height, margin=dict(l=50, r=20, t=55, b=45), font=dict(size=12))
    return fig


# --- pattern grid -----------------------------------------------------------------------------------------------------------------------------------------

def glyph_data(state: Sequence[int], side: int, target: Sequence[int] | None = None, selected: tuple[int, int] | None = None) -> dict:
    """Cells of a side x side grid. `state` is bipolar. `target` (when the stage allows it) marks damaged cells; otherwise nothing is revealed."""
    s = hm.validate_bipolar(state)
    if len(s) != side * side:
        raise ValueError("state length does not match the grid")
    t = hm.validate_bipolar(target, len(s)) if target is not None else None
    cells = []
    for k, v in enumerate(s):
        r, c = divmod(k, side)
        cells.append({"row": r + 1, "col": c + 1, "value": v, "text": _sgn(v), "damaged": (t is not None and t[k] != v), "selected": selected == (r + 1, c + 1)})
    return {"side": side, "cells": cells, "damaged": sum(1 for c in cells if c["damaged"]) if t is not None else None}


def glyph_figure(state: Sequence[int], side: int, title: str, target: Sequence[int] | None = None, selected: tuple[int, int] | None = None) -> go.Figure:
    d = glyph_data(state, side, target, selected)
    z = [[0] * side for _ in range(side)]
    txt = [[""] * side for _ in range(side)]
    for c in d["cells"]:
        z[c["row"] - 1][c["col"] - 1] = c["value"]
        txt[c["row"] - 1][c["col"] - 1] = c["text"] + (" ✱" if c["damaged"] else "")
    fig = go.Figure(go.Heatmap(z=z, text=txt, texttemplate="%{text}", x=list(range(1, side + 1)), y=list(range(1, side + 1)), showscale=False, xgap=3, ygap=3,
                               colorscale=[[0, "#dee2e6"], [1, "#1c7ed6"]], zmin=-1, zmax=1, hovertemplate="row %{y}, col %{x}: %{text}<extra></extra>"))
    for c in d["cells"]:
        if c["damaged"] or c["selected"]:
            fig.add_shape(type="rect", x0=c["col"] - .5, x1=c["col"] + .5, y0=c["row"] - .5, y1=c["row"] + .5, line=dict(color=_NEG if c["damaged"] else _ACC, width=3, dash="solid" if c["damaged"] else "dot"))
    fig.update_yaxes(autorange="reversed", title="row", dtick=1)
    fig.update_xaxes(title="column", dtick=1)
    cap = "  ·  ✱ outlined = damaged cell (shown only when the stage allows it)" if target is not None else ""
    return _base(fig, title + cap, 380)


# --- weight matrix ------------------------------------------------------------------------------------------------------------------------------------------

def matrix_data(W: Sequence[Sequence[float]], selected: tuple[int, int] | None = None) -> dict:
    W = hm.validate_weights(W)
    n = len(W)
    return {"n": n, "z": [list(r) for r in W], "text": [[f"{W[i][j]:+.2f}" if i != j else "0" for j in range(n)] for i in range(n)],
            "selected": selected, "partner": (selected[1], selected[0]) if selected else None}


def matrix_figure(W: Sequence[Sequence[float]], title: str = "Weight matrix  wᵢⱼ", selected: tuple[int, int] | None = None) -> go.Figure:
    d = matrix_data(W, selected)
    n = d["n"]
    fig = go.Figure(go.Heatmap(z=d["z"], text=d["text"], texttemplate="%{text}", x=list(range(1, n + 1)), y=list(range(1, n + 1)), colorscale="RdBu", zmid=0, showscale=True,
                               xgap=2, ygap=2, colorbar=dict(title="wᵢⱼ"), hovertemplate="w[%{y},%{x}] = %{z:.3f}<extra></extra>"))
    for pos, dash in ((selected, "solid"), (d["partner"], "dot")):
        if pos:
            fig.add_shape(type="rect", x0=pos[1] - .5, x1=pos[1] + .5, y0=pos[0] - .5, y1=pos[0] + .5, line=dict(color="#212529", width=3, dash=dash))
    fig.update_yaxes(autorange="reversed", title="unit i (receives)", dtick=1)
    fig.update_xaxes(title="unit j (sends)", dtick=1)
    return _base(fig, title + ("  ·  solid = selected, dotted = symmetric partner" if selected else ""), 400)


# --- the unit graph with the local-field contributions ---------------------------------------------------------------------------------------------------

def unit_graph_data(W: Sequence[Sequence[float]], s: Sequence[int], unit: int | None = None) -> dict:
    W = hm.validate_weights(W)
    s = hm.validate_bipolar(s, len(W))
    n = len(W)
    nodes = [{"unit": i + 1, "state": s[i], "x": math.cos(2 * math.pi * i / n + math.pi / 2), "y": math.sin(2 * math.pi * i / n + math.pi / 2)} for i in range(n)]
    edges = [{"i": i + 1, "j": j + 1, "weight": W[i][j], "active": unit in (i + 1, j + 1)} for i in range(n) for j in range(i + 1, n) if W[i][j] != 0]
    terms = hm.local_field_terms(W, s, unit) if unit else []
    return {"nodes": nodes, "edges": edges, "unit": unit, "terms": terms, "field": sum(t["product"] for t in terms) if unit else None}


def unit_graph_figure(W, s, unit: int | None = None, title: str = "Units and connections") -> go.Figure:
    d = unit_graph_data(W, s, unit)
    pos = {nd["unit"]: nd for nd in d["nodes"]}
    fig = go.Figure()
    for e in d["edges"]:
        a, b = pos[e["i"]], pos[e["j"]]
        fig.add_trace(go.Scatter(x=[a["x"], b["x"]], y=[a["y"], b["y"]], mode="lines", showlegend=False, hoverinfo="skip",
                                 line=dict(color=_POS if e["weight"] > 0 else _NEG, width=4 if e["active"] else 1.2, dash="solid" if e["weight"] > 0 else "dash")))
        if e["active"] or len(d["edges"]) <= 6:
            fig.add_annotation(x=(a["x"] + b["x"]) / 2, y=(a["y"] + b["y"]) / 2, text=f"{e['weight']:+.2f}", showarrow=False, bgcolor="rgba(255,255,255,.65)", font=dict(size=11, color="#212529"))
    fig.add_trace(go.Scatter(x=[p["x"] for p in d["nodes"]], y=[p["y"] for p in d["nodes"]], mode="markers+text", showlegend=False,
                             text=[f"{p['unit']}<br>{_sgn(p['state'])}" for p in d["nodes"]], textposition="middle center",
                             marker=dict(size=46, color=["#1c7ed6" if p["state"] > 0 else "#dee2e6" for p in d["nodes"]], symbol=["square" if p["unit"] == unit else "circle" for p in d["nodes"]],
                                         line=dict(width=3 if unit else 1, color="#212529")), textfont=dict(color="#212529"),
                             hovertemplate="unit %{text}<extra></extra>"))
    fig.update_xaxes(visible=False, range=[-1.5, 1.5])
    fig.update_yaxes(visible=False, range=[-1.4, 1.4], scaleanchor="x")
    cap = "  ·  solid line = positive weight, dashed = negative; square = selected unit" if unit else ""
    return _base(fig, title + cap, 360)


# --- Hopfield energy trajectory ---------------------------------------------------------------------------------------------------------------------------------

def trace_data(run: dict) -> dict:
    rows = [{"step": 0, "unit": None, "field": None, "state": run["initial"], "energy": run["energies"][0], "changed": None, "tie": None}]
    rows += [{"step": r["step"], "unit": r["unit"], "field": r["field"], "state": r["state_after"], "energy": r["energy_after"], "changed": r["changed"], "tie": r["tie"]} for r in run["steps"]]
    return {"rows": rows, "energies": [r["energy"] for r in rows]}


def trace_figure(run: dict, title: str = "Energy after each update") -> go.Figure:
    d = trace_data(run)
    xs = [r["step"] for r in d["rows"]]
    hov = ["start: " + " ".join(_sgn(v) for v in d["rows"][0]["state"])] + [
        f"step {r['step']}: unit {r['unit']}, h = {r['field']:+.3f}, {'flipped' if r['changed'] else ('held (h = 0)' if r['tie'] else 'unchanged')}<br>state " + " ".join(_sgn(v) for v in r["state"]) for r in d["rows"][1:]]
    sym = ["circle"] + ["diamond" if r["changed"] else "circle-open" for r in d["rows"][1:]]
    fig = go.Figure(go.Scatter(x=xs, y=d["energies"], mode="lines+markers", marker=dict(size=11, symbol=sym, color=_POS), line=dict(color=_POS), text=hov, hovertemplate="%{text}<br>E = %{y:.3f}<extra></extra>"))
    fig.update_xaxes(title="update number (◆ = a unit flipped, ◯ = no change)", dtick=1)
    fig.update_yaxes(title="energy E(s)")
    return _base(fig, title, 330)


def terms_data(W, s) -> dict:
    t = hm.energy_terms(W, s)
    return {"terms": t, "labels": [f"w{x['i']}{x['j']}·s{x['i']}s{x['j']}" for x in t], "values": [x["term"] for x in t], "sum": sum(x["term"] for x in t), "energy": hm.energy(W, s)}


def terms_figure(W, s, title: str = "Pairwise terms  wᵢⱼ sᵢ sⱼ") -> go.Figure:
    d = terms_data(W, s)
    fig = go.Figure(go.Bar(x=d["labels"], y=d["values"], marker_color=[_POS if v > 0 else (_NEG if v < 0 else "#adb5bd") for v in d["values"]], text=[f"{v:+.2f}" for v in d["values"]], textposition="outside"))
    fig.update_yaxes(title="term value")
    return _base(fig, f"{title}  →  sum = {d['sum']:+.2f}, E = −sum = {d['energy']:+.2f}", 330)


# --- the full state space of a small network ------------------------------------------------------------------------------------------------------------------

def state_space_data(W, patterns: Sequence[Sequence[int]] = ()) -> dict:
    rows = hm.state_table(W, patterns)
    return {"rows": rows, "n_states": len(rows), "stable": [r["state"] for r in rows if r["stable"]]}


def state_space_figure(W, patterns: Sequence[Sequence[int]] = (), selected: Sequence[int] | None = None, title: str = "Energy of every state") -> go.Figure:
    d = state_space_data(W, patterns)
    rows = sorted(d["rows"], key=lambda r: (r["energy"], r["state"]))
    labels = ["".join("+" if v > 0 else "−" for v in r["state"]) for r in rows]
    fig = go.Figure(go.Bar(x=labels, y=[r["energy"] for r in rows], marker=dict(color=[_ACC if r["stable"] else "#adb5bd" for r in rows], pattern_shape=["/" if r["stable"] else "" for r in rows],
                                                                              line=dict(width=[3 if (selected is not None and r["state"] == tuple(selected)) else 0 for r in rows], color="#212529")),
                           text=[("◆ stable " + r["kind"]).strip() if r["stable"] else "" for r in rows], textposition="outside", textangle=-60,
                           hovertemplate="state %{x}<br>E = %{y:.3f}<extra></extra>"))
    fig.update_xaxes(title="state s (sorted by energy; + = +1, − = −1)", tickangle=-60)
    fig.update_yaxes(title="energy E(s)")
    return _base(fig, title + "  ·  hatched purple = stable under the update rule", 430)


# --- failure explorer ----------------------------------------------------------------------------------------------------------------------------------------------

def endpoint_data(W, patterns: Sequence[Sequence[int]], order: Sequence[int], cues: Sequence[tuple[str, Sequence[int]]]) -> dict:
    rows = []
    for name, cue in cues:
        run = hm.settle(W, cue, order)
        rows.append({"cue": name, "initial": tuple(cue), "final": run["final"], "updates": len(run["steps"]), "flips": run["flips"], "kind": hm.classify_state(run["final"], patterns), "stable": hm.is_stable(W, run["final"])})
    counts = {k: sum(1 for r in rows if r["kind"] == k) for k in ("stored", "inverse", "other")}
    return {"rows": rows, "counts": counts}


def endpoint_figure(counts: dict, title: str = "Where the cues ended up") -> go.Figure:
    names = {"stored": "a stored pattern", "inverse": "an inverse", "other": "neither (spurious)"}
    fig = go.Figure(go.Bar(x=[names[k] for k in ("stored", "inverse", "other")], y=[counts.get(k, 0) for k in ("stored", "inverse", "other")], marker_color=[_POS, _ACC, _NEG],
                           marker_pattern_shape=["", "/", "x"], text=[counts.get(k, 0) for k in ("stored", "inverse", "other")], textposition="outside"))
    fig.update_yaxes(title="number of cues", dtick=1)
    fig.update_xaxes(title="endpoint")
    return _base(fig, title, 320)


# --- Boltzmann ------------------------------------------------------------------------------------------------------------------------------------------------------------

def distribution_data(d: dict) -> dict:
    return {"labels": list(d["labels"]), "energy": list(d["energies"]), "P": list(d["P"]), "T": d["T"], "Z": d["Z"], "sum_P": sum(d["P"])}


def distribution_figure(d: dict, selected: str | None = None, title: str | None = None) -> go.Figure:
    v = distribution_data(d)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12, subplot_titles=("Energy E(x)  (lower = favoured)", f"Exact probability P(x)  at T = {v['T']:g}"))
    fig.add_trace(go.Bar(x=v["labels"], y=v["energy"], marker_color=[_NEG if e > 0 else _POS for e in v["energy"]], text=[f"{e:+.2f}" for e in v["energy"]], textposition="outside", showlegend=False), 1, 1)
    fig.add_trace(go.Bar(x=v["labels"], y=v["P"], marker_color=[_ACC if (selected == lab) else _POS for lab in v["labels"]], text=[f"{p:.3f}" for p in v["P"]], textposition="outside", showlegend=False), 2, 1)
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=v["labels"])      # "000".."111" must not be parsed as numbers
    fig.update_xaxes(title_text="state  v₁ v₂ h", row=2, col=1)
    fig.update_yaxes(title_text="E", row=1, col=1)
    fig.update_yaxes(title_text="P", range=[0, max(v["P"]) * 1.25], row=2, col=1)
    z = "—" if v["Z"] is None else f"{v['Z']:.4f}"
    return _base(fig, title or f"Boltzmann distribution (Z = {z}; probabilities sum to {v['sum_P']:.3f})", 520)


def temperature_data(dists: dict) -> dict:
    ts = sorted(dists)
    return {"T": ts, "labels": list(dists[ts[0]]["labels"]), "P": {t: list(dists[t]["P"]) for t in ts}, "Z": {t: dists[t]["Z"] for t in ts}}


def temperature_figure(dists: dict, title: str = "The same eight states at different temperatures") -> go.Figure:
    v = temperature_data(dists)
    fig = go.Figure()
    shapes = ["", "/", "x", "."]
    for k, t in enumerate(v["T"]):
        fig.add_trace(go.Bar(x=v["labels"], y=v["P"][t], name=f"T = {t:g}", marker_pattern_shape=shapes[k % len(shapes)], hovertemplate="state %{x}: P = %{y:.4f}<extra>T = " + f"{t:g}</extra>"))
    fig.update_layout(barmode="group")
    fig.update_xaxes(title="state  v₁ v₂ h", type="category", categoryorder="array", categoryarray=v["labels"])
    fig.update_yaxes(title="exact probability P(x)")
    return _base(fig, title + "  ·  each group sums to 1", 400)


def sample_data(summary: dict) -> dict:
    labs = summary["labels"]
    return {"labels": list(labs), "exact": [summary["exact"][l] for l in labs], "freq": [summary["freq"][l] for l in labs], "counts": [summary["counts"][l] for l in labs],
            "diff": [summary["diff"][l] for l in labs], "total": summary["total"]}


def sample_figure(summary: dict, title: str | None = None) -> go.Figure:
    v = sample_data(summary)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=v["labels"], y=v["exact"], name="exact probability (calculated)", marker_pattern_shape="/"))
    fig.add_trace(go.Bar(x=v["labels"], y=v["freq"], name=f"sample frequency (n = {v['total']}, drawn)", customdata=v["counts"], hovertemplate="state %{x}: %{y:.4f} (%{customdata} of " + f"{v['total']})<extra></extra>"))
    fig.update_layout(barmode="group")
    fig.update_xaxes(title="state  v₁ v₂ h", type="category", categoryorder="array", categoryarray=v["labels"])
    fig.update_yaxes(title="probability or relative frequency")
    return _base(fig, title or "Exact probability vs finite sample", 400)


def sample_trace_data(run: dict, limit: int = 80) -> dict:
    return {"states": ["".join(map(str, s)) for s in run["samples"][:limit]], "energies": list(run["energies"][:limit]), "shown": min(limit, len(run["samples"])), "total": len(run["samples"])}


def sample_trace_figure(run: dict, limit: int = 80) -> go.Figure:
    v = sample_trace_data(run, limit)
    fig = go.Figure(go.Scatter(x=list(range(1, v["shown"] + 1)), y=v["energies"], mode="lines+markers", text=v["states"], marker=dict(size=6, color=_ACC), line=dict(width=1, color=_ACC),
                               hovertemplate="sample %{x}: state %{text}, E = %{y:.2f}<extra></extra>"))
    fig.update_xaxes(title=f"sample number (first {v['shown']} of {v['total']})")
    fig.update_yaxes(title="energy of the sampled state")
    return _base(fig, "The seeded sampler's energy trace", 300)


def cooling_figure(stages: list[dict]) -> go.Figure:
    fig = go.Figure(go.Scatter(x=[f"T = {s['T']:g}" for s in stages], y=[s["mean_energy"] for s in stages], mode="lines+markers+text", text=["".join(map(str, s["final_state"])) for s in stages],
                               textposition="top center", marker=dict(size=10, color=_ACC)))
    fig.update_yaxes(title="mean energy of sampled states")
    fig.update_xaxes(title="stage (T lowered step by step); label = last state")
    return _base(fig, "Lowering the temperature gradually  ·  an intuition, not a guaranteed optimiser", 330)


def bm_units_figure(W=bm.CANON_W, b=bm.CANON_B, units=bm.UNITS, selected: str | None = None) -> go.Figure:
    pos = {"v1": (-1.0, 0.8), "v2": (1.0, 0.8), "h": (0.0, -0.8)}
    fig = go.Figure()
    for i in range(3):
        for j in range(i + 1, 3):
            a, c = pos[units[i]], pos[units[j]]
            fig.add_trace(go.Scatter(x=[a[0], c[0]], y=[a[1], c[1]], mode="lines", showlegend=False, hoverinfo="skip", line=dict(color=_POS if W[i][j] > 0 else _NEG, width=3, dash="solid" if W[i][j] > 0 else "dash")))
            fig.add_annotation(x=(a[0] + c[0]) / 2, y=(a[1] + c[1]) / 2, text=f"w = {W[i][j]:+.1f}", showarrow=False, bgcolor="rgba(255,255,255,.7)", font=dict(color="#212529"))
    fig.add_trace(go.Scatter(x=[pos[u][0] for u in units], y=[pos[u][1] for u in units], mode="markers+text", showlegend=False, textposition="middle center", textfont=dict(color="#212529"),
                             text=[f"{u}<br>b = {b[k]:+.1f}" for k, u in enumerate(units)], marker=dict(size=70, symbol=["square", "square", "circle"], color=["#a5d8ff", "#a5d8ff", "#ffd8a8"],
                                                                                                         line=dict(width=[4 if u == selected else 2 for u in units], color="#212529"))))
    fig.update_xaxes(visible=False, range=[-1.7, 1.7])
    fig.update_yaxes(visible=False, range=[-1.3, 1.3])
    return _base(fig, "Two visible units (squares) and one hidden unit (circle)  ·  dashed = negative weight", 340)
