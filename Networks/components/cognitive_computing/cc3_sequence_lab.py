"""Arc 3 sequence lab (Missions 1-4): the same-signal puzzle, the recurrent architecture, the hand-calculated first updates, and sequence order.

Modes / views (each used by exactly one mission stage):
  incident     : opener | inspect | predict | why | context | loop | transfer | reflect
  architecture : feedforward | build | handoff | terms | dims | lanes | weight_state | mechanism
  calculation  : contract | terms | step1_z | step1_h | step2_rec | step2_h | output | trace
  order        : pair | predict | run_a | run_b | permute | compare | cause | transfer
Gate views show only INPUTS and formulas before the gate passes; computed numbers appear afterwards. Every number comes from cc3_srn_model."""

from __future__ import annotations

import itertools
from typing import Any

import streamlit as st

from components.cognitive_computing import cc3_figures as figs
from components.cognitive_computing import cc3_gates as gates
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M
from components.cognitive_computing import cc3_state as state
from components.cognitive_computing import cc3_ui as ui

MODES = ("incident", "architecture", "calculation", "order")
SC = S.SCALAR


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "incident"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc3_sequence_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _t(seq) -> str:
    return " → ".join(S.LABEL[int(x)] for x in seq)


def _chart(fig, iid: str, name: str) -> None:
    st.plotly_chart(fig, key=_k(iid, name))


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


R = M.forward(SC, S.CANON_SEQ)


# =============================================================================== incident (Mission 1) =====================================================================

def _snippets(iid: str, selected_a=None, selected_b=None, key="tl") -> None:
    c = st.columns(2)
    with c[0]:
        _chart(figs.timeline_figure(S.RISING_HISTORY, "Snippet A - after rising readings", selected_a, S.TIMES), iid, key + "a")
    with c[1]:
        _chart(figs.timeline_figure(S.COOLING_HISTORY, "Snippet B - after cooling readings", selected_b, S.TIMES), iid, key + "b")


def _opener(config: dict, iid: str) -> None:
    st.markdown("Two incident snippets from Aster Research Station end in the **same** symbol. Select which step is the *current* reading in each snippet.")
    c = st.columns(2)
    a = c[0].radio("Snippet A: the current reading is step…", [1, 2, 3], index=None, key=_k(iid, "a"), horizontal=True)
    b = c[1].radio("Snippet B: the current reading is step…", [1, 2, 3], index=None, key=_k(iid, "b"), horizontal=True)
    _snippets(iid, a, b)
    if a == 3 and b == 3:
        st.markdown(f"Both current readings are **{S.LABEL[0]}**. The earlier symbols differ: `{_t(S.RISING_HISTORY[:2])}` versus `{_t(S.COOLING_HISTORY[:2])}`.")
        state.mark_done(iid)
    else:
        st.caption("The current reading is the latest one - the last step of each snippet.")


def _inspect(config: dict, iid: str) -> None:
    which = st.radio("Snippet", ["A (after rising)", "B (after cooling)"], horizontal=True, key=_k(iid, "which"))
    seq = S.RISING_HISTORY if which.startswith("A") else S.COOLING_HISTORY
    t = st.select_slider("Time step", [1, 2, 3], value=3, key=_k(iid, "t"))
    _chart(figs.timeline_figure(seq, f"Snippet {which[0]}", t, S.TIMES), iid, "tl")
    cur, hist = S.LABEL[seq[t - 1]], seq[: t - 1]
    st.markdown(f"At step {t} ({S.TIMES[t - 1]}) the current symbol is **{cur}**; the context before it is " + (f"`{_t(hist)}`." if hist else "empty - nothing came before."))
    ui.explored(iid, "t", (which[0], t), 4)
    ui.done_note(iid, "Move through several steps in both snippets to continue.")


def _predict(config: dict, iid: str) -> None:
    def ctx(card):
        _snippets(iid, 3, 3)
        st.caption("Make a hypothesis before any model is shown. It is saved with your notebook and is not marked right or wrong.")

    def after(card):
        a, b = M.current_only(S.RISING_HISTORY[-1]), M.current_only(S.COOLING_HISTORY[-1])
        st.markdown("A model that sees only the current reading gives:")
        ui.table([{"snippet": "A (after rising)", "current x": 0, "output score": ui.num(a["y"])}, {"snippet": "B (after cooling)", "current x": 0, "output score": ui.num(b["y"])}])
    _gate("m1_predict", iid, ctx, after)


