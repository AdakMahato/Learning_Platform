"""Arc 5 error lab (Missions 1-2): prediction, target, residual and loss, then the loss curve, slope, secant/tangent, central difference and the gradient map.

Modes / views (each used by exactly one mission stage):
  error : opener | residual | rowloss | shape | halfsq | batch | notprob | clue
  slope : secant | tangent | sign | flat | central | deriv | gradmap | report
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc5_model."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc5_figures as F
from components.cognitive_computing import cc5_gates as gates
from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing import cc5_state as state
from components.cognitive_computing import cc5_ui as ui

MODES = ("error", "slope")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "error"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc5_error_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _pred() -> list[float]:
    return [gates.BENCH["w"] * x + gates.BENCH["b"] for x in gates.K().D["x"]]


def _rows_table(ids: list[str], cols=("id", "x", "t", "yhat")) -> None:
    k = gates.K()
    ui.table([{c: (ui.num(k.rows[i][c], 4) if isinstance(k.rows[i][c], float) else k.rows[i][c]) for c in cols} for i in ids])


def _train_table() -> None:
    k = gates.K()
    ui.table([{"row": k.D["ids"][i], "x": k.D["x"][i], "t": round(k.D["t"][i], 4)} for i in k.D["train"]])


# =================================================================================== error (Mission 1) =========================================================================
def _opener(config: dict, iid: str) -> None:
    k = gates.K()
    st.markdown("A prediction bench has returned a **mismatch report**. Before any maths: look at the prediction (✕) and the target (●, training; ◆, validation) for a few rows. The bench's model is a hand-set straight line.")
    sel = st.select_slider("Select a row", options=k.D["ids"], value=k.D["ids"][0], key=_k(iid, "row"))
    st.plotly_chart(F.lollipop_figure(k.D, _pred(), sel, "Target and prediction (loss not shown yet)", reveal_loss=False), key=_k(iid, "lol"))
    r = k.rows[sel]
    st.markdown(f"**{sel}** · x = {r['x']:+.2f} · target t = {r['t']:.4f} · prediction ŷ = {r['yhat']:.4f}. The orange stem is the visible miss.")
    guess = st.radio("Your first impression of this row's miss", ["small", "moderate", "large"], index=None, key=_k(iid, "guess"), horizontal=True)
    if guess:
        st.caption("Recorded for this session only - this opener is an exploration, not a graded stage.")
    ui.explored(iid, "row", sel, 4)
    ui.done_note(iid, "Select at least four different rows to continue.")


def _residual(config: dict, iid: str) -> None:
    k = gates.K()
    sel = st.select_slider("Row", options=k.D["ids"], value="r2", key=_k(iid, "row"))
    conv = st.radio("Sign convention", ["e = ŷ − t (this course)", "e′ = t − ŷ"], key=_k(iid, "conv"), horizontal=True)

    def ctx(jr):
        r = k.rows[sel]
        sign = -1.0 if conv.startswith("e′") else 1.0
        st.plotly_chart(F.lollipop_figure(k.D, _pred(), sel, "Three aligned values for the selected row", reveal_loss=False), key=_k(iid, "lol"))
        st.latex(r"e=\hat y-t")
        ui.table([{"quantity": "target t", "value": f"{r['t']:.4f}"}, {"quantity": "prediction ŷ = 0.4 + 0.2x", "value": f"{r['yhat']:.4f}"}, {"quantity": f"residual under the chosen convention ({'t − ŷ' if sign < 0 else 'ŷ − t'})", "value": f"{sign * r['e']:+.4f}"}])

    _gate("m1_residual", iid, ctx)


def _rowloss(config: dict, iid: str) -> None:
    k = gates.K()
    st.markdown("A **per-row loss** is ℓ = ½e². The **batch loss** averages the per-row losses. Rows chosen for this exercise: r0, r4 and r8.")

    def ctx(jr):
        _rows_table(["r0", "r4", "r8"])
        st.latex(r"\ell_n=\tfrac12 e_n^2,\qquad L=\frac{1}{N}\sum_n \ell_n\quad(N=3)")

    def after(jr):
        st.plotly_chart(F.lossbars_figure(list(k.rows.values()), ["r0", "r4", "r8"]), key=_k(iid, "bars"))

    _gate("m1_rowloss", iid, ctx, after)


def _shape(config: dict, iid: str) -> None:
    e = st.slider("A hypothetical residual e", -1.0, 1.0, 0.1, 0.05, key=_k(iid, "e"))

    def ctx(jr):
        st.plotly_chart(F.shape_figure(e), key=_k(iid, "shape"))
        st.caption("Move e: the squared loss grows like e², the absolute loss like |e|. Compare a miss of 0.1 with a miss of 0.4.")

    _gate("m1_shape", iid, ctx)


def _halfsq(config: dict, iid: str) -> None:
    yh = st.slider("Prediction ŷ", 0.0, 1.0, 0.7, 0.05, key=_k(iid, "yh"))
    tt = st.slider("Target t", 0.0, 1.0, 0.3, 0.05, key=_k(iid, "tt"))

    def ctx(jr):
        e = yh - tt
        st.latex(rf"L=\tfrac12(\hat y-t)^2=\tfrac12({yh:.2f}-{tt:.2f})^2")
        st.plotly_chart(F.shape_figure(e, "Your point on the loss curve"), key=_k(iid, "shape"))
        st.caption("The gate fixes ŷ = 0.7 and t = 0.3; the sliders let you see how the loss responds to other values.")

    def after(jr):
        st.markdown("**Worked:** e = 0.7 − 0.3 = 0.4; L = ½ · 0.4² = 0.08. Sanity check: if ŷ = t then e = 0 and L = 0.")

    _gate("m1_halfsq", iid, ctx, after)


def _batch(config: dict, iid: str) -> None:
    k = gates.K()
    pick = st.multiselect("Rows in the batch (the gate uses r1, r4, r7)", k.D["ids"], default=["r1", "r4", "r7"], key=_k(iid, "pick"))

    def ctx(jr):
        if pick:
            _rows_table(pick)
        st.latex(r"L=\frac{1}{2N}\sum_{n}(\hat y_n-t_n)^2")

    def after(jr):
        if pick:
            st.plotly_chart(F.lossbars_figure(list(k.rows.values()), pick, "Selectable per-row losses and their mean"), key=_k(iid, "bars"))

    _gate("m1_batch", iid, ctx, after)


def _notprob(config: dict, iid: str) -> None:
    def ctx(jr):
        with st.container(border=True):
            st.markdown("**Synthetic model card.** Task: regress a signal value in [0, 1]. Output: one number per row. Mean half-squared loss on 9 rows: 0.0295. Data: synthetic.")
    _gate("m1_notprob", iid, ctx)


def _clue(config: dict, iid: str) -> None:
    k = gates.K()
    w = st.slider("Weight w", -1.0, 1.0, 0.2, 0.05, key=_k(iid, "w"))
    b = st.slider("Bias b", 0.0, 1.0, 0.4, 0.05, key=_k(iid, "b"))

    def ctx(jr):
        st.plotly_chart(F.line_figure(k.D, w, b), key=_k(iid, "line"))
        st.caption("Drag the dials and watch the line. No training yet: you only learn which parameter moves what.")
    _gate("m1_clue", iid, ctx)


# =================================================================================== slope (Mission 2) =========================================================================
def _xt():
    k = gates.K()
    return k.xtr, k.ttr


def _secant(config: dict, iid: str) -> None:
    xs, ts = _xt()
    a = st.slider("Left point w₁", -0.4, 0.9, 0.2, 0.05, key=_k(iid, "a"))
    c = st.slider("Right point w₂", -0.4, 0.9, 0.5, 0.05, key=_k(iid, "c"))
    if a == c:
        st.warning("Choose two different points.")
        return

    def ctx(jr):
        st.plotly_chart(F.curve_figure(gates.B_FIX, xs, ts, secant=(a, c), reveal=False, title="L(w) with a secant between two points (slope shown after you answer)"), key=_k(iid, "curve"))
        st.markdown(f"L({a:g}) = **{gates._L(a):.5f}**, L({c:g}) = **{gates._L(c):.5f}**. The gate asks about w = 0.2 and w = 0.5.")

    _gate("m2_secant", iid, ctx)


def _tangent(config: dict, iid: str) -> None:
    xs, ts = _xt()
    h = st.select_slider("Probe distance h", options=[0.4, 0.2, 0.1, 0.02], value=0.4, key=_k(iid, "h"))

    def ctx(jr):
        st.plotly_chart(F.curve_figure(gates.B_FIX, xs, ts, probes=(0.6,), secant=(0.6, 0.6 + h), tangent=0.6, reveal=False, title=f"Secant from w = 0.6 to w = {0.6 + h:g} against the tangent"), key=_k(iid, "curve"))
        ui.table([{"h": hh, "L(0.6 + h)": round(gates._L(0.6 + hh), 5)} for hh in (0.4, 0.2, 0.1, 0.02)] + [{"h": "L(0.6)", "L(0.6 + h)": round(gates._L(0.6), 5)}])
        st.latex(r"\text{slope}\approx\frac{L(w+h)-L(w)}{h}")

    def after(jr):
        ui.table([{"h": hh, "forward-difference slope": round((gates._L(0.6 + hh) - gates._L(0.6)) / hh, 4)} for hh in (0.4, 0.2, 0.1, 0.02)] + [{"h": "tangent (analytic)", "forward-difference slope": round(gates._g(0.6)[0], 4)}])

    _gate("m2_tangent", iid, ctx, after)


def _sign(config: dict, iid: str) -> None:
    xs, ts = _xt()
    w = st.slider("Weight w", -0.6, 1.0, 0.9, 0.05, key=_k(iid, "w"))

    def ctx(jr):
        g = gates._g(w)[0]
        st.plotly_chart(F.curve_figure(gates.B_FIX, xs, ts, probes=(w,), arrow=True, reveal=False, title="Move w: the arrow shows the locally downhill direction"), key=_k(iid, "curve"))
        st.latex(r"\frac{\partial L}{\partial w}=\frac1N\sum_n(w x_n+b-t_n)\,x_n\qquad(b=0.5)")
        _train_table()
        st.caption("Direction of steepest descent at the chosen w: " + ("decrease w" if g > 0 else "increase w" if g < 0 else "already flat"))

    _gate("m2_sign", iid, ctx)


def _flat(config: dict, iid: str) -> None:
    xs, ts = _xt()
    w = st.slider("Probe w", -0.2, 0.5, 0.3, 0.02, key=_k(iid, "w"))

    def ctx(jr):
        g = gates._g(w)[0]
        st.plotly_chart(F.curve_figure(gates.B_FIX, xs, ts, probes=(w,), reveal=False, title="A flat patch near the bottom of the curve"), key=_k(iid, "curve"))
        st.progress(min(1.0, abs(g) / 0.5), text=f"slope magnitude strip: |dL/dw| at w = {w:g} (full bar = 0.5)")
        st.caption("The gate asks about w = 0.12. Compute dL/dw there with the same formula as the previous stage.")

    _gate("m2_flat", iid, ctx)


def _central(config: dict, iid: str) -> None:
    xs, ts = _xt()
    h = st.select_slider("Probe distance h", options=[0.4, 0.2, 0.1, 0.05], value=0.1, key=_k(iid, "h"))

    def ctx(jr):
        st.plotly_chart(F.curve_figure(gates.B_FIX, xs, ts, probes=(0.6,), secant=(0.6 - h, 0.6 + h), tangent=0.6, reveal=False, title="Two-sided probe around w = 0.6"), key=_k(iid, "curve"))
        ui.table([{"point": f"L(0.6 − 0.1)", "value": round(gates._L(0.5), 5)}, {"point": "L(0.6)", "value": round(gates._L(0.6), 5)}, {"point": "L(0.6 + 0.1)", "value": round(gates._L(0.7), 5)}])
        st.latex(r"\text{central: }\frac{L(w+h)-L(w-h)}{2h}\qquad\text{forward: }\frac{L(w+h)-L(w)}{h}")

    _gate("m2_central", iid, ctx)


def _deriv(config: dict, iid: str) -> None:
    steps = ["L = ½ (ŷ − t)²", "dL/dŷ = ½ · 2 · (ŷ − t) · d(ŷ − t)/dŷ", "d(ŷ − t)/dŷ = 1 (t is a constant)", "dL/dŷ = ŷ − t"]
    n = int(st.session_state.get(_k(iid, "n"), 1))
    for line in steps[:n]:
        st.markdown(f"- {line}")
    if n < len(steps) and st.button("Reveal the next line", key=_k(iid, "next")):
        st.session_state[_k(iid, "n")] = n + 1
        st.rerun()
    _gate("m2_deriv", iid)


def _gradmap(config: dict, iid: str) -> None:
    xs, ts = _xt()
    w = st.slider("w", -1.0, 1.0, 0.6, 0.05, key=_k(iid, "w"))
    b = st.slider("b", -0.5, 1.0, 0.9, 0.05, key=_k(iid, "b"))

    def ctx(jr):
        st.plotly_chart(F.contour_figure(xs, ts, grad_at=None, title="Loss surface (training rows, ŷ = w·x + b)"), key=_k(iid, "cont"))
        st.latex(r"\frac{\partial L}{\partial w}=\frac1N\sum_n e_n x_n,\qquad \frac{\partial L}{\partial b}=\frac1N\sum_n e_n,\qquad e_n=wx_n+b-t_n")
        _train_table()
        st.caption(f"Point to inspect: (w, b) = ({w:g}, {b:g}). The gate uses (0.6, 0.9).")

    def after(jr):
        st.plotly_chart(F.contour_figure(xs, ts, grad_at=(0.6, 0.9), title="Gradient at (0.6, 0.9) and the descent direction"), key=_k(iid, "cont2"))

    _gate("m2_gradmap", iid, ctx, after)


def _report(config: dict, iid: str) -> None:
    p = gates._precision()

    def ctx(jr):
        st.plotly_chart(F.precision_figure(p), key=_k(iid, "prec"))
        ui.table([{"h": f"{h:g}", "central error": f"{v['central']:.2e}", "forward error": f"{v['forward']:.2e}"} for h, v in p["errors"].items()])
        st.caption("The analytic slope of this loss is the model gradient; finite differences only check it.")

    _gate("m2_report", iid, ctx)


_VIEWS = {("error", "opener"): _opener, ("error", "residual"): _residual, ("error", "rowloss"): _rowloss, ("error", "shape"): _shape, ("error", "halfsq"): _halfsq, ("error", "batch"): _batch,
          ("error", "notprob"): _notprob, ("error", "clue"): _clue, ("slope", "secant"): _secant, ("slope", "tangent"): _tangent, ("slope", "sign"): _sign, ("slope", "flat"): _flat,
          ("slope", "central"): _central, ("slope", "deriv"): _deriv, ("slope", "gradmap"): _gradmap, ("slope", "report"): _report}
