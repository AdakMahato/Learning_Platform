"""Arc 3 figure factories (pure Plotly; no Streamlit). Every figure has a `*_data` twin returning the numbers it draws, so tests assert on the
data (compared with the engine and the independent oracle) rather than on pixels. Meaning never rests on colour alone: symbols carry text
labels, cells carry their values as text, and divergence/boundary markers have labels. Step labels are categorical so "1","2" are never
parsed as numbers."""

from __future__ import annotations

import math
from typing import Sequence

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M

_A, _B, _ACC, _GREY = "#0b7285", "#c2410c", "#5f3dc4", "#868e96"
_SYMBOL_SHAPE = {1: "triangle-up", 0: "square", -1: "triangle-down"}


def _base(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(title=dict(text=title, font=dict(size=15)), height=height, margin=dict(l=55, r=20, t=60, b=50), font=dict(size=12),
                      legend=dict(orientation="h", y=-0.22))
    return fig


def _cat(fig: go.Figure, labels: Sequence[str], **kw) -> None:
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=list(labels), **kw)


def step_labels(n: int) -> list[str]:
    return [str(i) for i in range(1, n + 1)]


# --- sequence timeline / event ribbon ------------------------------------------------------------------------------------------------------------------

def timeline_data(seq: Sequence[int], selected: int | None = None, times: Sequence[str] | None = None, boundary_after: int | None = None) -> dict:
    s = M.validate_sequence(seq)
    return {"steps": step_labels(len(s)), "symbols": [S.LABEL[x] for x in s], "values": list(s), "times": list(times) if times else None, "selected": selected,
            "boundary_after": boundary_after, "current": S.LABEL[s[selected - 1]] if selected else None}


def timeline_figure(seq: Sequence[int], title: str, selected: int | None = None, times: Sequence[str] | None = None, boundary_after: int | None = None) -> go.Figure:
    d = timeline_data(seq, selected, times, boundary_after)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d["steps"], y=d["values"], mode="lines+markers+text", text=d["symbols"], textposition="top center", line=dict(color=_GREY, width=1, dash="dot"),
                             marker=dict(size=[20 if (selected and i + 1 == selected) else 13 for i in range(len(d["steps"]))], color=[_ACC if (selected and i + 1 == selected) else _A for i in range(len(d["steps"]))],
                                         symbol=[_SYMBOL_SHAPE[v] for v in d["values"]], line=dict(width=2, color="white")),
                             hovertemplate="step %{x}: %{text} (x = %{y})<extra></extra>", name="input symbol"))
    if selected:
        fig.add_vrect(x0=selected - 1.5, x1=selected - 0.5, fillcolor=_ACC, opacity=0.10, line_width=0)
    if boundary_after:
        fig.add_vline(x=boundary_after - 0.5, line=dict(color=_B, width=2, dash="dash"), annotation_text="sequence boundary", annotation_position="top")
    _cat(fig, d["steps"], title="time step" + ("  (" + " · ".join(times) + ")" if times else ""))
    fig.update_yaxes(title="encoded input x", tickvals=[-1, 0, 1], ticktext=["FALL −1", "FLAT 0", "RISE +1"], range=[-1.6, 1.8])
    return _base(fig, title, 300)


# --- recurrent node-link diagram -------------------------------------------------------------------------------------------------------------------------

def network_data(model: dict, selected_step: dict | None = None, recurrent: bool = True) -> dict:
    m = M.as_vector_model(model)
    nodes = ([{"id": f"x{i + 1}", "layer": "input", "index": i + 1} for i in range(m["d_x"])] + [{"id": f"h{i + 1}", "layer": "hidden", "index": i + 1} for i in range(m["d_h"])]
             + [{"id": f"y{i + 1}", "layer": "output", "index": i + 1} for i in range(m["d_y"])])
    edges = ([{"kind": "input→hidden", "from": f"x{j + 1}", "to": f"h{i + 1}", "weight": m["Wx"][i][j]} for i in range(m["d_h"]) for j in range(m["d_x"])]
             + [{"kind": "recurrent (previous h → h)", "from": f"h{j + 1}", "to": f"h{i + 1}", "weight": m["Wh"][i][j]} for i in range(m["d_h"]) for j in range(m["d_h"]) if recurrent]
             + [{"kind": "hidden→output", "from": f"h{j + 1}", "to": f"y{i + 1}", "weight": m["Wy"][i][j]} for i in range(m["d_y"]) for j in range(m["d_h"])])
    return {"model_id": m["id"], "dims": (m["d_x"], m["d_h"], m["d_y"]), "nodes": nodes, "edges": edges, "step": selected_step}


