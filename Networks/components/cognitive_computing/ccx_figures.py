"""Plotly figure builders for the Concepts atlas and the Sandbox tools. Every figure has a title, labelled axes with units and a legend where there is more than one series; `alt_text` returns a plain-text description
so no learning outcome depends on colour or on the graph alone. Pure functions of their data (no Streamlit, no storage)."""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from components.cognitive_computing import ccx_sandbox_models as SM

_LAYOUT = dict(margin=dict(l=50, r=20, t=50, b=50), height=340, legend=dict(orientation="h", y=-0.28), template="plotly_dark")


def _base(title: str, xlabel: str, ylabel: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(title=title, xaxis_title=xlabel, yaxis_title=ylabel, **_LAYOUT)
    return fig


def line(title: str, xlabel: str, ylabel: str, x: list, series: dict[str, list]) -> go.Figure:
    fig = _base(title, xlabel, ylabel)
    for i, (name, ys) in enumerate(series.items()):
        fig.add_trace(go.Scatter(x=x, y=ys, mode="lines+markers", name=name, line=dict(dash=["solid", "dash", "dot"][i % 3]), connectgaps=False))
    return fig


def bar(title: str, xlabel: str, ylabel: str, x: list, y: list) -> go.Figure:
    fig = _base(title, xlabel, ylabel)
    fig.add_trace(go.Bar(x=x, y=y, text=[f"{v:.4g}" for v in y], textposition="outside", name=ylabel))
    fig.update_layout(showlegend=False)
    return fig


def flow(title: str, nodes: list[str]) -> go.Figure:
    fig = _base(title, "", "")
    n = len(nodes)
    xs = [i / max(n - 1, 1) for i in range(n)] if n > 1 else [0.5]
    fig.add_trace(go.Scatter(x=xs, y=[0] * n, mode="markers+text", text=nodes, textposition="top center", marker=dict(size=22, symbol="square"), showlegend=False))
    for a, b in zip(xs, xs[1:]):
        fig.add_annotation(x=b, y=0, ax=a, ay=0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowwidth=2)
    fig.update_xaxes(visible=False, range=[-0.15, 1.15]); fig.update_yaxes(visible=False, range=[-1, 1])
    fig.update_layout(height=220)
    return fig


def raster(title: str, window: int, trains: dict[str, list[int]]) -> go.Figure:
    fig = _base(title, "time step", "spike train")
    for k, (name, s) in enumerate(trains.items()):
        fig.add_trace(go.Scatter(x=s, y=[k] * len(s), mode="markers", marker=dict(symbol="line-ns-open", size=18, line=dict(width=3)), name=name))
    fig.update_xaxes(range=[0, window + 1]); fig.update_yaxes(tickvals=list(range(len(trains))), ticktext=list(trains), range=[-0.6, len(trains) - 0.4])
    return fig


def heat(title: str, grid: list[list[float]]) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=grid, text=[[str(v) for v in r] for r in grid], texttemplate="%{text}", colorscale="Viridis", showscale=True, colorbar=dict(title="pixel value")))
    fig.update_layout(title=title, xaxis_title="column", yaxis_title="row", yaxis_autorange="reversed", **{k: v for k, v in _LAYOUT.items() if k != "legend"})
    return fig


# ------------------------------------------------------------------------------------------------------------------------------------------------ model figures
def threshold_figure(r: dict[str, Any]) -> go.Figure:
    fig = _base("Temperature record, threshold and alarms (synthetic)", "reading index", "temperature (deg C)")
    a, b = r["fault_window"]
    fig.add_vrect(x0=a - 0.5, x1=b + 0.5, fillcolor="orange", opacity=0.18, line_width=0, annotation_text="true fault", annotation_position="top left")
    fig.add_trace(go.Scatter(x=list(range(len(r["series"]))), y=r["series"], mode="lines+markers", name="reading"))
    fig.add_hline(y=r["threshold"], line_dash="dash", annotation_text=f"threshold {r['threshold']:g}")
    fig.add_trace(go.Scatter(x=r["alarms"], y=[r["series"][i] for i in r["alarms"]], mode="markers", marker=dict(symbol="x", size=13, line=dict(width=2)), name="alarm"))
    return fig


