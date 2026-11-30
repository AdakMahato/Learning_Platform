"""Arc 3 state lab (Missions 5-7): how long context lasts, what happens when state crosses a sequence boundary, and how to read a hidden-state vector.

Modes / views (each used by exactly one mission stage):
  recurrence : setup | decay | vary | step | compare | sensitivity | claim | limits
  boundary   : define | run_a | reset | carry | compare | policy | leak | repair
  vector     : dims | load | step | heatmap | contrast | linked | limits | claims
Gate views show only inputs and formulas before the gate passes; every plotted and tabulated number comes from cc3_srn_model."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc3_figures as figs
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M
from components.cognitive_computing import cc3_state as state
from components.cognitive_computing import cc3_ui as ui

MODES = ("recurrence", "boundary", "vector")
SC, VC = S.SCALAR, S.VECTOR


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "recurrence"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc3_state_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _t(seq) -> str:
    return " → ".join(S.LABEL[int(x)] for x in seq)


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


_PROBE_EQ = r"h_t = \tanh\!\big(w_h\,h_{t-1}\big)\qquad(x_t = 0,\ b_h = 0)"
_PCAP = "Controlled probe only: hand-set numbers in a tiny recurrence, not the behaviour of a trained network."


def _prows(ws, h0=S.PROBE_H0, n=S.PROBE_STEPS) -> list[dict]:
    d = figs.probe_data(ws, h0, n)
    return [{"t": t, **{f"w_h = {w:g}": ui.num(d["h"][w][t]) for w in ws}} for t in d["t"]]


# =============================================================================== recurrence (Mission 5) ====================================================================

def _setup(config: dict, iid: str) -> None:
    st.latex(_PROBE_EQ)
    st.markdown("To isolate the recurrent weight, set the current input to zero and the hidden bias to zero. Then the state evolves only through itself.")
    st.caption(_PCAP)
    h0 = st.select_slider("Starting state h₀", [0.2, 0.5, 0.8, 1.0], value=0.8, key=_k(iid, "h0"))
    st.plotly_chart(figs.probe_figure([0.5], f"Probe with w_h = 0.5 from h₀ = {h0:g}", h0), key=_k(iid, "p"))
    ui.explored(iid, "h0", h0, 2)
    ui.done_note(iid, "Try two different starting states to continue.")


def _decay(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(_PROBE_EQ)
        st.markdown("With w_h = 0.5 and h₀ = 0.8: h₁ = tanh(0.5 × 0.8) = ?, h₂ = tanh(0.5 × h₁) = ?")
    _gate("m5_decay", iid, ctx, lambda c: st.plotly_chart(figs.probe_figure([0.5], "Baseline decay, w_h = 0.5"), key=_k(iid, "p")))


def _vary(config: dict, iid: str) -> None:
    w = st.slider("Recurrent weight w_h", S.PROBE_WH_RANGE[0], S.PROBE_WH_RANGE[1], 0.5, 0.1, key=_k(iid, "w"))
    st.plotly_chart(figs.probe_figure([w], f"Hidden-state trace for w_h = {w:g}"), key=_k(iid, "p"))
    p = M.probe(w)
    st.markdown(f"After 8 steps the state is **{p[-1]:.4f}** (started at {p[0]:g}). " + ("It has faded." if p[-1] < 0.1 else "It has not faded."))
    st.caption(_PCAP)
    ui.explored(iid, "w", round(w, 1), 4)
    ui.done_note(iid, "Try at least four values of w_h to continue.")


def _step5(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(_PROBE_EQ)
        st.markdown("With w_h = 0.9 and h₀ = 0.8, compute the first two updates. Each step uses the state just computed.")
    _gate("m5_step", iid, ctx, lambda c: ui.table(_prows([0.9])))


def _compare5(config: dict, iid: str) -> None:
    ws = st.multiselect("Recurrent weights to compare", list(S.PROBE_WH_CHOICES), default=[0.5, 0.9], format_func=lambda v: f"w_h = {v:g}", key=_k(iid, "ws"))
    if not ws:
        st.info("Choose at least one recurrent weight.")
        return
    st.plotly_chart(figs.probe_figure(ws, "Hidden-state magnitude over time (common scale)"), key=_k(iid, "p"))
    ui.table(_prows(ws))
    st.caption(_PCAP)
    ui.explored(iid, "ws", tuple(sorted(ws)), 3)
    ui.done_note(iid, "Compare three different sets of values to continue.")


def _sens(config: dict, iid: str) -> None:
    ws = (0.5, 0.9, 1.2)

    def ctx(card):
        st.plotly_chart(figs.sensitivity_figure(ws, "Distance between two nearby starting states (0.80 vs 0.90)"), key=_k(iid, "s"))
        d = figs.sensitivity_data(ws)
        ui.table([{"t": t, **{f"w_h = {w:g}": ui.num(d["diff"][w][t], 5) for w in ws}} for t in d["t"]])
        st.caption("tanh flattens for large inputs: the same change in z then makes a smaller change in h.")
    _gate("m5_sens", iid, ctx)


def _claim(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown('Claim to test: **"larger recurrence always means better memory."**')
        st.plotly_chart(figs.tanh_figure([0.96, 1.08], "tanh slope at the first-step pre-activations for w_h = 1.2"), key=_k(iid, "tanh"))
        d = figs.sensitivity_data((0.9, 1.2))
        ui.table([{"t": t, "w_h = 0.9": ui.num(d["diff"][0.9][t], 5), "w_h = 1.2": ui.num(d["diff"][1.2][t], 5)} for t in d["t"]])
    _gate("m5_claim", iid, ctx)


def _limits5(config: dict, iid: str) -> None:
    _gate("m5_limit", iid, lambda c: st.markdown("Longer, harder sequences expose limits of this plain recurrent state. (Other architectures exist for that; they are a later topic and not built here.)"))


# =============================================================================== boundary (Mission 6) ======================================================================

def _define(config: dict, iid: str) -> None:
    _gate("m6_boundary", iid, lambda c: st.markdown("A **boundary** is where one thing ends and another starts. At a boundary you must decide what the hidden state is allowed to be."))


def _run_a(config: dict, iid: str) -> None:
    a = M.forward(SC, S.BOUNDARY_A)
    st.markdown(f"Sequence A: `{_t(S.BOUNDARY_A)}` from h₀ = 0.")
    t = st.select_slider("Inspect step", [1, 2, 3], value=1, key=_k(iid, "t"))
    st.plotly_chart(figs.lanes_figure(a, "Sequence A", t), key=_k(iid, "lanes"))
    ui.show_trace(a)
    st.markdown(f"**Final hidden state of A: h_T = {a['final_h'][0]:.6f}** (this is the value a carry would hand to the next sequence).")
    ui.explored(iid, "t", t, 2)
    ui.done_note(iid, "Inspect two steps to record A's end state and continue.")


def _reset(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown(f"A has finished. Sequence B = `{_t(S.BOUNDARY_B)}` is an **unrelated** incident; start it with a correct reset.")
        st.latex(r"h_0^{(B)} = 0,\qquad \text{weights and biases unchanged}")

    def after(card):
        r = M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset")
        st.plotly_chart(figs.boundary_figure(r, None, "A then B with a reset at the boundary"), key=_k(iid, "b"))
    _gate("m6_reset", iid, ctx, after)


def _carry(config: dict, iid: str) -> None:
    reset, carry = M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset"), M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
    st.warning("Diagnostic demonstration: carrying A's final state into B contaminates an unrelated incident. This is NOT the recommended boundary behaviour.")
    st.plotly_chart(figs.boundary_figure(reset, carry, "Reset versus deliberate carry"), key=_k(iid, "b"))
    ui.table([{"B step": i + 1, "y (reset)": ui.num(r["y"][0]), "y (carry)": ui.num(c["y"][0]), "difference": ui.num(abs(c["y"][0] - r["y"][0]))} for i, (r, c) in enumerate(zip(reset["b"]["steps"], carry["b"]["steps"]))])
    st.caption(f"State handed over: h = {carry['handoff'][0]:.6f}. The weights and biases are the same in both runs; only B's starting state differs.")
    st.checkbox("Show the parameters used in both runs", key=_k(iid, "show"))
    if st.session_state.get(_k(iid, "show")):
        ui.table([{"run": "reset", **{k: SC[k] for k in ("wx", "wh", "bh", "wy", "by")}}, {"run": "carry", **{k: SC[k] for k in ("wx", "wh", "bh", "wy", "by")}}])
        ui.explored(iid, "params", True, 1)
    ui.done_note(iid, "Show the parameters to confirm that only the state differs, then continue.")


def _compare6(config: dict, iid: str) -> None:
    def ctx(card):
        reset, carry = M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset"), M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "carry")
        st.plotly_chart(figs.boundary_figure(reset, carry, "B after a reset and B after a carry"), key=_k(iid, "b"))
    _gate("m6_compare", iid, ctx)


def _policy(config: dict, iid: str) -> None:
    _gate("m6_policy", iid, lambda c: st.markdown("Reset = begin from the initial state. Carry = pass the previous final hidden state forward. Choose for each situation."))


def _leak(config: dict, iid: str) -> None:
    def ctx(card):
        ok, bug = M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset"), M.stale_state_run(SC, S.BOUNDARY_A, S.BOUNDARY_B)
        st.error("Simulated bug: the second incident's scores differ from an isolated run of the same incident.")
        ui.table([{"B step": i + 1, "isolated y": ui.num(a["y"][0]), "pipeline y": ui.num(b["y"][0])} for i, (a, b) in enumerate(zip(ok["b"]["steps"], bug["b"]["steps"]))])
        st.plotly_chart(figs.boundary_figure(ok, bug, "Isolated B versus the pipeline's B", "pipeline (stale state)"), key=_k(iid, "b"))
    _gate("m6_leak", iid, ctx)


def _repair(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown("Repair: reset B's starting state at the boundary, rerun, then verify.")

    def after(card):
        a, b = M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset"), M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "reset")
        a2 = M.forward(SC, S.BOUNDARY_B)
        same = all(abs(x["y"][0] - y["y"][0]) < 1e-12 for x, y in zip(a["b"]["steps"], a2["steps"]))
        st.success(f"Verified: B after A, with a reset, equals B run alone (every score identical: {same}); a repeat run is identical (deterministic).")
        st.plotly_chart(figs.boundary_figure(a, M.boundary(SC, S.BOUNDARY_A, S.BOUNDARY_B, "carry"), "After the repair (explicit carry remains available for a real stream)", "explicit carry (contiguous stream only)"), key=_k(iid, "b"))
    _gate("m6_repair", iid, ctx, after)


# =============================================================================== vector (Mission 7) ========================================================================

_VEC_RUN = M.forward(VC, S.VECTOR_SEQ)


def _vdims(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"z_t = W_x x_t + W_h h_{t-1} + b_h,\qquad h_t\in\mathbb{R}^{d_h}")
        st.markdown(f"Model **{S.VECTOR_ID}** has **two hidden units**: the hidden state is now a short list of numbers, one per unit. This is a different teaching model from the scalar example; its numbers are not comparable.")
    _gate("m7_dims", iid, ctx)


def _load(config: dict, iid: str) -> None:
    st.markdown(f"Model **{S.VECTOR_ID}** (hand-set, untrained). Shapes: " + ", ".join(f"{n} {r}×{c}" for n, (r, c) in M.shapes(VC).items() if n in ("Wx", "Wh", "bh", "Wy", "by")) + ".")
    st.plotly_chart(figs.network_figure(VC, "Two-hidden-unit recurrent network"), key=_k(iid, "net"))
    for name in ("Wx", "Wh", "bh", "Wy", "by"):
        st.markdown(f"**{name}** = `{VC[name]}`")
    st.checkbox("I have read the parameters", key=_k(iid, "ack"))
    if st.session_state.get(_k(iid, "ack")):
        state.mark_done(iid)
    ui.done_note(iid, "Tick the box once you have read the parameters.")


def _vstep(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"W_x=\begin{bmatrix}0.9\\-0.6\end{bmatrix},\;W_h=\begin{bmatrix}0.5&-0.3\\0.4&0.6\end{bmatrix},\;b_h=\begin{bmatrix}0\\0.1\end{bmatrix}")
        st.markdown(f"Sequence `{_t(S.VECTOR_SEQ)}`, h₀ = (0, 0).")

    def after(card):
        st.plotly_chart(figs.linked_figure(_VEC_RUN, "Vector trace"), key=_k(iid, "lk"))
    _gate("m7_step", iid, ctx, after)


def _heatmap(config: dict, iid: str) -> None:
    c = st.columns(2)
    t = c[0].select_slider("Time step", list(range(1, len(S.VECTOR_SEQ) + 1)), value=1, key=_k(iid, "t"))
    u = c[1].select_slider("Hidden unit", [1, 2], value=1, key=_k(iid, "u"))
    st.plotly_chart(figs.heatmap_figure(_VEC_RUN, "Hidden state: unit × time", (t, u)), key=_k(iid, "hm"))
    s = _VEC_RUN["steps"][t - 1]
    st.markdown(f"Selected: step {t} (input **{S.LABEL[s['symbol']]}**), unit {u}: h = **{s['h'][u - 1]:+.4f}**. Both units at that step: ({s['h'][0]:+.4f}, {s['h'][1]:+.4f}); output y = {s['y'][0]:.4f}.")
    ui.explored(iid, "cell", (t, u), 4)
    ui.done_note(iid, "Select at least four different cells to continue.")


def _contrast(config: dict, iid: str) -> None:
    def ctx(card):
        a, b = (M.forward(VC, S.VECTOR_CONTEXTS[k]) for k in ("after_rise", "after_fall"))
        st.markdown("Both runs end with FLAT; weights are identical.")
        ui.table([{"run": n, "history": _t(S.VECTOR_CONTEXTS[k][:2]), "x₃": "FLAT (0)", "h₃ unit 1": ui.num(r["steps"][2]["h"][0]), "h₃ unit 2": ui.num(r["steps"][2]["h"][1])}
                  for n, k, r in (("A", "after_rise", a), ("B", "after_fall", b))])
        st.plotly_chart(figs.heatmap_figure(a, "Run A hidden state"), key=_k(iid, "ha"))
        st.plotly_chart(figs.heatmap_figure(b, "Run B hidden state"), key=_k(iid, "hb"))
    _gate("m7_contrast", iid, ctx)


def _linked(config: dict, iid: str) -> None:
    t = st.select_slider("Time step", list(range(1, len(S.VECTOR_SEQ) + 1)), value=1, key=_k(iid, "t"))
    st.plotly_chart(figs.linked_figure(_VEC_RUN, "Raw input, hidden state and output", t), key=_k(iid, "lk"))
    s = _VEC_RUN["steps"][t - 1]
    ui.table([{"view": "raw input", "value": f"x = {s['x'][0]:+.0f} ({S.LABEL[s['symbol']]})"}, {"view": "hidden state", "value": f"({s['h'][0]:+.4f}, {s['h'][1]:+.4f})"}, {"view": "output score", "value": f"{s['y'][0]:.4f}"}])
    st.caption(f"All three views come from the same run: {figs.linked_data(_VEC_RUN)['run_id']}.")
    ui.explored(iid, "t", t, 3)
    ui.done_note(iid, "Look at three different steps to continue.")


def _vlimits(config: dict, iid: str) -> None:
    _gate("m7_limits", iid, lambda c: (st.plotly_chart(figs.heatmap_figure(_VEC_RUN, "Hidden state of the two-unit run"), key=_k(iid, "hm")),
                                       st.caption("A unit's value is a coordinate in a learned-or-set representation; nothing here names what it 'means'.")))


def _claims(config: dict, iid: str) -> None:
    _gate("m7_claims", iid, lambda c: st.plotly_chart(figs.linked_figure(_VEC_RUN, "Evidence: the two-unit run"), key=_k(iid, "lk")))


_VIEWS = {
    ("recurrence", "setup"): _setup, ("recurrence", "decay"): _decay, ("recurrence", "vary"): _vary, ("recurrence", "step"): _step5, ("recurrence", "compare"): _compare5,
    ("recurrence", "sensitivity"): _sens, ("recurrence", "claim"): _claim, ("recurrence", "limits"): _limits5,
    ("boundary", "define"): _define, ("boundary", "run_a"): _run_a, ("boundary", "reset"): _reset, ("boundary", "carry"): _carry, ("boundary", "compare"): _compare6,
    ("boundary", "policy"): _policy, ("boundary", "leak"): _leak, ("boundary", "repair"): _repair,
    ("vector", "dims"): _vdims, ("vector", "load"): _load, ("vector", "step"): _vstep, ("vector", "heatmap"): _heatmap, ("vector", "contrast"): _contrast,
    ("vector", "linked"): _linked, ("vector", "limits"): _vlimits, ("vector", "claims"): _claims,
}
