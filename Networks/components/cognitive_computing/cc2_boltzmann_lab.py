"""Arc 2 Boltzmann lab (Missions 6 and 7): the three-unit binary energy-based model - its energy, the exact eight-state distribution,
temperature, conditional probabilities and seeded Gibbs sampling. A thin renderer over cc2_boltzmann_model and cc2_figures.

Modes / views:
  energy_table            : predict | meet | formula | table                         (CC2-M6)
  distribution            : weights | normalize | marginal | table_gate | predict | explorer   (CC2-M6 / M7)
  conditional_probability : explore | guided                                      (CC2-M7)
  sampling                : run | compare | cooling | interpret                    (CC2-M7)
The toy parameters are hand-set and illustrative. Exact probabilities are calculated; sample frequencies are drawn and are labelled as such.
"""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_figures as figs
from components.cognitive_computing import cc2_gates as gates
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import cc2_state as state
from components.cognitive_computing import cc2_ui as ui

MODES = ("energy_table", "distribution", "conditional_probability", "sampling")
W, B = S.BM_W, S.BM_B
STATES = bm.enumerate_states(3)
LABELS = [bm.label(s) for s in STATES]


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "energy_table"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc2_boltzmann_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


_ENERGY_LATEX = r"E(v_1,v_2,h)=-0.6\,v_1v_2-1.0\,v_1h+0.4\,v_2h+0.2\,v_1-0.1\,v_2-0.3\,h"


def _terms_rows(x) -> list[dict]:
    names = bm.UNITS
    rows = []
    for t in bm.energy_terms(x, W, B):
        if t["kind"] == "pair":
            rows.append({"term": f"−w({names[t['i'] - 1]},{names[t['j'] - 1]})·{names[t['i'] - 1]}·{names[t['j'] - 1]}", "weight / bias": t["weight"], "value": t["term"]})
        else:
            rows.append({"term": f"−b({names[t['i'] - 1]})·{names[t['i'] - 1]}", "weight / bias": t["bias"], "value": t["term"]})
    return rows


def _lab(x) -> str:
    return "".join(map(str, x))


# =============================================================================== CC2-M6 ===================================================================================

def _predict6(config: dict, iid: str) -> None:
    ui.render_gate("m6_predict", iid, context=lambda j: st.markdown("A **Hopfield** step: same state, same weights → same next state, every time. A **Boltzmann** stochastic unit update: compute a probability, then draw a random number."))


def _meet(config: dict, iid: str) -> None:
    u = st.radio("Highlight a unit", list(bm.UNITS), horizontal=True, index=None, key=_k(iid, "u"))
    st.plotly_chart(figs.bm_units_figure(selected=u), key=_k(iid, "fig"))
    txt = {"v1": "A visible unit: an externally inspected variable in this teaching example.", "v2": "A visible unit: an externally inspected variable in this teaching example.",
           "h": "A hidden unit: an internal variable that influences the joint distribution but is not read out directly."}
    if u:
        st.markdown(txt[u])
        if state.observe(iid, "u", u) >= 2:
            state.mark_done(iid)
    st.caption("The weights and biases are hand-set teaching values - they are not trained, and the units do not stand for anything in the real world.")


def _formula(config: dict, iid: str) -> None:
    def ctx(j):
        st.latex(r"E(\mathbf{x})=-\sum_{i<j}w_{ij}x_ix_j-\sum_i b_ix_i")
        st.latex(_ENERGY_LATEX)
        st.info("The v₂h term is **+0.4** because the weight w(v₂,h) is **−0.4**, and the formula has a leading minus: −(−0.4)·v₂·h = +0.4·v₂·h.")
        st.markdown("Worked state **111**:")
        ui.table(_terms_rows((1, 1, 1)))
        st.markdown(f"Sum of the six terms = **E(111) = {bm.energy((1, 1, 1), W, B):+.1f}**.")

    def after(j):
        xo = st.selectbox("Now inspect any state", LABELS, key=_k(iid, "x"))
        x = tuple(int(c) for c in xo)
        ui.table(_terms_rows(x))
        st.markdown(f"E({_lab(x)}) = **{bm.energy(x, W, B):+.2f}**")
        if state.observe(iid, "x", xo) >= 3:
            state.mark_done(iid)
    ui.render_gate("m6_energy", iid, context=ctx, after_pass=after)


