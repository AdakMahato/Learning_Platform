"""Arc 4 growth lab (Missions 5-7): the cascade (second candidate, design matrices, frozen versus refitted parameters, snapshot replay), stopping and validation
(error target, maximum units, patience, complexity, model selection) and failure diagnosis (constant and duplicate candidates, score versus gain, a frozen-weight
mutation, label noise, strict versus permissive stopping, repairing a configuration).

Modes / views (each used by exactly one mission stage):
  cascade  : signals | calc | audition | install | matrix | diff | replay | compare
  stopping : compare | settings | patience | gap | complexity | rerun | select | claim
  failure  : constant | duplicate | gains | frozen | noise | stopping | repair | limits
Every run is a deterministic engine run for the exact settings shown; nothing is a stored picture."""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_figures as F
from components.cognitive_computing import cc4_gates as gates
from components.cognitive_computing import cc4_journal as J
from components.cognitive_computing import cc4_runs as R
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import cc4_state as state
from components.cognitive_computing import cc4_ui as ui

MODES = ("cascade", "stopping", "failure")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "cascade"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc4_growth_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _chart(fig, iid: str, name: str) -> None:
    st.plotly_chart(fig, key=_k(iid, name))


def _gate(gid: str, iid: str, context=None, after=None, custom_fields: tuple = ()) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after, custom_fields=custom_fields)


def _snap_table(run: dict) -> None:
    ui.table([{"snapshot": s["index"], "hidden units": s["units"], "installed": s["installed"] or "-", "candidate score": ui.num(s["candidate_score"]), "training MSE": ui.num(s["train_mse"]),
               "validation MSE": ui.num(s["val_mse"]), "complexity": s["complexity"], "best": "★" if s["is_best"] else ""} for s in run["snapshots"]])


def _cfg_controls(iid: str, defaults: dict, prefix: str = "") -> tuple[int, int, float]:
    c = st.columns(3)
    mu = c[0].slider("Maximum hidden units", S.MAX_UNITS_RANGE[0], S.MAX_UNITS_RANGE[1], int(defaults["max_units"]), key=_k(iid, prefix + "mu"))
    pa = c[1].slider("Patience (installs without improvement)", S.PATIENCE_RANGE[0], S.PATIENCE_RANGE[1], int(defaults["patience"]), key=_k(iid, prefix + "pa"))
    et = c[2].slider("Validation-MSE target", S.ERROR_TARGET_RANGE[0], S.ERROR_TARGET_RANGE[1], float(defaults["error_target"]), 0.01, key=_k(iid, prefix + "et"))
    return int(mu), int(pa), round(float(et), 6)


def _run_view(run: dict, iid: str, name: str, show_table: bool = True) -> None:
    _chart(F.growth_figure(run), iid, name)
    st.markdown(f"**Stopped because {M.STOP_TEXT[run['stop_reason']]}.** Best validation checkpoint: snapshot {run['best_index']} ({run['snapshots'][run['best_index']]['units']} hidden units).")
    if show_table:
        _snap_table(run)


# =============================================================================== cascade (Mission 5) =======================================================================

def _signals(config: dict, iid: str) -> None:
    k = gates.K()
    m1, c = k.sn[1]["model"], k.win[1]
    _gate("m5_signals", iid, lambda card: (_chart(F.cascade_figure(m1, k.D, c, None, title="H1 installed; a second candidate (dashed) is being built"), iid, "g"),
                                           st.markdown("The second candidate's incoming weights are drawn dashed: they are trainable until it is installed.")))


def _calc(config: dict, iid: str) -> None:
    k = gates.K()
    c = k.win[1]
    row = k.rows["r06"]

    def ctx(card):
        st.latex(r"v=\tanh\bigl(w_x\,x + w_{H_1}\,H_1 + b\bigr),\qquad H_1=\tanh(w\,x+b)\ \text{(installed, frozen)}")
        st.markdown(f"**Candidate:** w_x = {c['w'][0]:+.4f}, w_H1 = {c['w'][1]:+.4f}, b = {c['b']:+.4f}. **Row** r06: x = {row['x']:+.1f}. **H1's frozen parameters:** w = {k.sn[1]['model']['hidden'][0]['w'][0]:+.4f}, b = {k.sn[1]['model']['hidden'][0]['b']:+.4f}.")

    _gate("m5_calc", iid, ctx)


