"""Arc 1 handover lab (Mission 8): the neural-model-card capstone. Every view is a validated gate; the card preview and dossier are built
from the learner's own recorded evidence, and every completion check shown is recomputed from that evidence on each render.

Export/import covers ONLY the Arc 1 card (key cc1_feedforward_model_card). The ordinary mission-progress backup does not include it.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc1_ffn_card as card_mod
from components.cognitive_computing import cc1_ffn_figures as figs
from components.cognitive_computing import cc1_ffn_gates as gates
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_state as state
from components.cognitive_computing import cc1_ui as ui

MODES = ("model_card",)
NET = m.CANONICAL
X3, XR = (0.35, 0.9), (0.15, 0.7)


def is_complete(instance_id: str) -> bool:
    return state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    iid, view = config.get("instance_id", "default"), config.get("view")
    ui.setup(config)
    fn = _VIEWS.get(view)
    if fn is None:
        st.error(f"Unknown cc1_handover_lab view: {view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


# --- card preview / dossier ------------------------------------------------------------------------------------------------------------------------------

def card_summary(card: dict, show_source: bool = True) -> list[dict]:
    mdl = card["model"]
    rows = [{"item": "model", "value": f"{mdl['model_id']}: {' – '.join(str(n) for n in mdl['architecture'])} (inputs – hidden – output)"},
            {"item": "features", "value": ", ".join(mdl["feature_names"]) + " (synthetic, normalised to [0, 1])"},
            {"item": "activations", "value": f"hidden: {mdl['hidden_activation']}; output: {mdl['output_activation']}"},
            {"item": "label convention", "value": f"demo class 1 iff score ≥ {mdl['decision_threshold']:g} (a stated convention, not a policy)"}]
    if show_source:
        rows.append({"item": "parameter source", "value": f"{mdl['parameter_source']} - set by hand for teaching; not trained, not calibrated"})
    return rows


def _trace_rows(point: tuple[float, float]) -> list[dict]:
    t = m.forward(NET, point)
    return [{"quantity": "input x", "value": str(point)}, {"quantity": "hidden z⁽¹⁾", "value": str(tuple(round(v, 4) for v in t["layers"][0]["z"]))},
            {"quantity": "hidden a⁽¹⁾", "value": str(tuple(round(v, 4) for v in t["layers"][0]["a"]))}, {"quantity": "output z⁽²⁾", "value": f"{t['output_z']:.4f}"},
            {"quantity": "pattern score s", "value": f"{t['score']:.4f}"}, {"quantity": "demo label", "value": str(t["label"])}]


def _check_rows(card: dict) -> list[dict]:
    return [{"check": name, "status": "✅ validated" if ok else "⬜ not yet"} for name, ok in card_mod.arc_checks(card).items()]


def render_card_preview(card: dict, show_source: bool = True) -> None:
    st.markdown("##### Model card preview")
    ui.table(card_summary(card, show_source))
    st.markdown("**Canonical forward pass (recomputed):**")
    ui.table(_trace_rows(m.CANONICAL_POINTS["FFN-P1"]))
    exps = card.get("experiments") or []
    if exps:
        e = exps[-1]
        st.markdown(f"**Experiment:** `{e['parameter']}` → {e['value']:g}; " + "; ".join(f"{r['input'][-2:]}: {r['before']:.4f} → {r['after']:.4f}" for r in e["results"]))
    else:
        st.markdown("**Experiment:** none recorded yet.")
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(_check_rows(card))


def _stored_vs_recomputed() -> None:
    c = st.columns(2)
    c[0].markdown("**Stored in the card**\n\n- the canonical parameters\n- your validated answers\n- experiment inputs\n- format version")
    c[1].markdown("**Recomputed on load - never stored**\n\n- traces, scores and labels\n- every figure\n- before/after results\n- every completion check")


def dossier(card: dict) -> None:
    st.markdown("##### Handover dossier")
    mdl = card["model"]
    st.markdown(f"**Architecture.** {' – '.join(str(n) for n in mdl['architecture'])}; hidden {mdl['hidden_activation']}, output {mdl['output_activation']}; features: {', '.join(mdl['feature_names'])}.")
    st.markdown(f"**Parameter source.** `{mdl['parameter_source']}` - assigned by hand for this teaching example; not learned from data.")
    ui.table(_trace_rows(m.CANONICAL_POINTS["FFN-P1"]))
    exps = card.get("experiments") or []
    st.markdown("**Controlled experiment.** " + (f"`{exps[-1]['parameter']}` set to {exps[-1]['value']:g}; observation: {exps[-1]['observation'].replace('_', ' ')}." if exps else "none recorded."))
    x = card.get("xor_evidence", {})
    st.markdown(f"**XOR evidence.** Four rows checked: {'yes' if x.get('four_rows_checked') else 'no'}. Single-unit limitation explained: {'yes' if x.get('linear_limitation_explained') else 'no'}. "
                "The nonlinear network is a hand-specified construction showing representational ability, not training.")
    it = card.get("interpretation", {})
    labels = dict(gates._LIMITS)
    st.markdown("**Limitations.** " + ("; ".join(labels.get(k, k) for k in it.get("limitations", [])) or "not yet recorded") + ".")
    st.markdown(f"**Calibration.** The score is not a calibrated probability (recorded: {it.get('score_is_calibrated_probability')}).")
    nxt = dict(gates._NEXT).get(it.get("next_experiment"), "not yet recorded")
    st.markdown(f"**Next experiment.** {nxt}.")
    st.markdown("**Checks.**")
    ui.table(_check_rows(card))


# --- artifact transfer --------------------------------------------------------------------------------------------------------------------------------------------

def artifact_panel(iid: str) -> None:
    st.markdown("##### Export / import the Arc 1 model card")
    st.caption(state.persistence_note())
    st.download_button("Export model card (JSON)", data=card_mod.export_json(state.get_card()), file_name="cc1_feedforward_model_card.json",
                       mime="application/json", key=_k(iid, "xfer_export"))
    up = st.file_uploader("Import a model card (JSON, up to 200 KB)", type=["json"], key=_k(iid, "xfer_upload"))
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
            st.info(f"Preview: {p['gates_validated']} of {p['gates_total']} gates validated, {p['experiments']} experiment(s), {p['checks_passed']} of {p['checks_total']} checks pass "
                    "(all recomputed from the file's evidence - a 'validated' flag in a file is ignored). Confirming replaces your current card.")
            c = st.columns(2)
            if c[0].button("Confirm import", key=_k(iid, "xfer_confirm")):
                state.confirm_import()
                st.rerun()
            if c[1].button("Cancel", key=_k(iid, "xfer_cancel")):
                state.cancel_import()
                st.rerun()


# --- views ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _architecture(config: dict, iid: str) -> None:
    ui.render_gate("m8_arch", iid, context=lambda card: (ui.table(card_summary(card, show_source=False)), ui.table(figs.shape_tiles())))


def _predict_run(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown(f"Held-back input **x = {X3}** - not one of the worked examples.")
        st.plotly_chart(figs.network_figure(NET, m.forward(NET, X3), known=()), key=_k(iid, "fig"))

    def after(card):
        st.plotly_chart(figs.network_figure(NET, m.forward(NET, X3), title="Executed trace for the held-back input"), key=_k(iid, "fig2"))
        ui.table(_trace_rows(X3))
        st.caption("Compare the trace with your prediction. Differences are about arithmetic and parameters - they say nothing about physical truth.")
    ui.render_gate("m8_predict", iid, context=ctx, after_pass=after)


def _numeric(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown(f"Reference input **x = {XR}**.")
        st.plotly_chart(figs.network_figure(NET, m.forward(NET, XR), known=()), key=_k(iid, "fig"))
    ui.render_gate("m8_numeric", iid, context=ctx)


def _perturb(config: dict, iid: str) -> None:
    def ctx(card):
        st.markdown("Baseline values for the same input (you computed them in the previous step):")
        st.plotly_chart(figs.network_figure(NET, m.forward(NET, XR), highlight_unit=(1, 0)), key=_k(iid, "fig"))

    def after(card):
        net2 = m.set_parameter(NET, "b1[1]", -0.3)
        ui.table(figs.comparison_rows(m.forward(NET, XR), m.forward(net2, XR)))
    ui.render_gate("m8_perturb", iid, context=ctx, after_pass=after)


def _claims(config: dict, iid: str) -> None:
    ui.render_gate("m8_claims", iid, context=lambda card: ui.table(_trace_rows(m.CANONICAL_POINTS["FFN-P1"])))


def _limits(config: dict, iid: str) -> None:
    ui.render_gate("m8_limits", iid)


def _save(config: dict, iid: str) -> None:
    def ctx(card):
        render_card_preview(card)
        _stored_vs_recomputed()

    def after(card):
        st.caption(state.persistence_note())
    ui.render_gate("m8_save", iid, context=ctx, after_pass=after)


def _dossier(config: dict, iid: str) -> None:
    ui.render_gate("m8_dossier", iid, context=lambda card: dossier(card), after_pass=lambda card: artifact_panel(iid))


_VIEWS = {"architecture": _architecture, "predict_run": _predict_run, "numeric": _numeric, "perturb": _perturb, "claims": _claims,
          "limits": _limits, "save": _save, "dossier": _dossier}
