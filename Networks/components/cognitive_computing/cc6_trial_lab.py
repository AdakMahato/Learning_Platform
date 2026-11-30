"""Arc 6 trial lab (Missions 6-8): the long-delay trial with a trained one-unit Elman cell and hand-set gated diagnostics, where memory breaks, and the capstone recall dossier.

Modes / views (each used by exactly one mission stage):
  trial    : ladder | train | horizon | gated | distractor | carry | metric | followup
  breaks   : reset | saturation | flood | boundary | clip_trunc | repair | postmortem | range
  capstone : hypothesis | delay | baseline | train | gates | failure | limit | commit
Only the Elman cell is trained; LSTM/GRU traces are always labelled controlled diagnostics. Gate views show only givens before the gate passes; every number comes from cc6_model."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc6_figures as F
from components.cognitive_computing import cc6_gates as gates
from components.cognitive_computing import cc6_journal as J
from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing import cc6_state as state
from components.cognitive_computing import cc6_ui as ui

MODES = ("trial", "breaks", "capstone")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "trial"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc6_trial_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None, custom_fields: tuple = ()) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after, custom_fields=custom_fields)


# =================================================================================== trial (Mission 6) =========================================================================
def _ladder(config: dict, iid: str) -> None:
    d = st.slider("Select a delay", 1, 10, 4, 1, key=_k(iid, "d"))

    def ctx(jr):
        rows = list(gates._ladder())
        st.plotly_chart(F.ladder_figure(rows, d), key=_k(iid, "lad"))
        r = rows[d - 1]
        st.markdown(f"Delay **{d}**: training recall {r['train_recall']:.3f}, validation recall **{r['val_recall']:.3f}** (chance = 0.5).")
        st.caption("Identical settings at every delay: one hidden unit, η = 0.1, 150 epochs, fixed seed, eight training and eight validation sequences.")

    _gate("m6_ladder", iid, ctx)


def _train(config: dict, iid: str) -> None:
    def ctx(jr):
        r = gates._run(4)
        st.plotly_chart(F.curves_figure(r, "Delay-4 run: training and validation loss and recall"), key=_k(iid, "cur"))
        st.markdown(f"Settings: hidden {r['config']['hidden']}, η = {r['config']['lr']}, {r['config']['epochs']} epochs, seed {r['config']['seed']}. Gradients come from sequences {', '.join(r['gradient_sequences'])}.")

    _gate("m6_train", iid, ctx)


def _horizon(config: dict, iid: str) -> None:
    def ctx(jr):
        p = M.final_params(gates._run(8))
        seq = S.build_sequences(8)["train"][0]
        hz = M.horizon(p, seq["x"], seq["target"])
        st.plotly_chart(F.horizon_figure(hz, None, "Gradient horizon for the delay-8 cell (one training sequence)"), key=_k(iid, "hz"))
        st.latex(r"\log_{10}\frac{\lVert\delta_T\rVert}{\lVert\delta_0\rVert}")

    _gate("m6_horizon", iid, ctx)


def _gated(config: dict, iid: str) -> None:
    def ctx(jr):
        seq = S.GATE_SEQ
        elman = [float(h[0]) for h in M.forward(M.final_params(gates._run(4)), [1.0] + list(seq[1:5]))["h"]]
        st.plotly_chart(F.trace_figure({"trained Elman (delay 4)": elman, "LSTM keeper (hand-set)": [s["h"] for s in M.lstm_run(seq, S.PROFILES["keeper"])], "GRU keeper (hand-set)": [s["h"] for s in M.gru_run(seq, S.GRU_PROFILES["keeper"])]},
                                       None, "Three-model timeline: one trained cell, two controlled diagnostics", "hidden state"), key=_k(iid, "tr"))
        st.caption("The gated traces use hand-set bias schedules; no gated model is trained in this arc.")

    _gate("m6_gated", iid, ctx)


def _distractor6(config: dict, iid: str) -> None:
    pos = st.slider("Distractor step to replay", 1, 4, 4, 1, key=_k(iid, "step"))
    val = st.select_slider("Value", options=[-1.0, -0.4, 0.4, 1.0], value=1.0, key=_k(iid, "val"))

    def ctx(jr):
        p = M.final_params(gates._run(4))
        seq = S.build_sequences(4)["val"][0]
        changed = M.with_distractor(seq, pos, val)
        st.plotly_chart(F.trace_figure({"original": M.hidden_trace(p, seq["x"]), f"step {pos} set to {val:+.1f}": M.hidden_trace(p, changed["x"])}, pos, "Hidden state of the delay-4 cell before and after one controlled change", "hidden state h"),
                        key=_k(iid, "tr"))
        st.caption("The gate fixes step 4 = +1.0 and asks for the change in the READOUT; your sliders replay other single changes.")
        state.observe(iid, "pos", (pos, val))

    _gate("m6_distractor", iid, ctx)


def _carry6(config: dict, iid: str) -> None:
    def ctx(jr):
        p = M.final_params(gates._run(4))
        st.plotly_chart(F.carry_figure(p, S.build_sequences(4)["train"][:2]), key=_k(iid, "carryfig"))
        st.caption("Two independent TRAINING sequences back to back: solid = state reset at the boundary, dashed = previous state carried in.")

    _gate("m6_carry", iid, ctx)


def _metric(config: dict, iid: str) -> None:
    def ctx(jr):
        p = M.final_params(gates._run(6))
        rows = [{"sequence": s["id"], "cue": f"{s['cue']:+.0f}", "readout": round(M.predict(p, s["x"]), 4)} for s in S.build_sequences(6)["val"]]
        ui.table(rows)
        st.caption("Sort each row by the sign of its readout against its cue.")

    _gate("m6_metric", iid, ctx, lambda jr: st.plotly_chart(F.confusion_figure(gates._conf()), key=_k(iid, "cm")))


def _followup(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.ladder_figure(list(gates._ladder()), 8, None, "The failure to explain: delay 8 with a one-unit cell"), key=_k(iid, "lad"))
        st.markdown("Plan one next experiment: change **one** setting, hold the rest, and state a prediction that the result could contradict.")

    _gate("m6_followup", iid, ctx)


# =================================================================================== breaks (Mission 7) ========================================================================
def _breset(config: dict, iid: str) -> None:
    pol = st.radio("Policy at the boundary", ["reset to 0", "carry over"], key=_k(iid, "pol"), horizontal=True)

    def ctx(jr):
        p = M.final_params(gates._run(4))
        seqs = S.build_sequences(4)["val"][:3]
        st.plotly_chart(F.carry_figure(p, seqs, policy=pol), key=_k(iid, "carryfig"))
        r = F.carry_readout(p, seqs, pol)
        st.caption(f"Selected policy: {pol}. Sequence 2 starts from h = {r['start_state']:+.4f} and its first state is {r['first_state']:+.4f}. "
                   f"{'The previous example leaks into this one.' if r['leaks'] else 'Each example starts clean.'} The recall on all validation sequences is asked in the gate.")
        state.observe(iid, "pol", pol)

    _gate("m7_reset", iid, ctx)


def _bsat(config: dict, iid: str) -> None:
    z = st.slider("Pre-activation z", -4.0, 4.0, 0.0, 0.1, key=_k(iid, "z"))

    def ctx(jr):
        st.plotly_chart(F.saturation_figure(z), key=_k(iid, "sat"))
        state.observe(iid, "z", round(z, 1))

    _gate("m7_saturation", iid, ctx)


def _bflood(config: dict, iid: str) -> None:
    pos = st.slider("Distractor to toggle", 1, 4, 2, 1, key=_k(iid, "which"))
    on = st.toggle("Set it to +1", value=True, key=_k(iid, "on"))

    def ctx(jr):
        p = M.final_params(gates._run(4))
        seq = S.build_sequences(4)["val"][0]
        mod = M.with_distractor(seq, pos, 1.0) if on else seq
        st.plotly_chart(F.trace_figure({"original": M.hidden_trace(p, seq["x"]), "your change": M.hidden_trace(p, mod["x"])}, pos, "One distractor at a time (cue and target preserved)", "hidden state h"), key=_k(iid, "tr"))
        st.caption("The gate asks which single step shifts the READOUT most when set to +1, and by how much.")

    _gate("m7_flood", iid, ctx)


def _bboundary(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.ladder_figure(list(gates._ladder()), None, None, "Sweep only the delay (one-unit cell, identical settings)"), key=_k(iid, "lad"))

    _gate("m7_boundary", iid, ctx)


def _bclip(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"intervention": "clip the global norm", "keeps": "every contribution, rescaled", "drops": "nothing"}, {"intervention": "truncate the backward window", "keeps": "the latest steps", "drops": "distant contributions"},
                  {"intervention": "refuse the setting", "keeps": "the previous valid configuration", "drops": "the invalid run"}])

    _gate("m7_clip_trunc", iid, ctx)


def _brepair(config: dict, iid: str) -> None:
    hid = st.select_slider("Hidden size (change ONE setting)", options=[1, 2, 3], value=1, key=_k(iid, "h"))

    def ctx(jr):
        r = gates._run(8, int(hid))
        st.plotly_chart(F.curves_figure(r, f"Delay 8 with hidden = {hid}: same case, one setting changed"), key=_k(iid, "cur"))
        st.caption(f"Held fixed: delay 8, η = {S.LR_DEFAULT}, {S.EPOCHS_DEFAULT} epochs, seed {S.SEED_DEFAULT}, same sequences.")
        state.observe(iid, "h", hid)

    _gate("m7_repair", iid, ctx)


def _bpost(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.ladder_figure(list(gates._ladder()), 8), key=_k(iid, "lad"))
        p = M.final_params(gates._run(8))
        seq = S.build_sequences(8)["train"][0]
        st.plotly_chart(F.horizon_figure(M.horizon(p, seq["x"], seq["target"]), None, "Gradient horizon at delay 8"), key=_k(iid, "hz"))

    _gate("m7_postmortem", iid, ctx)


def _brange(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.ladder_figure(list(gates._ladder()), None, None, "What was tested: delays 1-10, one cell size, one seed"), key=_k(iid, "lad"))

    _gate("m7_range", iid, ctx, lambda jr: st.plotly_chart(F.ladder_figure(list(gates._ladder()), None, gates.supported_max(), "Supported range shaded"), key=_k(iid, "lad2")))


# =================================================================================== capstone (Mission 8) ======================================================================
def dossier(jr: dict, iid: str = "dossier") -> None:
    st.markdown("##### Recall dossier")
    cfg = gates.cap_cfg(jr)
    st.markdown(f"**Case.** {S.DATASET_ID}: 8 training and 8 validation sequences, cue at t = 0, readout after step {cfg['delay']}. {S.FIDELITY}")
    st.markdown("**Baselines.** always-guess +1 recalls 0.5 of the balanced validation sequences; the persistent-cue rule recalls 1.0.")
    rec = jr.get("training_record")
    if rec:
        c = rec["config"]
        st.markdown(f"**Elman reference.** hidden {c['hidden']}, η = {c['lr']}, {c['epochs']} epochs, seed {c['seed']}; final training loss {rec['final_train_loss']:.5f}, validation recall **{rec['final_val_recall']:.3f}** (training recall {rec['final_train_recall']:.3f}).")
        r = gates.cap_run(jr)
        st.plotly_chart(F.curves_figure(r, "Your reference run"), key=_k(iid, "dc"))
    else:
        st.caption("The training record appears once you have recorded the case and the settings.")
    gd = jr.get("gate_diagnostics")
    st.markdown("**Controlled gate diagnostics.** " + (f"LSTM keeper final cell state {gd['lstm_keeper']['c_final']:.4f}; GRU keeper final state {gd['gru_keeper']['h_final']:.4f}. {gd['label']}." if gd else "not yet recorded"))
    fc = jr.get("failure_comparison")
    st.markdown("**Failure comparison.** " + (f"recall {fc['val_recall_reset']:.3f} with a proper reset versus {fc['val_recall_carry_bug']:.3f} when the state is carried across sequences (a software bug)." if fc else "not yet recorded"))
    lim = jr.get("limitations") or []
    st.markdown("**Claim and caveats.** " + (f"{lim[0]['claim']} Caveats: {', '.join(lim[0]['caveats'])}." if lim else "not yet recorded"))
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(ui.check_rows(jr))


def _chypothesis(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("**The case.** A relay's beacon must reach the readout after a stream of distractors, and a status report claims the cue was kept. Your job is an evidence-based recommendation, not a verdict on every network.")
        seq = S.build_sequences(S.DELAY_DEFAULT)["train"][0]
        st.plotly_chart(F.timeline_figure(seq, None, None, "A sample case: cue, distractors, readout"), key=_k(iid, "tl"))

    _gate("m8_hypothesis", iid, ctx)


def _cdelay(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        d = st.slider("Delay (steps)", 1, 10, int(cfg["delay"]), 1, key=_k(iid, "delay"))
        seq = S.build_sequences(d)["train"][0]
        st.plotly_chart(F.timeline_figure(seq, d, None, f"Delay {d}: readout after step {d} (sequence length {d + 1})"), key=_k(iid, "tl"))

    _gate("m8_delay", iid, ctx, custom_fields=("delay",))


def _cbaseline(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        va = S.build_sequences(cfg["delay"])["val"]
        ui.table([{"sequence": s["id"], "cue": f"{s['cue']:+.0f}"} for s in va])
        st.markdown(f"Delay {cfg['delay']}. Score 'always +1' and 'repeat the first input' on these validation sequences.")

    _gate("m8_baseline", iid, ctx)


def _ctrain(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        c = st.columns(3)
        h = c[0].slider("Hidden units", 1, 3, int(cfg["hidden"]), 1, key=_k(iid, "hidden"))
        lr = c[1].slider("Learning rate η", S.LR_RANGE[0], S.LR_RANGE[1], float(cfg["lr"]), 0.001, key=_k(iid, "lr"), format="%.3f")
        ep = c[2].slider("Epochs", 1, S.EPOCH_MAX, int(cfg["epochs"]), 1, key=_k(iid, "epochs"))
        st.markdown(f"Delay {cfg['delay']} (from the previous stage), seed {S.SEED_DEFAULT}. Gradients use the 8 training sequences only; the 8 validation sequences evaluate.")
        st.caption(f"Settings in view: hidden {h}, η {lr:g}, {ep} epochs.")

    def after(jr):
        r = gates.cap_run(jr)
        st.plotly_chart(F.curves_figure(r, "Your bounded run"), key=_k(iid, "cur"))

    _gate("m8_train", iid, ctx, after, custom_fields=("hidden", "lr", "epochs"))


def _cgates(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.schedule_figure(S.PROFILES["keeper"], "LSTM keeper schedule (hand-set)"), key=_k(iid, "sch"))
        traces = {"LSTM keeper": [s["c"] for s in M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])], "GRU keeper": [s["h"] for s in M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])]}
        st.plotly_chart(F.trace_figure(traces, None, "Controlled gate diagnostics on the cue-and-distractors sequence", "cell / hidden state"), key=_k(iid, "tr"))

    _gate("m8_gates", iid, ctx)


def _cfailure(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        p = M.final_params(gates.cap_run(jr))
        st.plotly_chart(F.carry_figure(p, S.build_sequences(cfg["delay"])["val"][:2]), key=_k(iid, "carryfig"))
        st.caption("Your reference on two independent validation sequences: reset (solid) versus the state-carry bug (dashed).")

    _gate("m8_failure", iid, ctx)


def _climit(config: dict, iid: str) -> None:
    def ctx(jr):
        r = gates.cap_run(jr)
        h = r["history"][-1]
        ui.table([{"evidence": "reference validation recall", "value": round(h["val_recall"], 4)}, {"evidence": "chance (balanced cues)", "value": 0.5}, {"evidence": "sequences", "value": "8 training / 8 validation, synthetic"}])

    _gate("m8_limit", iid, ctx)


def _ccommit(config: dict, iid: str) -> None:
    def after(jr):
        st.success("Dossier committed: " + ("stage **arc6_sequence_memory_baseline** reached." if jr.get("current_stage") == J.STAGE_FINAL else "stage not yet reached - check the list below."), icon="✅")
        ui.table(ui.check_rows(jr))
        ui.artifact_panel(iid, "cc6_sequence_memory_labbook.json")

    _gate("m8_commit", iid, lambda jr: dossier(jr, iid), after)


_VIEWS = {("trial", "ladder"): _ladder, ("trial", "train"): _train, ("trial", "horizon"): _horizon, ("trial", "gated"): _gated, ("trial", "distractor"): _distractor6, ("trial", "carry"): _carry6, ("trial", "metric"): _metric,
          ("trial", "followup"): _followup, ("breaks", "reset"): _breset, ("breaks", "saturation"): _bsat, ("breaks", "flood"): _bflood, ("breaks", "boundary"): _bboundary, ("breaks", "clip_trunc"): _bclip,
          ("breaks", "repair"): _brepair, ("breaks", "postmortem"): _bpost, ("breaks", "range"): _brange, ("capstone", "hypothesis"): _chypothesis, ("capstone", "delay"): _cdelay, ("capstone", "baseline"): _cbaseline,
          ("capstone", "train"): _ctrain, ("capstone", "gates"): _cgates, ("capstone", "failure"): _cfailure, ("capstone", "limit"): _climit, ("capstone", "commit"): _ccommit}