def hopfield_figure(r: dict[str, Any]) -> go.Figure:
    fig = _base("Energy after each sweep", "sweep (0 = the cue)", "energy E (dimensionless)")
    fig.add_trace(go.Scatter(x=[t["sweep"] for t in r["trace"]], y=[t["energy"] for t in r["trace"]], mode="lines+markers", name="E of the state"))
    fig.add_hline(y=r["e_target"], line_dash="dot", annotation_text=f"stored pattern {r['target']}: E = {r['e_target']:g}")
    return fig


def gradient_figure(rs: dict[str, dict[str, Any]]) -> go.Figure:
    fig = _base("Loss at each step", "step t", "loss L(theta) (log scale)")
    for name, r in rs.items():
        fig.add_trace(go.Scatter(x=[x["t"] for x in r["rows"]], y=[max(x["loss"], 1e-12) for x in r["rows"]], mode="lines+markers", name=name))
    fig.update_yaxes(type="log")
    return fig


def theta_figure(r: dict[str, Any]) -> go.Figure:
    fig = _base("Parameter theta at each step", "step t", "theta")
    fig.add_trace(go.Scatter(x=[x["t"] for x in r["rows"]], y=[x["theta"] for x in r["rows"]], mode="lines+markers", name="theta_t"))
    fig.add_hline(y=r["c"], line_dash="dash", annotation_text=f"minimum c = {r['c']:g}")
    return fig


def recurrent_figure(rs: dict[str, dict[str, Any]]) -> go.Figure:
    fig = _base("Hidden state after an input of 1 at step 1", "step t", "h_t")
    for name, r in rs.items():
        fig.add_trace(go.Scatter(x=list(range(len(r["h"]))), y=r["h"], mode="lines+markers", name=name))
    return fig


def cumulative_product_figure(r: dict[str, Any]) -> go.Figure:
    fig = _base("Sensitivity of the last state to the first (|product of factors|)", "steps multiplied", "|dh_t / dh_1| (log scale)")
    prod, ys, xs = 1.0, [], []
    for k, f in enumerate(r["factors"], start=1):
        prod *= f; xs.append(k); ys.append(max(abs(prod), 1e-300))
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines+markers", name="|product|"))
    fig.add_hline(y=1.0, line_dash="dot", annotation_text="1 = signal preserved")
    fig.update_yaxes(type="log")
    return fig


def lif_figure(r: dict[str, Any]) -> go.Figure:
    fig = _base("Membrane voltage and spikes (normalised units)", "step t", "voltage v")
    fig.add_trace(go.Scatter(x=list(range(1, len(r["voltage"]) + 1)), y=r["voltage"], mode="lines+markers", name="v after the step"))
    fig.add_hline(y=r["v_th"], line_dash="dash", annotation_text=f"threshold {r['v_th']:g}")
    fig.add_hline(y=r["asymptote"], line_dash="dot", annotation_text=f"input I = {r['asymptote']:g}", annotation_position="bottom right")
    fig.add_trace(go.Scatter(x=r["spikes"], y=[r["voltage"][t - 1] for t in r["spikes"]], mode="markers", marker=dict(symbol="star", size=14), name="spike (voltage before reset)"))
    return fig


def fusion_figure(r: dict[str, Any]) -> go.Figure:
    labels, vals, seen = ["prior"], [r["prior"]], set()
    for s in r["steps"]:
        labels.append("+ " + s["item"] + (" (counted again)" if s["item"] in seen else "")); seen.add(s["item"])
        vals.append(s["odds_after"] / (1 + s["odds_after"]))
    fig = bar("Probability of a fault as evidence is added", "evidence added in order", "P(fault)", labels, vals)
    fig.add_hline(y=r["decision_threshold"], line_dash="dash", annotation_text=f"act if P >= {r['decision_threshold']:.3g}")
    fig.update_yaxes(range=[0, 1])
    return fig


def boltzmann_figure(energies: list[float], result: dict[float, list[float]]) -> go.Figure:
    fig = _base("Probability of each state at different temperatures", "state (energy)", "P(state)")
    for T, P in result.items():
        fig.add_trace(go.Bar(x=[f"state {i} (E = {e:g})" for i, e in enumerate(energies)], y=P, name=f"T = {T:g}"))
    fig.update_layout(barmode="group")
    return fig


