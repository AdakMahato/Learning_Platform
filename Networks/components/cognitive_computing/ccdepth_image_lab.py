"""Panel of the depth stage CC15-M6-D1 (view `image`): design an extraction pipeline for each of two applications, judge it on the tuning images, and (after the gate is passed) on separate held-out images."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_image as I
from components.cognitive_computing.ccdepth_lab import passed


def _fmt(v: float | None) -> str:
    return "-" if v is None else f"{v:.2f}"


def _figure(fx: dict, res: dict) -> go.Figure:
    img = fx["image"]
    fig = go.Figure(go.Heatmap(z=img.tolist(), colorscale="Greys", showscale=False, hoverinfo="z"))
    tr = fx["truth"]
    fig.add_trace(go.Scatter(x=[c for _, c in tr], y=[r for r, _ in tr], mode="markers", marker=dict(symbol="circle-open", size=16, line=dict(color="#d62728", width=3)), name="true spot"))
    kept = res["dets"]
    fig.add_trace(go.Scatter(x=[d["centroid"][1] for d in kept], y=[d["centroid"][0] for d in kept], mode="markers", name="region found",
                             marker=dict(symbol="square", size=8, color="#1f77b4", line=dict(color="white", width=1))))
    fig.update_yaxes(autorange="reversed", visible=False)
    fig.update_xaxes(visible=False)
    fig.update_layout(title=f"{fx['id']}: {res['tp']} found, {res['fp']} false, {res['fn']} missed", height=250, margin=dict(l=5, r=5, t=40, b=5), legend=dict(orientation="h", y=-0.1))
    return fig


def _read(ctx, app: str) -> dict:
    """The pipeline currently set for an application, read from the widget state (defaults when its widgets have not been drawn yet)."""
    g = st.session_state.get
    pre = g(ctx.k(f"{app}_pre"), "raw")
    mn = g(ctx.k(f"{app}_min"), 4)
    return I.validate({"pre": pre, "polarity": g(ctx.k(f"{app}_pol"), "bright"), "thr": g(ctx.k(f"{app}_{pre}_thr"), 128 if pre == "raw" else 25), "min_area": mn, "max_area": max(g(ctx.k(f"{app}_max"), 400), mn)})


def _controls(ctx, app: str) -> dict:
    c1, c2 = st.columns(2)
    with c1:
        pre = ctx.radio(f"{app}_pre", "Preprocessing", list(I.PRE), horizontal=True, format_func=lambda v: "none (raw pixels)" if v == "raw" else "subtract the local background")
    with c2:
        ctx.radio(f"{app}_pol", "Objects are", list(I.POLARITY), horizontal=True, format_func=lambda v: f"{v}er than their surroundings")
    hi = 255 if pre == "raw" else 120
    ctx.slider(f"{app}_{pre}_thr", "Threshold" + (" (grey level)" if pre == "raw" else " (contrast from the local mean)"), 0, hi, 128 if pre == "raw" else 25, 1)
    c3, c4 = st.columns(2)
    with c3:
        ctx.slider(f"{app}_min", "Smallest region kept (pixels)", 1, 30, 4, 1)
    with c4:
        ctx.slider(f"{app}_max", "Largest region kept (pixels)", 30, 1024, 400, 10)
    return _read(ctx, app)


def _show(app: str, which: str, p: dict, title: str) -> dict:
    res = I.evaluate(app, which, p)
    st.markdown(f"**{title}:** {res['tp']} found, {res['fp']} false, {res['fn']} missed - precision {_fmt(res['precision'])}, recall {_fmt(res['recall'])}.")
    st.table(pd.DataFrame([{"image": r["id"], "true spots": r["tp"] + r["fn"], "found": r["tp"], "false regions": r["fp"], "missed": r["fn"]} for r in res["per_image"]]))
    fails = [(r["id"], f"missed spot at {s}", why) for r in res["per_image"] for s, why in r["fn_reasons"]] + [(r["id"], f"false region at ({c[0]:.1f}, {c[1]:.1f}), area {a}", why) for r in res["per_image"] for c, a, why in r["fp_reasons"]]
    if fails:
        with st.expander(f"The {len(fails)} error(s) and what caused each", expanded=False):
            st.table(pd.DataFrame(fails, columns=["image", "error", "likely cause"]))
    return res


def panel(ctx) -> None:
    app = ctx.radio("app", "Application", list(I.APPS), horizontal=True, format_func=lambda a: f"{a}: {I.APPS[a]['name']}")
    info = I.APPS[app]
    st.markdown(f"**Constraint:** {info['device']}. Subtracting the local background costs {I.COST['background']} operations per pixel; raw pixels cost {I.COST['raw']}.")
    p = _controls(ctx, app)
    st.markdown(f"This pipeline costs **{I.COST[p['pre']]}** operation(s) per pixel: " + ("within" if I.COST[p["pre"]] <= info["budget"] else "**over**") + f" the budget of {info['budget']}.")
    res = _show(app, "tune", p, f"Tuning images of application {app}")
    with st.expander("Look at the tuning images (red ring = true spot, square = region found)", expanded=False):
        cols = st.columns(len(res["per_image"]))
        for col, fx, r in zip(cols, I.fixtures(app, "tune"), res["per_image"]):
            with col:
                ctx.chart(_figure(fx, r), f"fig_{app}_{fx['id']}")
    st.markdown("##### Four named pipelines on the tuning images")
    rows = []
    for k, q in I.NAMED.items():
        ea, eb = I.evaluate("A", "tune", q), I.evaluate("B", "tune", q)
        rows.append({"pipeline": I.NAME_TEXT[k], "lamp panel (found / false / missed)": f"{ea['tp']} / {ea['fp']} / {ea['fn']}", "corrosion (found / false / missed)": f"{eb['tp']} / {eb['fp']} / {eb['fn']}", "operations per pixel": I.COST[q["pre"]]})
    st.table(pd.DataFrame(rows))
    st.markdown("##### Held-out images")
    if not passed(ctx):
        st.info("The held-out images of both applications are scored once, with the settings you leave in each application, after you pass the evidence below. Until then they are not shown and play no part in the questions.")
    else:
        st.markdown("Scored now with the pipeline you last set for each application. They were not used to design anything; changing a setting now and looking again would turn them into tuning images.")
        for a in I.APPS:
            q = _read(ctx, a)
            _show(a, "heldout", q, f"Application {a} ({q['pre']}, {q['polarity']}, threshold {q['thr']}, regions {q['min_area']}-{q['max_area']} pixels)")
    st.caption("Rule-based pipelines on a few synthetic images per application: they show that polarity, lighting and area limits matter, not how a method performs on real photographs, other defects or other cameras. No learned vision model is used.")
