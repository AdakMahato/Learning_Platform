"""Arc 3 handover lab (Mission 8): trace an unfamiliar sequence case, defend the state boundary, state a limitation and a controlled next experiment, and
commit the Temporal Context Notebook.

Every view is a validated gate; the dossier and every completion check shown are recomputed from the learner's own evidence. Export/import covers
ONLY the Arc 3 notebook (key cc3_temporal_context_notebook); the ordinary progress backup does not include it.

Modes / views:
  capstone : request | define | predict | trace | boundary | limits | next | commit
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc3_figures as figs
from components.cognitive_computing import cc3_gates as gates
from components.cognitive_computing import cc3_notebook as J
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import cc3_srn_model as M
from components.cognitive_computing import cc3_state as state
from components.cognitive_computing import cc3_ui as ui

MODES = ("capstone",)
SC = S.SCALAR


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "capstone"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc3_handover_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _t(seq) -> str:
    return " → ".join(S.LABEL[int(x)] for x in seq)


def _case(iid: str, name: str = "case") -> None:
    c = st.columns(2)
    with c[0]:
        st.plotly_chart(figs.timeline_figure(S.CAP_P, "History P", 3), key=_k(iid, name + "p"))
    with c[1]:
        st.plotly_chart(figs.timeline_figure(S.CAP_Q, "History Q", 3), key=_k(iid, name + "q"))


def _check_rows(nb: dict) -> list[dict]:
    return [{"check": n, "status": "✅ validated" if ok else "⬜ not yet"} for n, ok in J.arc_checks(nb).items()]


def dossier(nb: dict, iid: str = "dossier") -> None:
    st.markdown("##### Temporal context dossier")
    st.markdown(f"**Model.** {S.SCALAR_ID} (hand-set, untrained): w_x = 0.8, w_h = 0.5, b_h = −0.1, w_y = 1.2, b_y = 0.05. **Initial state.** h₀ = 0, reset at the boundary between P and Q.")
    cap = J.capstone_summary()
    st.markdown(f"**Case.** P = `{_t(S.CAP_P)}`, Q = `{_t(S.CAP_Q)}`. At step 3 both read FLAT: P has h₃ = {cap['p_h'][2]:+.4f}, y₃ = {cap['p_y'][2]:.4f}; Q has h₃ = {cap['q_h'][2]:+.4f}, y₃ = {cap['q_y'][2]:.4f}.")
    st.markdown(f"**Boundary.** Q's first score is {cap['reset_first_y']:.4f} after a reset and {cap['carry_first_y']:.4f} if P's final state is carried in (a deliberate diagnostic, not the policy for unrelated incidents).")
    lim = nb.get("limitations") or []
    labels = dict(gates._LIM)
    st.markdown("**Limitation.** " + (labels.get(lim[0]["limitation"], "-") if lim else "not yet recorded") + ". The scores are illustrative model scores, not calibrated probabilities; hidden state is a compressed number, not a readable meaning.")
    nxt = nb.get("next_experiment")
    st.markdown("**Next experiment.** " + (f"change only one factor ({nxt['variable']}) and keep everything else the same." if nxt else "not yet recorded"))
    st.plotly_chart(figs.comparison_figure(M.compare(SC, S.CAP_P, S.CAP_Q), "P versus Q (same weights, h₀ = 0)", "P", "Q"), key=_k(iid, "cmp"))
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(_check_rows(nb))


def artifact_panel(iid: str) -> None:
    st.markdown("##### Export / import the Arc 3 notebook")
    st.caption(state.persistence_note())
    st.download_button("Export notebook (JSON)", data=J.export_json(state.get_notebook()), file_name="cc3_temporal_context_notebook.json", mime="application/json", key=_k(iid, "xfer_export"))
    up = st.file_uploader("Import a notebook (JSON, up to 100 KB)", type=["json"], key=_k(iid, "xfer_upload"))
    if up is not None:
        data = up.getvalue()
        sig = (up.name, len(data))
        if st.session_state.get(_k(iid, "xfer_sig")) != sig:
            st.session_state[_k(iid, "xfer_sig")] = sig
            res = state.stage_import(data)
            st.session_state[_k(iid, "xfer_err")] = None if res["ok"] else res["errors"]
        pending = state.pending_import()
        errs = st.session_state.get(_k(iid, "xfer_err"))
        if errs:
            st.error("Import rejected - your saved work was not changed: " + "; ".join(errs))
        elif pending:
            p = pending["preview"]
            st.info(f"Preview: {p['gates_validated']} of {p['gates_total']} gates validated, {p['checks_passed']} of {p['checks_total']} checks pass (all recomputed from the file's evidence - "
                    "a 'validated' flag in a file is ignored). Confirming replaces your current notebook.")
            c = st.columns(2)
            if c[0].button("Confirm import", key=_k(iid, "xfer_confirm")):
                state.confirm_import()
                st.rerun()
            if c[1].button("Cancel", key=_k(iid, "xfer_cancel")):
                state.cancel_import()
                st.rerun()


# --- views ------------------------------------------------------------------------------------------------------------------------------------------------------

def _request(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown("**Handover request.** Aster's reviewer sends a new case: the same FLAT arrives after two different two-step histories. Using the scalar teaching model, trace what each history does to the hidden state and score, say how the boundary between the incidents was handled, and say what the result does *not* show.")
        _case(iid)
    ui.render_gate("m8_ack", iid, context=ctx)


def _define(config: dict, iid: str) -> None:
    ui.render_gate("m8_define", iid, context=lambda c: (st.markdown("Record the configuration of the run you will trace."), _case(iid)))


def _predict(config: dict, iid: str) -> None:
    ui.render_gate("m8_predict", iid, context=lambda c: (_case(iid), st.caption("Predict before tracing - your prediction is saved and compared with the trace later.")))


def _trace(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"z_t = 0.8\,x_t + 0.5\,h_{t-1} - 0.1,\quad h_t=\tanh(z_t),\quad h_0 = 0")
        st.markdown(f"P = `{_t(S.CAP_P)}`, Q = `{_t(S.CAP_Q)}` - two separate runs, each from h₀ = 0.")

    def after(card):
        st.plotly_chart(figs.comparison_figure(M.compare(SC, S.CAP_P, S.CAP_Q), "Your traced runs", "P", "Q"), key=_k(iid, "cmp"))
        pr = state.get_notebook().get("predictions") or []
        pred = next((p["value"] for p in pr if p["gate"] == "m8_predict"), None)
        c = M.compare(SC, S.CAP_P, S.CAP_Q)
        if pred:
            actual = "p" if c["a"]["y_series"][2][0] > c["b"]["y_series"][2][0] else "q"
            st.markdown(f"Your prediction was **{dict(gates.GATES['m8_predict'].fields[0].options)[pred]}**; the trace gives y₃(P) = {c['a']['y_series'][2][0]:.4f} and y₃(Q) = {c['b']['y_series'][2][0]:.4f} (higher: {actual.upper()}).")
    ui.render_gate("m8_trace", iid, context=ctx, after_pass=after)


def _boundary(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown("Run Q **after** P twice: once with a reset at the boundary and once carrying P's final state.")
        st.plotly_chart(figs.boundary_figure(M.boundary(SC, S.CAP_P, S.CAP_Q, "reset"), M.boundary(SC, S.CAP_P, S.CAP_Q, "carry"), "P then Q: reset versus carry"), key=_k(iid, "b"))
    ui.render_gate("m8_boundary", iid, context=ctx)


def _limits(config: dict, iid: str) -> None:
    ui.render_gate("m8_limit", iid, context=lambda c: st.markdown("A trace shows what a fixed model does; it cannot show more than that."))


def _next(config: dict, iid: str) -> None:
    ui.render_gate("m8_next", iid, context=lambda c: st.markdown("Design one follow-up run about the recurrent weight."))


def _commit(config: dict, iid: str) -> None:
    def after(nb):
        st.success("Notebook committed: " + ("stage **arc3_temporal_context_baseline** reached." if nb.get("current_stage") == J.STAGE_BASELINE else "stage not yet reached - check the list below."), icon="✅")
        ui.table(_check_rows(nb))
        artifact_panel(iid)
    ui.render_gate("m8_commit", iid, context=lambda nb: dossier(nb, iid), after_pass=after)


_VIEWS = {("capstone", "request"): _request, ("capstone", "define"): _define, ("capstone", "predict"): _predict, ("capstone", "trace"): _trace, ("capstone", "boundary"): _boundary,
          ("capstone", "limits"): _limits, ("capstone", "next"): _next, ("capstone", "commit"): _commit}
