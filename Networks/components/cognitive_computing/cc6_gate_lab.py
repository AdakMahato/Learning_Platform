"""Arc 6 gate lab (Missions 4-5): LSTM and GRU gate mechanics as CONTROLLED FORWARD DIAGNOSTICS - scalar units whose gates are hand-set (a bias schedule per gate). Nothing here is trained and
no view claims it is. Conventions are stated once: LSTM gate order forget, input, candidate, output; GRU as in cc6_model (z multiplies the OLD state; other references swap z and 1 - z).

Modes / views (each used by exactly one mission stage):
  lstm : roles | forget | write | cell | hidden | keepcue | profiles | caveats
  gru  : reset | update | full | compare | inventory | noreset | onefactor | memo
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

MODES = ("lstm", "gru")
LS, GR = S.LSTM_STEP, S.GRU_STEP


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "lstm"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    st.caption("Controlled diagnostics: the gate values below are hand-set numbers, not learned parameters.")
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc6_gate_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


def _lstm_givens() -> None:
    ui.table([{"symbol": k, "value": v} for k, v in (("f (forget gate)", LS["f"]), ("i (input gate)", LS["i"]), ("g (candidate)", LS["g"]), ("o (output gate)", LS["o"]), ("c_prev", LS["c_prev"]))])


def _gru_givens() -> None:
    ui.table([{"symbol": k, "value": v} for k, v in (("z (update gate)", GR["z"]), ("r (reset gate)", GR["r"]), ("Wn·x", GR["Wn_x"]), ("Un", GR["Un_h"]), ("bias", GR["bn"]), ("h_prev", GR["h_prev"]))])


# =================================================================================== LSTM (Mission 4) ==========================================================================
def _roles(config: dict, iid: str) -> None:
    sel = st.selectbox("Switch one control on and read the diagram", ["f (forget)", "i (input)", "g (candidate)", "o (output)"], key=_k(iid, "sel"))

    def ctx(jr):
        st.latex(r"c_t=f_t\odot c_{t-1}+i_t\odot g_t,\qquad h_t=o_t\odot\tanh(c_t)")
        st.markdown({"f (forget)": "f scales the OLD cell state before anything is added.", "i (input)": "i scales the candidate before it is written.", "g (candidate)": "g = tanh(...) is the proposed new content.", "o (output)": "o scales how much of tanh(c) leaves the cell."}[sel])
        st.plotly_chart(F.contribution_figure(0.45, 0.24, "Where each control acts on the cell update", show_values=False), key=_k(iid, "bar"))

    _gate("m4_roles", iid, ctx)


def _forget(config: dict, iid: str) -> None:
    f = st.slider("Forget gate f", 0.0, 1.0, 0.6, 0.05, key=_k(iid, "f"))
    c = st.slider("Previous cell state", -1.0, 1.0, 0.8, 0.1, key=_k(iid, "c"))

    def ctx(jr):
        _lstm_givens()
        st.latex(r"\text{retained}=f\cdot c_{t-1}")
        st.plotly_chart(F.contribution_figure(f * c, 0.0, "Retained part for your dials (no value labels)", show_values=False), key=_k(iid, "bar"))
        state.observe(iid, "f", round(f, 2))

    _gate("m4_forget", iid, ctx, lambda jr: st.markdown(f"**Ledger:** {LS['f']} × {LS['c_prev']} = {LS['f'] * LS['c_prev']:.2f}."))


def _write(config: dict, iid: str) -> None:
    i = st.slider("Input gate i", 0.0, 1.0, 0.5, 0.05, key=_k(iid, "i"))
    g = st.slider("Candidate g", -1.0, 1.0, 0.4, 0.1, key=_k(iid, "g"))

    def ctx(jr):
        _lstm_givens()
        st.latex(r"\text{written}=i\cdot g")
        st.plotly_chart(F.contribution_figure(0.0, i * g, "Written part for your dials (no value labels)", show_values=False), key=_k(iid, "bar"))
        state.observe(iid, "i", round(i, 2))

    _gate("m4_write", iid, ctx, lambda jr: st.markdown(f"**Ledger:** {LS['i']} × {LS['g']} = {LS['i'] * LS['g']:.2f}."))


def _cell(config: dict, iid: str) -> None:
    def ctx(jr):
        _lstm_givens()
        st.latex(r"c_t=f\,c_{t-1}+i\,g")

    def after(jr):
        x = gates.lstm_fx()
        st.plotly_chart(F.contribution_figure(x["keep"], x["write"], "The cell update with its parts"), key=_k(iid, "bar"))

    _gate("m4_cell", iid, ctx, after)


def _hidden(config: dict, iid: str) -> None:
    o = st.slider("Output gate o (what-if)", 0.0, 1.0, 0.4, 0.05, key=_k(iid, "o"))

    def ctx(jr):
        _lstm_givens()
        st.markdown("Use the cell state c = 0.69 from the previous stage.")
        st.latex(r"h_t=o_t\,\tanh(c_t)")
        state.observe(iid, "o", round(o, 2))

    def after(jr):
        r = M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])
        st.plotly_chart(F.cellhidden_figure(r, "Cell state versus hidden state on the keeper schedule"), key=_k(iid, "ch"))

    _gate("m4_hidden", iid, ctx, after)


def _keepcue(config: dict, iid: str) -> None:
    f = st.slider("Forget gate held across the trace", 0.3, 1.0, 0.7, 0.05, key=_k(iid, "f"))

    def ctx(jr):
        c0 = LS["i"] * LS["g"]
        trace = [c0 * f ** k for k in range(6)]
        st.plotly_chart(F.trace_figure({f"cell state, f = {f:g}": trace}, None, "A cue written once, then held with a constant forget gate", "cell state c", hover=False), key=_k(iid, "tr"))
        st.markdown("Input gate closed after the write; the gate fixes f = 0.9 and asks for the cell value after 5 steps.")
        state.observe(iid, "f", round(f, 2))

    _gate("m4_keepcue", iid, ctx)


def _profiles(config: dict, iid: str) -> None:
    def ctx(jr):
        traces = {n: [s["c"] for s in M.lstm_run(S.GATE_SEQ, S.PROFILES[n])] for n in S.PROFILES}
        st.plotly_chart(F.trace_figure(traces, None, "Cell state on the same cue-and-distractors sequence", "cell state c"), key=_k(iid, "tr"))
        prof = st.selectbox("Inspect a schedule", list(S.PROFILES), key=_k(iid, "p"))
        st.plotly_chart(F.schedule_figure(S.PROFILES[prof], f"Gate schedule for '{prof}' (σ of the bias)"), key=_k(iid, "sch"))
        st.caption("Schedules are hand-set; choose the behaviour each one produces.")

    _gate("m4_profiles", iid, ctx)


def _caveats(config: dict, iid: str) -> None:
    hid = st.select_slider("Hidden size for the inventory chart", options=[2, 4, 5, 6], value=2, key=_k(iid, "h"))

    def ctx(jr):
        st.plotly_chart(F.inventory_figure(hid), key=_k(iid, "inv"))
        st.latex(r"\text{per gate block: }H\cdot1+H^2+H\ \text{parameters (input weight, recurrent weight, bias)}")
        st.caption("The gate asks for ONE unit (H = 1). Costs are operation and parameter counts - not a speed or accuracy claim.")

    _gate("m4_caveats", iid, ctx)


# =================================================================================== GRU (Mission 5) ===========================================================================
def _greset(config: dict, iid: str) -> None:
    r = st.slider("Reset gate r (what-if)", 0.0, 1.0, 0.7, 0.05, key=_k(iid, "r"))

    def ctx(jr):
        _gru_givens()
        st.latex(r"n=\tanh\!\big(W_n x+U_n\,(r\odot h_{t-1})+b\big)")
        st.markdown(f"What-if r = {r:g}: the candidate would see {r:g} of the old state. The gate fixes r = 0.4.")
        state.observe(iid, "r", round(r, 2))

    _gate("m5_reset", iid, ctx)


def _gupdate(config: dict, iid: str) -> None:
    z = st.slider("Update gate z (what-if)", 0.0, 1.0, 0.5, 0.05, key=_k(iid, "z"))

    def ctx(jr):
        _gru_givens()
        st.markdown("Candidate from the previous stage: n = 0.6411.")
        st.plotly_chart(F.mixture_figure(GR["h_prev"], 0.6411, z), key=_k(iid, "mix"))
        st.latex(r"h_t=(1-z)\odot n+z\odot h_{t-1}")
        state.observe(iid, "z", round(z, 2))

    _gate("m5_update", iid, ctx)


def _gfull(config: dict, iid: str) -> None:
    def ctx(jr):
        _gru_givens()
        st.latex(r"r\odot h_{t-1},\quad n=\tanh(W_nx+U_n(r\odot h_{t-1})+b),\quad h_t=(1-z)n+z\,h_{t-1}")

    def after(jr):
        x = gates.gru_fx()
        ui.table([{"step": "r·h_prev", "value": round(x["reset_h"], 5)}, {"step": "candidate pre-activation", "value": round(x["pre"], 5)}, {"step": "n", "value": round(x["n"], 5)}, {"step": "z·h_prev", "value": round(x["keep"], 5)},
                  {"step": "(1 − z)·n", "value": round(x["write"], 5)}, {"step": "h", "value": round(x["h"], 5)}])

    _gate("m5_full", iid, ctx, after)


def _gcompare(config: dict, iid: str) -> None:
    def ctx(jr):
        ls = [s["h"] for s in M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])]
        gs = [s["h"] for s in M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])]
        st.plotly_chart(F.trace_figure({"LSTM keeper": ls, "GRU keeper": gs}, None, "Hidden state on the same sequence (controlled diagnostics, not trained)", "hidden state h"), key=_k(iid, "tr"))
        ui.table([{"t": t, "x_t": S.GATE_SEQ[t]} for t in range(len(S.GATE_SEQ))])

    _gate("m5_compare", iid, ctx)


def _ginv(config: dict, iid: str) -> None:
    hid = st.select_slider("Hidden size for the chart", options=[1, 2, 4, 6], value=2, key=_k(iid, "h"))

    def ctx(jr):
        st.plotly_chart(F.inventory_figure(hid), key=_k(iid, "inv"))
        st.latex(r"\text{block}=H+H^2+H,\qquad\text{GRU}=3\,\text{blocks},\ \text{LSTM}=4\,\text{blocks}")
        st.caption("The gate asks about H = 3, which the chart does not offer: apply the formula.")

    _gate("m5_inventory", iid, ctx)


def _gnoreset(config: dict, iid: str) -> None:
    def ctx(jr):
        _gru_givens()
        st.markdown("A diagram omitted the reset gate: the candidate is computed from the FULL old state.")
        st.latex(r"n_{\text{wrong}}=\tanh(W_nx+U_n\,h_{t-1}+b)")

    def after(jr):
        x = gates.gru_fx()
        st.plotly_chart(F.trace_figure({"with reset": [x["n"]] * 2, "without reset": [x["n_no_reset"]] * 2}, None, "The candidate with and without the reset", "candidate n"), key=_k(iid, "tr"))

    _gate("m5_noreset", iid, ctx, after)


def _gone(config: dict, iid: str) -> None:
    z = st.slider("Change only z", 0.0, 1.0, 0.5, 0.05, key=_k(iid, "z"))

    def ctx(jr):
        _gru_givens()
        st.markdown("Candidate n = 0.6411 and old state h_prev = 0.8 stay fixed; only z moves.")
        st.plotly_chart(F.mixture_figure(GR["h_prev"], 0.6411, z, "One-factor-at-a-time: z moves the state between the candidate and the old state"), key=_k(iid, "mix"))
        state.observe(iid, "z", round(z, 2))

    _gate("m5_onefactor", iid, ctx)


def _gmemo(config: dict, iid: str) -> None:
    def ctx(jr):
        inv = M.inventory(1)
        ls, gs = M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])[-1]["h"], M.gru_run(S.GATE_SEQ, S.GRU_PROFILES["keeper"])[-1]["h"]
        ui.table([{"cell": "GRU", "gate blocks": 3, "parameters (1 unit)": inv["gru"]["params"], "final state on the keeper trace": round(gs, 4)}, {"cell": "LSTM", "gate blocks": 4, "parameters (1 unit)": inv["lstm"]["params"], "final state on the keeper trace": round(ls, 4)}])
        st.markdown("**Task:** carry one cue across five distractors with as few parameters as possible. Fill the memo: a choice and the caveats.")

    _gate("m5_memo", iid, ctx)


_VIEWS = {("lstm", "roles"): _roles, ("lstm", "forget"): _forget, ("lstm", "write"): _write, ("lstm", "cell"): _cell, ("lstm", "hidden"): _hidden, ("lstm", "keepcue"): _keepcue, ("lstm", "profiles"): _profiles,
          ("lstm", "caveats"): _caveats, ("gru", "reset"): _greset, ("gru", "update"): _gupdate, ("gru", "full"): _gfull, ("gru", "compare"): _gcompare, ("gru", "inventory"): _ginv, ("gru", "noreset"): _gnoreset,
          ("gru", "onefactor"): _gone, ("gru", "memo"): _gmemo}