# ------------------------------------------------------------------------------------------------------------------------------------------------ dispatch and text alternatives
def model_figures(model: str) -> list[tuple[go.Figure, str]]:
    """(figure, plain-text description) pairs for the default scenario of a model, used by the Concepts page."""
    if model == "threshold":
        r = SM.decision_threshold(35.0, 1)
        return [(threshold_figure(r), f"At threshold 35 the rule alarms at readings {r['alarms']}: {r['tp']} inside the fault window 8-13, {r['fp']} outside it; {r['fn']} fault readings are missed; detection delay {r['delay']} readings.")]
    if model == "hopfield":
        r = SM.hopfield_recall(["A", "B"], "A", [0])
        return [(hopfield_figure(r), f"The cue has energy {r['trace'][0]['energy']:g}; after {r['sweeps']} sweeps the state has energy {r['trace'][-1]['energy']:g}, equal to the stored pattern's, and never rose in between.")]
    if model == "gradient":
        rs = {f"eta = {e:g}": SM.gradient_descent(e, steps=12) for e in (0.1, 0.75, 1.2)}
        return [(gradient_figure(rs), "eta = 0.1 shrinks the loss steadily; eta = 0.75 overshoots but still shrinks; eta = 1.2 exceeds 2/a = 1 and the loss grows every step.")]
    if model == "recurrent":
        rs = {f"w = {w:g}": SM.recurrent_gradient(w, 1.0, 10) for w in (0.5, 1.0)}
        return [(recurrent_figure(rs), "With w = 0.5 the hidden state decays quickly after the input; with w = 1.0 it decays more slowly because tanh saturates less."),
                (cumulative_product_figure(SM.recurrent_gradient(0.5, 1.0, 10)), "For w = 0.5 the product of per-step factors shrinks by orders of magnitude: the first input has almost no influence on the last state.")]
    if model == "lif":
        r = SM.lif_neuron(0.9, 0.6, 1.0, 40)
        return [(lif_figure(r), f"With leak 0.9, threshold 0.6 and input 1 the voltage climbs towards 1 and crosses 0.6 at step {r['first_spike']}; spikes occur at {r['spikes']}.")]
    if model == "fusion":
        r = SM.evidence_fusion(0.05, ["vibration", "heat", "report"])
        return [(fusion_figure(r), f"Starting from 0.05, each independent piece of evidence multiplies the odds; after all three the probability is {r['posterior']:.3f}, above the action threshold {r['decision_threshold']:.2f}.")]
    if model == "boltzmann":
        E = [0.0, 1.0, 2.0]; res = {}
        import math as _m
        for T in (0.5, 1.0, 4.0):
            q = [_m.exp(-e / T) for e in E]; Z = sum(q); res[T] = [x / Z for x in q]
        return [(boltzmann_figure(E, res), "At T = 0.5 almost all probability sits on the lowest-energy state; at T = 4 the three states are close to equally likely.")]
    raise KeyError(model)


def figure_from_spec(spec: dict[str, Any]) -> go.Figure:
    k = spec["kind"]
    if k == "line":
        return line(spec["title"], spec["xlabel"], spec["ylabel"], spec["x"], spec["series"])
    if k == "bar":
        return bar(spec["title"], spec["xlabel"], spec["ylabel"], spec["x"], spec["y"])
    if k == "flow":
        return flow(spec["title"], spec["nodes"])
    if k == "raster":
        return raster(spec["title"], spec["window"], spec["trains"])
    if k == "heat":
        return heat(spec["title"], spec["grid"])
    raise KeyError(k)


def alt_text(spec: dict[str, Any]) -> str:
    k = spec["kind"]
    if k in ("line", "bar"):
        if k == "bar":
            return "; ".join(f"{x}: {v:.4g}" for x, v in zip(spec["x"], spec["y"])) + "."
        return " ".join(f"{name}: " + ", ".join(f"{x}: {('n/a' if v is None else format(v, '.4g'))}" for x, v in zip(spec["x"], ys)) + "." for name, ys in spec["series"].items())
    if k == "flow":
        return spec.get("caption", " -> ".join(spec["nodes"]))
    if k == "raster":
        return " ".join(f"{n}: spikes at {s}." for n, s in spec["trains"].items())
    if k == "heat":
        return "Grid rows: " + "; ".join(str(r) for r in spec["grid"]) + "."
    return ""
