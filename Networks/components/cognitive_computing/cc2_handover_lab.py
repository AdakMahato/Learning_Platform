"""Arc 2 handover lab (Mission 8): the unfamiliar pattern-recovery capstone and the Associative Memory Journal.

Every view is a validated gate (or records a setting); the dossier and every completion check shown are recomputed from the learner's own
evidence. Export/import covers ONLY the Arc 2 journal (key cc2_associative_memory_journal); the ordinary progress backup does not include it.

Modes / views:
  comparison : predict | configure | execute | compare | limit
  dossier    : review
  commit     : defend
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_figures as figs
from components.cognitive_computing import cc2_gates as gates
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_journal as J
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import cc2_state as state
from components.cognitive_computing import cc2_ui as ui

MODES = ("comparison", "dossier", "commit")
KIND_LABEL = {"intended": "the intended pattern β", "other_stored": "a different stored pattern", "inverse": "the inverse of a stored pattern", "spurious": "a stable state that is neither"}


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "comparison"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc2_handover_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _plain(s) -> str:
    return "".join("+" if v > 0 else "−" for v in s)


def _cue_table() -> None:
    cue, tgt = S.cue_for(S.CAPSTONE_CUE), S.PATTERNS8["beta"]
    ui.table([{"unit": i + 1, "β (stored)": tgt[i], "cue": cue[i], "damaged": "✱" if cue[i] != tgt[i] else ""} for i in range(8)])


# --- journal views --------------------------------------------------------------------------------------------------------------------------------------------

def _check_rows(j: dict) -> list[dict]:
    return [{"check": n, "status": "✅ validated" if ok else "⬜ not yet"} for n, ok in J.arc_checks(j).items()]


def dossier(j: dict, iid: str = "dossier") -> None:
    st.markdown("##### Handover dossier")
    hs, bs = J.hopfield_summary(j), J.boltzmann_summary(j)
    if hs:
        o = gates.hopfield_outcome(hs["memory_set"], hs["update_schedule"])
        st.markdown(f"**Hopfield.** Memory set **{S.MEMORY_SET_LABELS[hs['memory_set']]}**, update order **{hs['update_schedule']}**. The cue (β with units 4 and 5 damaged, d_H = {hs['initial_hamming_distance']}) "
                    f"settled at `{_plain(o['final'])}` after {len(hs['update_units'])} updates: **{KIND_LABEL[o['kind']]}**; distance to β = {hs['final_hamming_distance']}; "
                    f"energy {hs['energy_trace'][0]:+.2f} → {hs['energy_trace'][-1]:+.2f}.")
        st.plotly_chart(figs.trace_figure(o["run"], "Energy trace of your Hopfield run"), key=_k(iid, "trace"))
    else:
        st.markdown("**Hopfield.** not yet configured.")
    if bs:
        st.markdown(f"**Boltzmann.** T = {bs['temperature']:g} (dimensionless), seed {bs['seed']}, {bs['sample_count']} samples. Exact P(111) = {bs['exact']['111']:.4f}; "
                    f"largest gap between sample frequency and exact probability = {bs['max_abs_diff']:.4f}.")
    else:
        st.markdown("**Boltzmann.** not yet configured.")
    lim = j.get("limitations") or []
    labels = dict(gates._LIMITS)
    st.markdown("**Limitation.** " + (labels.get(lim[0]["limitation"], "-") if lim else "not yet recorded") + ". "
                "The stored patterns and the Boltzmann parameters are synthetic and hand-set; nothing here was trained.")
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(_check_rows(j))


def artifact_panel(iid: str) -> None:
    st.markdown("##### Export / import the Arc 2 journal")
    st.caption(state.persistence_note())
    st.download_button("Export journal (JSON)", data=J.export_json(state.get_journal()), file_name="cc2_associative_memory_journal.json", mime="application/json", key=_k(iid, "xfer_export"))
    up = st.file_uploader("Import a journal (JSON, up to 100 KB)", type=["json"], key=_k(iid, "xfer_upload"))
    if up is not None:
        data = up.getvalue()
        sig = (up.name, len(data))
        if st.session_state.get(_k(iid, "xfer_sig")) != sig:
            st.session_state[_k(iid, "xfer_sig")] = sig
            res = state.stage_import(data)
            st.session_state[_k(iid, "xfer_err")] = None if res["ok"] else res["errors"]
        pending = state.pending_import()
        errs = st.session_state.get(_k(iid, "xfer_err"))
        if errs:
            st.error("Import rejected - your saved work was not changed: " + "; ".join(errs))
        elif pending:
            p = pending["preview"]
            st.info(f"Preview: {p['gates_validated']} of {p['gates_total']} gates validated, {p['checks_passed']} of {p['checks_total']} checks pass (all recomputed from the file's evidence - "
                    "a 'validated' flag in a file is ignored). Confirming replaces your current journal.")
            c = st.columns(2)
            if c[0].button("Confirm import", key=_k(iid, "xfer_confirm")):
                state.confirm_import()
                st.rerun()
            if c[1].button("Cancel", key=_k(iid, "xfer_cancel")):
                state.cancel_import()
                st.rerun()


# --- views -----------------------------------------------------------------------------------------------------------------------------------------------------

def _predict(config: dict, iid: str) -> None:
    ui.render_gate("m8_predict", iid, context=lambda j: (_cue_table(), st.caption("Two of β's eight units are damaged (✱). You will choose which stored set and which update order to use in the next step.")))


def _configure(config: dict, iid: str) -> None:
    j = state.get_journal()
    cur = j.get("hopfield_experiment") or {}
    c = st.columns(2)
    sid = c[0].selectbox("Stored memory set", list(S.CAPSTONE_SETS), index=list(S.CAPSTONE_SETS).index(cur["memory_set"]) if cur.get("memory_set") in S.CAPSTONE_SETS else None,
                         format_func=lambda k: S.MEMORY_SET_LABELS[k], key=_k(iid, "set"), placeholder="Choose a memory set")
    sch = c[1].selectbox("Update order", list(S.CAPSTONE_SCHEDULES), index=list(S.CAPSTONE_SCHEDULES).index(cur["update_schedule"]) if cur.get("update_schedule") in S.CAPSTONE_SCHEDULES else None,
                         format_func=lambda k: f"{k}: " + "→".join(str(u) for u in S.SCHEDULES8[k]), key=_k(iid, "sched"), placeholder="Choose an update order")
    if sid:
        st.plotly_chart(figs.matrix_figure(S.memory_weights(sid), f"Weights Hebbian-stored from {S.MEMORY_SET_LABELS[sid]} (N = 8, 1/N scaling)"), key=_k(iid, "mat"))
        st.caption("Provenance: the matrix is computed from the stored patterns by the Hebbian rule in Mission 2. More patterns in the same eight units means more interference.")
    if st.button("Use this configuration", key=_k(iid, "use"), type="primary", disabled=not (sid and sch)):
        err = state.record_hopfield(sid, sch)
        if err:
            st.error(err)
        else:
            st.rerun()
    if gates._config(state.get_journal()) is not None:
        st.success("Configuration recorded in your journal.", icon="✅")
        state.mark_done(iid)


def _execute(config: dict, iid: str) -> None:
    cfg = gates._config(state.get_journal())
    if cfg is None:
        st.info("Record a configuration in the previous step first.")
        return
    o = gates.hopfield_outcome(*cfg)

    def ctx(j):
        st.plotly_chart(figs.trace_figure(o["run"], f"Your run · {S.MEMORY_SET_LABELS[cfg[0]]} · {cfg[1]} order"), key=_k(iid, "fig"))
        ui.table([{"step": r["step"], "unit": r["unit"], "field h": r["field"], "decision": "flip" if r["changed"] else ("hold (h = 0)" if r["tie"] else "unchanged"), "energy after": r["energy_after"]}
                  for r in o["run"]["steps"] if r["changed"] or r["step"] == len(o["run"]["steps"])])
        st.caption(f"Only the flips (and the final step) are listed. Final state `{_plain(o['final'])}`; stable: {'yes' if o['stable'] else 'no'}.")
    ui.render_gate("m8_run", iid, context=ctx)


def _compare(config: dict, iid: str) -> None:
    j = state.get_journal()
    cur = j.get("boltzmann_experiment") or {}
    c = st.columns(3)
    T = c[0].slider("Temperature T (dimensionless)", S.BM_T_RANGE[0], S.BM_T_RANGE[1], float(cur.get("temperature") or 1.0), 0.1, key=_k(iid, "T"))
    seed = int(c[1].number_input("Seed", 0, 9999, int(cur.get("seed") if cur.get("seed") is not None else S.BM_SEED), 1, key=_k(iid, "seed")))
    n = c[2].select_slider("Samples", S.BM_SAMPLE_CHOICES, value=cur.get("sample_count") or S.BM_SAMPLES, key=_k(iid, "n"))
    if st.button("Record these sampling settings", key=_k(iid, "rec"), type="primary"):
        err = state.record_boltzmann(round(T, 2), seed, int(n))
        if err:
            st.error(err)
        else:
            st.rerun()
    bs = J.boltzmann_summary(state.get_journal())
    if bs is None:
        st.info("Record your sampling settings to compare the exact distribution with a drawn sample.")
        return
    d = bm.distribution(S.BM_W, S.BM_B, bs["temperature"])
    run = bm.gibbs_sample(S.BM_W, S.BM_B, bs["temperature"], bs["seed"], bs["sample_count"])
    sm = bm.sampling_summary(run["samples"], d)
    st.plotly_chart(figs.sample_figure(sm, f"Exact distribution vs your sample · T = {bs['temperature']:g}, seed {bs['seed']}"), key=_k(iid, "fig"))
    st.caption("Keep the two models separate: the Hopfield settle gives one deterministic endpoint for a cue and an update order; the Boltzmann model gives probabilities, and a sample is one random draw sequence.")
    ui.render_gate("m8_compare", iid)


def _limit(config: dict, iid: str) -> None:
    cfg = gates._config(state.get_journal())
    if cfg is None:
        st.info("Record a configuration first.")
        return

    def ctx(j):
        rows = []
        for sch in S.CAPSTONE_SCHEDULES:
            o = gates.hopfield_outcome(cfg[0], sch)
            rows.append({"update order": sch, "endpoint": _plain(o["final"]), "relation": KIND_LABEL[o["kind"]], "distance to β": o["d_after"]})
        st.markdown(f"Same cue and memory set (**{S.MEMORY_SET_LABELS[cfg[0]]}**), three update orders:")
        ui.table(rows)
        bs = J.boltzmann_summary(j)
        if bs:
            st.markdown(f"Sampling: largest gap between a drawn frequency and the exact probability = {bs['max_abs_diff']:.4f}.")
    ui.render_gate("m8_limit", iid, context=ctx)


def _review(config: dict, iid: str) -> None:
    ui.render_gate("m8_dossier", iid, context=lambda j: dossier(j, iid))


def _defend(config: dict, iid: str) -> None:
    def after(j):
        st.success("Journal committed: " + ("stage **arc2_associative_memory_baseline** reached." if j.get("current_stage") == J.STAGE_BASELINE else "stage not yet reached - check the list below."), icon="✅")
        ui.table(_check_rows(j))
        artifact_panel(iid)
    ui.render_gate("m8_defend", iid, context=lambda j: ui.table(_check_rows(j)), after_pass=after)


_VIEWS = {
    ("comparison", "predict"): _predict, ("comparison", "configure"): _configure, ("comparison", "execute"): _execute, ("comparison", "compare"): _compare,
    ("comparison", "limit"): _limit, ("dossier", "review"): _review, ("commit", "defend"): _defend,
}