def _pos(layer: str, idx: int, n: int) -> tuple[float, float]:
    x = {"input": 0.0, "hidden": 1.0, "output": 2.0}[layer]
    return x, (n - 1) / 2 - (idx - 1)


def network_figure(model: dict, title: str, selected_step: dict | None = None, recurrent: bool = True) -> go.Figure:
    d = network_data(model, selected_step, recurrent)
    n_h = d["dims"][1]
    fig = go.Figure()
    pos = {}
    for nd in d["nodes"]:
        n = {"input": d["dims"][0], "hidden": d["dims"][1], "output": d["dims"][2]}[nd["layer"]]
        pos[nd["id"]] = _pos(nd["layer"], nd["index"], max(n, 1))
    for e in d["edges"]:
        x0, y0 = pos[e["from"]]
        x1, y1 = pos[e["to"]]
        if e["from"].startswith("h") and e["to"].startswith("h"):
            if e["from"] == e["to"]:                                              # a visible loop above the unit
                fig.add_annotation(x=x1 + 0.06, y=y1 + 0.17, ax=x0 - 0.06, ay=y0 + 0.17, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=2, arrowcolor=_B)
                fig.add_annotation(x=x0, y=y0 + 0.36, text=f"w_h {e['weight']:+.2f}", showarrow=False, font=dict(color=_B))
            else:
                off = 0.18 if y1 < y0 else -0.18
                fig.add_annotation(x=x1 - 0.06, y=y1 + off * 0.3, ax=x0 + 0.06, ay=y0 - off * 0.3, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=1.5, arrowcolor=_B)
                fig.add_annotation(x=x0 + 0.02, y=(y0 + y1) / 2 + (0.1 if y1 < y0 else -0.1), text=f"{e['weight']:+.2f}", showarrow=False, font=dict(color=_B, size=11))
        else:
            fig.add_annotation(x=x1 - 0.1, y=y1, ax=x0 + 0.1, ay=y0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=1.5, arrowcolor=_A)
            fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2 + 0.07, text=f"{e['weight']:+.2f}", showarrow=False, font=dict(color=_A, size=11))
    labels = []
    for nd in d["nodes"]:
        label = {"input": "x", "hidden": "h", "output": "y"}[nd["layer"]]
        txt = f"{label}{nd['index']}"
        st = selected_step
        if st:
            v = {"input": st["x"], "hidden": st["h"], "output": st["y"]}[nd["layer"]][nd["index"] - 1]
            txt += f"<br>{v:+.3f}"
        labels.append(txt)
    fig.add_trace(go.Scatter(x=[pos[n["id"]][0] for n in d["nodes"]], y=[pos[n["id"]][1] for n in d["nodes"]], mode="markers+text", text=labels, textposition="middle center",
                             marker=dict(size=46, color="white", line=dict(width=2, color=_ACC)), hoverinfo="text", showlegend=False))
    fig.update_xaxes(visible=False, range=[-0.5, 2.5])
    fig.update_yaxes(visible=False, range=[-(n_h) / 2 - 0.7, n_h / 2 + 0.9])
    fig.add_annotation(x=0.0, y=-(n_h) / 2 - 0.5, text="input layer", showarrow=False)
    fig.add_annotation(x=1.0, y=-(n_h) / 2 - 0.5, text="hidden layer (orange arrows = recurrent, from the previous step)", showarrow=False)
    fig.add_annotation(x=2.0, y=-(n_h) / 2 - 0.5, text="output", showarrow=False)
    return _base(fig, title, 380)


# --- number flow (one step) --------------------------------------------------------------------------------------------------------------------------------

