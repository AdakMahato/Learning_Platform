"""Arc 4 baseline lab (Missions 1-2): the Two-Band Signature Bench and the zero-hidden-unit baseline, then residuals, squared error and MSE.

Modes / views (each used by exactly one mission stage):
  bench    : opener | predict | reveal | baseline | beta0 | beta1 | residuals | capacity
  residual : predict | define | worked | squares | metrics | region | altered | reasoning
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc4_cascade_model."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_figures as F
from components.cognitive_computing import cc4_gates as gates
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import cc4_state as state
from components.cognitive_computing import cc4_ui as ui

MODES = ("bench", "residual")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "bench"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc4_baseline_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _chart(fig, iid: str, name: str) -> None:
    st.plotly_chart(fig, key=_k(iid, name))


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _equation(m: dict) -> str:
    return f"ŷ(x) = {m['beta'][0]:.4f} {m['beta'][1]:+.4f}·x"


# =============================================================================== bench (Mission 1) =========================================================================

def _opener(config: dict, iid: str) -> None:
    k = gates.K()
    st.markdown("Aster's archive holds **21 synthetic signature records**: one normalised coordinate `x`, and a hidden yes/no label. Look at where the samples sit before any theory.")
    sel = st.select_slider("Select a sample", options=k.D["ids"], value=k.D["ids"][0], key=_k(iid, "row"))
    i = k.D["ids"].index(sel)
    _chart(F.bench_figure(k.D, None, reveal=False, selected=sel, title="Samples (targets still hidden)"), iid, "bench")
    st.markdown(f"**{sel}** · x = {k.D['x'][i]:+.1f} · split: **{'training' if k.D['split'][i] == 'train' else 'validation'}** (marker shape) · label not shown yet.")
    ui.explored(iid, "row", sel, 5)
    ui.done_note(iid, "Select at least five different samples to continue.")


def _predict(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m1_predict", iid, lambda c: (_chart(F.bench_figure(k.D, None, reveal=False, title="Samples (targets still hidden)"), iid, "bench"), st.caption("Commit a hypothesis before any model is shown. It is saved with your journal and is not marked right or wrong.")))


def _reveal(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m1_split", iid, lambda c: (_chart(F.bench_figure(k.D, None, reveal=True, title="Targets revealed · circles = training, diamonds = validation"), iid, "bench"),
                                      st.caption("Teal fill = target 1, white fill = target 0. The shaded windows are where the rule produces target 1.")))


def _baseline(config: dict, iid: str) -> None:
    k = gates.K()
    st.markdown("A model with **no hidden units** computes one straight-line **score**: ŷ(x) = β₀ + β₁x, fitted by least squares on the training rows only.")
    st.latex(r"\hat y(x)=\beta_0+\beta_1 x")
    st.markdown(f"Fitted by the engine: **{_equation(k.B)}**. A score is not a probability; if a class label is shown, the convention is class = 1 iff ŷ ≥ 0.5.")
    show = st.toggle("Show the 0.5 class threshold", key=_k(iid, "thr"))
    sel = st.select_slider("Inspect a row", options=k.D["ids"], value="r14", key=_k(iid, "row"))

    def ctx(card):
        _chart(F.bench_figure(k.D, k.B, True, sel, show, title="Zero-hidden-unit baseline"), iid, "bench")
        ui.detail_card(k.rows[sel])

    _gate("m1_line", iid, ctx)


def _beta0(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.latex(r"\beta_0=\bar t-\beta_1\bar x,\qquad \bar x = 0 \Rightarrow \beta_0=\bar t=\frac{1}{n}\sum_p t_p")
        st.markdown("**Givens:** the 11 training rows. **Unknown:** β₀. **Variables:** t = target, n = number of training rows, x̄ = mean of x (it is 0 on this grid).")
        ui.table([{"row": r["id"], "x": r["x"], "t": r["t"]} for r in M.rows(k.B, k.D) if r["split"] == "train"])

    _gate("m1_b0", iid, ctx, lambda c: st.markdown(f"Check: β₀ = 4/11 = {4 / 11:.6f}; the engine's fit has β₀ = {k.B['beta'][0]:.6f}."))


def _beta1(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.latex(r"\beta_1=\frac{\sum_p (x_p-\bar x)(t_p-\bar t)}{\sum_p (x_p-\bar x)^2}\;\overset{\bar x=0}{=}\;\frac{\sum_p x_p t_p}{\sum_p x_p^2}")
        st.markdown("**Givens:** the training rows with their products. **Unknown:** β₁.")
        ui.table([{"row": r["id"], "x": r["x"], "t": r["t"], "x·t": round(r["x"] * r["t"], 4), "x²": round(r["x"] ** 2, 4)} for r in M.rows(k.B, k.D) if r["split"] == "train"])

    _gate("m1_b1", iid, ctx, lambda c: st.markdown(f"Check: β₁ = −0.4/4.4 = {-0.4 / 4.4:.6f}; engine fit {k.B['beta'][1]:.6f}. Sign: the score falls slightly as x grows - even though the target is high on **both** sides of the centre."))


def _residuals(config: dict, iid: str) -> None:
    k = gates.K()
    sel = st.select_slider("Select a row", options=k.D["ids"], value="r04", key=_k(iid, "row"))

    def ctx(card):
        _chart(F.residual_figure(k.D, k.B, sel, title="Residual stems  e = t − ŷ  (circles train, diamonds validation)"), iid, "res")
        ui.detail_card(k.rows[sel])

    _gate("m1_resid", iid, ctx)


def _capacity(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.markdown("Try to out-fit the least-squares line by hand. Move the sliders: the training MSE can approach the optimum but never go below it.")
        b0 = st.slider("β₀", -1.0, 1.0, float(round(k.B["beta"][0], 1)), 0.01, key=_k(iid, "b0"))
        b1 = st.slider("β₁", -1.0, 1.0, float(round(k.B["beta"][1], 1)), 0.01, key=_k(iid, "b1"))
        alt = M.with_output(k.B, [b0, b1])
        c = st.columns(2)
        c[0].metric("your line: training MSE", f"{M.mse(alt, k.D, 'train'):.4f}")
        c[1].metric("least squares: training MSE", f"{M.mse(k.B, k.D, 'train'):.4f}")
        _chart(F.bench_figure(k.D, alt, True, title="Your hand-tuned line"), iid, "bench")

    _gate("m1_capacity", iid, ctx)


# =============================================================================== residual (Mission 2) ======================================================================

def _r_predict(config: dict, iid: str) -> None:
    k = gates.K()
    sel = st.select_slider("Reveal one row's residual", options=k.D["ids"], value=k.D["ids"][0], key=_k(iid, "row"))

    def ctx(card):
        _chart(F.residual_figure(k.D, k.B, None, muted=True, title="Residuals (hidden until you choose)"), iid, "res")
        if sel == k.D["ids"][0] and not st.session_state.get(_k(iid, "row_moved")):
            st.caption("No residual is shown yet. Commit your prediction, or move the slider to reveal one row at a time.")
        else:
            st.session_state[_k(iid, "row_moved")] = True
            st.caption(f"Row {sel}: residual e = {k.rows[sel]['residual']:+.4f}  (one row revealed at a time).")

    _gate("m2_predict", iid, ctx, lambda c: _chart(F.residual_figure(k.D, k.B, title="All residuals"), iid, "all"))


def _define(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.latex(r"e_p = t_p-\hat y_p\qquad \text{(target minus score)}")
        sel = st.select_slider("Look at one point", options=k.D["ids"], value="r04", key=_k(iid, "row"))
        ui.detail_card(k.rows[sel])
        _chart(F.residual_figure(k.D, k.B, sel), iid, "res")

    _gate("m2_define", iid, ctx)


def _worked(config: dict, iid: str) -> None:
    k = gates.K()
    r = k.rows["r04"]

    def ctx(card):
        st.latex(r"\hat y = \beta_0+\beta_1 x = \tfrac{4}{11}-\tfrac{1}{11}x,\qquad e = t-\hat y")
        st.markdown(f"**Given:** row {r['id']} has x = {r['x']:+.1f} and t = {r['t']}. **Unknown:** ŷ and e. Substitute step by step.")

    _gate("m2_worked", iid, ctx, lambda c: st.markdown(f"ŷ = 4/11 − (−0.6)/11 = {r['score']:.4f}; e = {r['t']} − {r['score']:.4f} = {r['residual']:+.4f}  (positive: the score is below the target)."))


def _squares(config: dict, iid: str) -> None:
    k = gates.K()
    rows_ = [k.rows[i] for i in gates.SQ_ROWS]

    def ctx(card):
        st.latex(r"\mathrm{MSE}=\frac1N\sum_p e_p^{2}")
        st.markdown("**Given** these residuals (from the engine). Square each, then average the four.")
        ui.table([{"row": r["id"], "x": r["x"], "t": r["t"], "e": round(r["residual"], 4)} for r in rows_])

    _gate("m2_squares", iid, ctx, lambda c: _chart(F.squares_figure(k.D, k.B, list(gates.SQ_ROWS)), iid, "sq"))


def _metrics(config: dict, iid: str) -> None:
    k = gates.K()

    def ctx(card):
        st.markdown("Intermediate values: for each split, N and Σe². Divide to get the two MSEs. Validation labels are **not** used to fit the line.")
        ui.sums_table([("baseline", k.B)], k.D)

    _gate("m2_metrics", iid, ctx, lambda c: st.markdown(f"Training MSE {M.mse(k.B, k.D, 'train'):.4f}; validation MSE {M.mse(k.B, k.D, 'val'):.4f}."))


def _region(config: dict, iid: str) -> None:
    k = gates.K()
    lo, hi = st.select_slider("Region of x to inspect", options=[round(-1 + 0.1 * i, 1) for i in range(21)], value=(-0.8, -0.5), key=_k(iid, "rng"))
    d = F.residual_data(k.D, k.B, None, (lo, hi))
    inside = [r for r in d["rows"] if r["id"] in d["in_region"]]

    def ctx(card):
        _chart(F.residual_figure(k.D, k.B, None, (lo, hi), title="Filtered error map"), iid, "res")
        if inside:
            st.markdown(f"Rows in [{lo:+.1f}, {hi:+.1f}]: {len(inside)} · mean residual {sum(r['residual'] for r in inside) / len(inside):+.4f}")
            ui.row_table(inside)

    _gate("m2_region", iid, ctx)


def _altered(config: dict, iid: str) -> None:
    k = gates.K()
    alt = M.with_output(k.B, S.ALT_BETA)

    def ctx(card):
        st.markdown(f"Fitted line: **{_equation(k.B)}**.  Altered line: **ŷ = {S.ALT_BETA[0]} + {S.ALT_BETA[1]}·x** (set by hand, not fitted).")
        _chart(F.bench_figure(k.D, k.B, True, title="Fitted baseline versus a hand-altered line", extra_models=[("altered line", alt)]), iid, "bench")
        _chart(F.residual_figure(k.D, alt, title="Residuals of the altered line"), iid, "res")
        ui.sums_table([("altered", alt), ("fitted", k.B)], k.D)

    _gate("m2_altered", iid, ctx)


def _reasoning(config: dict, iid: str) -> None:
    k = gates.K()
    _gate("m2_reasoning", iid, lambda c: _chart(F.residual_figure(k.D, k.B, title="Structured residuals: where the line is wrong"), iid, "res"))


_VIEWS = {("bench", "opener"): _opener, ("bench", "predict"): _predict, ("bench", "reveal"): _reveal, ("bench", "baseline"): _baseline, ("bench", "beta0"): _beta0, ("bench", "beta1"): _beta1,
          ("bench", "residuals"): _residuals, ("bench", "capacity"): _capacity,
          ("residual", "predict"): _r_predict, ("residual", "define"): _define, ("residual", "worked"): _worked, ("residual", "squares"): _squares, ("residual", "metrics"): _metrics,
          ("residual", "region"): _region, ("residual", "altered"): _altered, ("residual", "reasoning"): _reasoning}