def _audition(config: dict, iid: str) -> None:
    k = gates.K()
    ran = st.session_state.get(_k(iid, "ran")) or ui.already_passed("m5_aud2")
    if not ran:
        st.markdown("The model now contains H1, so its predictions - and therefore its residuals - have changed. Run a new audition on the refreshed residuals.")
        if st.button("Run the stage-1 audition", type="primary", key=_k(iid, "go")):
            st.session_state[_k(iid, "ran")] = True
            st.rerun()
        return
    c = st.columns(2)
    c[0].plotly_chart(F.residual_figure(k.D, k.sn[0]["model"], title="Residuals before H1"), key=_k(iid, "r0"))
    c[1].plotly_chart(F.residual_figure(k.D, k.sn[1]["model"], title="Residuals now (with H1)"), key=_k(iid, "r1"))
    _chart(F.arena_figure(k.pools[1], k.D, title="Stage-1 candidate pool"), iid, "arena")
    _chart(F.score_bars_figure(k.pools[1]), iid, "bars")
    _gate("m5_aud2", iid)


def _install2(config: dict, iid: str) -> None:
    k = gates.K()
    m1, m2 = k.sn[1]["model"], k.sn[2]["model"]
    done = st.session_state.get(_k(iid, "done")) or ui.already_passed("m5_inst2")
    if not done:
        _chart(F.cascade_figure(m1, k.D, k.win[1], None, title="Before: one frozen unit and a candidate"), iid, "before")
        if st.button("Install the stage-1 winner as H2", type="primary", key=_k(iid, "do")):
            st.session_state[_k(iid, "done")] = True
            st.rerun()
        return
    _chart(F.cascade_figure(m2, k.D, title="After: a two-unit cascade (H2 reads x and H1)"), iid, "after")
    _gate("m5_inst2", iid)


def _matrix(config: dict, iid: str) -> None:
    k = gates.K()
    m1, m2 = k.sn[1]["model"], k.sn[2]["model"]
    ids = ["r00", "r04", "r06", "r10"]
    xs = np.asarray([k.D["x"][k.D["ids"].index(i)] for i in ids])

    def table_for(model):
        phi = M.design(model["hidden"], xs)
        return [{"row": i, **{c: round(float(phi[j, ci]), 4) for ci, c in enumerate(model["columns"])}} for j, i in enumerate(ids)]

    def ctx(card):
        st.markdown("**Φ with one hidden unit** (selected rows). Installing H2 appends one column: the new unit's activation on every row.")
        ui.table(table_for(m1))

    def after(card):
        st.markdown("**Φ with two hidden units** - the first three columns are unchanged.")
        ui.table(table_for(m2))

    _gate("m5_matrix", iid, ctx, after)


def _diff(config: dict, iid: str) -> None:
    k = gates.K()
    a, b = k.sn[1]["model"], k.sn[2]["model"]

    def ctx(card):
        st.markdown("**Frozen incoming parameters of H1** before and after H2 was installed:")
        ui.table([{"parameter": "H1 weight on x", "before": a["hidden"][0]["w"][0], "after": b["hidden"][0]["w"][0]}, {"parameter": "H1 bias", "before": a["hidden"][0]["b"], "after": b["hidden"][0]["b"]}])
        st.markdown("**Output coefficients** (refittable):")
        ui.table([{"column": c, "before": ui.num(a["beta"][i]), "after": ui.num(b["beta"][i])} for i, c in enumerate(a["columns"])] + [{"column": "H2", "before": "-", "after": ui.num(b["beta"][3])}])
        _chart(F.coef_figure([("1 hidden unit", a), ("2 hidden units", b)]), iid, "coef")

    _gate("m5_diff", iid, ctx)