def flow_data(step: dict, unit: int = 0) -> dict:
    """The terms of one update for a hidden unit, in computation order (all engine values)."""
    return {"t": step.get("t"), "x": step["x"][unit] if len(step["x"]) > unit else step["x"][0], "h_prev": step["h_prev"][unit], "input_term": step["input_term"][unit],
            "recurrent_term": step["recurrent_term"][unit], "bias": step["bias"][unit], "z": step["z"][unit], "h": step["h"][unit],
            "o": step["o"][0], "y": step["y"][0]}


def flow_figure(step: dict, title: str, unit: int = 0, upto: int = 9) -> go.Figure:
    f = flow_data(step, unit)
    names = ["input contribution", "recurrent contribution", "bias", "z (sum)"]
    vals = [f["input_term"], f["recurrent_term"], f["bias"], f["z"]][: max(0, min(upto, 4))]
    fig = go.Figure(go.Waterfall(x=names[: len(vals)], y=vals, measure=["relative", "relative", "relative", "total"][: len(vals)], text=[f"{v:+.4f}" for v in vals], textposition="outside",
                                 connector=dict(line=dict(color=_GREY)), increasing=dict(marker=dict(color=_A)), decreasing=dict(marker=dict(color=_B)), totals=dict(marker=dict(color=_ACC))))
    after = []
    if upto >= 5:
        after.append(f"h = tanh(z) = {f['h']:+.4f}")
    if upto >= 6:
        after.append(f"o = {f['o']:+.4f}")
    if upto >= 7:
        after.append(f"y = sigmoid(o) = {f['y']:.4f}")
    if after:
        fig.add_annotation(xref="paper", yref="paper", x=1.0, y=1.12, xanchor="right", text="   ·   ".join(after), showarrow=False)
    fig.update_yaxes(title="value")
    _cat(fig, names[: len(vals)], title=f"step {f['t']}: x = {f['x']:+.0f}, previous state h = {f['h_prev']:+.4f}")
    return _base(fig, title, 380)


# --- timestep lanes --------------------------------------------------------------------------------------------------------------------------------------------

LANES = ("x_t", "h_(t−1)", "z_t", "h_t", "y_t")


def lanes_data(trace: dict, selected: int | None = None) -> dict:
    steps = trace["steps"]
    cols = step_labels(len(steps))
    rows = {"x_t": [f"{s['x'][0]:+.0f}" for s in steps], "h_(t−1)": [f"{s['h_prev'][0]:+.4f}" for s in steps], "z_t": [f"{s['z'][0]:+.4f}" for s in steps],
            "h_t": [f"{s['h'][0]:+.4f}" for s in steps], "y_t": [f"{s['y'][0]:.4f}" for s in steps]}
    return {"columns": cols, "rows": rows, "selected": selected, "handoff": [(i, i + 1) for i in range(1, len(steps))]}


def lanes_figure(trace: dict, title: str, selected: int | None = None) -> go.Figure:
    d = lanes_data(trace, selected)
    fig = go.Figure()
    xs, ys, tx = [], [], []
    for lane in LANES:
        for c, v in zip(d["columns"], d["rows"][lane]):
            xs.append(c)
            ys.append(lane)
            tx.append(v)
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="text", text=tx, textfont=dict(size=13), hoverinfo="skip", showlegend=False))
    if selected:
        fig.add_vrect(x0=selected - 1.5, x1=selected - 0.5, fillcolor=_ACC, opacity=0.12, line_width=0)
    for a, b in d["handoff"]:                                                         # h_t of step a becomes h_(t-1) of step b
        fig.add_annotation(x=str(b), y="h_(t−1)", ax=str(a), ay="h_t", xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowcolor=_B, arrowwidth=2)
    _cat(fig, d["columns"], title="time step", side="top")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=list(LANES), autorange="reversed", title="")
    return _base(fig, title + "  ·  orange arrows: the h computed at step t becomes the carried state at step t+1", 330)


# --- order comparison (side by side) ---------------------------------------------------------------------------------------------------------------------------

