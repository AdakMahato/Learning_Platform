"""Arc 5 chain lab (Missions 3-4): the computation graph and the chain rule, then the update rule, the exact worked step, learning-rate behaviour, the loss surface, momentum and clipping.

Modes / views (each used by exactly one mission stage):
  chain : graph | local | path | activation | outdelta | hidden | shared | checkpoint
  step  : rule | worked | tiny | large | surface | momentum | clip | choose
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc5_model."""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components.cognitive_computing import cc5_figures as F
from components.cognitive_computing import cc5_gates as gates
from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing import cc5_state as state
from components.cognitive_computing import cc5_ui as ui

MODES = ("chain", "step")
BP = S.BP


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "chain"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc5_chain_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _givens() -> dict[str, float]:
    return {"x": BP["x"], "W": BP["W"], "b": BP["bh"], "V": BP["V"], "c": BP["c"]}


def _graph(iid: str, name: str, values: dict, local=None, backward=None, highlight=None, title=None) -> None:
    kw = {"title": title} if title else {}
    st.plotly_chart(F.graph_figure(values, local, backward, highlight, **kw), key=_k(iid, name))


def _trace_values(tr: dict) -> dict:
    return {**_givens(), "z": tr["z"], "h": tr["h"], "yhat": tr["yhat"], "L": tr["loss"]}


def _local(tr: dict) -> dict:
    return {("x", "z"): BP["W"], ("W", "z"): BP["x"], ("b", "z"): 1.0, ("z", "h"): tr["tanh_prime"], ("h", "yhat"): BP["V"], ("V", "yhat"): tr["h"], ("c", "yhat"): 1.0, ("yhat", "L"): tr["e"]}


def _backward(tr: dict) -> dict:
    return {"L": 1.0, "yhat": tr["d_yhat"], "h": tr["d_h"], "z": tr["delta"], "W": tr["d_W"], "b": tr["d_bh"], "V": tr["d_V"], "c": tr["d_c"]}


def _fixture_table() -> None:
    ui.table([{"symbol": k, "value": v} for k, v in (("x", BP["x"]), ("W", BP["W"]), ("b", BP["bh"]), ("V", BP["V"]), ("c", BP["c"]), ("target t", BP["t"]))])


# =================================================================================== chain (Mission 3) =========================================================================
def _graph_view(config: dict, iid: str) -> None:
    tr = gates.K().bp
    node = st.selectbox("Select a node to inspect", ["x", "z", "h", "yhat", "L"], key=_k(iid, "node"), format_func=lambda v: {"yhat": "ŷ"}.get(v, v))

    def ctx(jr):
        _graph(iid, "g", _givens(), highlight=node, title="Forward graph (computed values hidden until you answer)")
        _fixture_table()
        st.latex(r"z=Wx+b,\quad h=\tanh z,\quad \hat y=Vh+c,\quad L=\tfrac12(\hat y-t)^2")

    def after(jr):
        _graph(iid, "g2", _trace_values(tr), highlight=node, title="Forward graph with every value")

    _gate("m3_graph", iid, ctx, after)


def _local_view(config: dict, iid: str) -> None:
    tr = gates.K().bp
    edge = st.radio("Edge to inspect", ["z → h", "h → ŷ", "W → z"], key=_k(iid, "edge"), horizontal=True)

    def ctx(jr):
        _graph(iid, "g", _trace_values(tr), title="Forward values; edges show which local derivative to compute")
        st.markdown({"z → h": "∂h/∂z = d tanh(z)/dz = 1 − h²", "h → ŷ": "∂ŷ/∂h = V", "W → z": "∂z/∂W = x"}[edge])

    def after(jr):
        _graph(iid, "g2", _trace_values(tr), local=_local(tr), title="Local derivative on every edge")

    _gate("m3_local", iid, ctx, after)


def _path_view(config: dict, iid: str) -> None:
    tr = gates.K().bp

    def ctx(jr):
        _graph(iid, "g", _trace_values(tr), highlight="h", title="Follow z → h → ŷ")
        ui.table([{"link": "∂h/∂z", "meaning": "change in h per unit z", "value": "you computed this"}, {"link": "∂ŷ/∂h", "meaning": "change in ŷ per unit h", "value": "= V"}])
        st.latex(r"\frac{\partial\hat y}{\partial z}=\frac{\partial\hat y}{\partial h}\cdot\frac{\partial h}{\partial z}")

    def after(jr):
        st.markdown(f"**Ledger:** ∂ŷ/∂z = {BP['V']} × {tr['tanh_prime']:.4f} = {BP['V'] * tr['tanh_prime']:.4f}")

    _gate("m3_path", iid, ctx, after)


