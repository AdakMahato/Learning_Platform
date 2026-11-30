"""Arc 8 replay lab (Missions 5-6): reconstructing the recent past from the state (term by term, one mode and two, all lags, error by lag, the time x lag map, the exact-buffer benchmark, the
approximation statement) and the trade-offs between dimension, window, step size, detail, cost and task - tuned only on the tuning signals.

Modes / views (each used by exactly one mission stage):
  replay   : rule | onemode | twomode | scan | errlag | heatmap | buffer | approx
  tradeoff : dimension | window | step | detail | cost | task | split | writeup
Gate views show only givens before the gate passes. Quantities that are MEASURED from a run (an error, a reconstruction value) are read from the plot by hovering - they are never printed
as text before the gate is solved; quantities that are COMPUTED by hand are never shown. Every number comes from cc8_model (widgets are `w_*`, charts `c_*`)."""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components.cognitive_computing import cc8_figures as F
from components.cognitive_computing import cc8_gates as gates
from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_reference as REF
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing import cc8_state as state
from components.cognitive_computing import cc8_ui as ui

MODES = ("replay", "tradeoff")
FX = gates.FIX5


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "replay"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc8_replay_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


def _e(d: int, sig: str = FX["sig"], theta: float = FX["theta"], dt: float = FX["dt"]) -> dict:
    return gates.E(sig, theta, dt, d)


# =================================================================================== replay (Mission 5) =========================================================================
def _rule(config: dict, iid: str) -> None:
    tau = st.slider("Look-back τ (seconds)", 0.0, 1.0, 0.25, 0.05, key=_k(iid, "w_tau"))

    def ctx(jr):
        m = gates.fix5_state(3)
        ui.table([{"coefficient": f"m{i}", "value": round(m[i], 4)} for i in range(3)])
        st.latex(r"\hat u(t-\tau)\approx\sum_{i=0}^{d-1}P_i(\tau/\theta)\,m_i(t)\qquad(\theta=1\ \mathrm{s},\ t=3.0\ \mathrm{s},\ d=3)")
        st.caption(f"Your slider is at τ = {tau:g} s (r = {tau:g}); the gate fixes τ = 0.25 s. The basis values and the sum are for you to compute.")
        state.observe(iid, "tau", round(tau, 2))

    _gate("m5_rule", iid, ctx)


def _onemode(config: dict, iid: str) -> None:
    def ctx(jr):
        m1 = gates.fix5_state(1)
        truth = S.signal(FX["sig"], FX["t"] - 0.5)
        ui.table([{"quantity": "m₀ (d = 1 state at t = 3.0 s)", "value": round(m1[0], 4)}, {"quantity": "actual sample u(2.5 s)", "value": round(truth, 4)}, {"quantity": "basis value P₀", "value": 1}])
        st.latex(r"\hat u(t-\tau)\approx P_0\,m_0")

    _gate("m5_onemode", iid, ctx)


def _twomode(config: dict, iid: str) -> None:
    on = st.checkbox("Include mode 1 (the linear mode)", value=False, key=_k(iid, "w_on"))

    def ctx(jr):
        e1, e2 = _e(1), _e(2)
        fig = F.recon_figure(e2 if on else e1, FX["t"], title=("Two modes" if on else "One mode") + ": estimate versus actual across the window", hover=True)
        _plot(fig, iid, "tr")
        ui.table([{"mode": 0, "basis value at r = 0.25": 1.0}, {"mode": 1, "basis value at r = 0.25": "for you to compute"}])
        state.observe(iid, "on", on)

    _gate("m5_twomode", iid, ctx)


def _scan(config: dict, iid: str) -> None:
    lag = st.slider("Look-back cursor (seconds)", 0.0, 1.0, 0.25, 0.05, key=_k(iid, "w_lag"))

    def ctx(jr):
        e = _e(3)
        fig = F.recon_figure(e, FX["t"], title="d = 3 reconstruction of the whole window at t = 3.0 s", hover=True)
        fig.add_vline(x=lag, line=dict(color=F.RED, dash="dot"), annotation_text=f"τ = {lag:g}", annotation_font_size=F.FONT)
        _plot(fig, iid, "tr")
        state.observe(iid, "lag", round(lag, 2))

    _gate("m5_scan", iid, ctx)


