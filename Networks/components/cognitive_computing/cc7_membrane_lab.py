"""Arc 7 membrane lab (Missions 1-2): the membrane trace and threshold line, the discrete event, and the leaky-bucket update v_t = a*v_(t-1) + (1 - a)*I_t.

Modes / views (each used by exactly one mission stage):
  watch  : opener | event_signal | threshold | nocross | marker | reset | scope | plan
  bucket : current | leak | update | carry | steady | tau | sampling | audit
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc7_model (chart/widget keys never reuse a gate field id: widgets are `w_*`, charts `c_*`)."""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components.cognitive_computing import cc7_figures as F
from components.cognitive_computing import cc7_gates as gates
from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import cc7_state as state
from components.cognitive_computing import cc7_ui as ui

MODES = ("watch", "bucket")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "watch"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc7_membrane_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None, custom_fields: tuple = ()) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after, custom_fields=custom_fields)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


def _free(i: float, alpha: float, steps: int) -> list[float]:
    """The no-reset membrane for a constant input (closed form I(1 - a^k), checked against the recurrence in the tests)."""
    return [M.alpha_step_response(alpha, i, k) for k in range(1, steps + 1)]


# =================================================================================== watch (Mission 1) ========================================================================
def _opener(config: dict, iid: str) -> None:
    st.markdown("A quiet membrane sits at 0 until current arrives. Choose a current and a threshold, **predict** whether an event appears, then watch the trace.")
    c = st.columns(2)
    i = c[0].slider("Input current I", 0.3, 1.5, 0.8, 0.05, key=_k(iid, "w_i"))
    th = c[1].slider("Threshold", 0.3, 1.2, 0.6, 0.05, key=_k(iid, "w_th"))
    guess = st.radio("Your first prediction: will the cell fire within 40 steps?", ["yes", "no", "not sure"], index=None, key=_k(iid, "w_guess"), horizontal=True)
    run = M.lif_run([i] * 40, M.LIFConfig(v_th=th))
    _plot(F.trace_figure(run, th, hover=True, title="Membrane voltage with your threshold (the star marks an event)"), iid, "tr")
    if guess:
        st.caption(f"Recorded for this session only - this opener is an exploration, not a graded stage. The run produced {run['n']} event(s).")
    ui.explored(iid, "i", round(i, 2), 4)
    ui.done_note(iid, "Try at least four different currents to continue.")


def _event_signal(config: dict, iid: str) -> None:
    layer = st.radio("Layer", ["voltage", "spike events", "both"], horizontal=True, key=_k(iid, "w_layer"))

    def ctx(jr):
        run = gates.K().run
        if layer == "voltage":
            _plot(F.trace_figure(run, 0.6, show_events=False, hover=True, title="The continuous layer: membrane voltage"), iid, "tr")
        elif layer == "spike events":
            _plot(F.raster_figure({"spike events": run["spikes"]}, 40, title="The discrete layer: spike events s_t"), iid, "tr")
        else:
            _plot(F.trace_figure(run, 0.6, hover=True, title="Both layers: voltage with the events it produces"), iid, "tr")
        st.caption("Worked example: constant I = 1, α = 0.9, threshold 0.6, reset on.")

    _gate("m1_event_signal", iid, ctx)


def _threshold(config: dict, iid: str) -> None:
    th = st.slider("Move the threshold line", 0.3, 1.0, 0.7, 0.05, key=_k(iid, "w_th"))

    def ctx(jr):
        _plot(F.multi_figure({"membrane (I = 0.8, no reset)": _free(0.8, 0.9, 40)}, th, title="Does the voltage ever reach the line? (40 steps)"), iid, "tr")
        st.caption(f"Line at {th:g}. The gate fixes two thresholds; use the slider to read the curve against them.")

    _gate("m1_threshold", iid, ctx)


def _nocross(config: dict, iid: str) -> None:
    c = st.columns(2)
    i = c[0].slider("Input current I", 0.3, 1.2, 0.55, 0.05, key=_k(iid, "w_i"))
    th = c[1].slider("Threshold", 0.3, 1.0, 0.6, 0.05, key=_k(iid, "w_th"))

    def ctx(jr):
        run = M.lif_run([i] * 60, M.LIFConfig(v_th=th))
        _plot(F.trace_figure(run, th, title="Current and threshold, 60 steps"), iid, "tr")
        st.caption(f"Your dials: I = {i:g}, threshold = {th:g}. The gate fixes threshold 0.6 and asks about four currents.")
        state.observe(iid, "i", round(i, 2))

    _gate("m1_nocross", iid, ctx)


