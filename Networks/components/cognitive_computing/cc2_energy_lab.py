"""Arc 2 energy lab (Mission 4): the Hopfield energy as a calculation, a trajectory and a landscape over all 16 states of the four-unit network.

Modes / views:
  energy_calculation : predict | define | target | corrupt | calc
  energy_trace       : before_after | descent
  state_space        : walk | minimum
Gate views show only the INPUTS (weights, states, term factors) before the gate passes; the computed terms and energies appear afterwards.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc2_figures as figs
from components.cognitive_computing import cc2_gates as gates
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import cc2_state as state
from components.cognitive_computing import cc2_ui as ui

MODES = ("energy_calculation", "energy_trace", "state_space")
W4 = hm.hebbian_weights([S.XI4])
STATES4 = hm.enumerate_states(4)
OPTS4 = ["".join("+" if v > 0 else "−" for v in s) for s in STATES4]


def _decode(o: str) -> tuple:
    return tuple(1 if c == "+" else -1 for c in o)


def _pretty(o: str) -> str:
    return _fmt(_decode(o))


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "energy_calculation"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc2_energy_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _fmt(s) -> str:
    return " ".join("+1" if v > 0 else "−1" for v in s)


def _plain(s) -> str:
    return "".join("+" if v > 0 else "−" for v in s)


def _inputs_table(s) -> None:
    ui.table([{"pair (i, j)": f"({t['i']}, {t['j']})", "w_ij": t["weight"], "s_i": t["si"], "s_j": t["sj"]} for t in hm.energy_terms(W4, s)])


def _results(iid: str, s) -> None:
    st.plotly_chart(figs.terms_figure(W4, s), key=_k(iid, "res"))


_FORMULA = r"E(\mathbf{s})=-\tfrac12\sum_{i}\sum_{j}w_{ij}s_is_j=-\sum_{i<j}w_{ij}s_is_j"


# =============================================================================== energy_calculation =======================================================================

def _predict(config: dict, iid: str) -> None:
    def ctx(j):
        r = hm.update_unit(W4, S.CUE4, 2)
        ui.table([{"": "before the update", "state": _fmt(r["state_before"])}, {"": "unit 2 updates under the rule", "state": f"{r['old']:+d} → {r['new']:+d}"}, {"": "after the update", "state": _fmt(r["state_after"])}])
        st.caption("Energy has not been defined yet - make a prediction from your intuition about settling.")
    ui.render_gate("m4_predict", iid, context=ctx)


def _define(config: dict, iid: str) -> None:
    st.latex(_FORMULA)
    st.caption("Assumptions behind the 'never increases' claim: symmetric weights, zero diagonal, no biases, and ONE unit updated at a time. Energy is a number assigned to a state - not heat, not temperature, and not a measured physical quantity.")
    o = st.selectbox("Pick a state", OPTS4, format_func=_pretty, key=_k(iid, "s"))
    s = _decode(o)
    d = figs.terms_data(W4, s)
    c = st.columns(2)
    c[0].metric("Pairwise form  −Σ_(i<j) w_ij s_i s_j", f"{d['energy']:+.2f}")
    c[1].metric("Full-sum form  −½ Σ_i Σ_j w_ij s_i s_j", f"{hm.energy_full_sum(W4, s):+.2f}")
    st.caption("The two forms agree because the weights are symmetric, so each pair appears twice in the full sum.")
    if state.observe(iid, "s", o) >= 3:
        state.mark_done(iid)


def _target(config: dict, iid: str) -> None:
    ui.render_gate("m4_target", iid, context=lambda j: (st.markdown(f"State: **ξ = {_fmt(S.XI4)}**"), st.latex(r"E=-\sum_{i<j}w_{ij}s_is_j"), _inputs_table(S.XI4)),
                   after_pass=lambda j: _results(iid, S.XI4))


def _corrupt(config: dict, iid: str) -> None:
    ui.render_gate("m4_corrupt", iid, context=lambda j: (st.markdown(f"State: **s = {_fmt(S.CUE4)}**"), _inputs_table(S.CUE4)), after_pass=lambda j: _results(iid, S.CUE4))


def _calc(config: dict, iid: str) -> None:
    ui.render_gate("m4_calc", iid, context=lambda j: (st.markdown(f"Start from **s = {_fmt(S.CUE4_ENERGY)}** and update **unit 1** (weights as before)."), _inputs_table(S.CUE4_ENERGY)),
                   after_pass=lambda j: st.plotly_chart(figs.trace_figure(hm.run_trace(W4, S.CUE4_ENERGY, (1,)), "Energy before and after the update"), key=_k(iid, "fig")))


# =============================================================================== energy_trace =============================================================================

def _before_after(config: dict, iid: str) -> None:
    name = st.radio("Update order", list(S.SCHEDULES4), horizontal=True, index=None, key=_k(iid, "sched"), format_func=lambda k: "→".join(str(u) for u in S.SCHEDULES4[k]))
    if not name:
        st.caption("Choose an order; the canonical one is 2 → 1 → 3 → 4.")
        return
    run = hm.run_trace(W4, S.CUE4, S.SCHEDULES4[name])
    st.plotly_chart(figs.trace_figure(run), key=_k(iid, "fig"))
    ui.table([{"step": 0, "unit": "-", "state": _fmt(run["initial"]), "energy": run["energies"][0], "change": "-"}] +
             [{"step": r["step"], "unit": r["unit"], "state": _fmt(r["state_after"]), "energy": r["energy_after"], "change": r["energy_after"] - r["energy_before"]} for r in run["steps"]])
    st.caption("Every energy value is recomputed from the state; the 'change' column is never positive for one-unit updates.")
    if state.observe(iid, "sched", name) >= 2:
        state.mark_done(iid)


def _descent(config: dict, iid: str) -> None:
    c = st.columns(2)
    o = c[0].selectbox("Starting state", OPTS4, format_func=_pretty, key=_k(iid, "s"))
    s = _decode(o)
    name = c[1].radio("Update order", list(S.SCHEDULES4), horizontal=True, key=_k(iid, "sched"), format_func=lambda k: "→".join(str(u) for u in S.SCHEDULES4[k]))
    run = hm.settle(W4, s, S.SCHEDULES4[name])
    st.plotly_chart(figs.trace_figure(run), key=_k(iid, "fig"))
    rises = max((r["energy_after"] - r["energy_before"] for r in run["steps"]), default=0.0)
    kind = hm.classify_state(run["final"], [S.XI4])
    c2 = st.columns(3)
    c2[0].metric("Largest single-update energy change", f"{rises:+.2f}")
    c2[1].metric("Final energy", f"{run['energies'][-1]:+.2f}")
    c2[2].metric("Final state", _plain(run["final"]))
    worst = max(r["energy_after"] - r["energy_before"] for s0 in STATES4 for r in hm.settle(W4, s0, S.SCHEDULES4[name])["steps"])
    st.caption(f"Across all 16 starting states with this order, no single update raised the energy (largest change {worst:+.2f}). Final state relation to ξ: **{kind}**.")
    if state.observe(iid, "s", o) >= 4:
        state.mark_done(iid)


# =============================================================================== state_space ==============================================================================

def _walk(config: dict, iid: str) -> None:
    o = st.selectbox("Select a state to inspect its one-bit neighbours", OPTS4, format_func=_pretty, key=_k(iid, "s"))
    s = _decode(o)
    st.plotly_chart(figs.state_space_figure(W4, [S.XI4], selected=s), key=_k(iid, "fig"))
    st.markdown(f"**{_fmt(s)}** has energy **{hm.energy(W4, s):+.2f}** and is {'stable' if hm.is_stable(W4, s) else 'not stable'}. Its one-bit neighbours:")
    ui.table([{"neighbour": _fmt(n), "energy": hm.energy(W4, n), "lower than the selected state?": "yes" if hm.energy(W4, n) < hm.energy(W4, s) else "no"} for n in hm.neighbours(s)])
    st.caption("This is a table of the energy function over 16 states, not a physical valley that something rolls through.")
    if state.observe(iid, "s", o) >= 3:
        state.mark_done(iid)


def _minimum(config: dict, iid: str) -> None:
    W = hm.hebbian_weights(S.TWO_PATTERN4)
    rows = hm.state_table(W, S.TWO_PATTERN4)
    st.markdown("Two patterns are stored in the same four units: ξ = [+1, +1, −1, −1] and ξ′ = [+1, −1, +1, −1].")
    st.plotly_chart(figs.state_space_figure(W, S.TWO_PATTERN4, title="Energy of every state · two stored patterns"), key=_k(iid, "fig"))
    stable = [r for r in rows if r["stable"]]
    po = st.selectbox("Inspect a stable state", ["".join("+" if v > 0 else "−" for v in r["state"]) for r in stable], format_func=_pretty, key=_k(iid, "pick"))
    pick = _decode(po)
    r = next(x for x in stable if x["state"] == pick)
    st.markdown(f"**{_fmt(pick)}**: energy {r['energy']:+.2f}; relation to the stored set: **{r['kind'] or 'neither'}**. No unit wants to change, because every unit already agrees with the sign of its local field.")
    st.caption("A stable state is a state where the update rule changes nothing. Stable does not mean it is the pattern you intended - note the inverses in this list.")
    if state.observe(iid, "pick", po) >= 2:
        state.mark_done(iid)


_VIEWS = {
    ("energy_calculation", "predict"): _predict, ("energy_calculation", "define"): _define, ("energy_calculation", "target"): _target, ("energy_calculation", "corrupt"): _corrupt,
    ("energy_calculation", "calc"): _calc, ("energy_trace", "before_after"): _before_after, ("energy_trace", "descent"): _descent,
    ("state_space", "walk"): _walk, ("state_space", "minimum"): _minimum,
}