def _activation_view(config: dict, iid: str) -> None:
    z = st.slider("Pre-activation z", -6.0, 6.0, 0.5, 0.1, key=_k(iid, "z"))
    d = F.activation_data(z)["at"]

    def ctx(jr):
        st.plotly_chart(F.activation_figure(z), key=_k(iid, "act"))
        ui.table([{"z": round(z, 2), "tanh′(z)": round(d["tanh_prime"], 4), "σ′(z)": round(d["sigmoid_prime"], 4)}])
        st.caption("Move z toward ±3: the derivative strip collapses. The gate uses z = 2.5 for tanh and z = 1.5 for the sigmoid.")

    _gate("m3_activation", iid, ctx)


def _outdelta_view(config: dict, iid: str) -> None:
    tr = gates.K().bp

    def ctx(jr):
        _graph(iid, "g", {**_givens(), "yhat": tr["yhat"], "L": None}, highlight="yhat", title="The forward pass gave ŷ; now go backward from the loss")
        st.markdown(f"Forward pass: ŷ = **{tr['yhat']:.4f}**, target t = **{BP['t']}**.")
        st.latex(r"\frac{\partial L}{\partial\hat y}=\hat y-t,\qquad \frac{\partial\hat y}{\partial c}=1")

    def after(jr):
        _graph(iid, "g2", _trace_values(tr), backward={"L": 1.0, "yhat": tr["d_yhat"], "c": tr["d_c"]}, highlight="yhat", title="Backward sensitivities at the output")

    _gate("m3_outdelta", iid, ctx, after)


def _hidden_view(config: dict, iid: str) -> None:
    tr = gates.K().bp
    with st.expander("What-if sandbox (does not change the gate's fixed network)"):
        x = st.slider("x", -2.0, 2.0, 1.0, 0.1, key=_k(iid, "wx"))
        w = st.slider("W", -2.0, 2.0, 0.8, 0.1, key=_k(iid, "ww"))
        t2 = M.backprop_trace({"W": [w], "bh": [BP["bh"]], "V": [BP["V"]], "c": BP["c"]}, x, BP["t"])
        st.markdown(f"With x = {x:g}, W = {w:g}: the gradient for W is **{'positive' if t2['d_W'] > 0 else 'negative' if t2['d_W'] < 0 else 'zero'}** "
                    f"and the unit is {'saturated (|tanh′| < 0.1)' if t2['tanh_prime'] < 0.1 else 'responsive'}. The numbers are for you to work out.")
        state.observe(iid, "x", round(x, 1))

    def ctx(jr):
        _graph(iid, "g", _givens(), title="One hidden unit: set the values and expand each formula")
        _fixture_table()
        st.latex(r"\frac{\partial L}{\partial W}=(\hat y-t)\cdot V\cdot(1-h^2)\cdot x")

    def after(jr):
        _graph(iid, "g2", _trace_values(tr), local=_local(tr), backward=_backward(tr), highlight="W", title="Forward values, local derivatives and backward sensitivities")
        st.markdown(f"**Ledger:** {tr['d_yhat']:.4f} × {BP['V']} × {tr['tanh_prime']:.4f} × {BP['x']} = {tr['d_W']:.4f}. Sanity check: central difference of L in W gives "
                    f"{M.central_difference(lambda w: M.total_loss({'W': [w], 'bh': [BP['bh']], 'V': [BP['V']], 'c': BP['c']}, [BP['x']], [BP['t']]), BP['W'], 1e-5):.4f}.")

    _gate("m3_hidden", iid, ctx, after)


def _shared_view(config: dict, iid: str) -> None:
    u, p, q = S.SHARED["u"], S.SHARED["p"], S.SHARED["q"]
    show = st.toggle("Show the summed gradient", key=_k(iid, "sum"))

    def ctx(jr):
        st.plotly_chart(F.branch_figure(u, p, q, show and ui.already_passed("m3_shared")), key=_k(iid, "br"))
        st.latex(r"s=u\,p+u\,q\quad\Rightarrow\quad \frac{\partial s}{\partial u}=\;?")
        if show and not ui.already_passed("m3_shared"):
            st.caption("The sum appears here once the gate is validated.")

    _gate("m3_shared", iid, ctx)


def _checkpoint_view(config: dict, iid: str) -> None:
    def ctx(jr):
        st.markdown("Rebuild the trail for ∂L/∂W of the same network. Local factors, in no particular order, are cards on the graph:")
        ui.table([{"card": c} for c in ("∂L/∂ŷ", "∂ŷ/∂h", "∂h/∂z", "∂z/∂W")])
        _graph(iid, "g", _givens(), highlight="W", title="Three links from the loss back to W")
        _fixture_table()

    _gate("m3_checkpoint", iid, ctx)


