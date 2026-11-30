"""Arc 8 basis lab (Missions 3-4): the shifted-Legendre look-back basis (values, normalisation, constant / linear / quadratic modes, shapes, dimension, an audit) and the LMU-style recurrence
(A and B, the sign convention, A m, B u, one Euler step, the stability guard, replaying a sequence, engine versus oracle).

Modes / views (each used by exactly one mission stage):
  basis      : zoo | normalize | constant | linear | quadratic | shapes | dimension | audit
  recurrence : build | sign | amul | bu | euler | guard | replay | oracle
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc8_model (widgets are `w_*`, charts `c_*`)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc8_figures as F
from components.cognitive_computing import cc8_gates as gates
from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_reference as REF
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing import cc8_state as state
from components.cognitive_computing import cc8_ui as ui

MODES = ("basis", "recurrence")


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "basis"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc8_basis_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _plot(fig, iid: str, name: str) -> None:
    ui.chart(fig, iid, "c_" + name)


# =================================================================================== basis (Mission 3) ========================================================================
def _zoo(config: dict, iid: str) -> None:
    orders = st.multiselect("Basis functions to show", [0, 1, 2], default=[0, 1, 2], format_func=lambda i: f"P{i}", key=_k(iid, "w_orders"))
    r = st.slider("Marker r", 0.0, 1.0, 0.5, 0.05, key=_k(iid, "w_r"))

    def ctx(jr):
        _plot(F.basis_figure(tuple(orders or [0]), r, hover=False), iid, "tr")
        st.latex(r"P_0=1,\quad P_1=2r-1,\quad P_2=6r^2-6r+1")
        st.caption("The gate asks for two values at r = 0.25.")
        state.observe(iid, "r", round(r, 2))

    _gate("m3_zoo", iid, ctx)


def _normalize(config: dict, iid: str) -> None:
    c = st.columns(2)
    tau = c[0].slider("Look-back τ (seconds)", 0.0, 2.0, 0.3, 0.1, key=_k(iid, "w_tau"))
    th = c[1].select_slider("Window θ (seconds)", options=[0.5, 1.0, 1.2, 2.0], value=1.2, key=_k(iid, "w_theta"))

    def ctx(jr):
        fig = F.curve_figure({"window [0, θ]": ([0.0, th], [0.0, 0.0]), "look-back τ": ([tau], [0.0])}, "Where the look-back sits in the window", "look-back (seconds)", "(axis)", hover=False)
        _plot(fig, iid, "tr")
        st.caption("Inside the window" if tau <= th + 1e-9 else "Outside the window: nothing can be reconstructed there")
        st.latex(r"r=\tau/\theta,\qquad 0\le r\le 1")
        state.observe(iid, "combo", f"{tau}-{th}")

    _gate("m3_normalize", iid, ctx)


def _constant(config: dict, iid: str) -> None:
    c = st.columns(2)
    off = c[0].slider("Constant input u", 0.0, 2.0, 1.0, 0.5, key=_k(iid, "w_off"))
    d = c[1].slider("Dimension d", 2, 4, 2, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        m = M.lmu_states([off] * 500, 1.0, 0.01, d)[-1]
        _plot(F.bars_figure({f"m{i}": v for i, v in enumerate(m)}, f"State after 5 s of constant input {off:g} (d = {d})", "state value", hover=False), iid, "tr")
        st.caption("Change the offset and watch which modes respond. The gate fixes u = 1, d = 2.")
        state.observe(iid, "off", off)

    _gate("m3_constant", iid, ctx)


def _linear(config: dict, iid: str) -> None:
    r = st.slider("Look-back position r", 0.0, 1.0, 0.75, 0.05, key=_k(iid, "w_r"))

    def ctx(jr):
        _plot(F.basis_figure((1,), r, "The linear mode P₁(r) = 2r − 1", hover=False), iid, "tr")
        st.caption("The marker follows r; the numeric value is for you to compute.")
        state.observe(iid, "r", round(r, 2))

    _gate("m3_linear", iid, ctx)


def _quadratic(config: dict, iid: str) -> None:
    r = st.slider("Look-back position r", 0.0, 1.0, 0.5, 0.05, key=_k(iid, "w_r"))

    def ctx(jr):
        _plot(F.basis_figure((0, 1, 2), r, "Mode decomposition: P₀, P₁, P₂ at the marker", hover=False), iid, "tr")
        st.latex(r"P_2(r)=6r^2-6r+1")
        state.observe(iid, "r", round(r, 2))

    _gate("m3_quadratic", iid, ctx)


def _shapes(config: dict, iid: str) -> None:
    sel = st.multiselect("Overlay", [0, 1, 2], default=[1, 2], format_func=lambda i: f"P{i}", key=_k(iid, "w_sel"))

    def ctx(jr):
        _plot(F.basis_figure(tuple(sel or [0]), None, "Where does each basis function change sign?", hover=False), iid, "tr")

    _gate("m3_shapes", iid, ctx)


def _dimension3(config: dict, iid: str) -> None:
    d = st.slider("State dimension d", 1, 6, 3, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        _plot(F.basis_figure(tuple(range(d)), None, f"A basis bank with d = {d} functions", hover=False), iid, "tr")
        st.caption("More functions can follow finer shape detail. The cost of using them is for you to count.")
        state.observe(iid, "d", d)

    def after(jr):
        ui.table([{"d": k, "multiply-adds per update": REF.ref_ops(k, 1)} for k in range(1, 7)])

    _gate("m3_dimension", iid, ctx, after)


def _audit3(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table(gates.audit_table())
        st.caption("An independent reference (exact rational arithmetic) is compared with the table of observed values.")

    _gate("m3_audit", iid, ctx)


# =================================================================================== recurrence (Mission 4) ====================================================================
def _build(config: dict, iid: str) -> None:
    d = st.slider("State dimension d", 1, 6, 3, 1, key=_k(iid, "w_d"))

    def ctx(jr):
        _plot(F.matrix_figure(d, values=False, title="A's structure: colours show sign, numbers appear after you answer"), iid, "tr")
        st.latex(r"A_{ij}=\begin{cases}(2i+1)(-1)&i<j\\ (2i+1)(-1)^{i-j+1}&i\ge j\end{cases}\qquad B_i=(2i+1)(-1)^i")
        state.observe(iid, "d", d)

    def after(jr):
        _plot(F.matrix_figure(3), iid, "tr2")

    _gate("m4_build", iid, ctx, after)


def _sign(config: dict, iid: str) -> None:
    c = st.columns(2)
    i = c[0].slider("Row i", 0, 2, 1, 1, key=_k(iid, "w_i"))
    j = c[1].slider("Column j", 0, 2, 2, 1, key=_k(iid, "w_j"))

    def ctx(jr):
        _plot(F.matrix_figure(3, mark=(i, j), values=False), iid, "tr")
        branch = "i < j" if i < j else "i ≥ j"
        st.markdown(f"Selected cell (i = {i}, j = {j}): branch **{branch}**, factor (2i + 1) = **{2 * i + 1}**. The sign and the entry are for you to work out.")
        state.observe(iid, "cell", (i, j))

    _gate("m4_sign", iid, ctx)


def _amul(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"row": "row 0", "A row": "[−1, −1]", "m": "(0.5, 0.2)", "(A m)₀": "?"}, {"row": "row 1", "A row": "[3, −3]", "m": "(0.5, 0.2)", "(A m)₁": "?"}])
        st.latex(r"(A\,m)_i=\sum_j A_{ij}\,m_j")

    _gate("m4_amul", iid, ctx)


def _bu(config: dict, iid: str) -> None:
    u = st.slider("Input u", -1.0, 1.0, 0.8, 0.1, key=_k(iid, "w_u"))

    def ctx(jr):
        am = gates._am(list(S.FIX["d2_m"]))
        bu = [b * u for b in M.b_vector(2)]
        _plot(F.bars_figure({"A m (comp 0)": am[0], "B u (comp 0)": bu[0], "A m (comp 1)": am[1], "B u (comp 1)": bu[1]}, "Recurrent and input contributions (heights only)", "contribution", hover=False), iid, "tr")
        st.caption("The gate fixes u = 0.8 and asks for the exact entries and the sums.")
        state.observe(iid, "u", round(u, 2))

    _gate("m4_bu", iid, ctx)


def _euler(config: dict, iid: str) -> None:
    rho = st.slider("ρ", 0.01, 0.05, 0.05, 0.01, key=_k(iid, "w_rho"))

    def ctx(jr):
        new = M.step(list(S.FIX["d2_m"]), rho, S.FIX["d2_u"], 2)
        _plot(F.bars_figure({"m₀ before": S.FIX["d2_m"][0], "m₀ after": new[0], "m₁ before": S.FIX["d2_m"][1], "m₁ after": new[1]}, f"One Euler step at your ρ = {rho:g} (heights only)", "state", hover=False), iid, "tr")
        st.latex(r"m_t=m_{t-1}+\rho\,(A\,m_{t-1}+B\,u_t)")
        st.caption("The gate fixes ρ = 0.05, m = (0.5, 0.2), u = 0.8.")
        state.observe(iid, "rho", rho)

    _gate("m4_euler", iid, ctx)


def _guard(config: dict, iid: str) -> None:
    c = st.columns(2)
    th = c[0].select_slider("θ (seconds)", options=list(S.THETA_CHOICES), value=1.0, key=_k(iid, "w_theta"))
    dt = c[1].select_slider("Δt (seconds)", options=list(S.DT_CHOICES), value=0.05, key=_k(iid, "w_dt"))

    def ctx(jr):
        msg = M.validate_setting(th, dt, 4)
        rho = dt / th
        _plot(F.bars_figure({"your ρ": rho, "cap": S.RHO_MAX}, "Step-ratio gauge", "ρ = Δt/θ", hover=False), iid, "tr")
        (st.success if msg is None else st.warning)("Your dials: accepted on the main path." if msg is None else f"Your dials: rejected - {msg}")
        state.observe(iid, "combo", f"{th}-{dt}")

    _gate("m4_guard", iid, ctx)


def _replay(config: dict, iid: str) -> None:
    n = st.slider("Replay up to sample", 1, 5, 2, 1, key=_k(iid, "w_n"))

    def ctx(jr):
        s = M.lmu_states(list(S.FIX["seq"][:n]), 1.0, 0.05, 2)
        _plot(F.state_figure(s, 0.05, f"State after the first {n} sample(s) of (1.0, 0.5, −0.5, 0.2, 0.8)"), iid, "tr")
        st.caption("The gate asks for the state after the 4th sample.")
        state.observe(iid, "n", n)

    _gate("m4_replay", iid, ctx)


def _oracle(config: dict, iid: str) -> None:
    case = st.radio("Reference case", ["five-sample d = 2 case", "worked d = 1 case"], horizontal=True, key=_k(iid, "w_case"))

    def ctx(jr):
        if case.startswith("five"):
            seq, d = list(S.FIX["seq"]), 2
        else:
            seq, d = [1.0] * 3, 1
        eng, ref = M.lmu_states(seq, 1.0, 0.05, d), REF.ref_states(seq, 1.0, 0.05, d)
        ui.table([{"sample": k + 1, "component": i, "engine": round(eng[k][i], 9), "independent oracle": round(ref[k][i], 9)} for k in range(len(seq)) for i in range(d)])
        state.observe(iid, "case", case)

    _gate("m4_oracle", iid, ctx)


_VIEWS = {("basis", "zoo"): _zoo, ("basis", "normalize"): _normalize, ("basis", "constant"): _constant, ("basis", "linear"): _linear, ("basis", "quadratic"): _quadratic, ("basis", "shapes"): _shapes,
          ("basis", "dimension"): _dimension3, ("basis", "audit"): _audit3, ("recurrence", "build"): _build, ("recurrence", "sign"): _sign, ("recurrence", "amul"): _amul, ("recurrence", "bu"): _bu,
          ("recurrence", "euler"): _euler, ("recurrence", "guard"): _guard, ("recurrence", "replay"): _replay, ("recurrence", "oracle"): _oracle}