def _marker(config: dict, iid: str) -> None:
    t = st.slider("Time cursor", 1, 20, 5, 1, key=_k(iid, "w_t"))

    def ctx(jr):
        _plot(F.trace_figure(gates.K().run, 0.6, upto=t, title=f"Worked example up to step {t} (a star marks an event)"), iid, "tr")
        st.latex(r"v_t=0.9\,v_{t-1}+0.1\cdot 1")
        st.caption("Place the marker on the first event; the voltage there is for you to compute.")

    _gate("m1_marker", iid, ctx)


def _reset(config: dict, iid: str) -> None:
    on = st.radio("Reset rule", ["reset to 0 after an event", "no reset (diagnostic only)"], key=_k(iid, "w_reset"), horizontal=True)

    def ctx(jr):
        run = M.lif_run([1.0] * 14, M.LIFConfig(reset=on.startswith("reset")))
        _plot(F.trace_figure(run, 0.6, title="The step after the first event, with and without the reset"), iid, "tr")
        st.latex(r"v_t=\alpha v_{t-1}+(1-\alpha)I_t\ ;\quad s_t=1\ \text{iff}\ v_t\ge v_{th}\ ;\quad v_t\leftarrow 0\ \text{after an event}")

    _gate("m1_reset", iid, ctx)