def comparison_data(cmp: dict) -> dict:
    a, b = cmp["a"], cmp["b"]
    n = len(a["steps"])
    return {"steps": step_labels(n), "seq_a": [S.LABEL[x] for x in a["sequence"]], "seq_b": [S.LABEL[x] for x in b["sequence"]],
            "h_a": [s["h"][0] for s in a["steps"]], "h_b": [s["h"][0] for s in b["steps"]], "y_a": [s["y"][0] for s in a["steps"]], "y_b": [s["y"][0] for s in b["steps"]],
            "dh": list(cmp["dh"]), "dy": list(cmp["dy"]), "first_state_difference": cmp["first_state_difference"], "first_input_difference": cmp["first_input_difference"]}


def comparison_figure(cmp: dict, title: str, name_a: str = "sequence A", name_b: str = "sequence B") -> go.Figure:
    d = comparison_data(cmp)
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.09, row_heights=[0.4, 0.3, 0.3],
                        subplot_titles=("hidden state h_t", "output score y_t (illustrative, not a probability)", "|h_t(A) − h_t(B)|  ·  difference per step"))
    la = [f"{s}" for s in d["seq_a"]]
    lb = [f"{s}" for s in d["seq_b"]]
    for row, (ka, kb) in enumerate((("h_a", "h_b"), ("y_a", "y_b")), start=1):
        fig.add_trace(go.Scatter(x=d["steps"], y=d[ka], mode="lines+markers+text", text=la, textposition="top center", name=f"{name_a}", legendgroup="a", showlegend=row == 1, line=dict(color=_A), marker=dict(symbol="circle", size=9)), row=row, col=1)
        fig.add_trace(go.Scatter(x=d["steps"], y=d[kb], mode="lines+markers+text", text=lb, textposition="bottom center", name=f"{name_b}", legendgroup="b", showlegend=row == 1, line=dict(color=_B, dash="dash"), marker=dict(symbol="diamond", size=9)), row=row, col=1)
    fig.add_trace(go.Bar(x=d["steps"], y=d["dh"], text=[f"{v:.3f}" for v in d["dh"]], textposition="outside", marker=dict(color=_ACC), name="|Δh|", showlegend=False), row=3, col=1)
    if d["first_state_difference"]:
        fig.add_vline(x=d["first_state_difference"] - 1, line=dict(color=_ACC, dash="dot"), annotation_text=f"first state difference: step {d['first_state_difference']}", annotation_position="top left")   # category k sits at index k-1
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=d["steps"])
    fig.update_xaxes(title="time step", row=3, col=1)
    return _base(fig, title, 640)


# --- hidden-state heatmap ---------------------------------------------------------------------------------------------------------------------------------------

def heatmap_data(trace: dict, selected: tuple[int, int] | None = None) -> dict:
    steps = trace["steps"]
    n_h = len(steps[0]["h"])
    z = [[s["h"][u] for s in steps] for u in range(n_h)]                       # [unit][time]
    return {"x": [f"{t}: {S.LABEL[s['symbol']]}" for t, s in enumerate(steps, start=1)], "y": [f"unit {u + 1}" for u in range(n_h)], "z": z,
            "text": [[f"{v:+.3f}" for v in row] for row in z], "selected": selected, "time_unit": [[steps[t]["h"][u] for u in range(n_h)] for t in range(len(steps))]}


def heatmap_figure(trace: dict, title: str, selected: tuple[int, int] | None = None) -> go.Figure:
    d = heatmap_data(trace, selected)
    fig = go.Figure(go.Heatmap(z=d["z"], x=d["x"], y=d["y"], text=d["text"], texttemplate="%{text}", zmin=-1, zmax=1, colorscale="RdBu", reversescale=True, xgap=2, ygap=2,
                               colorbar=dict(title="h"), hovertemplate="%{y}, step %{x}: %{text}<extra></extra>"))
    if selected:
        t, u = selected
        fig.add_shape(type="rect", xref="x", yref="y", x0=t - 1.5, x1=t - 0.5, y0=u - 1.5, y1=u - 0.5, line=dict(color=_ACC, width=3))
    fig.update_xaxes(title="time step and input symbol", type="category", categoryorder="array", categoryarray=d["x"])
    fig.update_yaxes(title="hidden unit", type="category", categoryorder="array", categoryarray=d["y"], autorange="reversed")
    return _base(fig, title, 260 + 40 * len(d["y"]))


