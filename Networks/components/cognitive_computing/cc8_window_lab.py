"""Arc 8 window lab (Missions 1-2): the sliding history window, the sample interval, an exact ring buffer versus a compact state, and then the discrete state-space update, units, the step
ratio, matched physical times and the update contract.

Modes / views (each used by exactly one mission stage):
  window : opener | theta | rate | buffer | state | compare | budget | plan
  state  : story | units | ratio | update | carry | matched | notstate | contract
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc8_model (widgets are `w_*`, charts `c_*`)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc8_figures as F
from components.cognitive_computing import cc8_gates as gates
from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing import cc8_state as state
from components.cognitive_computing import cc8_ui as ui

MODES = ("window", "state")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "window"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc8_window_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


# =================================================================================== window (Mission 1) ======================================================================
def _opener(config: dict, iid: str) -> None:
    st.markdown("A stream cannot keep every sample forever. Slide the window edge and see which part of the signal is **kept** (shaded) and which has **expired**.")
    c = st.columns(2)
    theta = c[0].slider("Window length θ (seconds)", 0.5, 3.0, 1.0, 0.25, key=_k(iid, "w_theta"))
    now = c[1].slider("Current time 'now' (seconds)", 1.0, 5.0, 3.0, 0.5, key=_k(iid, "w_now"))
    guess = st.radio("Your first prediction: can a handful of numbers summarise this whole window?", ["yes", "only roughly", "no"], index=None, key=_k(iid, "w_guess"), horizontal=True)
    _plot(F.signal_figure("mixed", now, theta, cues={"early ramp": 1.0, "pulse": 4.1}, title="Retained history (shaded) and expired history (unshaded)"), iid, "tr")
    if guess:
        st.caption("Recorded for this session only - this opener is an exploration, not a graded stage.")
    ui.explored(iid, "theta", round(theta, 2), 4)
    ui.done_note(iid, "Try at least four different window lengths to continue.")


def _theta(config: dict, iid: str) -> None:
    th = st.slider("Window length θ (seconds)", 0.25, 3.0, 1.0, 0.25, key=_k(iid, "w_theta"))

    def ctx(jr):
        _plot(F.signal_figure("pulse", S.NOW, th, cues={"pulse starts": S.PULSE_WINDOW[0]}, title=f"θ = {th:g} s at now = {S.NOW:g} s: is the pulse inside?"), iid, "tr")
        st.latex(r"\text{window}=[\,now-\theta,\ now\,]\quad(\text{both ends included})")
        state.observe(iid, "theta", round(th, 2))

    _gate("m1_theta", iid, ctx)


def _rate(config: dict, iid: str) -> None:
    dt = st.select_slider("Sample interval Δt (seconds)", options=[0.02, 0.04, 0.05, 0.1, 0.2], value=0.1, key=_k(iid, "w_dt"))

    def ctx(jr):
        fig = F.signal_figure("two_tone", dt=dt, title=f"Samples every {dt:g} s over a continuous signal")
        fig.update_xaxes(range=[0, 2.4])
        _plot(fig, iid, "tr")
        st.latex(r"\text{samples per second}=1/\Delta t")
        state.observe(iid, "dt", dt)

    _gate("m1_rate", iid, ctx)


def _buffer(config: dict, iid: str) -> None:
    mode = st.radio("Storage mode", ["exact ring buffer", "compact state"], horizontal=True, key=_k(iid, "w_mode"))

    def ctx(jr):
        ui.table([{"store": "exact ring buffer", "keeps": "every sample in the window, verbatim", "error": "none inside the window"}, {"store": "compact state (d numbers)", "keeps": "a summary of the window", "error": "an approximation"}])
        e = gates.E("two_tone", 1.0, 0.05, 3)
        _plot(F.recon_figure(e, 3.0, show_estimate=mode == "compact state", buffer=mode == "exact ring buffer", title=f"Window at t = 3 s as kept by the {mode}", hover=False), iid, "tr")
        state.observe(iid, "mode", mode)

    _gate("m1_buffer", iid, ctx)


def _state_stage(config: dict, iid: str) -> None:
    def ctx(jr):
        e = gates.E("two_tone", 1.0, 0.01, 2)
        series = {"input u_t": ([t for t in e["record"]["t"]], e["record"]["clean"]), "state m0": (e["record"]["t"], [s[0] for s in e["states"]]), "state m1": (e["record"]["t"], [s[1] for s in e["states"]])}
        _plot(F.curve_figure(series, "Input → state: a timeline of three different things", "time (seconds)", "value", hover=False), iid, "tr")
        st.latex(r"m_t=m_{t-1}+\rho\,(A\,m_{t-1}+B\,u_t)\ ,\qquad \hat u(t-\tau)\approx\sum_i P_i(\tau/\theta)\,m_i(t)")

    _gate("m1_state", iid, ctx)


def _compare(config: dict, iid: str) -> None:
    def ctx(jr):
        cues = {"cue A (1.0 s)": 1.0, "cue B (2.2 s)": 2.2}
        _plot(F.signal_figure("mixed", S.NOW, 0.5, cues=cues, title="Short window θ = 0.5 s at now = 3.0 s"), iid, "tr1")
        _plot(F.signal_figure("mixed", S.NOW, 2.0, cues=cues, title="Long window θ = 2.0 s at now = 3.0 s"), iid, "tr2")

    _gate("m1_compare", iid, ctx)


def _budget(config: dict, iid: str) -> None:
    c = st.columns(2)
    th = c[0].select_slider("Horizon θ (seconds)", options=list(S.THETA_CHOICES), value=2.0, key=_k(iid, "w_theta"))
    d = c[1].slider("State dimension d", 1, 6, 6, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        ui.table([{"setting": "horizon", "value": f"{th:g} s"}, {"setting": "sample interval", "value": "0.05 s"}, {"setting": "state dimension", "value": d}])
        st.caption("Counts appear after you answer. Compare the number of stored values for a buffer with the number in the state (the gate fixes θ = 2.0 s, Δt = 0.05 s, d = 6).")
        state.observe(iid, "combo", f"{th}-{d}")

    def after(jr):
        n = round(th / 0.05) + 1
        ui.table([{"store": "exact ring buffer", "values": n}, {"store": f"state (d = {d})", "values": d}, {"store": "ratio", "values": round(n / d, 3)}])

    _gate("m1_budget", iid, ctx, after)


def _plan(config: dict, iid: str) -> None:
    c = st.columns(2)
    lag = c[0].select_slider("Target look-back τ (seconds)", options=[0.25, 0.5, 0.75, 1.0, 1.5], value=0.5, key=_k(iid, "w_lag"))
    metric = c[1].radio("Error measure", ["MAE", "RMSE"], horizontal=True, key=_k(iid, "w_metric"))

    def ctx(jr):
        ui.table([{"plan item": "window θ", "value": "1.0 s"}, {"plan item": "target look-back", "value": f"{lag:g} s" + ("" if lag <= 1.0 else " (outside the window)")}, {"plan item": "error measure", "value": metric}, {"plan item": "scored on", "value": "evaluation signals only"}])

    _gate("m1_plan", iid, ctx)


# =================================================================================== state (Mission 2) =========================================================================
def _story(config: dict, iid: str) -> None:
    def ctx(jr):
        st.latex(r"m_{t-1}\ \longrightarrow\ \boxed{\ m_t=m_{t-1}+\rho\,(A\,m_{t-1}+B\,u_t)\ }\ \longrightarrow\ m_t\ \qquad\uparrow\ u_t")
        st.markdown("Each sample updates the state once. The state is a vector that summarises recent dynamics - not a copy of the samples.")

    _gate("m2_story", iid, ctx)


def _units(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"symbol": "t", "name": "time"}, {"symbol": "Δt", "name": "sample interval"}, {"symbol": "θ", "name": "window length"}, {"symbol": "u", "name": "input sample"}, {"symbol": "m", "name": "state vector"}, {"symbol": "ρ", "name": "Δt/θ"}])
        st.caption("Match each symbol to its unit, and catch a mismatch before dividing.")

    _gate("m2_units", iid, ctx)


def _ratio(config: dict, iid: str) -> None:
    c = st.columns(2)
    th = c[0].select_slider("θ (seconds)", options=list(S.THETA_CHOICES), value=1.0, key=_k(iid, "w_theta"))
    dt = c[1].select_slider("Δt (seconds)", options=list(S.DT_CHOICES), value=0.01, key=_k(iid, "w_dt"))

    def ctx(jr):
        rho = dt / th
        fig = F.bars_figure({"ρ = Δt/θ": rho, "supported cap": S.RHO_MAX}, "Step-ratio gauge (your dials)", "dimensionless ratio", hover=False)
        _plot(fig, iid, "tr")
        st.caption(("Within" if rho <= S.RHO_MAX + 1e-12 else "Above") + " the main-path cap for these dials. The gate fixes two other settings.")
        state.observe(iid, "combo", f"{th}-{dt}")

    _gate("m2_ratio", iid, ctx)


def _update(config: dict, iid: str) -> None:
    c = st.columns(3)
    rho = c[0].slider("ρ", 0.01, 0.1, 0.05, 0.01, key=_k(iid, "w_rho"))
    mp = c[1].slider("Previous state m", 0.0, 1.0, 0.0, 0.05, key=_k(iid, "w_m"))
    u = c[2].slider("Input u", 0.0, 2.0, 1.0, 0.25, key=_k(iid, "w_u"))

    def ctx(jr):
        ui.table([{"term": "ρ", "value": rho}, {"term": "−m + u", "value": round(-mp + u, 4)}, {"term": "m_new = m + ρ·(−m + u)", "value": round(mp + rho * (-mp + u), 4)}])
        st.latex(r"A=[-1],\ B=[1]\ \Rightarrow\ m_t=m_{t-1}+\rho\,(-m_{t-1}+u_t)")
        st.caption("The gate fixes ρ = 0.05, m₀ = 0, u = 1 (θ = 1, Δt = 0.05).")

    _gate("m2_update", iid, ctx)


def _carry(config: dict, iid: str) -> None:
    k = st.slider("Advance to sample", 1, 8, 3, 1, key=_k(iid, "w_k"))

    def ctx(jr):
        s = M.lmu_states([1.0] * k, 1.0, 0.05, 1)
        _plot(F.state_figure(s, 0.05, "State after each sample (constant input 1)"), iid, "tr")
        st.latex(r"m_2=m_1+\rho(-m_1+1)\ ,\quad m_3=m_2+\rho(-m_2+1)")

    _gate("m2_carry", iid, ctx)


def _matched(config: dict, iid: str) -> None:
    dt = st.radio("Highlight Δt", [0.05, 0.025], horizontal=True, key=_k(iid, "w_dt"))

    def ctx(jr):
        a = M.lmu_states([1.0] * 20, 1.0, 0.05, 1)
        b = M.lmu_states([1.0] * 40, 1.0, 0.025, 1)
        series = {"Δt = 0.05 s": ([0.05 * (k + 1) for k in range(20)], [s[0] for s in a]), "Δt = 0.025 s": ([0.025 * (k + 1) for k in range(40)], [s[0] for s in b])}
        _plot(F.curve_figure(series, "The same input, two step sizes, on a PHYSICAL time axis", "time (seconds)", "state m", hover=False, mark=0.2), iid, "tr")
        st.caption(f"Highlighted: Δt = {dt:g} s. Index 4 of the coarse run and index 8 of the fine run are both t = 0.2 s.")
        state.observe(iid, "dt", dt)

    _gate("m2_matched", iid, ctx)


def _notstate(config: dict, iid: str) -> None:
    show = st.radio("Display", ["internal state m", "reconstruction û"], horizontal=True, key=_k(iid, "w_show"))

    def ctx(jr):
        e = gates.E("two_tone", 1.0, 0.05, 2)
        if show == "internal state m":
            st_ = [s for s in e["states"]]
            _plot(F.state_figure(st_, 0.05, "Internal coordinates m0, m1 - not samples"), iid, "tr")
        else:
            _plot(F.recon_figure(e, 3.0, title="Reconstruction û(t − τ) read OUT of the state", hover=False), iid, "tr")
        state.observe(iid, "show", show)

    _gate("m2_notstate", iid, ctx)


def _contract(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("**Update contract:** start from m₀ = 0. For each sample, use the *previous* state for every component, then form the new state. Putting the steps out of order uses a half-updated state.")
        ui.table([{"step": "?", "operation": o} for _k_, o in gates._ORDER])

    _gate("m2_contract", iid, ctx)


_VIEWS = {("window", "opener"): _opener, ("window", "theta"): _theta, ("window", "rate"): _rate, ("window", "buffer"): _buffer, ("window", "state"): _state_stage, ("window", "compare"): _compare,
          ("window", "budget"): _budget, ("window", "plan"): _plan, ("state", "story"): _story, ("state", "units"): _units, ("state", "ratio"): _ratio, ("state", "update"): _update, ("state", "carry"): _carry,
          ("state", "matched"): _matched, ("state", "notstate"): _notstate, ("state", "contract"): _contract}
