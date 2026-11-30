"""Arc 4 candidate lab (Missions 3-4): candidate activations, the centred covariance score, a deterministic pool audition, ranking, and installing ONE candidate
(freezing its incoming weights, refitting the output layer, comparing training and validation, and failing to edit a frozen weight).

Modes / views (each used by exactly one mission stage):
  audition : pool | tanh | means | four_row | compare | run | rank | limit
  install  : inspect | roles | install | refit | train | val | frozen | explain
An audition never changes the active model; only the explicit install button does, and it adds exactly one unit."""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_figures as F
from components.cognitive_computing import cc4_gates as gates
from components.cognitive_computing import cc4_runs as R
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import cc4_state as state
from components.cognitive_computing import cc4_ui as ui

MODES = ("audition", "install")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "audition"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc4_candidate_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _chart(fig, iid: str, name: str) -> None:
    st.plotly_chart(fig, key=_k(iid, name))


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _cand_table(cands: list[dict]) -> None:
    ui.table([{"candidate": c["id"], "w (incoming)": ", ".join(f"{w:+.3f}" for w in c["w"]), "bias b": c["b"], "score S": c["score"], "rank": c.get("rank", "-")} for c in cands])


# =============================================================================== audition (Mission 3) ======================================================================

def _pool(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.markdown("The baseline is **active**. Below, six *candidate* hidden units are being built to explain its residuals. None of them is connected to the output.")
        _chart(F.arena_figure(k.pools[0], k.D, hide_scores=True, title="Candidate pool (activation v against x; scores are not shown yet)"), iid, "arena")
        st.markdown("**Active model:** " + f"ŷ(x) = {k.B['beta'][0]:.4f} {k.B['beta'][1]:+.4f}·x - zero hidden units.")

    _gate("m3_pool", iid, ctx)
    ui.fidelity_note()


def _tanh_view(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"v=\tanh(w\,x+b)")
        st.markdown(f"**Givens:** x = {S.WALK_X}, w = {S.WALK_W}, b = {S.WALK_B}. **Unknown:** the activation v. **Steps:** input contribution w·x → add bias → pre-activation → tanh.")

    def after(card):
        w = M.tanh_walk(*gates.WALK)
        ui.table([{"input contribution w·x": ui.num(w["contribution"]), "bias b": w["b"], "pre-activation": ui.num(w["pre"]), "v = tanh(pre)": ui.num(w["v"])}])
        zs = np.linspace(-3, 3, 61)
        fig = go.Figure(go.Scatter(x=zs, y=np.tanh(zs), mode="lines", name="tanh", line=dict(color=F.TEAL)))
        fig.add_trace(go.Scatter(x=[w["pre"]], y=[w["v"]], mode="markers", name="this candidate on this row", marker=dict(size=12, color=F.ORANGE, symbol="diamond")))
        fig.update_yaxes(range=[-1.1, 1.1])
        _chart(F._layout(fig, "tanh squashes any pre-activation into (−1, 1)", 280, "pre-activation", "v"), iid, "tanh")

    _gate("m3_tanh", iid, ctx, after)


def _means(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"S=\Bigl|\sum_p (v_p-\bar v)(e_p-\bar e)\Bigr|")
        st.markdown("v = candidate activation, e = residual, v̄ and ē their means. **Not** Pearson's r: nothing divides by the spreads.")
        ui.table([{"row": i + 1, "v": MINI_V[i], "e": MINI_E[i]} for i in range(4)])

    _gate("m3_means", iid, ctx, lambda c: _chart(F.cov_figure(M.cov_table(MINI_V, MINI_E)), iid, "cov"))


MINI_V, MINI_E = gates.MINI_V, gates.MINI_E


def _four(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"S=\Bigl|\sum_p (v_p-\bar v)(e_p-\bar e)\Bigr|")
        ui.table([{"row": i + 1, "v": S.FOUR_ROW_V[i], "e": S.FOUR_ROW_E[i]} for i in range(4)])
        st.caption("Exact ±1 activations are used only to make the arithmetic transparent; real tanh outputs lie strictly between −1 and +1.")

    _gate("m3_four", iid, ctx, lambda c: _chart(F.cov_figure(M.cov_table(S.FOUR_ROW_V, S.FOUR_ROW_E)), iid, "cov"))


def _compare(config: dict, iid: str) -> None:
    cands = {"aligned": S.FOUR_ROW_V, "sign-reversed": tuple(-v for v in S.FOUR_ROW_V), "constant": (0.3, 0.3, 0.3, 0.3)}

    def ctx(card):
        ui.table([{"candidate": n, **{f"v{i + 1}": v[i] for i in range(4)}} for n, v in cands.items()] + [{"candidate": "residual e", **{f"v{i + 1}": S.FOUR_ROW_E[i] for i in range(4)}}])

    def after(card):
        c = st.columns(3)
        for col, (n, v) in zip(c, cands.items()):
            col.plotly_chart(F.cov_figure(M.cov_table(v, S.FOUR_ROW_E), title=f"{n}: S = {M.cov_score(v, S.FOUR_ROW_E):.1f}"), key=_k(iid, n))
        st.markdown("The sign-reversed candidate carries the same information: the output layer simply learns the opposite sign. A constant candidate has no variation, so it carries none.")

    _gate("m3_compare", iid, ctx, after)


def _run(config: dict, iid: str) -> None:
    k = gates.K()
    n = st.slider("Pool size (2-8 candidates)", S.POOL_RANGE[0], S.POOL_RANGE[1], S.POOL_DEFAULT, key=_k(iid, "n"))
    if st.button("Run audition", key=_k(iid, "run")):
        st.session_state[_k(iid, "ran")] = n
    ran = st.session_state.get(_k(iid, "ran"))
    if ran is None and ui.already_passed("m3_audition"):
        ran = S.POOL_DEFAULT
    if ran is None:
        st.caption("Press **Run audition** to search the pool on the baseline's training residuals (seed 17, bounds ±4, deterministic).")
        return
    pool = R.audition(S.DATASET_ID, 0, ran)
    st.markdown(f"Last run: **{ran}** candidates (changing the slider does not change this result until you press the button again).")
    _chart(F.arena_figure(pool, k.D, title=f"Candidate pool ({ran} candidates, ranked by covariance score)"), iid, "arena")
    _chart(F.score_bars_figure(pool), iid, "bars")
    _cand_table(sorted(pool["candidates"], key=lambda c: c["rank"]))
    st.success("Active predictions unchanged by the audition." if pool["predictions_unchanged"] else "Active predictions CHANGED (this should never happen).")
    _gate("m3_audition", iid)


def _rank(config: dict, iid: str) -> None:
    k = gates.K()
    pool = k.pools[0]

    def ctx(card):
        chosen = st.session_state.get(_k(iid, "pred"))
        if chosen is None:
            _chart(F.arena_figure(pool, k.D, hide_scores=True, title="Pool (scores hidden): choose your predicted winner below"), iid, "arena")
            st.caption("Commit your prediction first; the ranking is shown afterwards.")
        else:
            _chart(F.score_bars_figure(pool), iid, "bars")
            _cand_table(sorted(pool["candidates"], key=lambda c: c["rank"]))
            st.markdown(f"You predicted **{chosen}**; the engine ranks **{pool['winner']}** first." + (" ✓" if chosen == pool["winner"] else ""))

    _gate("m3_rank", iid, ctx)


def _limit(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"S=\Bigl|\sum (v-\bar v)(e-\bar e)\Bigr| \qquad r=\frac{\sum (v-\bar v)(e-\bar e)}{\sqrt{\sum (v-\bar v)^2\,\sum (e-\bar e)^2}}")
        st.markdown("S is the numerator only. A high S is a *search signal*, not a promise about validation error.")

    def after(card):
        a = st.slider("Multiply every activation by…", 1, 20, 1, key=_k(iid, "scale"))
        v = [a * x for x in S.FOUR_ROW_V]
        r = float(np.corrcoef(v, S.FOUR_ROW_E)[0, 1])
        c = st.columns(2)
        c[0].metric("S (scales with v)", f"{M.cov_score(v, S.FOUR_ROW_E):.2f}")
        c[1].metric("Pearson r (does not)", f"{r:.3f}")

    _gate("m3_limit", iid, ctx, after)


# =============================================================================== install (Mission 4) =======================================================================

def _inspect(config: dict, iid: str) -> None:
    k = gates.K()
    win = k.win[0]

    def ctx(card):
        st.markdown(f"The pool's winner is **{win['id']}** (covariance score {win['score']:.4f}). It is still only a candidate: its parameters are trainable and it is not connected to the output.")
        _cand_table([win])
        _chart(F.overlay_figure([win], k.D, f"{win['id']} activation over x"), iid, "act")
        _chart(F.cascade_figure(k.B, k.D, win, None, title="Baseline plus the candidate (dashed = trainable, not yet connected)"), iid, "graph")

    _gate("m4_inspect", iid, ctx)


def _roles(config: dict, iid: str) -> None:
    k = gates.K()
    m1 = k.sn[1]["model"]

    def ctx(card):
        st.markdown("After installing H1, the graph has the connections below. Decide which are **frozen** and which are **refitted**.")
        _chart(F.cascade_figure(m1, k.D, None, None, title="The grown network (connection roles hidden)", neutral=True), iid, "graph")

    _gate("m4_roles", iid, ctx, lambda c: _chart(F.cascade_figure(m1, k.D, title="Roles revealed"), iid, "typed"))


def _install(config: dict, iid: str) -> None:
    k = gates.K()
    m1, win = k.sn[1]["model"], k.win[0]
    done = st.session_state.get(_k(iid, "installed"), False) or ui.already_passed("m4_install")
    if not done:
        _chart(F.cascade_figure(k.B, k.D, win, None, title="Before: baseline + candidate"), iid, "before")
        st.caption("Installing adds exactly one hidden unit, freezes its incoming weights, and refits the output coefficients by least squares.")
        if st.button("Install the winner", type="primary", key=_k(iid, "do")):
            st.session_state[_k(iid, "installed")] = True
            st.rerun()
        return
    st.success(f"Installed {m1['hidden'][0]['id']}: {m1['units']} hidden unit, columns of Φ = {m1['columns']}.")
    _chart(F.cascade_figure(m1, k.D, title="After: one frozen hidden unit"), iid, "after")
    _gate("m4_install", iid)


def _refit(config: dict, iid: str) -> None:
    k = gates.K()
    m1 = k.sn[1]["model"]
    xt = np.asarray([k.D["x"][i] for i in k.D["train"]])
    phi = M.design(m1["hidden"], xt)

    def ctx(card):
        st.latex(r"\Phi=[\,1,\;x,\;H_1\,],\qquad \beta^{*}=\arg\min_\beta \lVert \Phi\beta-t\rVert^{2}")
        ui.table([{"row": k.D["ids"][i], **{c: round(float(phi[j, c_i]), 4) for c_i, c in enumerate(m1["columns"])}, "t": k.D["t"][i]} for j, i in enumerate(k.D["train"][:6])])
        st.caption("First six training rows. Unregularised least squares (numpy.linalg.lstsq); no ridge term is added.")

    def after(card):
        ui.table([{"column": c, "coefficient": ui.num(b)} for c, b in zip(m1["columns"], m1["beta"])])
        st.caption(f"Design-matrix rank {m1['rank']} of {m1['n_columns']} columns.")

    _gate("m4_refit", iid, ctx, after)


def _train(config: dict, iid: str) -> None:
    k = gates.K()
    a, b = k.sn[0]["model"], k.sn[1]["model"]

    def ctx(card):
        c = st.columns(2)
        c[0].plotly_chart(F.residual_figure(k.D, a, title="Residuals before (0 units)"), key=_k(iid, "r0"))
        c[1].plotly_chart(F.residual_figure(k.D, b, title="Residuals after (1 unit)"), key=_k(iid, "r1"))
        ui.sums_table([("before", a), ("after", b)], k.D, ("train",))

    _gate("m4_train", iid, ctx)


def _val(config: dict, iid: str) -> None:
    k = gates.K()
    a, b = k.sn[0]["model"], k.sn[1]["model"]

    def ctx(card):
        st.markdown("Validation rows were never used to fit anything, so their error is separate evidence.")
        ui.sums_table([("before first install", a), ("after first install", b)], k.D, ("val",))
        if st.button("Trial-install the NEXT pool's winner (on a clone)", key=_k(iid, "trial")):
            st.session_state[_k(iid, "tried")] = True
        if st.session_state.get(_k(iid, "tried")):
            t = k.trial1
            ui.sums_table([("trial: with a second unit", t["model"])], k.D, ("val",))
            st.caption("The trial built a separate clone; the active 1-unit model is unchanged.")

    _gate("m4_val", iid, ctx)


def _frozen(config: dict, iid: str) -> None:
    k = gates.K()
    m1 = k.sn[1]["model"]
    u = m1["hidden"][0]
    st.markdown(f"H1's incoming parameters: weight on x = **{u['w'][0]:+.4f}**, bias = **{u['b']:+.4f}** (frozen).")
    idx = st.radio("Parameter to edit", [0, 1], format_func=lambda i: "weight on x" if i == 0 else "bias", horizontal=True, key=_k(iid, "idx"))
    val = st.number_input("New value", value=0.0, step=0.1, key=_k(iid, "val"))
    c = st.columns(2)
    if c[0].button("Try to edit the installed unit", key=_k(iid, "try")):
        try:
            M.set_incoming(m1, "H1", int(idx), float(val))
        except M.FrozenWeightError as e:
            st.session_state[_k(iid, "rej")] = str(e)
    if c[1].button("Edit in an isolated clone", key=_k(iid, "clone")):
        st.session_state[_k(iid, "cl")] = (int(idx), float(val))
    if st.session_state.get(_k(iid, "rej")):
        st.error("Rejected: " + st.session_state[_k(iid, "rej")])
    if st.session_state.get(_k(iid, "cl")):
        i, v = st.session_state[_k(iid, "cl")]
        clone = M.edit_in_clone(m1, k.D, "H1", i, v)
        st.info(f"Clone (snapshot {clone['clone_of_snapshot']}, edited): training MSE {M.mse(clone, k.D, 'train'):.4f} vs original {M.mse(m1, k.D, 'train'):.4f}; the original H1 still has w = {m1['hidden'][0]['w'][0]:+.4f}.")
    if (st.session_state.get(_k(iid, "rej")) and st.session_state.get(_k(iid, "cl"))) or ui.already_passed("m4_frozen"):
        _gate("m4_frozen", iid)
    else:
        st.caption("Do both: try to edit the installed unit, then edit a clone.")


def _explain(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m4_explain", iid, lambda c: _chart(F.cascade_figure(k.sn[1]["model"], k.D, title="Solid = frozen incoming · dotted = refittable output"), iid, "g"))


_VIEWS = {("audition", "pool"): _pool, ("audition", "tanh"): _tanh_view, ("audition", "means"): _means, ("audition", "four_row"): _four, ("audition", "compare"): _compare,
          ("audition", "run"): _run, ("audition", "rank"): _rank, ("audition", "limit"): _limit,
          ("install", "inspect"): _inspect, ("install", "roles"): _roles, ("install", "install"): _install, ("install", "refit"): _refit, ("install", "train"): _train,
          ("install", "val"): _val, ("install", "frozen"): _frozen, ("install", "explain"): _explain}