def linked_data(trace: dict) -> dict:
    steps = trace["steps"]
    return {"steps": step_labels(len(steps)), "x": [s["x"][0] for s in steps], "h": [list(s["h"]) for s in steps], "y": [s["y"][0] for s in steps], "run_id": f"{trace['model_id']}:{'.'.join(str(v) for v in trace['sequence'])}"}


def linked_figure(trace: dict, title: str, selected: int | None = None) -> go.Figure:
    d = linked_data(trace)
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.08, subplot_titles=("raw input x_t", "hidden state h_t (each unit)", "output score y_t"))
    fig.add_trace(go.Bar(x=d["steps"], y=d["x"], text=[S.LABEL[int(v)] for v in d["x"]], textposition="outside", marker=dict(color=_GREY), name="x_t"), row=1, col=1)
    for u in range(len(d["h"][0])):
        fig.add_trace(go.Scatter(x=d["steps"], y=[r[u] for r in d["h"]], mode="lines+markers", name=f"unit {u + 1}", marker=dict(symbol=["circle", "diamond", "square", "x"][u % 4], size=9)), row=2, col=1)
    fig.add_trace(go.Scatter(x=d["steps"], y=d["y"], mode="lines+markers+text", text=[f"{v:.3f}" for v in d["y"]], textposition="top center", name="y_t", line=dict(color=_ACC)), row=3, col=1)
    if selected:
        fig.add_vrect(x0=selected - 1.5, x1=selected - 0.5, fillcolor=_ACC, opacity=0.10, line_width=0)
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=d["steps"])
    fig.update_xaxes(title="time step", row=3, col=1)
    return _base(fig, f"{title}  ·  run {d['run_id']}", 600)


# --- recurrence probe, sensitivity, tanh curve ---------------------------------------------------------------------------------------------------------

def probe_data(w_values: Sequence[float], h0: float = S.PROBE_H0, steps: int = S.PROBE_STEPS) -> dict:
    return {"t": list(range(steps + 1)), "w": list(w_values), "h": {w: M.probe(w, h0, steps) for w in w_values}}


def probe_figure(w_values: Sequence[float], title: str, h0: float = S.PROBE_H0, steps: int = S.PROBE_STEPS) -> go.Figure:
    d = probe_data(w_values, h0, steps)
    fig = go.Figure()
    for k, w in enumerate(d["w"]):
        fig.add_trace(go.Scatter(x=d["t"], y=d["h"][w], mode="lines+markers", name=f"w_h = {w:g}", marker=dict(symbol=["circle", "square", "diamond", "triangle-up", "x", "cross"][k % 6], size=8)))
    fig.update_xaxes(title="time step t (zero input, zero bias)", dtick=1)
    fig.update_yaxes(title="hidden state h_t", range=[-0.05, 1.0])
    return _base(fig, title, 360)


def sensitivity_data(w_values: Sequence[float], h0_a: float = S.PROBE_H0, h0_b: float = S.PROBE_H0_NEAR, steps: int = S.PROBE_STEPS) -> dict:
    return {"t": list(range(steps + 1)), "diff": {w: M.probe_sensitivity(w, h0_a, h0_b, steps)["diff"] for w in w_values}}


def sensitivity_figure(w_values: Sequence[float], title: str, h0_a: float = S.PROBE_H0, h0_b: float = S.PROBE_H0_NEAR, steps: int = S.PROBE_STEPS) -> go.Figure:
    d = sensitivity_data(w_values, h0_a, h0_b, steps)
    fig = go.Figure()
    for k, w in enumerate(w_values):
        fig.add_trace(go.Scatter(x=d["t"], y=d["diff"][w], mode="lines+markers", name=f"w_h = {w:g}", marker=dict(symbol=["circle", "square", "diamond", "triangle-up", "x", "cross"][k % 6], size=8)))
    fig.update_xaxes(title="time step t", dtick=1)
    fig.update_yaxes(title=f"|h_t from {h0_a:g} − h_t from {h0_b:g}|", rangemode="tozero")
    return _base(fig, title, 340)


