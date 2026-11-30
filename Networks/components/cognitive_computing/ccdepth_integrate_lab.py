"""Panel of the depth stage CC16-M8-D1 (view `integrate`): see what the saved depth record holds, run the course's analytics tools on five workloads with numbers from their own engines, and commit the record by choosing tools for stated constraints."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.cognitive_computing import ccdepth_integrate as I
from components.cognitive_computing.ccdepth_arc import COMMIT

STATUS = {True: "✓ complete", False: "✗ not yet"}


def _record(ctx) -> None:
    api = ctx.api
    jr = api.state.get_journal()
    checks = api.journal.core_checks(jr)
    st.markdown("##### What your saved depth record holds")
    st.dataframe(pd.DataFrame([{"topic": name, "status": STATUS[ok]} for name, ok in checks.items()]), hide_index=True)
    open_checks = [n for n, ok in checks.items() if not ok]
    if open_checks:
        st.warning("These topics are still open, so the record cannot be committed yet: " + "; ".join(open_checks) + ". Finish the stage that records each (they carry a 'depth' notice in their missions), then come back.")
    ctx.api.state.observe(ctx.iid, "open_checks", len(open_checks))


def panel(ctx) -> None:
    _record(ctx)
    st.markdown("##### Five workloads, two candidate tools each (numbers from the course's engines)")
    c1, c2, c3 = st.columns(3)
    with c1:
        window = int(ctx.slider("window", "Detector window (readings)", 4, 10, 6, 1))
    with c2:
        horizon = int(ctx.radio("horizon", "Forecast horizon", [1, 6], horizontal=True, format_func=lambda h: f"{h} step{'s' if h > 1 else ''} ahead"))
    with c3:
        budget = int(ctx.slider("budget", "Compute budget (units)", 0, 65, I.BUDGET, 1))
    s = I.spikes(window)
    st.markdown(f"**1. Spike detection** (3 true spikes in a stream of {len(I.M15.BASE)} readings; window {window})")
    st.table(pd.DataFrame([{"tool": I.TOOLS[k], "spikes found (of 3)": v["found"], "false alarms": v["false_alarms"], "readings flagged": ", ".join(map(str, v["flagged"])) or "none"} for k, v in s.items()]))
    f = I.forecasts(horizon)
    st.markdown(f"**2. Forecast {horizon} step{'s' if horizon > 1 else ''} ahead** (mean absolute error on a fixed series; lower is better)")
    st.table(pd.DataFrame([{"tool": I.TOOLS[k], "mean absolute error": f"{v:.4f}"} for k, v in f.items()]))
    im = I.images()
    st.markdown("**3. Lamp panel on an edge camera** (2 operations per pixel allowed; errors on the lamp tuning images)")
    st.table(pd.DataFrame([{"tool": I.TOOLS[k], "errors on tuning images": v["errors"], "operations per pixel": v["cost"], "within the budget": "yes" if v["within_budget"] else "no"} for k, v in im.items()]))
    m = I.modules(budget)
    st.markdown(f"**4. Evidence modules within a budget of {budget} units** (the best subset by the Arc 15 fusion gain)")
    st.table(pd.DataFrame([{"modules chosen": " + ".join(m["modules"]) or "none", "cost": m["cost"], "gain (log-odds)": f"{m['gain']:.3f}"}]))
    st.caption("Each row is computed by the engine of the stage where you operated that tool, on that stage's fixed teaching data. No tool is best in general: the forecast tools swap places with the horizon, and the detectors depend on the window.")
    if ctx.api.journal.gate_passed(ctx.api.state.get_journal(), COMMIT):
        st.success("The depth record is committed: every topic is recorded and the integration questions are answered from the engines' numbers.")
    ctx.api.base.artifact_panel(ctx.iid, "cc_depth_labbook.json")