def _why(config: dict, iid: str) -> None:
    def ctx(card):
        a = M.current_only(0)
        st.latex(r"h = \tanh(w_x x + b_h),\quad y = \sigma(w_y h + b_y)\qquad\text{(no earlier state)}")
        st.markdown(f"For `x = 0` the same arithmetic runs in both snippets: z = {ui.num(a['z'])}, h = {ui.num(a['h'])}, y = {ui.num(a['y'])}.")
        _snippets(iid, 3, 3, "why")
    _gate("m1_why", iid, ctx)


def _context(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown("Compare two ways to read step *t*:")
        st.latex(r"\text{current-only: } y_t = f(x_t)\qquad\text{with a carried state: } y_t = f(x_t,\ h_{t-1})")
        st.caption("The carried state is a compressed number kept from earlier steps - not an inner thought, and not a copy of the sequence.")
    _gate("m1_context", iid, ctx)


def _loop(config: dict, iid: str) -> None:
    def ctx(card):
        _chart(figs.network_figure(SC, "Elman recurrent network (preview): orange arrows return the previous hidden state"), iid, "net")
    _gate("m1_loop", iid, ctx)


def _transfer(config: dict, iid: str) -> None:
    _gate("m1_transfer", iid, lambda c: st.markdown("Think of tasks where reading item *k* depends on what came before it."))


def _reflect(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown("Summary of the arc so far, with four names to keep apart:")
        ui.table([{"name": "x_t", "role": "current input"}, {"name": "h_(t−1)", "role": "carried history"}, {"name": "h_t", "role": "new state"}, {"name": "y_t", "role": "output score"}])
    _gate("m1_reflect", iid, ctx)


# =============================================================================== architecture (Mission 2) ==================================================================

def _feedforward(config: dict, iid: str) -> None:
    _gate("m2_ff", iid, lambda c: _chart(figs.network_figure(SC, "A feedforward network (Arc 1): information only moves left to right", recurrent=False), iid, "ff"))


def _build(config: dict, iid: str) -> None:
    def after(card):
        _chart(figs.network_figure(SC, "The Elman network you built"), iid, "net")
    _gate("m2_build", iid, lambda c: st.caption("Start from the feedforward picture and decide which connections an Elman network adds or keeps."), after)


def _handoff(config: dict, iid: str) -> None:
    def ctx(card):
        t = st.select_slider("Look at step t =", [2, 3], key=_k(iid, "t"))
        _chart(figs.lanes_figure(R, "State handoff between steps", t), iid, "lanes")
        st.caption(f"Step {t} receives the value that step {t - 1} produced; the weights are not what is handed over.")
    _gate("m2_handoff", iid, ctx)


def _terms(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"z_t = W_x\,x_t + W_h\,h_{t-1} + b_h \qquad h_t=\tanh(z_t) \qquad o_t=W_y\,h_t+b_y \qquad y_t=\sigma(o_t)")
        st.caption("W_x: input weights · W_h: recurrent weights · b_h: hidden bias · W_y, b_y: output weights and bias · σ: sigmoid.")
    _gate("m2_terms", iid, ctx)


def _dims(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"d_x = 1,\quad d_h = 2,\quad d_y = 1")
        st.markdown("The size of a matrix is (rows × columns). A matrix–vector product `A v` needs `A` to have as many columns as `v` has entries, and the result has as many entries as `A` has rows.")
        st.caption("A shape mismatch is rejected with a clear error; nothing is silently broadcast.")
    _gate("m2_dims", iid, ctx)


def _lanes(config: dict, iid: str) -> None:
    _gate("m2_lanes", iid, lambda c: _chart(figs.lanes_figure(R, "One timestep lane per step", 2), iid, "lanes"))


def _weight_state(config: dict, iid: str) -> None:
    def ctx(card):
        ui.table([{"step": s["t"], "W_x": SC["wx"], "W_h": SC["wh"], "h_t": ui.num(s["h"][0]), "y_t": ui.num(s["y"][0])} for s in R["steps"]])
        st.caption("Canonical scalar model on [RISE, FLAT, RISE]: look at which columns stay constant.")
    _gate("m2_weight_state", iid, ctx)


def _mechanism(config: dict, iid: str) -> None:
    _gate("m2_mech", iid, lambda c: st.markdown("Answer in your own terms: what does the recurrent edge carry, and what stays fixed?"))


# =============================================================================== calculation (Mission 3) ===================================================================

_GIVEN = "Model srn_scalar_v1 (hand-set, untrained): w_x = 0.8, w_h = 0.5, b_h = −0.1, w_y = 1.2, b_y = 0.05; RISE = +1, FLAT = 0, FALL = −1."


def _contract(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown(f"**{_GIVEN}**")
        _chart(figs.network_figure(SC, "The scalar model: 1 input, 1 hidden unit, 1 output"), iid, "net")
    _gate("m3_ack", iid, ctx)


def _terms3(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"z_t = 0.8\,x_t + 0.5\,h_{t-1} - 0.1")
        st.markdown("Three separate contributions are added **before** the activation.")
    _gate("m3_terms", iid, ctx)


def _step_ctx(iid: str, t: int, upto: int, subst: str):
    """Context before the gate: what is GIVEN and the substitution with the answer left blank; the engine figure appears only after the gate passes."""
    def ctx(card):
        x = int(R["steps"][t - 1]["x"][0])
        st.markdown(f"**Given:** x_{t} = {x:+d} ({S.LABEL[x]}), " + ("previous state h₀ = 0." if t == 1 else f"previous state h_{t - 1} computed at step {t - 1}."))
        st.latex(subst)

    def after(card):
        st.plotly_chart(figs.flow_figure(R["steps"][t - 1], f"Step {t}: number flow", upto=upto), key=_k(iid, "flow"))
    return ctx, after


def _step1_z(config: dict, iid: str) -> None:
    ctx, after = _step_ctx(iid, 1, 4, r"z_1 = 0.8\cdot(+1) + 0.5\cdot(0) - 0.1 = \;?")
    _gate("m3_step1_z", iid, ctx, after)


def _step1_h(config: dict, iid: str) -> None:
    ctx, after = _step_ctx(iid, 1, 5, r"h_1 = \tanh(z_1),\qquad z_1 = 0.7")
    _gate("m3_step1_h", iid, ctx, after)


def _step2_rec(config: dict, iid: str) -> None:
    ctx, after = _step_ctx(iid, 2, 3, r"0.5\cdot h_{t-1}\;=\;0.5\cdot h_?\;=\;?")
    _gate("m3_step2_rec", iid, ctx, after)


def _step2_h(config: dict, iid: str) -> None:
    ctx, after = _step_ctx(iid, 2, 6, r"z_2 = 0.8\cdot 0 + 0.5\,h_1 - 0.1,\qquad h_2=\tanh(z_2)")
    _gate("m3_step2_h", iid, ctx, after)


def _output(config: dict, iid: str) -> None:
    ctx, after = _step_ctx(iid, 2, 7, r"o_2 = 1.2\,h_2 + 0.05,\qquad y_2 = \dfrac{1}{1+e^{-o_2}}")
    _gate("m3_out", iid, ctx, after)


def _trace3(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"\text{sequence } [+1,\,0,\,+1],\qquad h_0 = 0")
        st.caption("Each step's recurrent term uses the previous step's computed h at full precision. Display rounding never feeds back into the calculation.")

    def after(card):
        ui.show_trace(R)
        t = st.select_slider("Inspect step", [1, 2, 3], value=2, key=_k(iid, "t"))
        st.plotly_chart(figs.lanes_figure(R, "Your trace, step by step", t), key=_k(iid, "lanes"))
        st.plotly_chart(figs.network_figure(SC, f"Values flowing through step {t}", {"x": R["steps"][t - 1]["x"], "h": R["steps"][t - 1]["h"], "y": R["steps"][t - 1]["y"]}), key=_k(iid, "net"))
    _gate("m3_trace", iid, ctx, after)


# =============================================================================== order (Mission 4) =========================================================================

def _pair_ids() -> list[str]:
    return list(S.PAIRS)


def _current_pair() -> str:
    return gates.current_pair(state.get_notebook())


def _pair_timelines(iid: str, pid: str) -> None:
    a, b = S.PAIRS[pid]
    c = st.columns(2)
    with c[0]:
        st.plotly_chart(figs.timeline_figure(a, "Sequence A", None), key=_k(iid, "tla"))
    with c[1]:
        st.plotly_chart(figs.timeline_figure(b, "Sequence B", None), key=_k(iid, "tlb"))


def _pair(config: dict, iid: str) -> None:
    pid = st.selectbox("Sequence pair (same symbols, different order)", _pair_ids(), index=_pair_ids().index(_current_pair()), format_func=lambda k: S.PAIR_LABELS[k], key=_k(iid, "pid"))
    a, b = S.PAIRS[pid]
    _pair_timelines(iid, pid)
    st.caption(f"Same symbols: {sorted(a) == sorted(b)} · identical weights · both start from h₀ = 0.")
    if st.button("Use this pair", key=_k(iid, "use"), type="primary"):
        err = state.record_order_pair(pid)
        if err:
            st.error(err)
        else:
            state.mark_done(iid)
    if state.is_explored(iid):
        st.success(f"Pair recorded: {S.PAIR_LABELS[pid]}.", icon="✅")


def _order_predict(config: dict, iid: str) -> None:
    _gate("m4_predict", iid, lambda c: (_pair_timelines(iid, _current_pair()), st.caption("The weights and h₀ are identical for both runs. Predict before running.")))


def _run(which: int):
    def view(config: dict, iid: str) -> None:
        pid = _current_pair()
        seq = S.PAIRS[pid][which]
        tr = M.forward(SC, seq)
        st.markdown(f"Sequence {'AB'[which]}: `{_t(seq)}` · model {S.SCALAR_ID} · h₀ = 0")
        t = st.select_slider("Inspect step", [1, 2, 3], value=1, key=_k(iid, "t"))
        st.plotly_chart(figs.lanes_figure(tr, f"Trace of sequence {'AB'[which]}", t), key=_k(iid, "lanes"))
        ui.show_trace(tr)
        ui.explored(iid, "t", t, 2)
        ui.done_note(iid, "Look at two or more steps to continue.")
    return view


def _permute(config: dict, iid: str) -> None:
    a, b = S.PAIRS[_current_pair()]
    perms = sorted(set(itertools.permutations(a)))
    pick = st.selectbox("Reorder sequence A's symbols", perms, format_func=_t, key=_k(iid, "perm"))
    cmp = M.compare(SC, a, pick)
    st.plotly_chart(figs.comparison_figure(cmp, "Original order vs your reordering", "original", "reordered"), key=_k(iid, "cmp"))
    first = cmp["first_state_difference"]
    st.markdown("Reordered: " + (f"the hidden states first differ at **step {first}**, and every later step is recomputed from there." if first else "identical to the original (the same order)."))
    st.caption("A bag of symbols forgets order; this recurrent update does not. The same symbols in another order give another trace.")
    ui.explored(iid, "perm", pick, 3)
    ui.done_note(iid, "Try at least three different orders to continue.")


def _order_compare(config: dict, iid: str) -> None:
    pid = _current_pair()
    _gate("m4_compare", iid, lambda c: st.plotly_chart(figs.comparison_figure(gates.pair_compare(pid), f"Your pair: {S.PAIR_LABELS[pid]}"), key=_k(iid, "cmp")))


def _order_cause(config: dict, iid: str) -> None:
    def ctx(card):
        c = gates.pair_compare(_current_pair())
        rows = []
        for name, r in (("A", c["a"]["steps"][1]), ("B", c["b"]["steps"][1])):
            rows.append({"run": name, "x₂": f"{r['x'][0]:+.0f}", "input term": ui.num(r["input_term"][0]), "previous state h₁": ui.num(r["h_prev"][0]), "recurrent term": ui.num(r["recurrent_term"][0]),
                         "z₂": ui.num(r["z"][0]), "h₂": ui.num(r["h"][0])})
        st.markdown("Step 2 of both runs:")
        ui.table(rows)
    _gate("m4_cause", iid, ctx)


def _order_transfer(config: dict, iid: str) -> None:
    def ctx(card):
        with st.expander("Trace tool: both sequences (engine-computed)"):
            for seq in S.TRANSFER_PAIR:
                st.markdown(f"`{_t(seq)}`")
                ui.show_trace(M.forward(SC, seq))
    _gate("m4_transfer", iid, ctx)


_VIEWS = {
    ("incident", "opener"): _opener, ("incident", "inspect"): _inspect, ("incident", "predict"): _predict, ("incident", "why"): _why, ("incident", "context"): _context,
    ("incident", "loop"): _loop, ("incident", "transfer"): _transfer, ("incident", "reflect"): _reflect,
    ("architecture", "feedforward"): _feedforward, ("architecture", "build"): _build, ("architecture", "handoff"): _handoff, ("architecture", "terms"): _terms,
    ("architecture", "dims"): _dims, ("architecture", "lanes"): _lanes, ("architecture", "weight_state"): _weight_state, ("architecture", "mechanism"): _mechanism,
    ("calculation", "contract"): _contract, ("calculation", "terms"): _terms3, ("calculation", "step1_z"): _step1_z, ("calculation", "step1_h"): _step1_h,
    ("calculation", "step2_rec"): _step2_rec, ("calculation", "step2_h"): _step2_h, ("calculation", "output"): _output, ("calculation", "trace"): _trace3,
    ("order", "pair"): _pair, ("order", "predict"): _order_predict, ("order", "run_a"): _run(0), ("order", "run_b"): _run(1), ("order", "permute"): _permute,
    ("order", "compare"): _order_compare, ("order", "cause"): _order_cause, ("order", "transfer"): _order_transfer,
}