def _table(config: dict, iid: str) -> None:
    xo = st.selectbox("Select a state", LABELS, key=_k(iid, "x"))
    x = tuple(int(c) for c in xo)
    ui.table([{"state v₁v₂h": _lab(s), "energy": bm.energy(s, W, B), "selected": "◀" if s == x else ""} for s in STATES])
    ui.table(_terms_rows(x))
    st.caption("State order is always v₁ v₂ h. The table is generated from the energy function, not typed in.")
    if state.observe(iid, "x", xo) >= 3:
        state.mark_done(iid)


def _weights(config: dict, iid: str) -> None:
    st.latex(r"q(\mathbf{x})=e^{-E(\mathbf{x})/T}\quad(T=1)")
    st.caption("q is an UNNORMALISED, positive weight - not yet a probability.")
    xo = st.selectbox("Select a state", LABELS, index=7, key=_k(iid, "x"))
    x = tuple(int(c) for c in xo)
    E = bm.energy(x, W, B)
    st.markdown(f"E({_lab(x)}) = {E:+.2f} → q = exp({-E:+.2f}) = **{math.exp(-E):.4f}**")
    st.caption("Lower energy gives a larger weight. Worked example: state 111 has E = −1.4, so q = exp(1.4) ≈ 4.0552.")
    if state.observe(iid, "x", xo) >= 3:
        state.mark_done(iid)


def _normalize(config: dict, iid: str) -> None:
    def after(j):
        d = bm.distribution(W, B, 1.0)
        ui.table([{"state": l, "energy": e, "q = exp(−E)": q, "P = q/Z": p} for l, e, q, p in zip(d["labels"], d["energies"], d["q"], d["P"])])
        st.plotly_chart(figs.distribution_figure(d, "111"), key=_k(iid, "fig"))
        st.caption("Interpretation: under these illustrative parameters and T = 1, 111 carries about 29% of the probability. It is not a claim that 111 appears 29% of the time in a short sample, nor a real-world prediction.")
    ui.render_gate("m6_norm", iid, context=lambda j: st.latex(r"Z=\sum_{\mathbf{x}}e^{-E(\mathbf{x})/T},\qquad P(\mathbf{x})=\frac{e^{-E(\mathbf{x})/T}}{Z}"), after_pass=after)


def _marginal(config: dict, iid: str) -> None:
    d = bm.distribution(W, B, 1.0)
    v = st.radio("Visible configuration (v₁ v₂)", ["00", "01", "10", "11"], horizontal=True, index=None, key=_k(iid, "v"))
    if not v:
        return
    rows = [{"hidden h": h, "joint state": v + str(h), "P(joint)": d["P"][d["labels"].index(v + str(h))]} for h in (0, 1)]
    ui.table(rows)
    m = bm.marginal(d, (1, 2))
    st.markdown(f"P(v₁v₂ = {v}) = P({v}0) + P({v}1) = **{m[v]:.4f}**. A hidden unit is *summed over* - never treated as 'unknown = 0'.")
    if state.observe(iid, "v", v) >= 3:
        state.mark_done(iid)


def _table_gate(config: dict, iid: str) -> None:
    ui.render_gate("m6_table", iid, context=lambda j: (st.latex(r"q=e^{-E},\ Z=\sum q,\ P=q/Z\ (T=1)"), ui.table([{"state": n, "energy": e} for n, e in S.SMALL_TABLE])))


# =============================================================================== CC2-M7 ===================================================================================