def _replay(config: dict, iid: str) -> None:
    k = gates.K()
    mx = st.slider("Grow up to (maximum hidden units)", 1, 6, 4, key=_k(iid, "mx"))
    run = R.grow(S.DATASET_ID, mx, 6, 0.0)
    snap = st.slider("Snapshot to inspect", 0, len(run["snapshots"]) - 1, min(2, len(run["snapshots"]) - 1), key=_k(iid, "snap"))
    s = run["snapshots"][snap]

    def ctx(card):
        _chart(F.cascade_figure(s["model"], k.D, title=f"Snapshot {snap}: {s['units']} hidden units, complexity {s['complexity']}"), iid, "g")
        c = st.columns(3)
        c[0].metric("training MSE", f"{s['train_mse']:.4f}")
        c[1].metric("validation MSE", f"{s['val_mse']:.4f}")
        c[2].metric("complexity", s["complexity"])
        _chart(F.growth_figure(run, snap), iid, "growth")
        ui.table([{"column": c, "coefficient": ui.num(b)} for c, b in zip(s["model"]["columns"], s["model"]["beta"])])
        state.observe(iid, "snap", snap)

    _gate("m5_replay", iid, ctx)


def _compare(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        c = st.columns(2)
        c[0].plotly_chart(F.cascade_figure(k.sn[3]["model"], k.D, title="Cascade: each unit reads x and all earlier units"), key=_k(iid, "casc"))
        c[1].plotly_chart(F.fixed_layer_figure(3), key=_k(iid, "fixed"))

    _gate("m5_cascade", iid, ctx)


# =============================================================================== stopping (Mission 6) ======================================================================

def _s_compare(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m6_compare", iid, lambda card: _run_view(k.run, iid, "g"))


def _settings(config: dict, iid: str) -> None:
    mu, pa, et = _cfg_controls(iid, {"max_units": 6, "patience": 6, "error_target": 0.0})
    run = R.grow(S.DATASET_ID, mu, pa, et)

    def ctx(card):
        _run_view(run, iid, "g", show_table=False)
        state.observe(iid, "cfg", (mu, pa, et))

    _gate("m6_settings", iid, ctx)


def _patience(config: dict, iid: str) -> None:
    run = R.grow(S.DATASET_ID, 6, 2, 0.0)
    _gate("m6_patience", iid, lambda card: (st.markdown("Configuration: maximum 6 units, patience 2, validation target 0."), _run_view(run, iid, "g")))


def _gap(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.markdown("This is a **genuine** run from the engine (canonical data, up to six units) - not a stored illustration.")
        _chart(F.growth_figure(k.run), iid, "g")
        ui.table([{"hidden units": s["units"], "training MSE": ui.num(s["train_mse"]), "validation MSE": ui.num(s["val_mse"])} for s in k.sn[3:]])

    _gate("m6_gap", iid, ctx)


def _complexity(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m6_complexity", iid, lambda card: (_chart(F.complexity_figure(k.run), iid, "g"), ui.table([{"hidden units": s["units"], "complexity": s["complexity"], "training MSE": ui.num(s["train_mse"]), "validation MSE": ui.num(s["val_mse"])} for s in k.sn])))


def _rerun(config: dict, iid: str) -> None:
    mu, pa, et = _cfg_controls(iid, {"max_units": 6, "patience": 2, "error_target": 0.0})
    if st.button("Rerun with these settings", key=_k(iid, "go")):
        st.session_state[_k(iid, "cfg")] = (mu, pa, et)
    cfg = st.session_state.get(_k(iid, "cfg"))

    def ctx(card):
        if cfg:
            st.markdown(f"Last rerun: max {cfg[0]}, patience {cfg[1]}, target {cfg[2]}.")
            _run_view(R.grow(S.DATASET_ID, *cfg), iid, "g", show_table=False)
            state.observe(iid, "cfg", cfg)
        else:
            st.caption("Change a setting and press **Rerun**; each run is computed fresh.")

    _gate("m6_rerun", iid, ctx)


def _select(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.markdown(f"**Constraint:** validation MSE ≤ {gates.SELECT_LIMIT}. Among snapshots that satisfy it, prefer the lowest complexity.")
        ui.table([{"snapshot": s["index"], "hidden units": s["units"], "complexity": s["complexity"], "training MSE": ui.num(s["train_mse"]), "validation MSE": ui.num(s["val_mse"]),
                   "meets the limit": "yes" if s["val_mse"] <= gates.SELECT_LIMIT else "no"} for s in k.sn])
        _chart(F.complexity_figure(k.run), iid, "cx")

    def after(card):
        ok = [s for s in k.sn if s["val_mse"] <= gates.SELECT_LIMIT]
        pick = min(ok, key=lambda s: (s["complexity"], s["index"]))
        _chart(F.bench_figure(k.D, k.B, True, title="Chosen model versus the baseline", extra_models=[(f"chosen ({pick['units']} units)", pick["model"])]), iid, "chosen")

    _gate("m6_select", iid, ctx, after)


def _claim(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m6_claim", iid, lambda card: _run_view(k.run, iid, "g", show_table=False))


# =============================================================================== failure (Mission 7) =======================================================================

def _constant(config: dict, iid: str) -> None:
    k = gates.K()
    flat = M.constant_candidate(k.B, k.D)

    def ctx(card):
        _chart(F.overlay_figure([k.win[0], flat], k.D, "The winner against a constant candidate"), iid, "ov")
        ui.table([{"candidate": c["id"], "activation spread": ui.num(max(c["activation"]) - min(c["activation"])), "score S": ui.num(c["score"]), "constant?": "yes" if c["flat"] else "no"} for c in (k.win[0], flat)])
        if st.button("Try to install the constant candidate", key=_k(iid, "try")):
            try:
                M.install(k.B, k.D, flat)
            except ValueError as e:
                st.error(f"Refused: {e}")

    _gate("m7_constant", iid, ctx)


def _duplicate(config: dict, iid: str) -> None:
    k = gates.K()
    dup = M.duplicate_candidate(k.win[0], k.B, k.D)
    _gate("m7_duplicate", iid, lambda card: (_chart(F.overlay_figure([k.win[0], dup], k.D, f"{k.win[0]['id']} and its near-duplicate {dup['id']}"), iid, "ov"),
                                              ui.table([{"candidate": c["id"], "w": ", ".join(f"{w:+.3f}" for w in c["w"]), "b": ui.num(c["b"]), "score S": ui.num(c["score"])} for c in (k.win[0], dup)])))


def _gains(config: dict, iid: str) -> None:
    k = gates.K()
    m1 = k.sn[1]["model"]
    top = sorted(k.pools[1]["candidates"], key=lambda c: c["rank"])
    trials = [M.trial_install(m1, k.D, c) for c in top[:3]]

    def ctx(card):
        st.markdown("Each bar group is a **trial install** on a clone of the one-unit model (the active model is not touched).")
        _chart(F.gains_figure(trials), iid, "g")
        ui.table([{"candidate": t["candidate"], "score S": ui.num(t["score"]), "training improvement": ui.num(t["train_improvement"]), "validation change": ui.num(t["val_change"])} for t in trials])

    _gate("m7_gains", iid, ctx)


def _frozen(config: dict, iid: str) -> None:
    k = gates.K()
    bad, stored = gates.bug_models()

    def tbl(m):
        return [{"unit": u["id"], "weights": ", ".join(f"{w:+.4f}" for w in u["w"]), "bias": ui.num(u["b"])} for u in m["hidden"]]

    def ctx(card):
        st.markdown("A saved 2-unit snapshot and a copy that someone edited. Frozen incoming parameters must be identical in both.")
        c = st.columns(2)
        with c[0]:
            st.markdown("**Stored snapshot**")
            ui.table(tbl(stored))
        with c[1]:
            st.markdown("**Current copy**")
            ui.table(tbl(bad))
        st.markdown(f"The invariant check says: **{'violated' if M.frozen_diff(bad, stored) else 'ok'}**.")

    def after(card):
        d = M.frozen_diff(bad, stored)
        ui.table([{"unit": x["unit"], "parameter": x["param"], "stored": ui.num(x["stored"]), "current": ui.num(x["current"])} for x in d])
        if st.button("Repair: restore the stored snapshot", key=_k(iid, "btn_repair")):
            fixed = M.repair(bad, stored, k.D)
            st.success(f"Restored. Invariant ok: {M.frozen_ok(fixed, stored)}; training MSE {M.mse(fixed, k.D, 'train'):.4f}.")

    _gate("m7_frozen", iid, ctx, after)


def _noise(config: dict, iid: str) -> None:
    k = gates.K()
    nz = R.dataset(S.NOISE_ID)
    b = M.fit_baseline(nz)

    def ctx(card):
        st.markdown("A **separate** variant: one training label is corrupted. The canonical rows below are unchanged.")
        c = st.columns(2)
        c[0].plotly_chart(F.bench_figure(k.D, k.B, True, title="Canonical"), key=_k(iid, "fig_canon"))
        c[1].plotly_chart(F.bench_figure(nz, b, True, title="Label-noise variant"), key=_k(iid, "fig_noisy"))
        ui.table([{"row": nz["ids"][i], "x": nz["x"][i], "canonical t": k.D["t"][i], "variant t": nz["t"][i]} for i in (6, 8, 10, 12, 14)])

    def after(card):
        _chart(F.bench_figure(nz, b, True, highlight=f"r{S.NOISE_FLIP_ROW:02d}", title="The corrupted label"), iid, "hl")
        run = R.grow(S.NOISE_ID, 6, 6, 0.0)
        _chart(F.growth_figure(run, title="Growth on the noisy data: training keeps falling, validation does not"), iid, "g")

    _gate("m7_noise", iid, ctx, after)


def _stopping(config: dict, iid: str) -> None:
    runs = {"strict (patience 1)": R.grow(S.DATASET_ID, **{"max_units": S.STRICT["max_units"], "patience": S.STRICT["patience"], "error_target": S.STRICT["error_target"]}),
            "permissive (patience 6)": R.grow(S.DATASET_ID, 6, 6, 0.0)}
    _gate("m7_stopping", iid, lambda card: _chart(F.stopping_figure(runs), iid, "g"))


def _repair(config: dict, iid: str) -> None:
    a = J.gate_answers(state.get_journal(), "m7_repair")
    d = {"max_units": int(a.get("max_units", 6)), "patience": int(a.get("patience", 1)), "error_target": float(a.get("error_target", 0.3))}

    def ctx(card):
        st.markdown("**The flawed run:** maximum 6 units, patience 1, target 0.3 - and it never grew. Set the three controls, preview the run, then check.")
        c = st.columns(3)
        c[0].slider("Maximum units", 0, 6, d["max_units"], key=_k(iid, "max_units"))
        c[1].slider("Patience", 1, 6, d["patience"], key=_k(iid, "patience"))
        c[2].slider("Validation-MSE target", 0.0, 0.3, d["error_target"], 0.01, key=_k(iid, "error_target"))
        mu = int(st.session_state.get(_k(iid, "max_units"), d["max_units"]))
        pa = int(st.session_state.get(_k(iid, "patience"), d["patience"]))
        et = round(float(st.session_state.get(_k(iid, "error_target"), d["error_target"])), 6)
        run = R.grow(S.DATASET_ID, mu, pa, et)
        _chart(F.growth_figure(run, title="Preview of your configuration"), iid, "g")
        st.caption(f"Stopped because {M.STOP_TEXT[run['stop_reason']]}; best checkpoint has {run['snapshots'][run['best_index']]['units']} hidden units and validation MSE {run['snapshots'][run['best_index']]['val_mse']:.4f}.")

    _gate("m7_repair", iid, ctx, custom_fields=("max_units", "patience", "error_target"))


def _limits(config: dict, iid: str) -> None:
    _gate("m7_limits", iid, lambda card: st.markdown(S.FIDELITY))


_VIEWS = {("cascade", "signals"): _signals, ("cascade", "calc"): _calc, ("cascade", "audition"): _audition, ("cascade", "install"): _install2, ("cascade", "matrix"): _matrix, ("cascade", "diff"): _diff,
          ("cascade", "replay"): _replay, ("cascade", "compare"): _compare,
          ("stopping", "compare"): _s_compare, ("stopping", "settings"): _settings, ("stopping", "patience"): _patience, ("stopping", "gap"): _gap, ("stopping", "complexity"): _complexity,
          ("stopping", "rerun"): _rerun, ("stopping", "select"): _select, ("stopping", "claim"): _claim,
          ("failure", "constant"): _constant, ("failure", "duplicate"): _duplicate, ("failure", "gains"): _gains, ("failure", "frozen"): _frozen, ("failure", "noise"): _noise,
          ("failure", "stopping"): _stopping, ("failure", "repair"): _repair, ("failure", "limits"): _limits}