# =================================================================================== step (Mission 4) =========================================================================
W = S.WORKED


def _rule_view(config: dict, iid: str) -> None:
    g = st.slider("Gradient g", -2.0, 2.0, -1.0, 0.1, key=_k(iid, "g"))
    eta = st.slider("Learning rate η", 0.01, 0.5, 0.05, 0.01, key=_k(iid, "eta"))

    def ctx(jr):
        direction = "right (θ increases)" if -eta * g > 0 else "left (θ decreases)" if -eta * g < 0 else "stays"
        st.markdown(f"θ′ = θ − η·g: the step goes **{direction}**; its size is η·|g| (value shown after you answer).")
        state.observe(iid, "g", round(g, 1))

    _gate("m4_rule", iid, ctx)


def _worked_view(config: dict, iid: str) -> None:
    s = gates.K().worked

    def ctx(jr):
        ui.table([{"given": k, "value": v} for k, v in (("x", W["x"]), ("t", W["t"]), ("w", W["w"]), ("b", W["b"]), ("η", W["eta"]))])
        st.latex(r"\hat y=wx+b,\;e=\hat y-t,\;L=\tfrac12e^2,\;\frac{\partial L}{\partial w}=e\,x,\;\frac{\partial L}{\partial b}=e,\;\theta'=\theta-\eta\,\partial L/\partial\theta")
        st.caption("Sample-level loss (N = 1), not a batch average.")

    def after(jr):
        ui.table([{"step": 1, "formula": "ŷ = wx + b", "substitution": f"0.2·2 + 0.1", "value": round(s["yhat"], 4)}, {"step": 2, "formula": "e = ŷ − t", "substitution": "0.5 − 1", "value": round(s["e"], 4)},
                  {"step": 3, "formula": "L = ½e²", "substitution": "½(−0.5)²", "value": round(s["loss"], 5)}, {"step": 4, "formula": "∂L/∂w = e·x", "substitution": "(−0.5)(2)", "value": round(s["d_w"], 4)},
                  {"step": 5, "formula": "∂L/∂b = e", "substitution": "−0.5", "value": round(s["d_b"], 4)}, {"step": 6, "formula": "w′ = w − η∂L/∂w", "substitution": "0.2 − 0.1(−1.0)", "value": round(s["w2"], 4)},
                  {"step": 7, "formula": "b′ = b − η∂L/∂b", "substitution": "0.1 − 0.1(−0.5)", "value": round(s["b2"], 4)}, {"step": 8, "formula": "ŷ′ = w′x + b′", "substitution": "0.3·2 + 0.15", "value": round(s["yhat2"], 4)},
                  {"step": 9, "formula": "L′ = ½(ŷ′ − t)²", "substitution": "½(−0.25)²", "value": round(s["loss2"], 5)}])
        st.markdown("**What-if:** try η = 0.8 (outside the capstone trainer's allowed range): ŷ′ = 2.5 and L′ = 1.125 - the step overshoots. Explained in the next stages.")

    _gate("m4_worked", iid, ctx, after)


def _sandbox(iid: str, etas: tuple[float, ...], steps: int = 12, show_factor: bool = False, title: str | None = None, name: str = "sb") -> None:
    kw = {"title": title} if title else {}
    st.plotly_chart(F.sandbox_figure(etas, steps, show_factor=show_factor, **kw), key=_k(iid, name))


def _tiny_view(config: dict, iid: str) -> None:
    eta = st.select_slider("Compare η = 0.01 with another rate", options=[0.05, 0.1, 0.2], value=0.1, key=_k(iid, "eta"))

    def ctx(jr):
        _sandbox(iid, (0.01, eta), title="Single-sample error against step (η = 0.01 versus your comparison)")
        st.markdown("Same problem as the worked example (x = 2, t = 1, w = 0.2, b = 0.1). Each step multiplies the error by a constant that depends on η and x² + 1.")

    def after(jr):
        _sandbox(iid, (0.01, eta), show_factor=True, title="With the per-step multipliers", name="sb2")
        ui.table([{"step": p["step"], "error e (η = 0.01)": round(p["e"], 4)} for p in M.sandbox_path(0.01, 6)])

    _gate("m4_tiny", iid, ctx, after)


def _large_view(config: dict, iid: str) -> None:
    def ctx(jr):
        _sandbox(iid, (0.35, S.WORKED_BIG_ETA), steps=6, title="Replay with η = 0.35 and η = 0.8 (display clipped)")
        st.caption("Outside the capstone trainer's range [0.001, 0.2]: this is a what-if sandbox on the single-sample problem.")

    def after(jr):
        _sandbox(iid, (0.35, S.WORKED_BIG_ETA), steps=6, show_factor=True, name="sb2")
        ui.table([{"step": p["step"], "error e (η = 0.8)": round(p["e"], 3)} for p in M.sandbox_path(S.WORKED_BIG_ETA, 5)])

    _gate("m4_large", iid, ctx, after)