def _rmse_by_lag(e: dict) -> list[float]:
    cols = list(zip(*e["errors"]))
    return [math.sqrt(sum(x * x for x in c if x is not None) / max(sum(1 for x in c if x is not None), 1)) for c in cols]


def _errlag(config: dict, iid: str) -> None:
    metric = st.radio("Error measure", ["MAE", "RMSE"], horizontal=True, key=_k(iid, "w_metric"))

    def ctx(jr):
        e = _e(4)
        if metric == "RMSE":
            e = {**e, "by_lag": _rmse_by_lag(e)}
        _plot(F.errlag_figure(e, f"{metric} by look-back (d = 4, θ = 1 s, Δt = 0.01 s; hover to read a lag)", hover=True), iid, "tr")
        st.caption("Every evaluation time from 1.0 s to 5.0 s (every 0.05 s) contributes to each lag's average.")
        state.observe(iid, "metric", metric)

    _gate("m5_errlag", iid, ctx)


def _heatmap(config: dict, iid: str) -> None:
    def ctx(jr):
        _plot(F.heat_figure(_e(4)), iid, "tr")
        st.caption("Rows are evaluation times, columns are look-backs; darker means larger error. Split the lag axis in thirds to answer.")

    _gate("m5_heatmap", iid, ctx)


def _buffer5(config: dict, iid: str) -> None:
    rep = st.radio("Representation", ["compact state (d = 4)", "exact ring buffer"], horizontal=True, key=_k(iid, "w_rep"))

    def ctx(jr):
        _plot(F.recon_figure(_e(4), FX["t"], show_estimate=rep.startswith("compact"), buffer=rep.startswith("exact"), title=f"{rep}: the window at t = 3.0 s", hover=True), iid, "tr")
        state.observe(iid, "rep", rep)

    _gate("m5_buffer", iid, ctx)


