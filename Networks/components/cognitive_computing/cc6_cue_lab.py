"""Arc 6 cue lab (Missions 1-2): the delayed-cue problem, then the unrolled tape - forward values, the readout, the loss and the backward pass.

Modes / views (each used by exactly one mission stage):
  cue  : opener | delay | state | distractor | readout | reset | baseline | hypothesis
  tape : shared | forward | carry | output | loss | back | accumulate | tape
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc6_model."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc6_figures as F
from components.cognitive_computing import cc6_gates as gates
from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing import cc6_state as state
from components.cognitive_computing import cc6_ui as ui

MODES = ("cue", "tape")
HAND = gates.HAND


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "cue"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc6_cue_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _seq(delay: int = 6, which: int = 0, split: str = "train") -> dict:
    return S.build_sequences(delay)[split][which]


# =================================================================================== cue (Mission 1) ===========================================================================
def _opener(config: dict, iid: str) -> None:
    st.markdown("A relay must report the **cue** it received at t = 0 after a stream of **distractors**. Choose a cue and a readout step and watch what stands between them.")
    cue = st.radio("Cue", ["+1", "−1"], key=_k(iid, "cue"), horizontal=True)
    delay = st.slider("Readout step (the delay)", 1, 10, 3, 1, key=_k(iid, "delay"))
    seq = {**_seq(delay), "x": [1.0 if cue == "+1" else -1.0] + _seq(delay)["x"][1:], "target": 1.0 if cue == "+1" else -1.0}
    st.plotly_chart(F.timeline_figure(seq, delay, None, "Cue, distractors and the readout step you chose"), key=_k(iid, "tl"))
    guess = st.radio("Your first prediction: will a simple recurrent cell still know the cue at this readout?", ["yes", "no", "not sure"], index=None, key=_k(iid, "guess"), horizontal=True)
    if guess:
        st.caption("Recorded for this session only - this opener is an exploration, not a graded stage.")
    ui.explored(iid, "delay", delay, 4)
    ui.done_note(iid, "Try at least four different readout steps to continue.")


def _delay(config: dict, iid: str) -> None:
    d = st.slider("Delay to inspect", 1, 6, 6, 1, key=_k(iid, "d"))

    def ctx(jr):
        hp, hm = gates.hand_h_pair(d)
        plus, minus = gates._pair(d)
        f1, f2 = M.forward(HAND, plus), M.forward(HAND, minus)
        st.plotly_chart(F.trace_figure({"cue +1": [float(h[0]) for h in f1["h"]], "cue −1": [float(h[0]) for h in f2["h"]]}, None, "Hand-set cell: the same distractors after a +1 and after a −1 cue", "hidden state h"), key=_k(iid, "tr"))
        ui.table([{"delay": d, "state at the readout after +1": round(hp, 5), "state at the readout after −1": round(hm, 5)}])
        st.latex(r"y=1.2\,h_T\quad(\text{hand-set readout, bias }0)")
        st.caption("The gate asks for the contrast y(+cue) − y(−cue) at delays 1 and 6; the slider shows the two hidden states you need at any delay.")

    _gate("m1_delay", iid, ctx)


def _state(config: dict, iid: str) -> None:
    seq = _seq(6)
    t = st.slider("Scrub the time step", 0, 6, 3, 1, key=_k(iid, "t"))

    def ctx(jr):
        f = M.forward(HAND, seq["x"])
        h = [float(v[0]) for v in f["h"]]
        st.plotly_chart(F.trace_figure({"h_t (hand-set cell)": h}, t, "Hidden state over the delay-6 sequence"), key=_k(iid, "tr"))
        ui.table([{"t": i, "x_t": round(x, 4), "h_t": round(hv, 5)} for i, (x, hv) in enumerate(zip(seq["x"], h))])
        st.markdown(f"At t = {t}: x = {seq['x'][t]:+.4f}, h = **{h[t]:+.5f}**. The readout weight is 1.2.")

    _gate("m1_state", iid, ctx)


def _distractor(config: dict, iid: str) -> None:
    seq = _seq(6)
    present = st.toggle("Distractor x₂ is present", value=True, key=_k(iid, "on"))
    f = M.forward(HAND, seq["x"])
    h1 = float(f["h"][1][0])

    def ctx(jr):
        st.markdown(f"Before the update: h₁ = **{h1:+.5f}**; the next input is x₂ = **{seq['x'][2]:+.4f}** ({'present' if present else 'switched off for this what-if'}).")
        st.latex(r"h_2=\tanh(0.9\,x_2+0.6\,h_1)")
        st.plotly_chart(F.timeline_figure({**seq, "x": seq["x"][:4]}, 3, None, "The first steps of the sequence"), key=_k(iid, "tl"))

    def after(jr):
        x2 = seq["x"][2] if present else 0.0
        h2 = M.forward(HAND, [seq["x"][0], seq["x"][1], x2])["h"][2][0]
        st.markdown(f"With x₂ {'present' if present else 'removed'}: h₂ = {float(h2):+.5f} (other history unchanged).")

    _gate("m1_distractor", iid, ctx, after)


def _readout(config: dict, iid: str) -> None:
    seq = _seq(6)
    r = st.slider("Move the readout marker", 0, 6, 6, 1, key=_k(iid, "r"))

    def ctx(jr):
        st.plotly_chart(F.timeline_figure(seq, r, None, "Sequence timeline with your readout marker"), key=_k(iid, "tl"))
        st.markdown("The cue is the first input (t = 0). The target is the cue itself, compared with the model's score computed from the state at the readout step.")

    _gate("m1_readout", iid, ctx)


def _reset(config: dict, iid: str) -> None:
    p = M.final_params(gates._run(4))
    seqs = S.build_sequences(4)["val"][:2]
    policy = st.radio("State policy at the boundary", ["reset to 0", "carry over"], key=_k(iid, "pol"), horizontal=True)

    def ctx(jr):
        st.plotly_chart(F.carry_figure(p, seqs, policy=policy), key=_k(iid, "carryfig"))
        r = F.carry_readout(p, seqs, policy)
        st.caption(f"Policy selected for the next evaluation: **{policy}**. Sequence 2 starts from h = {r['start_state']:+.4f} (first state {r['first_state']:+.4f}). "
                   "The gate compares both policies on all 8 validation sequences (trained delay-4 cell).")
        state.observe(iid, "pol", policy)

    _gate("m1_reset", iid, ctx)


def _baseline(config: dict, iid: str) -> None:
    va = S.build_sequences(6)["val"]

    def ctx(jr):
        ui.table([{"sequence": s["id"], "cue": f"{s['cue']:+.0f}"} for s in va])
        st.markdown("Rule 1 - **always answer +1**. Rule 2 - **repeat the first input** (a persistent cue). Recall = fraction of sequences whose answer has the cue's sign.")

    _gate("m1_baseline", iid, ctx)


def _hypothesis(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.ladder_figure(list(gates._ladder())), key=_k(iid, "lad"))
        st.caption("Observation to explain: the same one-unit cell, trained the same way, stops recalling the cue once the delay grows.")

    _gate("m1_hypothesis", iid, ctx)


# =================================================================================== tape (Mission 2) ==========================================================================
def _tape_ctx_figure(iid: str, name: str, values: bool, deltas: bool = False, title: str | None = None) -> None:
    k = gates.K()
    kw = {"title": title} if title else {}
    st.plotly_chart(F.unrolled_figure(k.f, list(k.delta) if deltas else None, show_values=values, **kw), key=_k(iid, name))


def _givens_table() -> None:
    ui.table([{"symbol": s, "value": v} for s, v in (("Wx", S.FIX["Wx"]), ("Wh", S.FIX["Wh"]), ("b", S.FIX["bh"]), ("readout weight", S.FIX["Wy"]), ("readout bias", S.FIX["by"]), ("x₀, x₁, x₂", "1.0, 0.3, −0.2"), ("target", S.FIX["target"]))])


def _shared(config: dict, iid: str) -> None:
    sel = st.slider("Select a time step in the unrolled graph", 0, 2, 1, 1, key=_k(iid, "t"))

    def ctx(jr):
        k = gates.K()
        fig = F.unrolled_figure(k.f, None, show_values=False, title="One cell, three copies: the same Wx, Wh and b at every step")
        st.plotly_chart(fig, key=_k(iid, "un"))
        st.caption(f"Step {sel} uses input x{sel} and the state from step {sel - 1 if sel else '−1 (zero)'}; its weights are the same objects as at every other step.")

    _gate("m2_shared", iid, ctx)


def _forward(config: dict, iid: str) -> None:
    def ctx(jr):
        _givens_table()
        _tape_ctx_figure(iid, "un", False, title="Forward tape (values appear after you answer)")
        st.latex(r"a_t=W_x x_t+W_h h_{t-1}+b,\qquad h_t=\tanh a_t")

    _gate("m2_forward", iid, ctx, lambda jr: _tape_ctx_figure(iid, "un2", True, title="Forward tape with the values you computed"))


def _carry(config: dict, iid: str) -> None:
    def ctx(jr):
        _givens_table()
        st.latex(r"a_2=W_x x_2+W_h h_1+b,\qquad h_2=\tanh a_2")
        _tape_ctx_figure(iid, "un", False)

    _gate("m2_carry", iid, ctx, lambda jr: _tape_ctx_figure(iid, "un2", True))


def _output(config: dict, iid: str) -> None:
    def ctx(jr):
        _givens_table()
        st.latex(r"y=W_y\,h_T+b_y")

    _gate("m2_output", iid, ctx, lambda jr: _tape_ctx_figure(iid, "un", True, title="The readout is taken from the last state only"))


def _loss(config: dict, iid: str) -> None:
    def ctx(jr):
        st.latex(r"L=\tfrac12\,(y-\text{target})^2\quad\text{(final step only)}")
        st.markdown("Change only the target to watch the loss respond; the model's output does not change.")
        tgt = st.slider("What-if target", -1.0, 1.0, 1.0, 0.5, key=_k(iid, "tgt"))
        st.markdown(f"With target {tgt:+.1f} the error would be y − target (you compute it for target = +1 in the gate).")

    _gate("m2_loss", iid, ctx)


def _back(config: dict, iid: str) -> None:
    def ctx(jr):
        _tape_ctx_figure(iid, "un", False, deltas=False, title="Forward values known; the backward pass runs right to left")
        st.latex(r"\delta^y=y-t,\quad\delta_T=(W_y\delta^y)(1-h_T^2),\quad\delta_t=(W_h\,\delta_{t+1})(1-h_t^2)")

    _gate("m2_back", iid, ctx, lambda jr: _tape_ctx_figure(iid, "un2", True, deltas=True, title="Backward arrows (orange) carry the deltas"))


def _accumulate(config: dict, iid: str) -> None:
    def ctx(jr):
        k = gates.K()
        ui.table([{"t": t, "h_(t−1)": round(float(k.h[t - 1]), 4) if t else 0.0, "δ_t": round(float(k.delta[t]), 4)} for t in range(3)])
        st.latex(r"\frac{\partial L}{\partial W_h}=\sum_t \delta_t\,h_{t-1}")
        _tape_ctx_figure(iid, "un", True, deltas=True, title="The same Wh at every transition collects a term per step")

    _gate("m2_accumulate", iid, ctx)


def _tape(config: dict, iid: str) -> None:
    def ctx(jr):
        _tape_ctx_figure(iid, "un", False, title="Rebuild the tape in execution order")
        st.caption("Forward steps first, then the readout and loss, then the backward steps.")

    _gate("m2_tape", iid, ctx)


_VIEWS = {("cue", "opener"): _opener, ("cue", "delay"): _delay, ("cue", "state"): _state, ("cue", "distractor"): _distractor, ("cue", "readout"): _readout, ("cue", "reset"): _reset, ("cue", "baseline"): _baseline,
          ("cue", "hypothesis"): _hypothesis, ("tape", "shared"): _shared, ("tape", "forward"): _forward, ("tape", "carry"): _carry, ("tape", "output"): _output, ("tape", "loss"): _loss, ("tape", "back"): _back,
          ("tape", "accumulate"): _accumulate, ("tape", "tape"): _tape}
