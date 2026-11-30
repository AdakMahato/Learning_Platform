"""Arc 2 memory lab (Missions 1, 2, 3 and 5): the Hopfield pattern grid, the Hebbian weight matrix, the one-unit-at-a-time update trace and
the failure explorer. A thin renderer: every number and figure comes from the pure engines (cc2_hopfield_model, cc2_figures); gates come
from cc2_gates through the generic renderer.

Modes / views (dispatch table `_VIEWS` at the bottom):
  pattern_recovery : archive | inspect | missing | cue_gate | hamming | predict | reveal            (CC2-M1)
  weight_matrix    : where | encode | outer | hebb | matrix | meaning | edit | reconstruct          (CC2-M2)
  hopfield_trace   : load | field | predict | commit | order | tie | compare | trace               (CC2-M3)
  failure_explorer : wrong | store | basins | spurious | inverse | sync | capacity | diagnose       (CC2-M5)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc2_figures as figs
from components.cognitive_computing import cc2_gates as gates
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_journal as journal
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import cc2_state as state
from components.cognitive_computing import cc2_ui as ui

MODES = ("pattern_recovery", "weight_matrix", "hopfield_trace", "failure_explorer")
W4 = hm.hebbian_weights([S.XI4])


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "pattern_recovery"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc2_memory_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _fmt(s) -> str:
    return " ".join("+1" if v > 0 else "−1" for v in s)


def _plain(s) -> str:
    return "".join("+" if v > 0 else "−" for v in s)


def _reset(iid: str, defaults: dict) -> None:
    for name, v in defaults.items():
        st.session_state[_k(iid, name)] = v


# =============================================================================== CC2-M1: pattern_recovery =================================================================

def _archive(config: dict, iid: str) -> None:
    st.plotly_chart(figs.glyph_figure(S.GLYPH_CUE_BIPOLAR, S.GLYPH_SIDE, "Archive thumbnail no longer matches the saved grid"), key=_k(iid, "fig"))
    st.caption("A saved 5 × 5 symbol grid. Each cell is active (+1) or inactive (−1). The original is not shown - you will have to decide how it could be recovered.")
    choice = st.radio("What could a recovery system do with only this damaged grid?", ["Search for the file by its name", "Use the damaged pattern itself to find the closest stored pattern",
                                                                                     "Nothing - once damaged, the pattern is lost"], index=None, key=_k(iid, "idea"))
    if choice:
        st.info("Keep your answer in mind: the next steps examine what 'finding the closest stored pattern' would require.")
        if state.observe(iid, "idea", choice) >= 1:
            state.mark_done(iid)


def _inspect(config: dict, iid: str) -> None:
    c = st.columns(2)
    r = c[0].selectbox("Row", [1, 2, 3, 4, 5], key=_k(iid, "row"))
    col = c[1].selectbox("Column", [1, 2, 3, 4, 5], key=_k(iid, "col"))
    d = figs.glyph_data(S.GLYPH_CUE_BIPOLAR, S.GLYPH_SIDE, selected=(r, col))
    cell = next(x for x in d["cells"] if x["row"] == r and x["col"] == col)
    st.plotly_chart(figs.glyph_figure(S.GLYPH_CUE_BIPOLAR, S.GLYPH_SIDE, "The damaged cue (selected cell outlined)", selected=(r, col)), key=_k(iid, "fig"))
    st.markdown(f"**Row {r}, column {col}** → state **{cell['text']}** ({'active' if cell['value'] > 0 else 'inactive'}). The grid does not say which cells are damaged.")
    if state.observe(iid, "cell", (r, col)) >= 3:
        state.mark_done(iid)
    st.caption(f"Cells inspected so far: {state.observed(iid, 'cell')} (inspect at least 3).")


def _missing(config: dict, iid: str) -> None:
    kinds = {"Known inactive cell (−1)": ("a real state", "−1 is a legitimate value: the cell is OFF."),
             "Damaged cell (flipped)": ("a wrong state", "The value is +1 or −1 like any other. The network cannot tell it is wrong - it only sees a value."),
             "Unavailable cell (no reading)": ("no state at all", "Nothing is known. It is NOT −1 and NOT 0; treating it as either would invent information.")}
    pick = st.radio("Compare three situations", list(kinds), index=None, key=_k(iid, "kind"))
    ui.table([{"situation": k, "what the value is": v[0], "valid bipolar value?": "yes" if k != "Unavailable cell (no reading)" else "no - a separate flag is needed"} for k, v in kinds.items()])
    if pick:
        st.markdown(f"**{pick}** - {kinds[pick][1]}")
        if state.observe(iid, "kind", pick) >= 3:
            state.mark_done(iid)
    st.caption("Arc 0's sensor statuses are a different domain: Aster's pattern archive is abstract symbols, not sensor readings.")


def _cue_gate(config: dict, iid: str) -> None:
    ui.render_gate("m1_cue", iid, context=lambda j: st.plotly_chart(figs.glyph_figure(S.GLYPH_CUE_BIPOLAR, S.GLYPH_SIDE, "The cue"), key=_k(iid, "fig")))


def _hamming(config: dict, iid: str) -> None:
    def ctx(j):
        ui.table([{"unit": i + 1, "ξ (stored)": S.XI4[i], "s (cue)": S.CUE4[i]} for i in range(4)])
        st.latex(r"d_H(\mathbf{s},\boldsymbol{\xi})=\sum_{i=1}^{N}\mathbb{1}[s_i\neq\xi_i]")
    ui.render_gate("m1_hamming", iid, context=ctx)


def _predict(config: dict, iid: str) -> None:
    ui.render_gate("m1_predict", iid, context=lambda j: st.plotly_chart(figs.glyph_figure(S.GLYPH_CUE_BIPOLAR, S.GLYPH_SIDE, "The cue the network will start from"), key=_k(iid, "fig")))


def _reveal(config: dict, iid: str) -> None:
    j = state.get_journal()
    if not journal.gate_passed(j, "m1_predict"):
        st.info("Commit your prediction in the earlier step first - the retrieval runs only after you have committed to an answer.")
        return
    pred = journal.gate_answers(j, "m1_predict").get("prediction")
    Wg = hm.hebbian_weights([S.GLYPH_TARGET_BIPOLAR])
    run = hm.settle(Wg, S.GLYPH_CUE_BIPOLAR)
    flips = [r for r in run["steps"] if r["changed"]]
    outcome = "recovered" if run["final"] == S.GLYPH_TARGET_BIPOLAR else "other"
    st.markdown(f"**You predicted:** {dict(prediction_labels())[pred]}. **Outcome:** the deterministic network {'recovered the original exactly' if outcome == 'recovered' else 'did not recover the original'}.")
    n = st.select_slider("Flips applied (in the order the units were updated)", options=list(range(0, len(flips) + 1)), key=_k(iid, "n"))
    state_now = flips[n - 1]["state_after"] if n else S.GLYPH_CUE_BIPOLAR
    st.plotly_chart(figs.glyph_figure(state_now, S.GLYPH_SIDE, f"After {n} flip(s) · distance to the original: {hm.hamming(state_now, S.GLYPH_TARGET_BIPOLAR)}", target=S.GLYPH_TARGET_BIPOLAR), key=_k(iid, "fig"))
    st.caption("Weights come from the single stored glyph (Hebbian, 25 units). One successful example is not evidence that every damaged pattern can be recovered - later missions show failures.")
    if state.observe(iid, "n", n) >= 2:
        state.mark_done(iid)


def prediction_labels():
    return (("recovered", "the original is recovered exactly"), ("stays", "the damage stays"), ("other", "it becomes something else"))


# =============================================================================== CC2-M2: weight_matrix ====================================================================

def _where(config: dict, iid: str) -> None:
    def ctx(j):
        c = st.columns(2)
        c[0].markdown("**An explicit list**\n\n`pattern 1 = [+1, +1, −1, −1]`\n\nOne stored copy; retrieval needs an index.")
        c[1].markdown("**A network of weights**\n\nNo copy of ξ is kept anywhere. Every pair of units shares one connection weight wᵢⱼ derived from the pattern.")
    ui.render_gate("m2_where", iid, context=ctx)


def _encode(config: dict, iid: str) -> None:
    def ctx(j):
        st.latex(r"s_i = 2b_i - 1 \qquad\Longleftrightarrow\qquad b_i = \frac{s_i + 1}{2}")
        st.caption("Binary {0, 1} and bipolar {−1, +1} describe the same on/off state but are different numbers; formulas written for one cannot take the other without conversion.")
    ui.render_gate("m2_encode", iid, context=ctx)


def _outer(config: dict, iid: str) -> None:
    c = st.columns(2)
    i = c[0].selectbox("Unit i", [1, 2, 3, 4], key=_k(iid, "i"))
    j = c[1].selectbox("Unit j", [1, 2, 3, 4], index=1, key=_k(iid, "j"))
    st.markdown(f"ξ{i} · ξ{j} = ({S.XI4[i - 1]:+d}) × ({S.XI4[j - 1]:+d}) = **{S.XI4[i - 1] * S.XI4[j - 1]:+d}**  → {'same state in the stored pattern' if S.XI4[i - 1] * S.XI4[j - 1] > 0 else 'opposite states in the stored pattern'}")
    ui.table([{"": f"ξ{a + 1} = {S.XI4[a]:+d}", **{f"ξ{b + 1}": hm.outer_product(S.XI4)[a][b] for b in range(4)}} for a in range(4)])
    st.caption("Raw outer product ξξᵀ. The diagonal entries are 1 here and will be set to 0 by the Hopfield rule.")
    if state.observe(iid, "pair", (min(i, j), max(i, j))) >= 3:
        state.mark_done(iid)


def _hebb(config: dict, iid: str) -> None:
    def ctx(j):
        st.latex(r"w_{ij}=\frac{1}{N}\sum_{\mu=1}^{P}\xi_i^{(\mu)}\xi_j^{(\mu)}\ (i\ne j),\qquad w_{ii}=0")
        st.caption("N = number of units (4), P = number of stored patterns (1), μ = pattern index, ξᵢ⁽ᵘ⁾ = unit i of pattern μ, wᵢⱼ = connection between units i and j. This 1/N scaling is this arc's chosen recipe, not a universal rule.")
        ui.table([{"": f"ξ{a + 1} = {S.XI4[a]:+d}", **{f"ξ{b + 1}": hm.outer_product(S.XI4)[a][b] for b in range(4)}} for a in range(4)])
    ui.render_gate("m2_hebb", iid, context=ctx)


def _matrix(config: dict, iid: str) -> None:
    c = st.columns(2)
    i = c[0].selectbox("Row i (receives)", [1, 2, 3, 4], key=_k(iid, "i"))
    j = c[1].selectbox("Column j (sends)", [1, 2, 3, 4], index=1, key=_k(iid, "j"))
    st.plotly_chart(figs.matrix_figure(W4, selected=(i, j)), key=_k(iid, "fig"))
    st.markdown(f"**w{i}{j} = {W4[i - 1][j - 1]:+.2f}**; its symmetric partner **w{j}{i} = {W4[j - 1][i - 1]:+.2f}**." + (" (the diagonal is zero: no self-connection)" if i == j else ""))
    if state.observe(iid, "cell", (i, j)) >= 3:
        state.mark_done(iid)


def _meaning(config: dict, iid: str) -> None:
    pair = st.radio("Choose a connection", ["w₂₁ = +0.25 (positive)", "w₂₃ = −0.25 (negative)"], index=None, key=_k(iid, "pair"))
    s = st.selectbox("Current state of the sending unit", [+1, -1], format_func=lambda v: f"{v:+d}", key=_k(iid, "s"))
    if pair:
        w = W4[1][0] if pair.startswith("w₂₁") else W4[1][2]
        contrib = w * s
        st.markdown(f"The weight multiplies the sender's **current** state: ({w:+.2f}) × ({s:+d}) = **{contrib:+.2f}** added to unit 2's local field. "
                    f"It {'pushes unit 2 toward +1' if contrib > 0 else 'pushes unit 2 toward −1'} right now - the same weight pushes the other way when the sender's state is flipped.")
        st.caption("So a positive weight is not 'good' and a negative weight is not 'bad': the effect depends on the sender's state.")
        if state.observe(iid, "pair", (pair, s)) >= 3:
            state.mark_done(iid)


def _edit(config: dict, iid: str) -> None:
    defaults = {f"u{k}": S.XI4[k - 1] > 0 for k in range(1, 5)}
    cols = st.columns(4)
    pat = []
    for k in range(1, 5):
        on = cols[k - 1].checkbox(f"unit {k} = +1", value=defaults[f"u{k}"], key=_k(iid, f"u{k}"))
        pat.append(1 if on else -1)
    st.button("Reset to the canonical pattern", key=_k(iid, "reset"), on_click=_reset, args=(iid, defaults))
    pat = tuple(pat)
    W = hm.hebbian_weights([pat])
    changed = sum(1 for a in range(4) for b in range(a + 1, 4) if W[a][b] != W4[a][b])
    st.plotly_chart(figs.matrix_figure(W, f"Weights for ξ = {_fmt(pat)}"), key=_k(iid, "fig"))
    st.markdown(f"{changed} of the 6 distinct weights differ from the canonical matrix. Changing one stored bit changes every weight attached to that unit.")
    if state.observe(iid, "pat", pat) >= 2:
        state.mark_done(iid)


def _reconstruct(config: dict, iid: str) -> None:
    ui.render_gate("m2_matrix", iid, context=lambda j: st.latex(r"w_{ij}=\xi_i\xi_j/N\ (i\neq j),\quad w_{ii}=0,\quad \boldsymbol{\xi}=[+1,+1,-1,-1],\ N=4"))


# =============================================================================== CC2-M3: hopfield_trace ===================================================================

def _load(config: dict, iid: str) -> None:
    st.plotly_chart(figs.matrix_figure(W4), key=_k(iid, "mat"))
    st.plotly_chart(figs.unit_graph_figure(W4, S.CUE4, title=f"The cue s = {_fmt(S.CUE4)}"), key=_k(iid, "fig"))
    pick = st.radio("Which unit will you update first?", [1, 2, 3, 4], horizontal=True, index=None, key=_k(iid, "first"), format_func=lambda u: f"unit {u}")
    if pick:
        st.caption("Unit 2 gives the clearest hand calculation in the next step; any unit is valid, because every unit will eventually be visited.")
        state.mark_done(iid)


def _field(config: dict, iid: str) -> None:
    u = st.selectbox("Unit", [1, 2, 3, 4], index=1, key=_k(iid, "unit"))
    terms = hm.local_field_terms(W4, S.CUE4, u)
    st.plotly_chart(figs.unit_graph_figure(W4, S.CUE4, unit=u), key=_k(iid, "fig"))
    ui.table([{"from unit j": t["from_unit"], "weight w": t["weight"], "state s_j": t["state"], "product w·s": t["product"]} for t in terms])
    h = sum(t["product"] for t in terms)
    st.markdown(f'<div class="cc2-formula">h{u} = ' + " + ".join(f"({t['weight']:+.2f})({t['state']:+d})" for t in terms) + f" = <b>{h:+.2f}</b></div>", unsafe_allow_html=True)
    st.caption("The local field is the signed weighted input to this unit. It is not a probability, an energy or an activation-function output.")
    if state.observe(iid, "unit", u) >= 2:
        state.mark_done(iid)


def _t_predict(config: dict, iid: str) -> None:
    ui.render_gate("m3_predict", iid, context=lambda j: st.plotly_chart(figs.unit_graph_figure(W4, S.CUE4, unit=2), key=_k(iid, "fig")))


def _commit(config: dict, iid: str) -> None:
    st.plotly_chart(figs.unit_graph_figure(W4, S.CUE4, unit=2, title="Before the update"), key=_k(iid, "fig0"))
    if st.button("Apply the update to unit 2 only", key=_k(iid, "apply"), type="primary"):
        st.session_state[_k(iid, "applied")] = True
    if st.session_state.get(_k(iid, "applied")):
        r = hm.update_unit(W4, S.CUE4, 2)
        ui.table([{"quantity": "before", "value": _fmt(r["state_before"])}, {"quantity": "selected unit", "value": r["unit"]}, {"quantity": "local field h", "value": r["field"]},
                  {"quantity": "decision", "value": f"h > 0 → +1 (was {r['old']:+d})"}, {"quantity": "after", "value": _fmt(r["state_after"])}, {"quantity": "units flipped", "value": int(r["changed"])}])
        st.plotly_chart(figs.unit_graph_figure(W4, r["state_after"], title="After the update - the other units were left as they were"), key=_k(iid, "fig1"))
        state.mark_done(iid)


def _order(config: dict, iid: str) -> None:
    name = st.radio("Update order", list(S.SCHEDULES4), horizontal=True, index=None, key=_k(iid, "sched"), format_func=lambda k: "→".join(str(u) for u in S.SCHEDULES4[k]))
    if not name:
        st.caption("Choose an order to run it from the canonical cue.")
        return
    run = hm.run_trace(W4, S.CUE4, S.SCHEDULES4[name])
    n = st.select_slider("Show the trace up to step", options=list(range(0, len(run["steps"]) + 1)), value=len(run["steps"]), key=_k(iid, "n"))
    st.plotly_chart(figs.trace_figure({**run, "steps": run["steps"][:n], "energies": run["energies"][:n + 1]}), key=_k(iid, "fig"))
    ui.table([{"step": r["step"], "unit": r["unit"], "field h": r["field"], "decision": "flip" if r["changed"] else ("hold (h = 0)" if r["tie"] else "unchanged"), "state after": _fmt(r["state_after"])} for r in run["steps"][:n]])
    st.caption("Each step uses the state left by the step before it - the fields are never all computed from the starting cue.")
    if state.observe(iid, "sched", name) >= 2:
        state.mark_done(iid)


def _tie(config: dict, iid: str) -> None:
    ui.render_gate("m3_tie", iid, context=lambda j: (st.plotly_chart(figs.unit_graph_figure(S.TIE_W, S.TIE_STATE, unit=1, title="A three-unit edge case: unit 1 selected"), key=_k(iid, "fig")),
                                                      st.caption("Rule: +1 if h > 0, −1 if h < 0, and keep the current state if h = 0.")))


def _compare(config: dict, iid: str) -> None:
    opts = {"The canonical cue": S.CUE4, "The second cue (unit 1 damaged)": S.CUE4_SECOND, "A two-unit cue": S.CUE4_ENERGY}
    name = st.radio("Cue", list(opts), index=None, key=_k(iid, "cue"))
    if not name:
        return
    cue = opts[name]
    run = hm.settle(W4, cue, (2, 1, 3, 4))
    d0, d1 = hm.hamming(cue, S.XI4), hm.hamming(run["final"], S.XI4)
    c = st.columns(3)
    c[0].metric("Hamming distance before", d0)
    c[1].metric("Hamming distance after", d1)
    c[2].metric("Stable?", "yes" if hm.is_stable(W4, run["final"]) else "no")
    st.markdown(f"Final state **{_fmt(run['final'])}**: " + ("it equals the stored pattern, so the memory was recovered." if d1 == 0 else "it differs from the stored pattern."))
    st.caption("A stable state is not automatically the intended memory - here it is, because only one pattern is stored. Mission 5 removes that guarantee.")
    if state.observe(iid, "cue", name) >= 2:
        state.mark_done(iid)


def _t_trace(config: dict, iid: str) -> None:
    ui.render_gate("m3_trace", iid, context=lambda j: (st.plotly_chart(figs.unit_graph_figure(W4, S.CUE4_SECOND, title=f"Second cue s = {_fmt(S.CUE4_SECOND)}"), key=_k(iid, "fig")),
                                                       st.caption("Use the same weights as before and the order 1 → 2 → 3 → 4.")))


# =============================================================================== CC2-M5: failure_explorer =================================================================

_SETS = list(S.MEMORY_SETS)
_ABG = "alpha_beta_gamma"


def _set_radio(iid: str, name: str = "set", default: int | None = None):
    return st.radio("Stored memory set", _SETS, index=default, key=_k(iid, name), format_func=lambda k: S.MEMORY_SET_LABELS[k], horizontal=True)


def _fail_run():
    return hm.settle(S.memory_weights(_ABG), S.cue_for(S.FAILURE_CUE), S.SCHEDULES8["forward"])


def _wrong(config: dict, iid: str) -> None:
    run = _fail_run()

    def ctx(j):
        ui.table([{"item": "stored patterns", "value": "α, β, γ (eight units each)"}, {"item": "cue", "value": f"γ with units 5 and 6 damaged: {_plain(run['initial'])}"},
                  {"item": "update order", "value": "1 → 2 → … → 8, repeated until a full sweep changes nothing"}, {"item": "final state", "value": _plain(run["final"])},
                  {"item": "equals γ?", "value": "no"}, {"item": "any unit still wants to change?", "value": "no"}])
        st.plotly_chart(figs.trace_figure(run), key=_k(iid, "fig"))
    ui.render_gate("m5_blame", iid, context=ctx)


def _store(config: dict, iid: str) -> None:
    sid = _set_radio(iid, default=None)
    if not sid:
        return
    W = S.memory_weights(sid)
    st.plotly_chart(figs.matrix_figure(W, f"Weights stored for {S.MEMORY_SET_LABELS[sid]}"), key=_k(iid, "fig"))
    pats = S.memory_patterns(sid)
    rows = [{"pattern": nm, "ξ₁ξ₂/N contribution to w₁₂": S.PATTERNS8[nm][0] * S.PATTERNS8[nm][1] / 8} for nm in S.MEMORY_SETS[sid]]
    ui.table(rows + [{"pattern": "sum = w₁₂", "ξ₁ξ₂/N contribution to w₁₂": W[0][1]}])
    st.caption("Every stored pattern adds its own contribution to the SAME matrix. Where patterns disagree the contributions cancel or distort each other: that is interference.")
    if state.observe(iid, "set", sid) >= 2:
        state.mark_done(iid)


def _basins_cues(sid: str):
    cues = []
    for nm in S.MEMORY_SETS[sid]:
        for u in range(1, 9):
            cues.append((f"{nm}, unit {u} damaged", S.corrupt(S.PATTERNS8[nm], (u,))))
    return cues


def _basins(config: dict, iid: str) -> None:
    sid = _set_radio(iid, default=None)
    order = st.radio("Update order", list(S.SCHEDULES8), horizontal=True, index=None, key=_k(iid, "order"))
    if not sid or not order:
        return
    d = figs.endpoint_data(S.memory_weights(sid), S.memory_patterns(sid), S.SCHEDULES8[order], _basins_cues(sid))
    st.plotly_chart(figs.endpoint_figure(d["counts"], f"Single-unit corruptions of each stored pattern · {S.MEMORY_SET_LABELS[sid]} · {order} order"), key=_k(iid, "fig"))
    ui.table([{"cue": r["cue"], "initial": _plain(r["initial"]), "settled at": _plain(r["final"]), "updates": r["updates"], "relation": r["kind"], "exact recovery": "yes" if r["final"] == S.PATTERNS8[r["cue"].split(",")[0]] else "no"} for r in d["rows"]])
    if state.observe(iid, "combo", (sid, order)) >= 2:
        state.mark_done(iid)


def _spurious(config: dict, iid: str) -> None:
    W = S.memory_weights(_ABG)
    fps = hm.find_fixed_points(W)
    pats = S.memory_patterns(_ABG)

    def ctx(j):
        st.markdown(f"Enumerating all 256 states of the α + β + γ network finds **{len(fps)}** stable states.")

    def after(j):
        end = _fail_run()["final"]
        ui.table([{"unit": i + 1, "field h": hm.local_field(W, end, i + 1), "state": end[i], "agrees": "yes"} for i in range(8)])
        counts = {k: sum(1 for f in fps if hm.classify_state(f, pats) == k) for k in ("stored", "inverse", "other")}
        st.markdown(f"Of the {len(fps)} stable states: {counts['stored']} are stored patterns, {counts['inverse']} are inverses and **{counts['other']}** are spurious.")
    ui.render_gate("m5_spurious", iid, context=ctx, after_pass=after)


def _inverse(config: dict, iid: str) -> None:
    inv = tuple(-v for v in S.XI4)
    ui.render_gate("m5_inverse", iid, context=lambda j: st.markdown(f"ξ = {_fmt(S.XI4)} and −ξ = {_fmt(inv)}. Compute with the same weights as before."),
                   after_pass=lambda j: st.plotly_chart(figs.state_space_figure(W4, [S.XI4], title="Both ξ and −ξ sit at the same energy and are stable"), key=_k(iid, "fig")))


def _sync(config: dict, iid: str) -> None:
    def ctx(j):
        st.plotly_chart(figs.unit_graph_figure(S.SYNC_W, S.SYNC_STATE, title=f"Two units, w₁₂ = 1; state {_fmt(S.SYNC_STATE)}"), key=_k(iid, "fig"))

    def after(j):
        sync = hm.run_sync(S.SYNC_W, S.SYNC_STATE, 4)
        asyn = hm.run_trace(S.SYNC_W, S.SYNC_STATE, (1, 2))
        ui.table([{"synchronous step": k, "state": _fmt(s), "energy": e} for k, (s, e) in enumerate(zip(sync["states"], sync["energies"]))])
        st.markdown(f"One-unit-at-a-time updates from the same start: energy {asyn['energies'][0]:+.0f} → {asyn['energies'][-1]:+.0f}, then it stops at {_fmt(asyn['final'])}. The energy-descent argument needs ONE unit updated at a time.")
    ui.render_gate("m5_sync", iid, context=ctx, after_pass=after)


def _capacity(config: dict, iid: str) -> None:
    sid = _set_radio(iid, default=None)
    if not sid:
        return
    W, pats = S.memory_weights(sid), S.memory_patterns(sid)
    stable_pats = sum(1 for p in pats if hm.is_stable(W, p))
    d = figs.endpoint_data(W, pats, S.SCHEDULES8["forward"], _basins_cues(sid))
    exact = sum(1 for r, (nm, _) in zip(d["rows"], _basins_cues(sid)) if r["final"] == S.PATTERNS8[nm.split(",")[0]])
    c = st.columns(3)
    c[0].metric("Stored patterns", len(pats))
    c[1].metric("…that are themselves stable", f"{stable_pats} of {len(pats)}")
    c[2].metric("One-unit cues recovered exactly", f"{exact} of {len(d['rows'])}")
    st.plotly_chart(figs.endpoint_figure(d["counts"], f"Endpoints · {S.MEMORY_SET_LABELS[sid]} · forward order"), key=_k(iid, "fig"))
    st.caption("A qualitative demonstration with a few small examples: storing more patterns in the same eight units makes recovery less reliable. It does not give a universal capacity figure.")
    if state.observe(iid, "set", sid) >= 3:
        state.mark_done(iid)


def _diagnose(config: dict, iid: str) -> None:
    run = _fail_run()
    ui.render_gate("m5_diagnose", iid, context=lambda j: (st.plotly_chart(figs.trace_figure(run, "The wrong-recovery trace (cue from γ, memory set α + β + γ)"), key=_k(iid, "fig")),
                                                          ui.table([{"fact": "final state", "value": _plain(run["final"])}, {"fact": "every unit agrees with its field", "value": "yes"},
                                                                    {"fact": "equals a stored pattern or an inverse", "value": "no"}])))


_VIEWS = {
    ("pattern_recovery", "archive"): _archive, ("pattern_recovery", "inspect"): _inspect, ("pattern_recovery", "missing"): _missing, ("pattern_recovery", "cue_gate"): _cue_gate,
    ("pattern_recovery", "hamming"): _hamming, ("pattern_recovery", "predict"): _predict, ("pattern_recovery", "reveal"): _reveal,
    ("weight_matrix", "where"): _where, ("weight_matrix", "encode"): _encode, ("weight_matrix", "outer"): _outer, ("weight_matrix", "hebb"): _hebb,
    ("weight_matrix", "matrix"): _matrix, ("weight_matrix", "meaning"): _meaning, ("weight_matrix", "edit"): _edit, ("weight_matrix", "reconstruct"): _reconstruct,
    ("hopfield_trace", "load"): _load, ("hopfield_trace", "field"): _field, ("hopfield_trace", "predict"): _t_predict, ("hopfield_trace", "commit"): _commit,
    ("hopfield_trace", "order"): _order, ("hopfield_trace", "tie"): _tie, ("hopfield_trace", "compare"): _compare, ("hopfield_trace", "trace"): _t_trace,
    ("failure_explorer", "wrong"): _wrong, ("failure_explorer", "store"): _store, ("failure_explorer", "basins"): _basins, ("failure_explorer", "spurious"): _spurious,
    ("failure_explorer", "inverse"): _inverse, ("failure_explorer", "sync"): _sync, ("failure_explorer", "capacity"): _capacity, ("failure_explorer", "diagnose"): _diagnose,
}