def _predict7(config: dict, iid: str) -> None:
    ui.render_gate("m7_predict", iid, context=lambda j: st.markdown("The exact distribution depends on the dimensionless temperature T (strictly positive; **not** degrees Celsius). Three settings: **T = 0.5, 1.0, 2.0**."))


def _explorer(config: dict, iid: str) -> None:
    lo, hi = S.BM_T_RANGE
    T = st.slider("Temperature T (dimensionless)", lo, hi, 1.0, 0.1, key=_k(iid, "T"))
    st.button("Reset to T = 1.0", key=_k(iid, "reset"), on_click=lambda: st.session_state.__setitem__(_k(iid, "T"), 1.0))
    d = bm.distribution(W, B, T)
    st.plotly_chart(figs.distribution_figure(d), key=_k(iid, "fig"))
    top = max(range(8), key=lambda i: d["P"][i])
    c = st.columns(3)
    c[0].metric("Z", f"{d['Z']:.4f}")
    c[1].metric("P(111)", f"{d['P'][7]:.4f}")
    c[2].metric("Most probable state", d["labels"][top])
    st.caption("The energies never change with T - only how strongly they are favoured. Every distribution sums to 1.")
    if state.observe(iid, "T", round(T, 1)) >= 3:
        state.mark_done(iid)


def _cond_explore(config: dict, iid: str) -> None:
    c = st.columns(3)
    unit = c[0].selectbox("Update unit", [1, 2, 3], format_func=lambda u: bm.UNITS[u - 1], key=_k(iid, "unit"))
    others = [u for u in (1, 2, 3) if u != unit]
    vals = {}
    for col, u in zip(c[1:], others):
        vals[u] = col.radio(f"{bm.UNITS[u - 1]} =", [0, 1], horizontal=True, key=_k(iid, f"o{u}"))
    T = st.slider("Temperature T", S.BM_T_RANGE[0], S.BM_T_RANGE[1], 1.0, 0.1, key=_k(iid, "T"))
    x = [0, 0, 0]
    for u, v in vals.items():
        x[u - 1] = v
    r = bm.conditional_one(unit, tuple(x), W, B, T)
    st.latex(rf"h_{{{bm.UNITS[unit - 1]}}}={B[unit - 1]:+.1f}" + "".join(rf"{W[unit - 1][u - 1]:+.1f}\cdot{vals[u]}" for u in others) + rf"={r['field']:+.2f}")
    st.markdown(f"P({bm.UNITS[unit - 1]} = 1 | others) = σ(h/T) = σ({r['field'] / T:+.2f}) = **{r['p_one']:.4f}**")
    st.caption("This is a CONDITIONAL probability for one unit with the others held fixed - not the probability of a whole state.")
    if state.observe(iid, "combo", (unit, vals[others[0]], vals[others[1]], round(T, 1))) >= 3:
        state.mark_done(iid)


def _guided(config: dict, iid: str) -> None:
    ui.render_gate("m7_cond", iid, context=lambda j: (st.latex(r"h_{v_1}=b_{v_1}+w(v_1,v_2)\,v_2+w(v_1,h)\,h,\qquad P(v_1=1\mid v_2,h)=\sigma(h_{v_1}/T)"),
                                                       st.markdown("Hold **v₂ = 1** and **h = 1**.")))


def _sample_controls(iid: str) -> tuple[float, int, int]:
    c = st.columns(3)
    T = c[0].slider("Temperature T", S.BM_T_RANGE[0], S.BM_T_RANGE[1], 1.0, 0.1, key=_k(iid, "T"))
    seed = int(c[1].number_input("Seed", 0, 9999, S.BM_SEED, 1, key=_k(iid, "seed")))
    n = c[2].select_slider("Samples (sweeps)", S.BM_SAMPLE_CHOICES, value=S.BM_SAMPLES, key=_k(iid, "n"))
    return round(T, 2), seed, int(n)


def _run_button(iid: str, T: float, seed: int, n: int) -> dict | None:
    if st.button("Run the sampler", key=_k(iid, "run"), type="primary"):
        st.session_state[_k(iid, "result")] = {"T": T, "seed": seed, "n": n, "run": bm.gibbs_sample(W, B, T, seed, n)}
    return st.session_state.get(_k(iid, "result"))


