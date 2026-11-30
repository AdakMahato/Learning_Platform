"""Arc 6 BPTT lab (Mission 3, The Gradient Hiking Trail): the local recurrent factor, products of factors across time, vanishing and exploding paths, clipping versus truncation,
saturation and a gradient audit.

Mode / views (trail; each used by exactly one stage): local | product | vanish | explode | clip | truncate | saturation | audit
Gate views show only givens before the gate passes; computed results appear afterwards. The multiplicative path is an ILLUSTRATIVE diagnostic, not a theorem about trained networks."""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components.cognitive_computing import cc6_figures as F
from components.cognitive_computing import cc6_gates as gates
from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing import cc6_state as state
from components.cognitive_computing import cc6_ui as ui

MODES = ("trail",)


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "trail"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc6_bptt_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _local(iid: str, config: dict) -> None:
    a = st.slider("Recurrent weight a", 0.0, 1.6, 0.8, 0.05, key=_k(iid, "a"))
    h = st.slider("State |h|", 0.0, 0.95, 0.6, 0.05, key=_k(iid, "h"))

    def ctx(jr):
        st.latex(r"\text{one step back multiplies the gradient by } a\,(1-h^2)")
        st.markdown(f"Your dials: a = {a:g}, |h| = {h:g}. The gate fixes a = 0.8 and h = 0.6; the factor itself appears once you answer.")
        st.plotly_chart(F.path_figure((0.4, 0.8, 1.2), 8, "How a repeated factor behaves (illustrative)"), key=_k(iid, "path"))
        state.observe(iid, "a", round(a, 2))

    _gate("m3_local", iid, ctx, lambda jr: st.markdown(f"**Ledger:** 0.8 × (1 − 0.6²) = 0.8 × 0.64 = {0.8 * 0.64:.3f}; your dials give {M.path_factor(a, h):.3f}."))


def _product(config: dict, iid: str) -> None:
    steps = st.slider("Horizon (transitions)", 1, 8, 4, 1, key=_k(iid, "n"))

    def ctx(jr):
        st.plotly_chart(F.path_figure((0.4,), 8, "The worked example: factor 0.4 per transition"), key=_k(iid, "path"))
        st.markdown("**Givens:** a = 0.8 and every local tanh derivative is 0.5, so one transition keeps 0.8 × 0.5 of the magnitude. **Unknown:** what survives after 2 and 4 transitions.")
        st.caption(f"Horizon cursor: {steps} transition(s) (values appear after you answer). This is an illustrative product, not an exact claim about every trained RNN.")

    def after(jr):
        ui.table([{"transitions": k, "retained": f"{0.4 ** k:.4f}"} for k in range(1, 9)])

    _gate("m3_product", iid, ctx, after)


def _vanish(config: dict, iid: str) -> None:
    def ctx(jr):
        lo, hi = 0.8 * (1 - 0.3 ** 2), 0.8 * (1 - 0.9 ** 2)
        st.plotly_chart(F.path_figure((lo, hi), 10, "Two activation traces, same recurrent weight a = 0.8"), key=_k(iid, "path"))
        st.latex(r"\log_{10}\big(a(1-h^2)\big)^4=4\log_{10}\big(a(1-h^2)\big)")

    def after(jr):
        lo, hi = 0.8 * (1 - 0.3 ** 2), 0.8 * (1 - 0.9 ** 2)
        ui.table([{"|h|": 0.3, "factor": round(lo, 4), "factor⁴": round(lo ** 4, 6)}, {"|h|": 0.9, "factor": round(hi, 4), "factor⁴": round(hi ** 4, 8)}])

    _gate("m3_vanish", iid, ctx, after)


def _explode(config: dict, iid: str) -> None:
    gain = st.slider("Recurrent gain a (toy diagnostic)", 0.5, 2.0, 1.2, 0.1, key=_k(iid, "a"))

    def ctx(jr):
        f = gain * (1 - 0.2 ** 2)
        st.plotly_chart(F.path_figure((f, 0.768), 10, "Path magnitude with a safe display clamp", names=("your gain", "a = 0.8 reference (shrinking)")), key=_k(iid, "path"))
        st.caption("The plot clamps at 10⁶ so a growing path stays finite; the gate fixes a = 1.6 and |h| = 0.2.")
        state.observe(iid, "gain", round(gain, 1))

    _gate("m3_explode", iid, ctx)