def _scope(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("**This is** a deterministic leaky integrate-and-fire (LIF) teaching simulation with one declared convention.")
        st.markdown("**This is not** a biological neuron, a hardware model or an energy model. A hard threshold is non-differentiable, so backpropagation derivatives do not pass through a spike.")
        ui.table([{"convention": k, "rule": v} for k, v in S.CONVENTION.items()])

    _gate("m1_scope", iid, ctx)


def _plan(config: dict, iid: str) -> None:
    i2 = st.slider("Candidate new current", 0.3, 1.2, 0.5, 0.05, key=_k(iid, "w_i"))

    def ctx(jr):
        base = M.lif_run([1.0] * 40, M.LIFConfig())
        new = M.lif_run([i2] * 40, M.LIFConfig())
        _plot(F.raster_figure({"I = 1.0": base["spikes"], f"I = {i2:g}": new["spikes"]}, 40, title="One variable changed, everything else held"), iid, "ra")
        st.caption("The plan card: variable = current; hold α, threshold, run length and the reset rule.")

    _gate("m1_plan", iid, ctx)


# =================================================================================== bucket (Mission 2) ========================================================================
def _current(config: dict, iid: str) -> None:
    seg = st.slider("Select a segment (1-3)", 1, 3, 2, 1, key=_k(iid, "w_seg"))

    def ctx(jr):
        _plot(F.current_figure(gates.PIECE, mark=seg * 4 - 3, title=f"Piecewise input current - segment {seg} starts at the marked step"), iid, "tr")
        st.latex(r"v_t=\alpha\,v_{t-1}+(1-\alpha)\,I_t")

    _gate("m2_current", iid, ctx)


def _leak(config: dict, iid: str) -> None:
    c = st.columns(2)
    tau = c[0].slider("τ (time constant)", 2.0, 20.0, 10.0, 1.0, key=_k(iid, "w_tau"))
    dt = c[1].slider("Δt (step)", 0.5, 4.0, 1.0, 0.5, key=_k(iid, "w_dt"))

    def ctx(jr):
        a = M.alpha_from_tau(tau, dt)
        _plot(F.curve_figure({"fraction kept": (list(range(0, 11)), [a ** k for k in range(11)])}, "How much of a voltage is still there after k steps", "steps k", "fraction retained", hover=False, ymax=1.05), iid, "tr")
        st.latex(r"\alpha=e^{-\Delta t/\tau}")
        st.caption(f"Dials give α ≈ {a:.2f}. The gate fixes two (τ, Δt) pairs and asks for α to four places.")
        state.observe(iid, "tau", round(tau, 1))

    _gate("m2_leak", iid, ctx)


def _update(config: dict, iid: str) -> None:
    c = st.columns(3)
    a = c[0].slider("α", 0.1, 0.99, 0.8, 0.01, key=_k(iid, "w_a"))
    v = c[1].slider("Previous voltage", 0.0, 1.0, 0.3, 0.05, key=_k(iid, "w_v"))
    i = c[2].slider("Input I", 0.0, 1.5, 0.5, 0.05, key=_k(iid, "w_i"))

    def ctx(jr):
        keep, inj = a * v, (1 - a) * i
        _plot(F.bars_figure({"retained α·v": keep, "injected (1−α)·I": inj}, "Where the new voltage comes from (dials)", "voltage share", hover=False), iid, "tr")
        st.latex(r"v_t=\underbrace{\alpha v_{t-1}}_{\text{retained}}+\underbrace{(1-\alpha)I_t}_{\text{injected}}")
        st.caption("Bar heights only; the gate asks for exact arithmetic on its own numbers.")

    _gate("m2_update", iid, ctx)


def _carry(config: dict, iid: str) -> None:
    k = st.slider("Advance to step", 1, 8, 3, 1, key=_k(iid, "w_k"))

    def ctx(jr):
        _plot(F.multi_figure({"v_t (I = 1, α = 0.9)": _free(1.0, 0.9, k)}, 0.6, title="Carrying the voltage forward one step at a time"), iid, "tr")
        st.latex(r"v_2=0.9\,v_1+0.1\ ;\quad v_3=0.9\,v_2+0.1")

    _gate("m2_carry", iid, ctx)


def _steady(config: dict, iid: str) -> None:
    c = st.columns(2)
    i = c[0].slider("Input I", 0.2, 1.2, 0.7, 0.05, key=_k(iid, "w_i"))
    n = c[1].slider("Steps shown", 5, 80, 40, 5, key=_k(iid, "w_n"))

    def ctx(jr):
        fig = F.multi_figure({"v_t (no reset)": _free(i, 0.9, n)}, 0.6, title="The no-reset voltage settles")
        fig.add_hline(y=i, line=dict(color=F.ORANGE, dash="dot"), annotation_text="settles here", annotation_font_size=F.FONT)
        _plot(fig, iid, "tr")
        st.latex(r"v_k=I\,(1-\alpha^{k})")
        state.observe(iid, "i", round(i, 2))

    _gate("m2_steady", iid, ctx)


def _tau(config: dict, iid: str) -> None:
    c = st.columns(2)
    a = c[0].slider("A: α", 0.5, 0.97, 0.8, 0.01, key=_k(iid, "w_a"))
    b = c[1].slider("B: α", 0.5, 0.99, 0.95, 0.01, key=_k(iid, "w_b"))

    def ctx(jr):
        _plot(F.multi_figure({"A": _free(1.0, a, 30), "B": _free(1.0, b, 30)}, 0.6, title="Same current I = 1, threshold 0.6, two leak factors"), iid, "tr")
        st.caption("Change one dial at a time. The gate fixes A = 0.8 and B = 0.95.")

    _gate("m2_tau", iid, ctx)


def _sampling(config: dict, iid: str) -> None:
    dt = st.radio("Sampling step Δt (τ = 10)", [1, 3], horizontal=True, key=_k(iid, "w_dt"))

    def ctx(jr):
        series = {}
        for d in (1, 3):
            a = M.alpha_from_tau(10, d)
            series[f"Δt = {d}"] = ([k * d for k in range(1, 61 // d + 1)], _free(1.0, a, 60 // d))
        fig = F.curve_figure(series, "The same cell sampled at two steps (time = step × Δt)", "time (units)", "voltage v (normalised)", hover=False)
        fig.add_hline(y=0.6, line=dict(color=F.GREY, dash="dash"), annotation_text="threshold", annotation_font_size=F.FONT)
        _plot(fig, iid, "tr")
        st.caption(f"Highlighted choice: Δt = {dt}. Convert the first event step into time units for both.")

    _gate("m2_sampling", iid, ctx)


def _audit(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table(gates.audit_table())
        st.caption("Worked example (I = 1, α = 0.9, threshold 0.6, reset on): expected stored voltage versus the engine under test.")

    def after(jr):
        exp, bad = gates.const_run(1.0, 12), gates.const_run(1.0, 12, reset=False)
        _plot(F.multi_figure({"expected": M.membrane(exp), "engine under test": M.membrane(bad)}, 0.6, title="Expected versus engine"), iid, "tr2")

    _gate("m2_audit", iid, ctx, after)


_VIEWS = {("watch", "opener"): _opener, ("watch", "event_signal"): _event_signal, ("watch", "threshold"): _threshold, ("watch", "nocross"): _nocross, ("watch", "marker"): _marker, ("watch", "reset"): _reset,
          ("watch", "scope"): _scope, ("watch", "plan"): _plan, ("bucket", "current"): _current, ("bucket", "leak"): _leak, ("bucket", "update"): _update, ("bucket", "carry"): _carry, ("bucket", "steady"): _steady,
          ("bucket", "tau"): _tau, ("bucket", "sampling"): _sampling, ("bucket", "audit"): _audit}
