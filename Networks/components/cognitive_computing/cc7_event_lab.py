"""Arc 7 event lab (Missions 3-4): from voltage to events - the first crossing, emit-before-reset, the threshold edge, counting in a window - and then the refractory state machine.

Modes / views (each used by exactly one mission stage):
  events : first | emit | resume | edge | nospike | multi | count | audit
  pause  : why | counter | compare | indep | paired | recover | broken | rule
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc7_model (widgets are `w_*`, charts `c_*`)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc7_figures as F
from components.cognitive_computing import cc7_gates as gates
from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import cc7_state as state
from components.cognitive_computing import cc7_ui as ui

MODES = ("events", "pause")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "events"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc7_event_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


def _free(i: float, alpha: float, steps: int) -> list[float]:
    return [M.alpha_step_response(alpha, i, k) for k in range(1, steps + 1)]


# =================================================================================== events (Mission 3) ========================================================================
def _first(config: dict, iid: str) -> None:
    th = st.slider("Move the threshold", 0.3, 0.95, 0.5, 0.05, key=_k(iid, "w_th"))

    def ctx(jr):
        _plot(F.multi_figure({"v_t (I = 1, α = 0.9, no reset)": _free(1.0, 0.9, 30)}, th, title="Find the first step with v_t ≥ threshold"), iid, "tr")
        st.caption("The gate fixes two thresholds; the slider lets you read the crossing for any other.")
        state.observe(iid, "th", round(th, 2))

    _gate("m3_first", iid, ctx)


def _emit(config: dict, iid: str) -> None:
    t = st.slider("Step the transition", 1, 10, 3, 1, key=_k(iid, "w_t"))

    def ctx(jr):
        run = gates.const_run(1.0, 20, alpha=0.8, th=0.7)
        _plot(F.trace_figure(run, 0.7, upto=t, title=f"α = 0.8, threshold 0.7, I = 1 - up to step {t}"), iid, "tr")
        st.caption("A transition has two numbers: the voltage that crossed (an x marker) and the voltage left behind after the reset (the line). Both are for you to compute.")

    _gate("m3_emit", iid, ctx)


def _resume(config: dict, iid: str) -> None:
    t = st.slider("Step the transition", 1, 10, 7, 1, key=_k(iid, "w_t"))

    def ctx(jr):
        run = gates.const_run(1.0, 20, alpha=0.8, th=0.7)
        _plot(F.trace_figure(run, 0.7, upto=t, title=f"α = 0.8, threshold 0.7, I = 1 - up to step {t}"), iid, "tr")
        st.latex(r"v_{t+1}=0.8\cdot 0+0.2\cdot 1\ ,\ \dots")

    _gate("m3_resume", iid, ctx)


def _edge(config: dict, iid: str) -> None:
    def ctx(jr):
        eq = S.EQUALITY
        run = M.lif_run([eq["I"]] * 4, M.LIFConfig(alpha=eq["alpha"], v_th=eq["v_th"]))
        st.markdown(f"Fixture: α = {eq['alpha']}, threshold = {eq['v_th']}, I = {eq['I']:g}. At the first step v₁ = 0.5·0 + 0.5·1 = **0.5**, exactly equal to the threshold.")
        ui.table([{"quantity": "v₁", "value": 0.5}, {"quantity": "threshold", "value": 0.5}, {"quantity": "difference v₁ − threshold", "value": 0.0}])
        _plot(F.trace_figure(run, eq["v_th"], hover=False, title="Boundary fixture"), iid, "tr")

    _gate("m3_edge", iid, ctx)


def _nospike(config: dict, iid: str) -> None:
    cur = st.radio("Edge fixture", [0.0, 0.3, 0.55], format_func=lambda v: "zero current" if v == 0 else f"I = {v:g}", horizontal=True, key=_k(iid, "w_i"))

    def ctx(jr):
        run = M.lif_run([cur] * 40, M.LIFConfig())
        _plot(F.trace_figure(run, 0.6, title="Subthreshold run"), iid, "tr")
        _plot(F.raster_figure({"events": run["spikes"]}, 40, title="Raster (an empty lane is a valid answer)"), iid, "ra")
        state.observe(iid, "i", cur)

    _gate("m3_nospike", iid, ctx)


def _multi(config: dict, iid: str) -> None:
    t = st.slider("Time cursor", 1, 40, 12, 1, key=_k(iid, "w_t"))

    def ctx(jr):
        _plot(F.trace_figure(gates.K().run, 0.6, upto=t, title=f"Sustained input, reset on - up to step {t}"), iid, "tr")
        st.caption("Count the stars. The reset restarts the climb after every event.")

    _gate("m3_multi", iid, ctx)


def _count(config: dict, iid: str) -> None:
    c = st.columns(2)
    a = c[0].slider("Window start a", 1, 40, 9, 1, key=_k(iid, "w_a"))
    b = c[1].slider("Window end b", 1, 40, 27, 1, key=_k(iid, "w_b"))

    def ctx(jr):
        lo, hi = min(a, b), max(a, b)
        _plot(F.raster_figure({"events": gates.K().spikes}, 40, window=(lo, hi), title="Inclusive window over the raster"), iid, "ra")
        st.latex(r"r=\frac{N}{T}\ ,\quad T=b-a+1\ \ (\text{both ends included})")
        st.caption("The gate fixes the window [9, 27]; the slider shows how the window moves over the raster.")

    _gate("m3_count", iid, ctx)


def _audit3(config: dict, iid: str) -> None:
    def ctx(jr):
        _plot(F.trace_figure(gates.K().run, 0.6, show_events=False, title="Voltage trace (events hidden): rebuild the event sequence"), iid, "tr")
        st.caption("Worked example: I = 1, α = 0.9, threshold 0.6, reset on, 40 steps.")

    def after(jr):
        bug = gates.const_run(1.0, 40, reset=False)
        _plot(F.raster_figure({"oracle": gates.K().spikes, "reset forgotten": bug["spikes"]}, 40, title="Oracle events versus the buggy implementation"), iid, "ra2")

    _gate("m3_audit", iid, ctx, after)


# =================================================================================== pause (Mission 4) =========================================================================
def _why(config: dict, iid: str) -> None:
    r = st.radio("Refractory steps R", [0, 2, 4], horizontal=True, key=_k(iid, "w_r"))

    def ctx(jr):
        run = gates.const_run(1.0, 40, refractory=r)
        _plot(F.trace_figure(run, 0.6, title=f"R = {r}: squares mark the paused steps"), iid, "tr")
        state.observe(iid, "r", r)

    _gate("m4_why", iid, ctx)


def _counter(config: dict, iid: str) -> None:
    t = st.slider("Scrub the counter", 1, 20, 10, 1, key=_k(iid, "w_t"))

    def ctx(jr):
        run = gates.const_run(1.0, 20, refractory=gates.R3)
        _plot(F.trace_figure(run, 0.6, upto=t, title=f"R = 3 - up to step {t}"), iid, "tr")
        _plot(F.counter_figure({**run, "steps": run["steps"][:t]}, title="Refractory counter (end of each step)"), iid, "cn")

    _gate("m4_counter", iid, ctx)


def _compare(config: dict, iid: str) -> None:
    sel = st.multiselect("Refractory durations to overlay", [0, 1, 2, 4], default=[0, 2], key=_k(iid, "w_rs"))

    def ctx(jr):
        trains = {f"R = {r}": gates.const_run(1.0, 60, refractory=r)["spikes"] for r in (sel or [0])}
        _plot(F.raster_figure(trains, 60, title="Same current (I = 1), different pauses"), iid, "ra")
        st.caption("Count each lane for the durations the gate asks about.")

    _gate("m4_compare", iid, ctx)


def _indep(config: dict, iid: str) -> None:
    c = st.columns(2)
    rs = c[0].radio("Reset after an event", ["on", "off (diagnostic)"], key=_k(iid, "w_reset"))
    rf = c[1].radio("Refractory steps", [0, 3], horizontal=True, key=_k(iid, "w_r"))

    def ctx(jr):
        run = gates.const_run(1.0, 40, refractory=rf, reset=rs == "on")
        _plot(F.trace_figure(run, 0.6, title="Two independent controls"), iid, "tr")
        st.caption(f"Reset {rs}; refractory {rf}. Toggle each control alone and compare.")
        state.observe(iid, "combo", f"{rs}-{rf}")

    _gate("m4_indep", iid, ctx)


def _paired(config: dict, iid: str) -> None:
    g = st.slider("Pulse gap (steps between the two pulse onsets)", 2, 8, 4, 1, key=_k(iid, "w_gap"))

    def ctx(jr):
        cur = S.pulse_current((S.ONSET, S.ONSET + g), steps=30)
        run = M.lif_run(cur, M.LIFConfig(refractory=gates.R3))
        _plot(F.current_figure(cur, title="Two strong pulses (4.0 for two steps each)"), iid, "in")
        _plot(F.trace_figure(run, 0.6, title="Voltage, events and paused steps (R = 3)"), iid, "tr")
        state.observe(iid, "gap", g)

    _gate("m4_paired", iid, ctx)


def _recover(config: dict, iid: str) -> None:
    t = st.slider("Advance past the counter", 1, 20, 10, 1, key=_k(iid, "w_t"))

    def ctx(jr):
        run = gates.const_run(1.0, 20, refractory=gates.R2)
        _plot(F.trace_figure(run, 0.6, upto=t, title=f"R = 2 - up to step {t}"), iid, "tr")

    _gate("m4_recover", iid, ctx)


def _broken(config: dict, iid: str) -> None:
    def ctx(jr):
        good = gates.const_run(1.0, 60, refractory=4)
        bug = M.lif_run_double_counter([1.0] * 60, M.LIFConfig(refractory=4))
        _plot(F.raster_figure({"trace A": good["spikes"], "trace B": bug["spikes"]}, 60, title="Two implementations, R = 4: which one has a shorter pause?"), iid, "ra")
        st.caption("One of A and B decrements the refractory counter twice per step.")

    _gate("m4_broken", iid, ctx)


def _rule(config: dict, iid: str) -> None:
    r = st.slider("Refractory steps R", 1, 4, 2, 1, key=_k(iid, "w_r"))

    def ctx(jr):
        rows = [{"step": "t", "input": "used", "voltage": "crosses, then resets to 0", "spike": "recorded"}]
        rows += [{"step": f"t+{k}", "input": "ignored", "voltage": "held at 0", "spike": "impossible"} for k in range(1, r + 1)]
        rows.append({"step": f"t+{r + 1}", "input": "used again", "voltage": "integrates", "spike": "possible"})
        ui.table(rows)
        st.caption("The rule card for the R you choose; the gate asks for the sentence that states it without ambiguity.")

    _gate("m4_rule", iid, ctx)


_VIEWS = {("events", "first"): _first, ("events", "emit"): _emit, ("events", "resume"): _resume, ("events", "edge"): _edge, ("events", "nospike"): _nospike, ("events", "multi"): _multi, ("events", "count"): _count,
          ("events", "audit"): _audit3, ("pause", "why"): _why, ("pause", "counter"): _counter, ("pause", "compare"): _compare, ("pause", "indep"): _indep, ("pause", "paired"): _paired, ("pause", "recover"): _recover,
          ("pause", "broken"): _broken, ("pause", "rule"): _rule}
