"""Arc 4 handover lab (Mission 8): defend a grown architecture on a shifted Two-Band Signature variant - configure bounded growth, fit the baseline, audition and install
candidates, compare training and held-out error, identify a remaining limitation, justify stopping or a next experiment, and commit the Cascade Growth Journal.

Every view is a validated gate; the dossier and every completion check shown are recomputed from the learner's own evidence. Export/import covers ONLY the Arc 4 journal
(key cc4_cascade_growth_journal); the ordinary progress backup does not include it.

Modes / views:
  capstone : request | config | baseline | growth | compare | limit | justify | commit
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_figures as F
from components.cognitive_computing import cc4_gates as gates
from components.cognitive_computing import cc4_journal as J
from components.cognitive_computing import cc4_runs as R
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import cc4_state as state
from components.cognitive_computing import cc4_ui as ui

MODES = ("capstone",)


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "capstone"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc4_handover_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _chart(fig, iid: str, name: str) -> None:
    st.plotly_chart(fig, key=_k(iid, name))


def _cap() -> dict:
    return R.dataset(S.CAPSTONE_ID)


def _check_rows(jr: dict) -> list[dict]:
    return [{"check": n, "status": "✅ validated" if ok else "⬜ not yet"} for n, ok in J.arc_checks(jr).items()]


def dossier(jr: dict, iid: str = "dossier") -> None:
    st.markdown("##### Cascade growth dossier")
    d = _cap()
    st.markdown(f"**Dataset and split.** {d['label']} (`{S.CAPSTONE_ID}`): 21 rows, 11 training (circles) and 10 validation (diamonds). Validation rows evaluate and stop; they never fit anything. {S.FIDELITY}")
    base = G_base()
    st.markdown(f"**Baseline.** ŷ = {base['beta'][0]:.4f} {base['beta'][1]:+.4f}·x; training MSE {M.mse(base, d, 'train'):.4f}, validation MSE {M.mse(base, d, 'val'):.4f}.")
    cap = jr.get("capstone")
    if cap:
        cfg, snaps = cap["config"], cap["snapshots"]
        best = snaps[cap["best_snapshot"]]
        st.markdown(f"**Search and growth settings.** pool {cap['search']['pool_size']}, seed {cap['search']['seed']}, bounds ±{cap['search']['bound']}; maximum {cfg['max_units']} units, patience {cfg['patience']}, validation target {cfg['error_target']}.")
        run = gates.cap_for(jr)
        st.markdown("**Candidate score history and installations.** " + "; ".join(f"stage {p['stage']}: winner {p['winner']} (S = {max(c['score'] for c in p['candidates']):.3f})" for p in run["pools"]))
        st.markdown("**Installed topology and frozen incoming parameters.**")
        ui.table([{"unit": u["id"], "reads": ", ".join(u["inputs"]), "incoming weights": ", ".join(f"{w:+.3f}" for w in u["incoming_weights"]), "bias": u["bias"], "frozen": "yes" if u["frozen"] else "no"} for u in cap["installed"]["hidden"]])
        st.markdown("**Output coefficients of the best checkpoint:**")
        ui.table([{"column": c, "coefficient": ui.num(b)} for c, b in zip(run["snapshots"][cap["best_snapshot"]]["model"]["columns"], run["snapshots"][cap["best_snapshot"]]["model"]["beta"])])
        st.markdown("**Training and validation by snapshot (best starred).**")
        ui.table([{"snapshot": s["index"], "units": s["units"], "training MSE": ui.num(s["train_mse"]), "validation MSE": ui.num(s["val_mse"]), "complexity": s["complexity"], "★": "★" if s["index"] == cap["best_snapshot"] else ""} for s in snaps])
        st.markdown(f"**Stopping.** {M.STOP_TEXT[cap['stop_reason']]}; best checkpoint = snapshot {cap['best_snapshot']} ({best['units']} units). **Chosen model.** " + (f"snapshot {cap['selected']['snap']} ({cap['selected']['decision'].replace('_', ' ')})" if cap.get("selected") else "not yet recorded"))
        _chart(F.growth_figure(run, title="Growth on the shifted bench"), iid, "dg")
    else:
        st.caption("The growth trace appears once the run is recorded.")
    lim = jr.get("limitations") or []
    st.markdown("**Limitation.** " + (f"largest held-out error at {lim[0]['row']}; the data are synthetic and tiny - not evidence of real-world performance; scores are not probabilities." if lim else "not yet recorded"))
    nxt = jr.get("next_experiment")
    st.markdown("**Decision / next experiment.** " + (f"{nxt['decision'].replace('_', ' ')} (checkpoint {nxt['checkpoint']}); re-run with a different seed or pool size to see whether the choice is stable." if nxt else "not yet recorded"))
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(_check_rows(jr))


def G_base() -> dict:
    return gates.cap_base()


def artifact_panel(iid: str) -> None:
    st.markdown("##### Export / import the Arc 4 journal")
    st.caption(state.persistence_note())
    st.download_button("Export journal (JSON)", data=J.export_json(state.get_journal()), file_name="cc4_cascade_growth_journal.json", mime="application/json", key=_k(iid, "xfer_export"))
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


# --- views ------------------------------------------------------------------------------------------------------------------------------------------------------

def _request(config: dict, iid: str) -> None:
    d = _cap()

    def ctx(card):
        st.markdown("**Handover request.** A second Aster bench uses the same 21-row grid and the same train/validation split, but both positive windows have moved by +0.1. Build the best defensible grown architecture, say where it is still weak, and decide whether to stop.")
        _chart(F.bench_figure(d, None, True, title=f"{d['label']}"), iid, "bench")

    _gate = ui.render_gate
    _gate("m8_request", iid, context=ctx)


def _config(config: dict, iid: str) -> None:
    saved = J.gate_answers(state.get_journal(), "m8_config")
    d = {**S.CAPSTONE_DEFAULT_CONFIG, **{k: v for k, v in saved.items() if k in S.CAPSTONE_DEFAULT_CONFIG}}

    def ctx(card):
        c = st.columns(3)
        c[0].slider("Maximum hidden units", 0, 6, int(d["max_units"]), key=_k(iid, "max_units"))
        c[1].slider("Patience", 1, 6, int(d["patience"]), key=_k(iid, "patience"))
        c[2].slider("Validation-MSE target", 0.0, 0.3, float(d["error_target"]), 0.01, key=_k(iid, "error_target"))
        st.caption(f"Fixed search settings: pool {S.POOL_DEFAULT}, seed {S.SEED_DEFAULT}, bounds ±{S.BOUND_DEFAULT:g}, coordinate search from step {S.STEP0}. " + S.FIDELITY)

    ui.render_gate("m8_config", iid, context=ctx, custom_fields=("max_units", "patience", "error_target"))


def _baseline(config: dict, iid: str) -> None:
    d, b = _cap(), gates.cap_base()

    def ctx(card):
        _chart(F.bench_figure(d, b, True, title="Zero-hidden-unit baseline on the shifted bench"), iid, "bench")
        _chart(F.residual_figure(d, b, title="Residuals of the baseline"), iid, "res")
        ui.sums_table([("baseline", b)], d)

    ui.render_gate("m8_baseline", iid, context=ctx, after_pass=lambda c: st.markdown(f"Baseline: ŷ = {b['beta'][0]:.4f} {b['beta'][1]:+.4f}·x."))


def _growth(config: dict, iid: str) -> None:
    def ctx(card):
        run = gates.cap_for(card)
        cfg = gates.cap_cfg(card)
        st.markdown(f"Your settings: maximum {cfg['max_units']} units, patience {cfg['patience']}, validation target {cfg['error_target']}. (Change them in the earlier stage; the run is recomputed.)")
        _chart(F.growth_figure(run), iid, "g")
        ui.table([{"snapshot": s["index"], "units": s["units"], "installed": s["installed"] or "-", "candidate score": ui.num(s["candidate_score"]), "complexity": s["complexity"]} for s in run["snapshots"]])
        last = run["snapshots"][-1]["model"]
        if last["hidden"]:
            st.markdown("**Frozen incoming-parameter record (final model):**")
            ui.table([{"unit": u["id"], "reads": ", ".join(u["inputs"]), "weights": ", ".join(f"{w:+.3f}" for w in u["w"]), "bias": ui.num(u["b"]), "frozen": "yes"} for u in last["hidden"]])
            _chart(F.cascade_figure(last, _cap(), title="Final topology"), iid, "topo")

    ui.render_gate("m8_growth", iid, context=ctx)


def _compare(config: dict, iid: str) -> None:
    def ctx(card):
        run = gates.cap_for(card)
        best = run["snapshots"][run["best_index"]]
        _chart(F.final_figure(_cap(), gates.cap_base(), best["model"], title=f"Baseline versus your best checkpoint ({best['units']} units)"), iid, "f")
        ui.sums_table([("baseline", gates.cap_base()), (f"best checkpoint ({best['units']} units)", best["model"])], _cap())
        st.caption("Divide each Σe² by N to get the MSE.")

    ui.render_gate("m8_compare", iid, context=ctx)


def _limit(config: dict, iid: str) -> None:
    def ctx(card):
        run = gates.cap_for(card)
        best = run["snapshots"][run["best_index"]]["model"]
        d = _cap()
        _chart(F.residual_figure(d, best, title="Residuals of your best checkpoint"), iid, "res")
        ui.row_table([r for r in M.rows(best, d) if r["split"] == "val"])

    ui.render_gate("m8_limit", iid, context=ctx)


def _justify(config: dict, iid: str) -> None:
    def ctx(card):
        run = gates.cap_for(card)
        _chart(F.growth_figure(run), iid, "g")
        _chart(F.complexity_figure(run), iid, "cx")
        st.markdown(f"Your run stopped because {M.STOP_TEXT[run['stop_reason']]}. Best-validation snapshot: {run['best_index']}. Choose a decision your trace supports.")

    ui.render_gate("m8_justify", iid, context=ctx)


def _commit(config: dict, iid: str) -> None:
    def after(jr):
        st.success("Journal committed: " + ("stage **arc4_growth_baseline** reached." if jr.get("current_stage") == J.STAGE_BASELINE else "stage not yet reached - check the list below."), icon="✅")
        ui.table(_check_rows(jr))
        artifact_panel(iid)

    ui.render_gate("m8_commit", iid, context=lambda jr: dossier(jr, iid), after_pass=after)


_VIEWS = {("capstone", "request"): _request, ("capstone", "config"): _config, ("capstone", "baseline"): _baseline, ("capstone", "growth"): _growth, ("capstone", "compare"): _compare,
          ("capstone", "limit"): _limit, ("capstone", "justify"): _justify, ("capstone", "commit"): _commit}