def _approx(config: dict, iid: str) -> None:
    d = st.slider("Dimension d", 1, 6, 3, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        _plot(F.recon_figure(_e(d), FX["t"], title=f"d = {d}: still an approximation", hover=True), iid, "tr")
        state.observe(iid, "d", d)

    _gate("m5_approx", iid, ctx)


# =================================================================================== tradeoff (Mission 6) =======================================================================
def _dimension6(config: dict, iid: str) -> None:
    d = st.slider("Dimension d to inspect", 1, 6, 4, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        ds = list(range(1, 7))
        _plot(F.tradeoff_figure(ds, [_e(k, "two_tone", 1.0, 0.01)["mae"] for k in ds], [REF.ref_ops(k, 1) for k in ds], "dimension d", "MAE and update cost against d (hover to read a point)", hover=True), iid, "to")
        _plot(F.recon_figure(_e(d, "two_tone", 1.0, 0.01), 3.0, title=f"d = {d}: the window at t = 3.0 s", hover=True), iid, "tr")
        state.observe(iid, "d", d)

    _gate("m6_dimension", iid, ctx)


def _window6(config: dict, iid: str) -> None:
    th = st.select_slider("θ to inspect (seconds)", options=[0.5, 1.0, 1.5, 2.0, 3.0], value=1.0, key=_k(iid, "w_theta"))

    def ctx(jr):
        ths = [0.5, 1.0, 1.5, 2.0, 3.0]
        _plot(F.tradeoff_figure(ths, [gates.E("two_tone", t, 0.01, 4)["mae"] for t in ths], [REF.ref_ops(4, 1)] * len(ths), "window θ (seconds)", "MAE against window length (d = 4, Δt = 0.01 s)", hover=True), iid, "to")
        _plot(F.errlag_figure(gates.E("two_tone", th, 0.01, 4), f"Error by look-back for θ = {th:g} s", hover=True), iid, "tr")
        state.observe(iid, "theta", th)

    _gate("m6_window", iid, ctx)


def _step6(config: dict, iid: str) -> None:
    dt = st.select_slider("Δt to inspect (seconds)", options=[0.05, 0.025, 0.0125, 0.01, 0.005], value=0.05, key=_k(iid, "w_dt"))

    def ctx(jr):
        dts = [0.05, 0.025, 0.0125, 0.01, 0.005]
        _plot(F.tradeoff_figure(dts, [gates.E("two_tone", 1.0, x, 4)["mae"] for x in dts], [float(M.n_samples(x)) for x in dts], "sample interval Δt (seconds)", "MAE and number of updates against Δt (matched physical times)", hover=True), iid, "to")
        st.caption(f"Highlighted Δt = {dt:g} s ({M.n_samples(dt)} updates). All runs are scored on the same 0.05 s grid of times and look-backs.")
        state.observe(iid, "dt", dt)

    _gate("m6_step", iid, ctx)


def _detail6(config: dict, iid: str) -> None:
    d = st.select_slider("Dimension d", options=[2, 4, 6], value=2, key=_k(iid, "w_d"))

    def ctx(jr):
        _plot(F.recon_figure(gates.E("pulse", 1.0, 0.01, d), 2.5, title=f"d = {d}: the window at t = 2.5 s (the pulse lies 0.2-0.5 s back)", hover=True), iid, "tr")
        state.observe(iid, "d", d)

    _gate("m6_detail", iid, ctx)


def _cost(config: dict, iid: str) -> None:
    c = st.columns(2)
    d = c[0].slider("Dimension d", 1, 6, 4, 1, key=_k(iid, "w_d"))
    dt = c[1].select_slider("Δt (seconds)", options=[0.005, 0.01, 0.02, 0.05], value=0.02, key=_k(iid, "w_dt"))

    def ctx(jr):
        st.latex(r"\text{updates}=\text{duration}/\Delta t\ ,\qquad \text{multiply-adds}=\text{updates}\times(d^2+d)")
        ui.table([{"setting": "duration", "value": "5 s"}, {"setting": "d", "value": d}, {"setting": "Δt", "value": f"{dt:g} s"}])
        st.caption("The counts appear after you answer (the gate fixes d = 4, Δt = 0.01 s). This is an operations proxy, not wall-clock time.")
        state.observe(iid, "combo", f"{d}-{dt}")

    def after(jr):
        n = M.n_samples(dt)
        ui.table([{"updates": n, "multiply-adds": M.ops(d, n)}])

    _gate("m6_cost", iid, ctx, after)


def _task(config: dict, iid: str) -> None:
    def ctx(jr):
        rows = []
        for sig in ("trend_wave", "pulse"):
            row = {"signal": S.SIGNAL_TEXT[sig]}
            for d in range(1, 7):
                row[f"d={d}"] = round(gates.E(sig, 1.0, 0.01, d)["mae"], 3)
            rows.append(row)
        ui.table(rows)
        st.caption("Scorecard on the TUNING signals (MAE). Objective: the smallest d with MAE ≤ 0.06.")

    _gate("m6_task", iid, ctx)


def _split(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"signal": sid, "set": "tuning" if sid in S.TUNING_IDS else "evaluation (held out)", "description": S.SIGNAL_TEXT[sid]} for sid in S.SIGNAL_IDS])

    _gate("m6_split", iid, ctx)


def _writeup(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"claim part": "resolution", "evidence": "error against d on the tuning signal"}, {"claim part": "horizon", "evidence": "error against θ"}, {"claim part": "cost", "evidence": "multiply-adds per update (d² + d)"}, {"claim part": "limitation", "evidence": "one signal, one step size"}])

    _gate("m6_writeup", iid, ctx)


_VIEWS = {("replay", "rule"): _rule, ("replay", "onemode"): _onemode, ("replay", "twomode"): _twomode, ("replay", "scan"): _scan, ("replay", "errlag"): _errlag, ("replay", "heatmap"): _heatmap,
          ("replay", "buffer"): _buffer5, ("replay", "approx"): _approx, ("tradeoff", "dimension"): _dimension6, ("tradeoff", "window"): _window6, ("tradeoff", "step"): _step6,
          ("tradeoff", "detail"): _detail6, ("tradeoff", "cost"): _cost, ("tradeoff", "task"): _task, ("tradeoff", "split"): _split, ("tradeoff", "writeup"): _writeup}