def _surface_view(config: dict, iid: str) -> None:
    k = gates.K()
    eta = st.slider("η for the preview", 0.05, 0.4, 0.2, 0.05, key=_k(iid, "eta"))

    def ctx(jr):
        st.plotly_chart(F.contour_figure(k.xtr, k.ttr, path=[{"step": 0, "w": 0.8, "b": -0.5}], title="Loss surface over (w, b); start at (0.8, −0.5)"), key=_k(iid, "cont"))
        st.latex(r"\partial L/\partial w=\tfrac1N\sum e_nx_n,\;\partial L/\partial b=\tfrac1N\sum e_n,\;e_n=wx_n+b-t_n")
        ui.table([{"row": k.D["ids"][i], "x": k.D["x"][i], "t": round(k.D["t"][i], 4)} for i in k.D["train"]])
        st.caption("The gate uses η = 0.2; the slider previews other rates on the picture.")

    def after(jr):
        path = M.descent_path(0.8, -0.5, eta, 6, k.xtr, k.ttr)
        st.plotly_chart(F.contour_figure(k.xtr, k.ttr, path=path, title=f"Path of 6 steps with η = {eta:g}"), key=_k(iid, "cont2"))

    _gate("m4_surface", iid, ctx, after)


def _momentum_view(config: dict, iid: str) -> None:
    k = gates.K()
    mu = st.slider("Momentum μ", 0.0, 0.95, S.MOMENTUM["mu"], 0.05, key=_k(iid, "mu"))

    def ctx(jr):
        st.latex(r"v\leftarrow\mu v-\eta g,\qquad\theta\leftarrow\theta+v")
        st.markdown(f"Start (0.8, −0.5), η = {S.MOMENTUM['eta']}, μ = {S.MOMENTUM['mu']} for the gate. Velocity starts at 0.")
        state.observe(iid, "mu", round(mu, 2))

    def after(jr):
        st.plotly_chart(F.momentum_figure(k.xtr, k.ttr, M.descent_path(0.8, -0.5, S.MOMENTUM["eta"], S.MOMENTUM["steps"], k.xtr, k.ttr), M.momentum_path(0.8, -0.5, S.MOMENTUM["eta"], mu, S.MOMENTUM["steps"], k.xtr, k.ttr)),
                        key=_k(iid, "mom"))

    _gate("m4_momentum", iid, ctx, after)


def _clip_view(config: dict, iid: str) -> None:
    thr = st.slider("Clip threshold", 0.5, 5.0, S.CLIP_THRESHOLD, 0.5, key=_k(iid, "thr"))

    def ctx(jr):
        st.plotly_chart(F.clip_figure(S.CLIP_VECTOR, thr, show_clipped=False, title="The raw gradient and the clip threshold circle"), key=_k(iid, "clip"))
        st.latex(r"g\leftarrow g\cdot\min\!\left(1,\frac{\tau}{\lVert g\rVert}\right)")
        st.caption("The gate fixes g = (3, 4) and τ = 2; the slider shows how other thresholds relate to the same vector.")

    def after(jr):
        st.plotly_chart(F.clip_figure(S.CLIP_VECTOR, thr), key=_k(iid, "clip2"))

    _gate("m4_clip", iid, ctx, after)


def _choose_view(config: dict, iid: str) -> None:
    def ctx(jr):
        _sandbox(iid, S.RATE_SET, show_factor=True, title="Five rates on the same problem (display clipped)")
        r = gates._choose_rates()
        ui.table([{"η": e, "multiplier per step": round(M.contraction_factor(e), 3), "|error| after 12 steps": f"{v:.3g}", "verdict": "stable" if abs(M.contraction_factor(e)) < 1 else "unstable"} for e, v in r.items()])

    _gate("m4_choose", iid, ctx)


_VIEWS = {("chain", "graph"): _graph_view, ("chain", "local"): _local_view, ("chain", "path"): _path_view, ("chain", "activation"): _activation_view, ("chain", "outdelta"): _outdelta_view,
          ("chain", "hidden"): _hidden_view, ("chain", "shared"): _shared_view, ("chain", "checkpoint"): _checkpoint_view, ("step", "rule"): _rule_view, ("step", "worked"): _worked_view,
          ("step", "tiny"): _tiny_view, ("step", "large"): _large_view, ("step", "surface"): _surface_view, ("step", "momentum"): _momentum_view, ("step", "clip"): _clip_view, ("step", "choose"): _choose_view}
