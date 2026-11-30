"""Arc 8 stress lab (Missions 7-8): noise, a declared missing interval, an oversized step in a separately bounded DIAGNOSTIC sandbox, too few modes, a window that is too short, a one-variable
repair, a scope checklist - and the capstone, the Window-Defence Dossier: choose a held-out benchmark, set theta / dt / d, run, reconstruct, benchmark against an exact buffer and a leaky trace,
defend a limitation and commit.

Modes / views (each used by exactly one mission stage):
  stress  : case | missing | noise | oversized | fewmodes | wrongwindow | recovery | risk
  dossier : hypothesis | params | dimension | run | reconstruct | baseline | defend | commit
Gate views show only givens before the gate passes; measured quantities are read from plots by hovering and never printed as text. The oversized-step sandbox is DIAGNOSTIC ONLY: it is flagged on
screen, its output is never stored, and no commit gate accepts it. Every number comes from cc8_model (widgets are `w_*`, charts `c_*`; the capstone settings widgets reuse their gate field ids)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc8_figures as F
from components.cognitive_computing import cc8_gates as gates
from components.cognitive_computing import cc8_journal as J
from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing import cc8_state as state
from components.cognitive_computing import cc8_ui as ui

MODES = ("stress", "dossier")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "stress"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc8_stress_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None, custom_fields: tuple = ()) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after, custom_fields=custom_fields)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


# =================================================================================== stress (Mission 7) =========================================================================
def _case(config: dict, iid: str) -> None:
    variant = st.radio("Stress variant to look at", ["missing interval", "noise", "sharp pulse"], horizontal=True, key=_k(iid, "w_variant"))

    def ctx(jr):
        if variant == "missing interval":
            fig = F.signal_figure("two_tone", dt=0.05, title="gap_stress_v1: the declared gap is shaded (those samples are missing)")
            fig.add_vrect(x0=S.GAP[0], x1=S.GAP[1], fillcolor=F.RED, opacity=0.12, line_width=0, annotation_text="missing samples", annotation_font_size=F.FONT, annotation_position="top left")
        elif variant == "noise":
            rec = M.record("two_tone", 0.01, 0.2)
            fig = F.curve_figure({"clean signal": (rec["t"], rec["clean"]), "noisy observation": (rec["t"], [v for v in rec["observed"]])}, "noise_stress_v1: a seeded noisy observation of the same signal", "time (seconds)", "value", hover=False)
        else:
            fig = F.signal_figure("pulse", title="A sharp 0.3 s pulse on a slow wave")
        _plot(fig, iid, "tr")
        state.observe(iid, "variant", variant)

    _gate("m7_case", iid, ctx)


def _missing(config: dict, iid: str) -> None:
    def ctx(jr):
        fig = F.signal_figure("two_tone", title="The declared gap (shaded): missing is not the same as zero")
        fig.add_vrect(x0=S.GAP[0], x1=S.GAP[1], fillcolor=F.RED, opacity=0.12, line_width=0, annotation_text="no readings", annotation_font_size=F.FONT, annotation_position="top left")
        _plot(fig, iid, "tr")
        r = gates.gap_runs()
        _plot(F.bars_figure({"hold (vs clean)": r["hold"]["mae"], "zero-fill (vs zero-filled record)": r["zero"]["mae"], "mask (observed samples only)": r["mask"]["mae"]}, "MAE under three missing-data policies (hover to read)", "MAE", hover=True), iid, "bar")
        st.caption("'zero' invents readings of 0 and scores against them; 'hold' repeats the last reading; 'mask' injects nothing and scores only the samples that were really observed.")

    _gate("m7_missing", iid, ctx)


def _noise(config: dict, iid: str) -> None:
    sg = st.slider("Noise σ", 0.0, S.NOISE_MAX, 0.2, 0.05, key=_k(iid, "w_sigma"))

    def ctx(jr):
        t = gates.E("two_tone", 1.0, 0.01, 4, round(sg, 4), None, "hold", "truth")["mae"]
        rc = gates.E("two_tone", 1.0, 0.01, 4, round(sg, 4), None, "hold", "record")["mae"]
        _plot(F.bars_figure({"against the clean signal": t, "against the noisy record": rc}, f"MAE at σ = {sg:g} (hover to read)", "MAE", hover=True), iid, "bar")
        st.caption("The memory sees the noisy samples; the question is which target the error should be measured against. The gate fixes σ = 0.2.")
        state.observe(iid, "sigma", round(sg, 2))

    _gate("m7_noise", iid, ctx)


def _oversized(config: dict, iid: str) -> None:
    c = st.columns(2)
    dt = c[0].select_slider("Δt (seconds), θ = 1 s", options=[0.05, 0.1, 0.15, 0.2, 0.3, 0.5], value=0.2, key=_k(iid, "w_dt"))
    d = c[1].slider("Dimension d", 1, 6, 6, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        st.warning("DIAGNOSTIC ONLY - this sandbox relaxes the step-ratio cap to show how the Euler update fails. Nothing here can be saved or committed.")
        r = M.diagnostic_run(1.0, dt, d, 80)
        _plot(F.norm_figure(r["norms"], hover=True), iid, "tr")
        st.markdown(f"ρ = {r['rho']:g} " + ("(within the main-path cap)." if r["main_path_ok"] else "(above the main-path cap of 0.05, so a real run would be rejected)."))
        st.caption("The gate fixes d = 6, Δt = 0.2 s. The run halts if the state exceeds the diagnostic bound.")
        state.observe(iid, "combo", f"{dt}-{d}")

    _gate("m7_oversized", iid, ctx)


def _fewmodes(config: dict, iid: str) -> None:
    d = st.select_slider("Dimension d", options=[2, 4, 6], value=2, key=_k(iid, "w_d"))

    def ctx(jr):
        _plot(F.recon_figure(gates.E("pulse", 1.0, 0.01, d), 2.5, title=f"d = {d}: the sharp pulse (0.2-0.5 s back from t = 2.5 s)", hover=True), iid, "tr")
        state.observe(iid, "d", d)

    _gate("m7_fewmodes", iid, ctx)


def _wrongwindow(config: dict, iid: str) -> None:
    tau = st.slider("Event look-back τ (seconds)", 0.2, 1.6, 1.4, 0.2, key=_k(iid, "w_tau"))

    def ctx(jr):
        fig = F.curve_figure({"window [0, θ = 1.0 s]": ([0.0, 1.0], [0.0, 0.0]), "the event": ([tau], [0.0])}, "Is the event inside the window?", "look-back (seconds before now)", "(axis)", hover=False)
        _plot(fig, iid, "tr")
        st.caption("Inside the window." if tau <= 1.0 + 1e-9 else "Outside the window: no reconstruction is defined there.")
        state.observe(iid, "tau", round(tau, 2))

    _gate("m7_wrongwindow", iid, ctx)


def _recovery(config: dict, iid: str) -> None:
    d = st.select_slider("Change ONLY the dimension to…", options=[2, 3, 4, 6], value=4, key=_k(iid, "w_d"))

    def ctx(jr):
        _plot(F.curve_figure({"before (d = 2)": (gates.E("pulse", 1.0, 0.01, 2)["lags"], gates.E("pulse", 1.0, 0.01, 2)["estimates"][gates.E("pulse", 1.0, 0.01, 2)["times"].index(2.5)]),
                              f"after (d = {d})": (gates.E("pulse", 1.0, 0.01, d)["lags"], gates.E("pulse", 1.0, 0.01, d)["estimates"][gates.E("pulse", 1.0, 0.01, d)["times"].index(2.5)])},
                             "Before and after one change (pulse, t = 2.5 s)", "look-back τ (seconds)", "estimate", hover=True), iid, "tr")
        state.observe(iid, "d", d)

    _gate("m7_recovery", iid, ctx)


def _risk(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("**What this teaching model includes:** a fixed LMU-style state-space memory, explicit Euler integration, a shifted-Legendre read-out and error measured on a fixed grid.")
        st.markdown("**What it omits:** training of the memory, any exact recovery of history beyond the window, and any published benchmark result.")

    _gate("m7_risk", iid, ctx)


# =================================================================================== dossier (Mission 8) =========================================================================
def _hypothesis(config: dict, iid: str) -> None:
    def ctx(jr):
        bench = st.session_state.get(_k(iid, "bench")) or gates.cap_cfg(jr)["bench"]
        _plot(F.signal_figure(bench, title=f"Benchmark preview: {S.SIGNAL_TEXT[bench]}"), iid, "tr")
        st.caption("The three held-out signals are used only to report the final result - never to choose a setting.")

    _gate("m8_hypothesis", iid, ctx)


def _params(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        c = st.columns(2)
        th = c[0].select_slider("Window θ (seconds)", options=list(S.THETA_CHOICES), value=cfg["theta"], key=_k(iid, "theta"))
        dt = c[1].select_slider("Sample interval Δt (seconds)", options=list(S.DT_CHOICES), value=cfg["dt"], key=_k(iid, "dt"))
        msg = M.validate_setting(th, dt, 1)
        (st.success if msg is None else st.warning)(f"ρ = Δt/θ = {dt / th:g}: " + ("accepted on the main path." if msg is None else f"refused - {msg}"))
        _plot(F.signal_figure(cfg["bench"], S.NOW, th, dt=dt if dt >= 0.025 else None, title=f"Benchmark with your window at now = {S.NOW:g} s" + (f" and samples every {dt:g} s" if dt >= 0.025 else "")), iid, "tr")

    _gate("m8_params", iid, ctx, custom_fields=("theta", "dt"))


def _dimension8(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        d = st.slider("Dimension d", 1, 6, int(cfg["d"]), 1, key=_k(iid, "d"))
        _plot(F.basis_figure(tuple(range(d)), None, f"The basis bank for d = {d}", hover=False), iid, "tr")
        ui.table([{"quantity": "numbers kept by the state", "value": d}, {"quantity": "multiply-adds per update", "value": M.ops(d, 1)}, {"quantity": "numbers an exact buffer keeps", "value": round(cfg["theta"] / cfg["dt"]) + 1}])

    _gate("m8_dimension", iid, ctx, custom_fields=("d",))


def _run8(config: dict, iid: str) -> None:
    def ctx(jr):
        e = gates.cap_exp(jr)
        _plot(F.state_figure(e["states"], e["dt"], f"State coefficients for your configuration (hover to read t = {S.NOW:g} s)", hover=True, mark=S.NOW), iid, "tr")
        c = gates.cap_cfg(jr)
        st.caption(f"Benchmark: {c['bench']}; θ = {c['theta']:g} s, Δt = {c['dt']:g} s, d = {c['d']}, seed-free deterministic run.")

    _gate("m8_run", iid, ctx)


def _reconstruct8(config: dict, iid: str) -> None:
    def ctx(jr):
        e = gates.cap_exp(jr)
        _plot(F.recon_figure(e, S.NOW, title=f"Your reconstruction of the window at t = {S.NOW:g} s", hover=True), iid, "tr")
        _plot(F.errlag_figure(e, "Error by look-back for your configuration", hover=True), iid, "er")

    _gate("m8_reconstruct", iid, ctx)


def _baseline8(config: dict, iid: str) -> None:
    sel = st.multiselect("Show", ["your state", "leaky trace (d = 1)", "exact ring buffer"], default=["your state", "leaky trace (d = 1)", "exact ring buffer"], key=_k(iid, "w_sel"))

    def ctx(jr):
        c = gates.cap_cfg(jr)
        e, lk = gates.cap_exp(jr), M.leaky_baseline(c["bench"], c["theta"], c["dt"])
        items = {}
        if "your state" in sel:
            items["your state"] = e["mae"]
        if "leaky trace (d = 1)" in sel:
            items["leaky trace (d = 1)"] = lk["mae"]
        if "exact ring buffer" in sel:
            items["exact ring buffer"] = 0.0
        _plot(F.bars_figure(items or {"(select a baseline)": 0.0}, "MAE of each method on the same cells (hover to read)", "MAE", hover=True), iid, "bar")
        st.caption("A fair comparison scores every method on the same benchmark signal, evaluation times and look-backs.")
        state.observe(iid, "sel", tuple(sel))

    _gate("m8_baseline", iid, ctx)


def _defend8(config: dict, iid: str) -> None:
    def ctx(jr):
        c = gates.cap_cfg(jr)
        ui.table([{"board": "task", "entry": f"remember the last {c['theta']:g} s of a '{c['bench']}' signal sampled every {c['dt']:g} s"}, {"board": "measured result", "entry": "your MAE, the leaky-trace MAE and the buffer's cost (previous stages)"},
                  {"board": "failure boundary", "entry": "fewer modes lose sharp detail; steps above ρ = 0.05 are refused"}])

    _gate("m8_defend", iid, ctx)


def dossier(jr: dict, iid: str = "dossier") -> None:
    st.markdown("##### Time-window report")
    st.markdown(f"**Case.** {S.DATASET_ID}: tuning signals {', '.join(S.TUNING_IDS)}; held-out evaluation signals {', '.join(S.EVAL_IDS)}. {S.FIDELITY}")
    cr = jr.get("capstone_record")
    if cr:
        c = cr["config"]
        st.markdown(f"**Configuration.** benchmark {c['bench']}, θ = {c['theta']:g} s, Δt = {c['dt']:g} s (ρ = {cr['rho']:g}), d = {c['d']}; stability indicator {cr['indicator']:.4f}; {cr['steps']} updates, {cr['ops']} multiply-adds.")
        st.markdown(f"**Result.** MAE {cr['mae']:.4f}, RMSE {cr['rmse']:.4f} over {cr['evaluation_cells']} evaluation cells.")
        b = cr.get("baselines")
        st.markdown("**Baselines.** " + (f"d = 1 leaky trace MAE {b['leaky_d1_mae']:.4f}; exact ring buffer stores {b['buffer']['values_stored']} values with zero error; buffer-to-state ratio {b['buffer_to_state_ratio']:.2f}." if b else "not yet recorded"))
    else:
        st.caption("The configuration and its metrics appear once you have recorded the benchmark, θ, Δt and d.")
    st.markdown("**Diagnostics.** Instability runs are diagnostic only and are never stored; the main path refused any ρ above 0.05.")
    lim = jr.get("limitations") or []
    st.markdown("**Claim and caveats.** " + (f"{lim[0]['claim']} Caveats: {', '.join(lim[0]['caveats'])}." if lim else "not yet recorded"))
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(ui.check_rows(jr))


def _commit(config: dict, iid: str) -> None:
    def after(jr):
        st.success("Report committed: " + (f"stage **{J.STAGE_FINAL}** reached." if jr.get("current_stage") == J.STAGE_FINAL else "stage not yet reached - check the list below."), icon="✅")
        ui.table(ui.check_rows(jr))
        ui.artifact_panel(iid, "cc8_time_window_labbook.json")

    _gate("m8_commit", iid, lambda jr: dossier(jr, iid), after)


_VIEWS = {("stress", "case"): _case, ("stress", "missing"): _missing, ("stress", "noise"): _noise, ("stress", "oversized"): _oversized, ("stress", "fewmodes"): _fewmodes, ("stress", "wrongwindow"): _wrongwindow,
          ("stress", "recovery"): _recovery, ("stress", "risk"): _risk, ("dossier", "hypothesis"): _hypothesis, ("dossier", "params"): _params, ("dossier", "dimension"): _dimension8, ("dossier", "run"): _run8,
          ("dossier", "reconstruct"): _reconstruct8, ("dossier", "baseline"): _baseline8, ("dossier", "defend"): _defend8, ("dossier", "commit"): _commit}
