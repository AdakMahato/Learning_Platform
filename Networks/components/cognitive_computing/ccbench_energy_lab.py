"""Lab bench component `ccbench_energy_lab` (view `cost`): the normalized energy proxy. The approved baseline stays fixed and visible; the learner varies sensitivity parameters and sees the costs, the winner
and the break-even event costs change. Everything is labelled as estimated normalized energy units, never joules. A thin dispatcher over the shared stage page."""

from __future__ import annotations

from dataclasses import replace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccbench_energy as N
from components.cognitive_computing.ccbench_common import make_lab

SWEEPS = {"Cost of a synaptic event (EU)": ("e_event", 0.05, 3.0), "Cost of an 8-bit multiply-accumulate (EU)": ("e_mac8", 0.05, 1.0), "Spikes per inference": ("spikes", 0, 128), "Pruned fraction": ("pruned_fraction", 0.0, 0.9)}
COLORS = {"dense_32": "#1f77b4", "dense_8bit": "#2ca02c", "pruned": "#9467bd", "spiking": "#d62728"}
DASH = {"dense_32": "solid", "dense_8bit": "dash", "pruned": "dot", "spiking": "dashdot"}
SYMBOL = {"dense_32": "circle", "dense_8bit": "square", "pruned": "triangle-up", "spiking": "diamond"}


def _reset(ctx) -> None:
    def cb():
        st.session_state[ctx.k("e_mac8")] = N.BASELINE.e_mac8
        st.session_state[ctx.k("e_event")] = N.BASELINE.e_event
        st.session_state[ctx.k("spikes")] = N.BASELINE.spikes
        st.session_state[ctx.k("pruned")] = int(N.BASELINE.pruned_fraction * 100)
        st.session_state[ctx.k("skip")] = N.BASELINE.skip_zeros
        st.session_state[ctx.k("inferences")] = N.BASELINE.inferences
    return cb


def _bar(a: N.Assumptions) -> go.Figure:
    c = N.per_inference(a)
    ops = {"dense_32": f"{N.MACS} x {a.e_mac32:g}", "dense_8bit": f"{N.MACS} x {a.e_mac8:g}", "pruned": f"{(N.MACS * (1 - a.pruned_fraction) if a.skip_zeros else N.MACS):g} x {a.e_mac32:g}",
           "spiking": f"{N.events(a)} x {a.e_event:g}"}
    fig = go.Figure()
    for k in N.CONFIGS:
        fig.add_bar(y=[N.NAMES[k]], x=[c[k]], orientation="h", name=N.NAMES[k], marker=dict(color=COLORS[k], pattern=dict(shape={"dense_32": "", "dense_8bit": "/", "pruned": ".", "spiking": "x"}[k])),
                    text=[f"{c[k]:,.1f} EU  ({ops[k]})"], textposition="auto")
    fig.update_layout(title="Estimated cost of one inference (EU = estimated normalized energy units; operations x unit cost)", xaxis_title="estimated normalized energy units (EU), not joules", showlegend=False,
                      height=300, margin=dict(l=10, r=10, t=50, b=40), yaxis=dict(autorange="reversed"))
    return fig


