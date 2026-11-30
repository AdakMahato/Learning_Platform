"""Panel of the depth stage CC16-M6-D1 (view `estimate`): estimate the confidence of question-answering candidates with a transparent logistic model, check its calibration and choose an abstention threshold. Test candidates appear only after the gate is passed."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_qa as Q
from components.cognitive_computing.ccdepth_lab import passed

TAUS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)


def _fmt(v: float | None, d: int = 3) -> str:
    return "-" if v is None else f"{v:.{d}f}"


def _reliability(cal: list[dict], title: str) -> go.Figure:
    pts = [c for c in cal if c["n"]]
    fig = go.Figure(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color="#999999", dash="dash"), name="perfect calibration"))
    fig.add_trace(go.Scatter(x=[c["mean_confidence"] for c in pts], y=[c["observed_correct"] for c in pts], mode="lines+markers", name="observed", marker=dict(size=[8 + c["n"] ** 0.5 * 2 for c in pts], symbol="diamond", color="#1f77b4"),
                             text=[f"n = {c['n']}" for c in pts], hoverinfo="text+x+y"))
    fig.update_layout(title=title, xaxis_title="mean confidence in the bin", yaxis_title="share actually correct", xaxis=dict(range=[0, 1]), yaxis=dict(range=[0, 1]), height=300,
                      margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def _cal_table(cal: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"confidence bin": c["bin"], "candidates": c["n"], "mean confidence": _fmt(c["mean_confidence"]), "share actually correct": _fmt(c["observed_correct"])} for c in cal])


def panel(ctx) -> None:
    fit_rows = Q.candidates("fit")
    st.markdown("##### The candidates (synthetic)")
    st.markdown("Each candidate answer has five numbers and a label saying whether it was right. 400 candidates are for fitting, 200 for validation (choosing a model and a threshold) and 200 are kept back until you pass the evidence below.")
    st.table(pd.DataFrame([{**{Q.LABEL[f].split(" (")[0]: r[f] for f in Q.FEATURES}, "right?": "yes" if r["correct"] else "no"} for r in fit_rows[:6]]))
    st.markdown("##### The reference model (all five numbers, penalty 1)")
    ref = Q.reference_model()
    st.markdown("Confidence = 1 / (1 + e^(−z)), with z = intercept + Σ weight × value. Estimated weights:")
    st.table(pd.DataFrame([{"term": "intercept", "weight": _fmt(ref["b"], 4)}] + [{"term": Q.LABEL[f].split(" (")[0], "weight": _fmt(ref["weights"][f], 4)} for f in ref["features"]]))
    ex = Q.example_candidate()
    st.markdown("Example candidate: " + ", ".join(f"{Q.LABEL[f].split(' (')[0]} = {ex[f]}" for f in Q.FEATURES) + ". Work out its z and its confidence with the scratch calculator below.")
    st.markdown("##### Reference model on the validation candidates")
    conf = [Q.confidence(ref, r) for r in Q.candidates("validation")]
    rows = Q.candidates("validation")
    sweep = []
    for t in TAUS:
        a = Q.abstention(conf, rows, t)
        sweep.append({"answer only if confidence is at least": t, "answered": a["answered"], "share of all candidates": _fmt(a["coverage"]), "share of answered that are right": _fmt(a["precision"])})
    st.table(pd.DataFrame(sweep))
    st.markdown("##### Which numbers does the model need?")
    sub = Q.subset_table()
    st.table(pd.DataFrame([{"numbers used": Q.SUBSET_TEXT[k], "Brier score on fitting candidates": _fmt(v["fit_brier"], 4), "Brier score on validation candidates": _fmt(v["val_brier"], 4)} for k, v in sub.items()]))
    st.caption("Brier score = mean of (confidence − 1 if right, 0 if wrong)², lower is better; always answering with the base rate scores about 0.19.")
    st.markdown("##### Build your own model")
    c1, c2 = st.columns(2)
    with c1:
        feats = tuple(ctx.multiselect("feats", "Numbers the model may use", list(Q.FEATURES), default=["retrieval"], format_func=lambda f: Q.LABEL[f]))
    with c2:
        l2 = float(ctx.select("l2", "Penalty on large weights", list(Q.L2_CHOICES), index=Q.L2_CHOICES.index(1.0)))
    tau = float(ctx.slider("tau", "Answer only if confidence is at least", 0.50, 0.95, Q.TAU_EXAMPLE, 0.01))
    if not feats:
        st.warning("Choose at least one number for the model to use.")
    else:
        mine = Q.fit(feats, l2)
        v = Q.evaluate(mine, "validation", tau)
        base = Q.raw_baseline("validation")
        st.table(pd.DataFrame([{"term": "intercept", "weight": _fmt(mine["b"], 4)}] + [{"term": Q.LABEL[f].split(" (")[0], "weight": _fmt(mine["weights"][f], 4)} for f in feats]))
        st.markdown(f"Validation Brier score **{v['brier']:.4f}** (the raw retrieval score used as a probability scores {base['brier']:.4f}). At confidence ≥ {tau:.2f} it answers {v['abstain']['answered']} of {v['n']} candidates "
                    f"(coverage {_fmt(v['abstain']['coverage'])}) and {_fmt(v['abstain']['precision'])} of those are right.")
        ctx.chart(_reliability(v["calibration"], "Reliability on validation candidates: does 'about 70 percent sure' mean right about 70 percent of the time?"), "rel")
        st.table(_cal_table(v["calibration"]))
        if passed(ctx):
            t = Q.evaluate(mine, "test", tau)
            st.markdown("##### The kept-back test candidates (scored once, with your model and threshold)")
            st.markdown(f"Brier score **{t['brier']:.4f}**; at confidence ≥ {tau:.2f} it answers {t['abstain']['answered']} of {t['n']} (coverage {_fmt(t['abstain']['coverage'])}) and {_fmt(t['abstain']['precision'])} of those are right. "
                        "Changing the model or threshold and looking again would turn these candidates into tuning data.")
            st.table(_cal_table(t["calibration"]))
        else:
            st.info("The test candidates are not shown, and are not used in any question, until you pass the evidence below.")
    st.caption("A local teaching model on synthetic candidates drawn from a known rule. It is not the IBM Watson service and makes no claim to reproduce any internal Watson estimator; a confidence estimated here says how often candidates like these were right, not that a particular answer is.")