def _clip(config: dict, iid: str) -> None:
    thr = st.slider("Clip threshold", 1.0, 12.0, S.CLIP_THRESHOLD, 1.0, key=_k(iid, "thr"))

    def ctx(jr):
        st.plotly_chart(F.clip_figure(S.CLIP_VECTOR, thr, show_clipped=False, title="Raw gradient and the threshold circle"), key=_k(iid, "clip"))
        st.latex(r"g\leftarrow g\cdot\min\!\left(1,\frac{\tau}{\lVert g\rVert}\right)")
        st.caption("The gate fixes g = (6, 8) and τ = 5.")

    _gate("m3_clip", iid, ctx, lambda jr: st.plotly_chart(F.clip_figure(S.CLIP_VECTOR, thr), key=_k(iid, "clip2")))


def _truncate(config: dict, iid: str) -> None:
    k = gates.K()
    w = st.slider("Keep the last w time steps of the backward pass", 1, 3, 2, 1, key=_k(iid, "w"))

    def ctx(jr):
        hz = M.horizon(gates.FIXP, k.xs, S.FIX["target"], w)
        st.plotly_chart(F.horizon_figure(hz, w, "Per-step contribution ‖δ_t‖ (hatched = omitted by truncation)"), key=_k(iid, "hz"))
        ui.table([{"t": t, "x_t": S.FIX["x"][t], "δ_t (full pass)": round(float(k.delta[t]), 4)} for t in range(3)])
        st.latex(r"\frac{\partial L}{\partial W_x}=\sum_t \delta_t\,x_t")
        st.caption("The gate compares the full backward pass with the last two steps only.")

    _gate("m3_truncate", iid, ctx)


def _saturation(config: dict, iid: str) -> None:
    z = st.slider("Pre-activation z", -4.0, 4.0, 0.0, 0.2, key=_k(iid, "z"))

    def ctx(jr):
        st.plotly_chart(F.saturation_figure(z), key=_k(iid, "sat"))
        state.observe(iid, "z", round(z, 1))
        st.caption("Compare the slope of tanh near 0 with its slope near ±3. The derivative values are for you to compute.")

    def after(jr):
        ui.table([{"z": zz, "tanh′(z)": round(1 - math.tanh(zz) ** 2, 5)} for zz in S.SATURATION_Z])

    _gate("m3_saturation", iid, ctx, after)


def _audit(config: dict, iid: str) -> None:
    k = gates.K()
    ana = k.b["grads"]["Wh"][0][0]

    def ctx(jr):
        st.markdown("Two observed gradients were reported for Wh by two implementations of the same model. Their magnitudes are shown after you answer; only their signs are given now.")
        ui.table([{"observed": "A", "sign": "negative" if ana < 0 else "positive"}, {"observed": "B", "sign": "positive" if ana < 0 else "negative"}])
        st.markdown("Compute the analytic gradient with BPTT, estimate it with a central difference (h = 10⁻⁵), then decide which observed value disagrees beyond a tolerance of 10⁻³.")
        ui.table([{"t": t, "x_t": S.FIX["x"][t], "h_t": round(float(k.h[t]), 5), "δ_t": round(float(k.delta[t]), 5)} for t in range(3)])

    def after(jr):
        chk = {r["param"]: r for r in M.gradient_check(gates.FIXP, k.xs, S.FIX["target"])}["Wh00"]
        st.plotly_chart(F.audit_figure(ana, chk["central_difference"], {"A": ana, "B": -ana}), key=_k(iid, "aud2"))

    _gate("m3_audit", iid, ctx, after)


_VIEWS = {("trail", "local"): lambda c, i: _local(i, c), ("trail", "product"): _product, ("trail", "vanish"): _vanish, ("trail", "explode"): _explode, ("trail", "clip"): _clip, ("trail", "truncate"): _truncate,
          ("trail", "saturation"): _saturation, ("trail", "audit"): _audit}
