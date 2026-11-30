"""Arc 7 code lab (Missions 5-6): what a spike train can carry - counts and rates over a window, current-to-rate curves, tuning, trial variability, a calibrated rate decoder - and then timing:
first-spike latency, intervals, paired-pulse signatures, jitter, a latency decoder and what a rate-only summary loses.

Modes / views (each used by exactly one mission stage):
  rate   : count | window | pattern | sweep | tuning | trials | decode | energy
  timing : latency | isi | ratetiming | paired | jitter | decoder | lost | claim
Gate views show only givens before the gate passes; computed results appear afterwards. Held-out cases are scored only AFTER the learner's gate passes and are never used to set a parameter.
Every number comes from cc7_model (widgets are `w_*`, charts `c_*`)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc7_figures as F
from components.cognitive_computing import cc7_gates as gates
from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import cc7_state as state
from components.cognitive_computing import cc7_ui as ui

MODES = ("rate", "timing")
CFG2 = M.LIFConfig(refractory=gates.R2)


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "rate"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc7_code_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


def _cal_rows(split: str = "calibration") -> list[dict]:
    return [{"case": f"{k + 1}", "family": f, **M.case_run(f, sp, CFG2)["features"]} for k, (f, sp) in enumerate(S.CASES[split])]


# =================================================================================== rate (Mission 5) ==========================================================================
def _count(config: dict, iid: str) -> None:
    c = st.columns(2)
    a = c[0].slider("Window start a", 1, 60, 10, 1, key=_k(iid, "w_a"))
    b = c[1].slider("Window end b", 1, 60, 45, 1, key=_k(iid, "w_b"))

    def ctx(jr):
        _plot(F.raster_figure({"events": gates.train_r2()}, 60, window=(min(a, b), max(a, b)), title="Spike train (I = 1, R = 2) with your inclusive window"), iid, "ra")
        st.caption("Count the events inside; the gate fixes two windows.")

    _gate("m5_count", iid, ctx)


def _window(config: dict, iid: str) -> None:
    w = st.slider("Window width", 5, 60, 30, 5, key=_k(iid, "w_w"))

    def ctx(jr):
        _plot(F.raster_figure({"events": gates.train_r2()}, 60, window=(1, w), title=f"First {w} steps; the gate compares steps 1-30 with 31-60"), iid, "ra")
        st.latex(r"r=N/T\quad\text{spikes per step}")
        state.observe(iid, "w", w)

    _gate("m5_window", iid, ctx)


def _pattern(config: dict, iid: str) -> None:
    def ctx(jr):
        near = M.case_run("near", {"onsets": (5, 11)}, CFG2)["run"]["spikes"]
        far = M.case_run("far", {"onsets": (5, 25)}, CFG2)["run"]["spikes"]
        _plot(F.raster_figure({"close pulses": near, "far-apart pulses": far}, 80, title="Same window, two patterns"), iid, "ra")

    _gate("m5_pattern", iid, ctx)


def _sweep(config: dict, iid: str) -> None:
    amp = st.slider("Current amplitude", 0.5, 2.0, 1.0, 0.1, key=_k(iid, "w_amp"))

    def ctx(jr):
        grid = [round(0.5 + 0.1 * k, 1) for k in range(16)]
        _plot(F.curve_figure({"rate (R = 3)": (grid, [M.rate_for_current(g) for g in grid])}, "Current-to-rate curve (100 steps each)", "current I", "rate (spikes per step)", mark=amp, hover=False), iid, "cv")
        st.caption("The gate asks for two exact points of this curve (count the spikes, divide by 100).")
        state.observe(iid, "amp", round(amp, 1))

    _gate("m5_sweep", iid, ctx)


def _tuning5(config: dict, iid: str) -> None:
    def ctx(jr):
        _plot(F.tuning_figure(gates.default_rows(), hover=False, title="Tuning curve over the tested stimulus values (100 steps, R = 3)"), iid, "tu")
        st.caption("Each point is one measured rate; values between the points were not tested.")

    _gate("m5_tuning", iid, ctx)


def _trials(config: dict, iid: str) -> None:
    c = st.columns(2)
    sg = c[0].slider("Noise σ", 0.0, S.NOISE_MAX, 0.3, 0.05, key=_k(iid, "w_sigma"))
    nt = c[1].slider("Trials", 1, 12, 8, 1, key=_k(iid, "w_trials"))

    def ctx(jr):
        counts = gates.noisy_counts(0.8, 60, sg, nt)
        _plot(F.bars_figure({f"trial {k + 1}": v for k, v in enumerate(counts)}, "Spike count of each trial (I = 0.8 plus noise)", "spikes in 60 steps", hover=False), iid, "bar")
        st.caption("The gate fixes σ = 0.3 and 8 trials; read the bars, then average.")
        state.observe(iid, "sigma", round(sg, 2))

    _gate("m5_trials", iid, ctx)


def _decode5(config: dict, iid: str) -> None:
    thr = st.slider("Count threshold for 'sustained' (calibration only)", 1, 8, gates.RATE_THR, 1, key=_k(iid, "w_thr"))

    def ctx(jr):
        rows = _cal_rows()
        ok = sum(1 for r in rows if (r["family"] == "sustained") == (r["count"] >= thr))
        ui.table([{"case": r["case"], "family": r["family"], "count": r["count"], "decoded sustained?": "yes" if r["count"] >= thr else "no"} for r in rows])
        st.caption(f"Calibration cases only: threshold {thr} gets {ok} of {len(rows)} right. The held-out cases appear after you pass this gate.")
        state.observe(iid, "thr", thr)

    def after(jr):
        held = _cal_rows("heldout")
        ui.table([{"case": r["case"], "family": r["family"], "count": r["count"], "decoded sustained?": "yes" if r["count"] >= gates.RATE_THR else "no"} for r in held])

    _gate("m5_decode", iid, ctx, after)


def _energy(config: dict, iid: str) -> None:
    def ctx(jr):
        rows = _cal_rows()
        ui.table([{"family": r["family"], "spike count": r["count"]} for r in rows])
        st.caption("The only quantity this simulation measures is the spike count - it has no energy model.")

    _gate("m5_energy", iid, ctx)


# =================================================================================== timing (Mission 6) ========================================================================
def _latency(config: dict, iid: str) -> None:
    def ctx(jr):
        a, b = gates._lat_run(0.9), gates._lat_run(1.0)
        _plot(F.raster_figure({"I = 0.9": a["run"]["spikes"], "I = 1.0": b["run"]["spikes"]}, 80, onset=S.ONSET, title="Latency ruler: onset at step 5, first spike of each lane", hover=False), iid, "ra")
        st.latex(r"\text{latency}=t_{\text{first}}-t_{\text{onset}}")

    _gate("m6_latency", iid, ctx)


def _isi(config: dict, iid: str) -> None:
    def ctx(jr):
        sp = gates._lat_run(0.9)["run"]["spikes"]
        _plot(F.raster_figure({"I = 0.9": sp}, 80, onset=S.ONSET, title="Spike train", hover=False), iid, "ra")
        _plot(F.isi_figure(M.isis(sp), hover=False), iid, "isi")
        st.latex(r"ISI_k=t_{k+1}-t_k")

    _gate("m6_isi", iid, ctx)


def _ratetiming(config: dict, iid: str) -> None:
    dec = st.radio("Decoder feature", ["rate (spike count)", "timing (first interval)"], horizontal=True, key=_k(iid, "w_dec"))

    def ctx(jr):
        cases = [("near", {"onsets": (5, 11)}), ("near", {"onsets": (5, 12)}), ("far", {"onsets": (5, 25)}), ("far", {"onsets": (5, 27)})]
        trains = {f"{f} {k + 1}": M.case_run(f, sp, CFG2)["run"]["spikes"] for k, (f, sp) in enumerate(cases)}
        _plot(F.raster_figure(trains, 80, title="Two close pairs and two far pairs", hover=False), iid, "ra")
        rows = []
        for k, (f, sp) in enumerate(cases):
            ft = M.case_run(f, sp, CFG2)["features"]
            rows.append({"train": f"{f} {k + 1}", "feature value": ft["count"] if dec.startswith("rate") else ft["isi"]})
        ui.table(rows)
        state.observe(iid, "dec", dec)

    _gate("m6_ratetiming", iid, ctx)


def _paired(config: dict, iid: str) -> None:
    g = st.slider("Pulse gap", 2, 8, 5, 1, key=_k(iid, "w_gap"))

    def ctx(jr):
        cur = S.pulse_current((S.ONSET, S.ONSET + g), steps=40)
        run = M.lif_run(cur, CFG2)
        _plot(F.current_figure(cur, hover=False, title="Input pulses (two steps of 4.0 each)"), iid, "in")
        _plot(F.trace_figure(run, 0.6, title="Events and paused steps (R = 2)"), iid, "tr")
        state.observe(iid, "gap", g)

    _gate("m6_paired", iid, ctx)


def _jitter(config: dict, iid: str) -> None:
    amp = st.slider("Jitter amplitude (steps)", 0, 2, 2, 1, key=_k(iid, "w_amp"))

    def ctx(jr):
        base = S.pulse_current((5, 11))
        trains = {f"shift {k:+d}": M.lif_run(M.jittered(base, k), CFG2)["spikes"] for k in range(-amp, amp + 1)}
        _plot(F.raster_figure(trains, 40, title="Raster fan: the same pulse pair shifted", hover=False), iid, "ra")
        state.observe(iid, "amp", amp)

    _gate("m6_jitter", iid, ctx)


def _decoder6(config: dict, iid: str) -> None:
    thr = st.slider("Latency threshold (calibration only)", 1, 12, gates.LAT_THR_PREVIEW, 1, key=_k(iid, "w_thr"))

    def ctx(jr):
        rows = _cal_rows()
        ok = sum(1 for r in rows if (r["latency"] is not None and r["latency"] >= thr) == (r["family"] == "sustained"))
        ui.table([{"case": r["case"], "family": r["family"], "latency": r["latency"], "decoded sustained?": "yes" if r["latency"] is not None and r["latency"] >= thr else "no"} for r in rows])
        st.caption(f"Calibration cases only: threshold {thr} gets {ok} of {len(rows)} right. Held-out cases appear after the gate.")
        state.observe(iid, "thr", thr)

    def after(jr):
        rows = _cal_rows("heldout")
        ui.table([{"case": r["case"], "family": r["family"], "latency": r["latency"], "decoded sustained?": "yes" if r["latency"] is not None and r["latency"] >= gates.LAT_THR_PREVIEW else "no"} for r in rows])

    _gate("m6_decoder", iid, ctx, after)


def _lost(config: dict, iid: str) -> None:
    view = st.radio("View", ["full spike trains", "counts only"], horizontal=True, key=_k(iid, "w_view"))

    def ctx(jr):
        cases = S.CASES["calibration"][::2]
        trains = {f"{f}": M.case_run(f, sp, CFG2)["run"]["spikes"] for f, sp in cases}
        if view == "full spike trains":
            _plot(F.raster_figure(trains, 80, title="Four calibration trains (one per family)", hover=False), iid, "ra")
        else:
            _plot(F.bars_figure({k: float(len(v)) for k, v in trains.items()}, "Only the count survives", "spikes", hover=False), iid, "bar")
        state.observe(iid, "view", view)

    _gate("m6_lost", iid, ctx)


def _claim6(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"family": r["family"], "count": r["count"], "first interval": r["isi"], "latency": r["latency"]} for r in _cal_rows()])
        st.caption("Codebook report: code, feature, time window, caveat - then the conclusion the table supports.")

    _gate("m6_claim", iid, ctx)


_VIEWS = {("rate", "count"): _count, ("rate", "window"): _window, ("rate", "pattern"): _pattern, ("rate", "sweep"): _sweep, ("rate", "tuning"): _tuning5, ("rate", "trials"): _trials, ("rate", "decode"): _decode5,
          ("rate", "energy"): _energy, ("timing", "latency"): _latency, ("timing", "isi"): _isi, ("timing", "ratetiming"): _ratetiming, ("timing", "paired"): _paired, ("timing", "jitter"): _jitter,
          ("timing", "decoder"): _decoder6, ("timing", "lost"): _lost, ("timing", "claim"): _claim6}