def tanh_data(points: Sequence[float]) -> dict:
    zs = [i / 20 for i in range(-80, 81)]
    return {"z": zs, "tanh": [math.tanh(z) for z in zs], "points": [(z, math.tanh(z), M.tanh_slope(z)) for z in points]}


def tanh_figure(points: Sequence[float], title: str) -> go.Figure:
    d = tanh_data(points)
    fig = go.Figure(go.Scatter(x=d["z"], y=d["tanh"], mode="lines", name="tanh(z)", line=dict(color=_GREY)))
    fig.add_trace(go.Scatter(x=[p[0] for p in d["points"]], y=[p[1] for p in d["points"]], mode="markers+text", name="operating points", marker=dict(size=11, color=_B, symbol="diamond"),
                             text=[f"slope {p[2]:.2f}" for p in d["points"]], textposition="bottom right"))
    fig.update_xaxes(title="pre-activation z")
    fig.update_yaxes(title="tanh(z)")
    return _base(fig, title, 330)


# --- reset / carry boundary -----------------------------------------------------------------------------------------------------------------------------------------

def boundary_data(reset: dict, carry: dict | None = None) -> dict:
    """Concatenated timeline: A's steps then B's steps. 'carry' (optional) is the second run of B starting from A's final state."""
    n_a, n_b = len(reset["a"]["steps"]), len(reset["b"]["steps"])
    labels = [f"A{i}" for i in range(1, n_a + 1)] + [f"B{i}" for i in range(1, n_b + 1)]
    out = {"labels": labels, "boundary_after": n_a, "reset_h": [s["h"][0] for s in reset["a"]["steps"]] + [s["h"][0] for s in reset["b"]["steps"]],
           "reset_y": [s["y"][0] for s in reset["a"]["steps"]] + [s["y"][0] for s in reset["b"]["steps"]], "carry_h": None, "carry_y": None, "handoff": None}
    if carry is not None:
        out["carry_h"] = [s["h"][0] for s in carry["a"]["steps"]] + [s["h"][0] for s in carry["b"]["steps"]]
        out["carry_y"] = [s["y"][0] for s in carry["a"]["steps"]] + [s["y"][0] for s in carry["b"]["steps"]]
        out["handoff"] = carry["handoff"][0]
    return out


def boundary_figure(reset: dict, carry: dict | None, title: str, show_carry_label: str = "carry (diagnostic)") -> go.Figure:
    d = boundary_data(reset, carry)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12, subplot_titles=("hidden state h_t", "output score y_t"))
    for row, key in ((1, "h"), (2, "y")):
        fig.add_trace(go.Scatter(x=d["labels"], y=d[f"reset_{key}"], mode="lines+markers", name="reset at the boundary", line=dict(color=_A), marker=dict(symbol="circle", size=8), showlegend=row == 1), row=row, col=1)
        if d[f"carry_{key}"] is not None:
            fig.add_trace(go.Scatter(x=d["labels"], y=d[f"carry_{key}"], mode="lines+markers", name=show_carry_label, line=dict(color=_B, dash="dash"), marker=dict(symbol="diamond", size=8), showlegend=row == 1), row=row, col=1)
    fig.add_vline(x=d["boundary_after"] - 0.5, line=dict(color=_GREY, width=3))
    fig.add_annotation(x=d["boundary_after"] - 0.5, y=0.0, yanchor="bottom", xref="x", yref="paper", text="◄ A | sequence boundary | B ►", showarrow=False, bgcolor="rgba(128,128,128,0.35)", font=dict(size=12))
    if d["handoff"] is not None:
        fig.add_annotation(x=d["labels"][d["boundary_after"]], y=d["handoff"], text=f"state handed over: {d['handoff']:+.3f}", showarrow=True, arrowhead=3, arrowcolor=_B, row=1, col=1)
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=d["labels"])
    return _base(fig, title, 520)
