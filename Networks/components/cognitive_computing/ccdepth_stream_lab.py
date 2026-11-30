"""Panel of the depth stage CC15-M1-D1 (view `stream`): one analytics task done in a single batch and in chunks, with memory and work counters and an agreement check."""

from __future__ import annotations


import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_stream as S


def _fmt(x: float) -> str:
    return f"{x:.3e}" if x != 0 and (abs(x) < 1e-3 or abs(x) >= 1e6) else f"{x:.6g}"


def _error_chart(chunk: int) -> go.Figure:
    labels = [f"{o:,}" for o in S.OFFSETS]
    stable = [max(S.compare(chunk, o)["agree"]["variance_rel"], 1e-17) for o in S.OFFSETS]
    naive = [max(S.compare(chunk, o)["agree"]["naive_variance_rel"], 1e-17) for o in S.OFFSETS]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=stable, name="chunked, stable merge", marker=dict(color="#1f77b4", pattern=dict(shape="/"))))
    fig.add_trace(go.Bar(x=labels, y=naive, name="one pass, sum of squares", marker=dict(color="#d62728", pattern=dict(shape="x"))))
    fig.update_layout(title="Relative error of the variance against the in-memory batch value, by size of the typical reading", xaxis_title="typical reading (offset added to every reading)",
                      yaxis_title="relative error (log scale)", yaxis_type="log", barmode="group", height=300, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.35))
    return fig


def panel(ctx) -> None:
    st.markdown(f"##### The data: {S.N_ROWS:,} synthetic sensor rows from {S.SENSORS} sensors")
    st.markdown("Each row is a sensor number and a reading in thousandths of a unit; about 1 row in 330 is an anomaly (more than 40 units above the typical reading). The rows are generated in a fixed order, so every run sees the same data.")
    c1, c2 = st.columns(2)
    with c1:
        chunk = int(ctx.select("chunk", "Chunk size (rows read at a time)", list(S.CHUNKS), index=S.CHUNKS.index(2_000), format_func=lambda c: f"{c:,} rows"))
    with c2:
        offset = int(ctx.select("offset", "Typical reading (offset added to every reading)", list(S.OFFSETS), index=0, format_func=lambda o: f"{o:,}"))
    cmp_ = S.compare(chunk, offset)
    b, s = cmp_["batch"], cmp_["stream"]
    st.markdown("##### Memory and work counters (exact counts, not timings)")
    st.table(pd.DataFrame([{"approach": "in memory, two passes", **{k: f"{v:,}" for k, v in b["counters"].items()}}, {"approach": f"chunks of {chunk:,}", **{k: f"{v:,}" for k, v in s["counters"].items()}}]).rename(
        columns={"peak_rows_held": "rows held at once", "passes": "passes over the data", "row_visits": "row visits", "merges": "chunk merges", "chunks": "chunks"}))
    st.markdown(f"The chunked approach holds **{S.ratio_held(chunk):g} times fewer rows** at once and visits the same number of rows.")
    st.markdown("##### Do the answers agree?")
    a = cmp_["agree"]
    rows = [("rows counted", f"{b['n']:,}", f"{s['n']:,}", "exact" if b["n"] == s["n"] else "DIFFERENT"),
            ("anomalies counted", f"{b['anomalies']:,}", f"{s['anomalies']:,}", "exact" if b["anomalies"] == s["anomalies"] else "DIFFERENT"),
            ("per-sensor counts", "all " + f"{b['sensor_count'][0]:,}", "all " + f"{s['sensor_count'][0]:,}", "exact" if a["count_exact"] else "DIFFERENT"),
            ("mean reading", _fmt(b["mean"]), _fmt(s["mean"]), f"relative difference {a['mean_rel']:.1e}"),
            ("variance (stable merge)", _fmt(b["variance"]), _fmt(s["variance"]), f"relative difference {a['variance_rel']:.1e}"),
            ("variance (one pass, sum of squares)", _fmt(b["variance"]), _fmt(cmp_["naive_variance"]), f"relative difference {a['naive_variance_rel']:.1e}" + ("  - WRONG" if a["naive_variance_rel"] > 1e-6 else ""))]
    st.table(pd.DataFrame(rows, columns=["statistic", "in memory", "chunked / one pass", "agreement"]))
    if a["naive_variance_rel"] > 1e-6:
        st.warning("The one-pass sum-of-squares variance has lost its accuracy: it subtracts two huge, almost equal numbers.")
    else:
        st.success("All three variances agree to rounding at this offset. Try a larger typical reading.")
    ctx.chart(_error_chart(chunk), "error")
    st.markdown("##### The stable chunk merge")
    st.markdown("Each chunk gives a count n, a mean m and a sum of squared deviations M2. Two summaries (nA, mA, M2A) and (nB, mB, M2B) merge into n = nA + nB, mean = mA + (mB − mA) nB / n, "
                "M2 = M2A + M2B + (mB − mA)² nA nB / n. The variance is M2 / (n − 1). No large sum of squares is ever formed, which is why it stays accurate.")
    st.caption("A teaching-scale demonstration of the method: synthetic rows in one Python process. Counters are rows and visits, not bytes or seconds; this is not a distributed platform and says nothing about disk, network, failures or throughput at production scale.")