def _sweep_chart(label: str, a: N.Assumptions) -> go.Figure:
    name, lo, hi = SWEEPS[label]
    steps = 60
    vals = [lo + (hi - lo) * i / steps for i in range(steps + 1)]
    if name == "spikes":
        vals = sorted({int(round(v)) for v in vals})
    rows = N.sweep(name, vals, a)
    fig = go.Figure()
    for k in N.CONFIGS:
        fig.add_scatter(x=vals, y=[r[k] for r in rows], mode="lines+markers", name=N.NAMES[k], line=dict(color=COLORS[k], dash=DASH[k]), marker=dict(symbol=SYMBOL[k], size=5))
    cur = getattr(a, name)
    fig.add_vline(x=cur, line=dict(color="#555555", dash="dash"), annotation_text="current value", annotation_position="top")
    fig.update_layout(title=f"Sensitivity: estimated cost of one inference against '{label}' (other parameters as set above)", xaxis_title=label, yaxis_title="estimated cost (EU)", height=340,
                      margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    return fig, rows


def v_cost(ctx) -> None:
    st.markdown("##### Fixed baseline (approved assumptions)")
    st.dataframe(pd.DataFrame({"quantity": ["32-bit multiply-accumulate (the unit)", "8-bit multiply-accumulate", "synaptic event", "layer", "spikes per inference", "pruned configuration"],
                               "baseline value": ["1.0 EU", "0.25 EU", "0.3 EU", "64 inputs x 32 outputs = 2 048 multiply-accumulates", "30, each reaching 32 outputs", "half of the weights removed, zero weights skipped"]}), hide_index=True)
    st.warning(N.DISCLAIMER)
    st.markdown("##### Sensitivity parameters (yours to vary)")
    c1, c2 = st.columns(2)
    with c1:
        e8 = ctx.slider("e_mac8", "Cost of an 8-bit multiply-accumulate (EU)", 0.05, 1.0, N.BASELINE.e_mac8, 0.05)
        ee = ctx.slider("e_event", "Cost of a synaptic event (EU)", 0.05, 3.0, N.BASELINE.e_event, 0.05)
        sp = ctx.slider("spikes", "Spikes per inference (each reaches all 32 outputs)", 0, 128, N.BASELINE.spikes, 1)
    with c2:
        pr = ctx.slider("pruned", "Fraction of weights removed in the pruned layer (%)", 0, 90, int(N.BASELINE.pruned_fraction * 100), 10)
        sk = ctx.checkbox("skip", "Hardware skips zero weights", True)
        nn = ctx.slider("inferences", "Inferences in the workload", 1, 1000, N.BASELINE.inferences, 1)
    ctx.button("reset", "Reset to the baseline", on_click=_reset(ctx))
    a = N.Assumptions(e_mac8=float(e8), e_event=float(ee), spikes=int(sp), pruned_fraction=pr / 100, skip_zeros=bool(sk), inferences=int(nn))
    plain = {"e_mac8": "8-bit multiply-accumulate cost", "e_event": "synaptic event cost", "spikes": "spikes per inference", "pruned_fraction": "pruned fraction", "skip_zeros": "zero-skipping hardware", "inferences": "number of inferences"}
    changed = [plain[n] for n in plain if getattr(a, n) != getattr(N.BASELINE, n)]
    st.caption("Baseline values in use." if not changed else "Sensitivity parameters changed from the baseline: " + ", ".join(changed) + ".")
    per, tot = N.per_inference(a), N.totals(a)
    ctx.chart(_bar(a), "bars")
    st.dataframe(pd.DataFrame([{"configuration": N.NAMES[k], "estimated cost, one inference (EU)": per[k], f"estimated total, {a.inferences} inference(s) (EU)": tot[k]} for k in N.CONFIGS]), hide_index=True)
    cheap = N.cheapest(a)
    st.markdown(f"**Cheapest under these assumptions:** {', '.join(N.NAMES[k] for k in cheap)}. This is a statement about the assumptions, not about any device.")
    b32, b8 = N.break_even_event_cost(a), N.break_even_event_cost(a, "dense_8bit")
    e1, e2 = st.columns(2)
    e1.metric("Break-even event cost against the 32-bit layer", "no events" if b32 == float("inf") else f"{b32:.3f} EU")
    e2.metric("Break-even event cost against the 8-bit layer", "no events" if b8 == float("inf") else f"{b8:.3f} EU")
    if not a.skip_zeros:
        st.info("Without zero-skipping hardware the pruned layer still performs every multiply-accumulate: removing weights saved nothing in this proxy. Smaller storage is not lower energy by itself.")
    label = ctx.select("sweep", "Parameter to sweep in the sensitivity chart", list(SWEEPS), index=0)
    fig, rows = _sweep_chart(label, a)
    ctx.chart(fig, "sweep")
    flips = N.flips(rows)
    name = SWEEPS[label][0]
    if flips:
        st.markdown("**The cheapest configuration changes** between: " + "; ".join(f"{r0[name]:.3g} and {r1[name]:.3g} ({'/'.join(N.NAMES[k] for k in r0['cheapest'])} to {'/'.join(N.NAMES[k] for k in r1['cheapest'])})" for r0, r1 in flips) + ".")
    else:
        st.markdown("**Stable over this sweep:** the same configuration is cheapest at every value tried.")
    st.markdown(f"**What this proxy does not establish.** {N.NOT_ESTABLISHED}")


VIEWS = {"cost": v_cost}
render, is_complete = make_lab(VIEWS)