def _sampling_run(config: dict, iid: str) -> None:
    T, seed, n = _sample_controls(iid)
    res = _run_button(iid, T, seed, n)
    st.caption("One sample = the state after one full sweep v₁ → v₂ → h, each unit drawn from its conditional probability. The same seed and settings always give the same sequence.")
    if res:
        st.plotly_chart(figs.sample_trace_figure(res["run"]), key=_k(iid, "tr"))
        st.markdown(f"First samples: `{', '.join(_lab(s) for s in res['run']['samples'][:12])}` … (T = {res['T']:g}, seed = {res['seed']}, {res['n']} samples)")
        state.mark_done(iid)


def _sampling_compare(config: dict, iid: str) -> None:
    T, seed, n = _sample_controls(iid)
    res = _run_button(iid, T, seed, n)
    if res:
        d = bm.distribution(W, B, res["T"])
        sm = bm.sampling_summary(res["run"]["samples"], d)
        st.plotly_chart(figs.sample_figure(sm), key=_k(iid, "fig"))
        ui.table([{"state": l, "exact P (calculated)": sm["exact"][l], "sample frequency (drawn)": sm["freq"][l], "empirical − exact": sm["diff"][l]} for l in sm["labels"]])
        st.markdown(f"Largest gap: **{sm['max_abs_diff']:.4f}** with {sm['total']} samples. A fixed seed makes the run repeatable; it does not make the frequencies equal the probabilities, and consecutive samples are correlated.")
        if state.observe(iid, "run", (res["seed"], res["n"], res["T"])) >= 2:
            state.mark_done(iid)


def _cooling(config: dict, iid: str) -> None:
    st.markdown("Lower the temperature step by step: T = " + " → ".join(f"{t:g}" for t in S.COOLING_TEMPS) + " (200 sweeps each, one continuing chain).")
    if st.button("Run the cooling schedule", key=_k(iid, "run"), type="primary"):
        st.session_state[_k(iid, "cool")] = bm.cooling_run(W, B, S.COOLING_TEMPS, 200, S.BM_SEED)
    res = st.session_state.get(_k(iid, "cool"))
    if res:
        st.plotly_chart(figs.cooling_figure(res["stages"]), key=_k(iid, "fig"))
        ui.table([{"T": s["T"], "mean energy": s["mean_energy"], "last state": _lab(s["final_state"])} for s in res["stages"]])
        st.caption("Sampling intuition only: this tiny demonstration gives no guarantee of finding a global minimum and shows nothing about convergence in general.")
        state.mark_done(iid)


def _interpret(config: dict, iid: str) -> None:
    dists = {t: bm.distribution(W, B, t) for t in S.BM_TEMPS}

    def ctx(j):
        st.plotly_chart(figs.temperature_figure(dists), key=_k(iid, "fig"))
        ui.table([{"state": l, **{f"T = {t:g}": dists[t]["P"][i] for t in S.BM_TEMPS}} for i, l in enumerate(dists[1.0]["labels"])])
    ui.render_gate("m7_interpret", iid, context=ctx)


_VIEWS = {
    ("energy_table", "predict"): _predict6, ("energy_table", "meet"): _meet, ("energy_table", "formula"): _formula, ("energy_table", "table"): _table,
    ("distribution", "weights"): _weights, ("distribution", "normalize"): _normalize, ("distribution", "marginal"): _marginal, ("distribution", "table_gate"): _table_gate,
    ("distribution", "predict"): _predict7, ("distribution", "explorer"): _explorer,
    ("conditional_probability", "explore"): _cond_explore, ("conditional_probability", "guided"): _guided,
    ("sampling", "run"): _sampling_run, ("sampling", "compare"): _sampling_compare, ("sampling", "cooling"): _cooling, ("sampling", "interpret"): _interpret,
}
