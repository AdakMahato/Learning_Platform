"""Arc 7 decode lab (Missions 7-8): tuning curves (sweep, measure, peak, gain and offset, noisy trials, a nearest-code decoder, extrapolation, a report) and the capstone, Pulse Forensics:
inspect an unlabeled recording, choose features, calibrate on calibration cases only, score the held-out cases once, stress the code, write the evidence and commit.

Modes / views (each used by exactly one mission stage):
  tuning    : sweep | measure | peak | gain | noisy | nearest | extrapolate | report
  forensics : hypothesis | raster | feature | calibrate | heldout | stress | evidence | commit
Gate views show only givens before the gate passes; computed results appear afterwards. Held-out recordings are never used to set a parameter. Every number comes from cc7_model
(widgets are `w_*`, charts `c_*`; the capstone settings sliders reuse their gate field ids on purpose and are collected by the generic renderer)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc7_figures as F
from components.cognitive_computing import cc7_gates as gates
from components.cognitive_computing import cc7_journal as J
from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import cc7_state as state
from components.cognitive_computing import cc7_ui as ui

MODES = ("tuning", "forensics")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "tuning"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc7_decode_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None, custom_fields: tuple = ()) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after, custom_fields=custom_fields)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


def _trains(rows: tuple, steps: int = gates.HERE) -> dict[str, list[int]]:
    cfg = M.LIFConfig(refractory=S.TUNING["refractory"])
    return {f"s = {gates.fmt(r['s'])}": M.lif_run([M.tuning_drive(r["s"])] * steps, cfg)["spikes"] for r in rows}


# =================================================================================== tuning (Mission 7) ========================================================================
def _sweep(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.sweep_cfg(jr)
        c = st.columns(3)
        lo = c[0].slider("Sweep start", 0.0, 0.5, float(cfg["lo"]), 0.05, key=_k(iid, "lo"))
        hi = c[1].slider("Sweep end", 0.3, 0.8, float(cfg["hi"]), 0.05, key=_k(iid, "hi"))
        n = c[2].slider("Number of values", 3, 12, int(cfg["n"]), 1, key=_k(iid, "n"))
        valid = hi - lo >= 0.2 - 1e-9
        if valid:
            vals = M.sweep_values(lo, hi, n)
            fig = F.curve_figure({"stimulus axis (tested values)": (vals, [0.0] * len(vals))}, "The values you would test (the axis stops where your sweep stops)", "stimulus value s", "(axis)", hover=False)
            _plot(fig, iid, "ax")
        else:
            st.warning("Leave at least 0.2 between the start and the end of the sweep.")

    _gate("m7_sweep", iid, ctx, custom_fields=("lo", "hi", "n"))


def _measure(config: dict, iid: str) -> None:
    def ctx(jr):
        rows = gates.cap_rows(jr)
        _plot(F.raster_figure(_trains(rows), gates.HERE, title="Raster grid: one deterministic trial per tested value (100 steps, R = 3)", hover=False), iid, "ra")
        st.caption("Your sweep from the previous stage. The gate asks for one cell of this grid.")

    _gate("m7_measure", iid, ctx)


def _peak(config: dict, iid: str) -> None:
    def ctx(jr):
        rows = gates.cap_rows(jr)
        vals = [r["s"] for r in rows]
        pick = st.select_slider("Move across the curve", options=vals, value=vals[0], format_func=gates.fmt, key=_k(iid, "w_pick"))
        _plot(F.tuning_figure(rows, highlight=pick, hover=False, title="Tuning curve for your sweep"), iid, "tu")
        state.observe(iid, "pick", pick)

    _gate("m7_peak", iid, ctx)


def _gain(config: dict, iid: str) -> None:
    c = st.columns(2)
    centre = c[0].select_slider("Centre of the curve", options=[0.3, 0.4, 0.5, 0.6], value=0.4, key=_k(iid, "w_centre"))
    gain = c[1].select_slider("Gain", options=[0.6, 0.8, 1.0, 1.2], value=1.0, key=_k(iid, "w_gain"))

    def ctx(jr):
        _plot(F.tuning_figure(gates.default_rows(), hover=False, extra={"changed": gates.default_rows(gain=gain, center=centre)}, title="Default curve and the changed curve (change one parameter at a time)"), iid, "tu")
        st.caption("Centre = horizontal shift. Gain = vertical scale. The gate fixes centre 0.5 and gain 0.6.")
        state.observe(iid, "combo", f"{centre}-{gain}")

    _gate("m7_gain", iid, ctx)


def _noisy(config: dict, iid: str) -> None:
    c = st.columns(2)
    sg = c[0].slider("Noise σ", 0.0, S.NOISE_MAX, gates.NOISY_SIGMA, 0.05, key=_k(iid, "w_sigma"))
    nt = c[1].slider("Trials", 1, S.TRIALS_MAX, gates.NOISY_TRIALS, 1, key=_k(iid, "w_trials"))

    def ctx(jr):
        counts = gates.tuning_noisy_counts(gates.NOISY_S, round(sg, 4), nt)
        _plot(F.bars_figure({f"trial {k + 1}": v for k, v in enumerate(counts)}, f"Per-trial counts at s = {gates.NOISY_S:g}", "spikes in 100 steps", hover=False), iid, "bar")
        st.caption(f"Dials: σ = {sg:g}, {nt} trial(s). The gate fixes σ = {gates.NOISY_SIGMA:g} and {gates.NOISY_TRIALS} trials.")
        state.observe(iid, "sigma", round(sg, 2))

    _gate("m7_noisy", iid, ctx)


def _nearest(config: dict, iid: str) -> None:
    def ctx(jr):
        book = gates.codebook()
        _plot(F.codebook_figure(book, {"A": gates.QUERY_A, "B": gates.QUERY_B}), iid, "cb")
        ui.table([{"class": k, "mean count": round(v[0], 3), "mean first interval": round(v[1], 3)} for k, v in book.items()])
        st.latex(r"d=\sqrt{(\Delta\text{count})^2+(\Delta\text{interval})^2}")

    _gate("m7_nearest", iid, ctx)


def _extrapolate(config: dict, iid: str) -> None:
    def ctx(jr):
        c = gates.sweep_cfg(jr)
        fig = F.tuning_figure(gates.cap_rows(jr), hover=False, title="Your measured sweep and three proposed queries")
        fig.add_vrect(x0=c["lo"], x1=c["hi"], fillcolor=F.TEAL, opacity=0.07, line_width=0, annotation_text="tested range", annotation_font_size=F.FONT, annotation_position="top left")
        for s, n in ((0.15, "q1"), (0.4, "q2"), (0.95, "q3")):
            fig.add_vline(x=s, line=dict(color=F.RED, dash="dot"), annotation_text=n, annotation_font_size=F.FONT)
        fig.update_xaxes(range=[-0.02, 1.0])
        _plot(fig, iid, "tu")

    _gate("m7_extrapolate", iid, ctx)


def _report(config: dict, iid: str) -> None:
    def ctx(jr):
        rows = gates.cap_rows(jr)
        _plot(F.tuning_figure(rows, hover=False, title="The evidence card: your measured tuning curve"), iid, "tu")
        ui.table([{"stimulus s": gates.fmt(r["s"]), "spikes in 100 steps": r["n"]} for r in rows])

    _gate("m7_report", iid, ctx)


# =================================================================================== forensics (Mission 8) ====================================================================
def _hypothesis(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("**Four designed families** populate the case file: one brief pulse, two close pulses, two far-apart pulses and a sustained current. Eight held-out recordings come from them; their labels stay hidden until you are done.")
        ui.table([{"family": S.FAMILY_TEXT[f]} for f in S.FAMILIES])

    _gate("m8_hypothesis", iid, ctx)


def _raster8(config: dict, iid: str) -> None:
    def ctx(jr):
        pick = st.session_state.get(_k(iid, "case")) or str(gates.forensics_cfg(jr)["case"])
        try:
            i = int(pick)
        except (TypeError, ValueError):
            i = 3
        fam, spec = S.CASES["heldout"][i - 1]
        run = M.case_run(fam, spec, gates.DEC_CFG)
        _plot(F.raster_figure({f"recording {i}": run["run"]["spikes"]}, S.LENGTH, onset=None, title=f"Recording {i} (family hidden)"), iid, "ra")
        st.caption("Pick a recording below, count its event markers and enter the number.")

    _gate("m8_raster", iid, ctx)


def _feature(config: dict, iid: str) -> None:
    def ctx(jr):
        book = gates.codebook()
        ui.table([{"family": k, "mean count": round(v[0], 3), "mean first interval": round(v[1], 3)} for k, v in book.items()])
        st.caption("Calibration means only. Which features separate the four families, and which pair do equal counts leave tied?")

    _gate("m8_feature", iid, ctx)


def _calibrate(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.forensics_cfg(jr)
        thr = st.slider("Interval threshold (close if first interval ≤ threshold)", S.ISI_RANGE[0], S.ISI_RANGE[1], int(cfg["isi_thr"]), 1, key=_k(iid, "isi_thr"))
        pairs = [(f, M.case_run(f, sp, gates.DEC_CFG)["features"]["isi"]) for f, sp in S.CASES["calibration"] if f in ("near", "far")]
        right = sum(1 for f, i in pairs if (i <= thr) == (f == "near"))
        ui.table([{"calibration case": f"{f} {k + 1}", "first interval": i, "decoded": "close" if i <= thr else "far"} for k, (f, i) in enumerate(pairs)])
        st.caption(f"Calibration cases only: this threshold separates {right} of {len(pairs)}. Held-out recordings are not shown here.")
        state.observe(iid, "thr", thr)

    _gate("m8_calibrate", iid, ctx, custom_fields=("isi_thr",))


def _heldout(config: dict, iid: str) -> None:
    def ctx(jr):
        thr = gates.forensics_cfg(jr)["isi_thr"]
        trains = {f"recording {k + 1}": M.case_run(f, sp, gates.DEC_CFG)["run"]["spikes"] for k, (f, sp) in enumerate(S.CASES["heldout"])}
        _plot(F.raster_figure(trains, S.LENGTH, title="Eight held-out recordings (families hidden)", hover=False), iid, "ra")
        st.caption(f"Decoder: count ≥ {S.COUNT_SUSTAINED} → sustained; 1 → brief; 2-3 spikes → close if the first interval ≤ {thr} (your calibrated threshold), otherwise far. Do not change it.")

    def after(jr):
        e = gates.held_eval(jr)
        _plot(F.confusion_figure(e["confusion"]), iid, "cm")
        ui.table([{"recording": k + 1, "true family": r["family"], "decoded": r["pred"]} for k, r in enumerate(e["rows"])])

    _gate("m8_heldout", iid, ctx, after)


def _stress(config: dict, iid: str) -> None:
    sc = st.select_slider("Drive scale", options=list(gates.stress_scales()), value=1.0, format_func=gates.fmt, key=_k(iid, "w_scale"))

    def ctx(jr):
        trains = {f"recording {k + 1}": M.case_run(f, sp, gates.DEC_CFG, sc)["run"]["spikes"] for k, (f, sp) in enumerate(S.CASES["heldout"])}
        _plot(F.raster_figure(trains, S.LENGTH, title=f"The same eight recordings at drive scale {sc:g}", hover=False), iid, "ra")
        st.caption("Scale each recording's input current. Decoded labels appear after the gate; look for the scale where the evidence disappears.")
        state.observe(iid, "scale", sc)

    def after(jr):
        ui.table(gates.stress_rows(jr))

    _gate("m8_stress", iid, ctx, after)


def _evidence(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("Compose the claim from the evidence you recorded: the calibrated threshold, the held-out score and the stress boundary.")
        ui.table([{"evidence": "calibrated interval threshold", "value": gates.forensics_cfg(jr)["isi_thr"]}, {"evidence": "held-out recordings", "value": "8 synthetic recordings of 4 designed families"}])

    _gate("m8_evidence", iid, ctx)


def dossier(jr: dict, iid: str = "dossier") -> None:
    st.markdown("##### Pulse forensics dossier")
    st.markdown(f"**Case.** {S.DATASET_ID}: four designed families, {len(S.CASES['calibration'])} calibration and {len(S.CASES['heldout'])} held-out recordings. {S.FIDELITY}")
    dr = jr.get("decoder_record")
    st.markdown("**Decoder.** " + (f"interval threshold {dr['isi_threshold']} (valid on calibration for {dr['calibration_interval'][0]}…{dr['calibration_interval'][1] - 1}); calibrated on {dr['calibrated_on']}." if dr else "not yet recorded"))
    ho = (dr or {}).get("heldout")
    st.markdown("**Held-out score.** " + (f"{ho['correct']} of {ho['of']} correct." if ho else "not yet recorded"))
    sr = jr.get("stress_record")
    st.markdown("**Stress boundary.** " + (f"accuracy first falls below the nominal score at drive scale {sr['fail_scale']:g}." if sr else "not yet recorded"))
    tr = jr.get("tuning_record")
    st.markdown("**Tuning (earlier mission).** " + (f"peak at s = {tr['peak']:g} (rate {tr['peak_rate']:.3f} per step) over the sweep {tr['sweep']['lo']:g}-{tr['sweep']['hi']:g}." if tr else "not yet recorded"))
    lim = jr.get("limitations") or []
    st.markdown("**Claim and caveats.** " + (f"{lim[0]['claim']} Caveats: {', '.join(lim[0]['caveats'])}." if lim else "not yet recorded"))
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(ui.check_rows(jr))


def _commit(config: dict, iid: str) -> None:
    def after(jr):
        st.success("Dossier committed: " + (f"stage **{J.STAGE_FINAL}** reached." if jr.get("current_stage") == J.STAGE_FINAL else "stage not yet reached - check the list below."), icon="✅")
        ui.table(ui.check_rows(jr))
        ui.artifact_panel(iid, "cc7_spike_signal_labbook.json")

    _gate("m8_commit", iid, lambda jr: dossier(jr, iid), after)


_VIEWS = {("tuning", "sweep"): _sweep, ("tuning", "measure"): _measure, ("tuning", "peak"): _peak, ("tuning", "gain"): _gain, ("tuning", "noisy"): _noisy, ("tuning", "nearest"): _nearest,
          ("tuning", "extrapolate"): _extrapolate, ("tuning", "report"): _report, ("forensics", "hypothesis"): _hypothesis, ("forensics", "raster"): _raster8, ("forensics", "feature"): _feature,
          ("forensics", "calibrate"): _calibrate, ("forensics", "heldout"): _heldout, ("forensics", "stress"): _stress, ("forensics", "evidence"): _evidence, ("forensics", "commit"): _commit}
