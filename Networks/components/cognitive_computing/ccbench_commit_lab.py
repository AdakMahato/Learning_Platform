"""Lab bench component `ccbench_commit_lab` (view `commit`): the commit step of the lab bench record (stage CC15-M8-B2).

The page shows what the saved lab bench record holds - the eight checks and, for every lab, how its result was produced (the learner's own self-reported run, the maintainer's reference result, or computed in the app
from fixed teaching data) - all recomputed from the stored evidence, never read from a flag. The commit questions are answered from that record; the gate (`ccbench_arc.BenchGateSet._commit_results`) recomputes
their keys from the same validated evidence. Export and import of the record are offered here; an imported record is previewed and recomputed before it replaces anything."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.cognitive_computing import ccbench_arc as BA
from components.cognitive_computing.ccbench_common import make_lab

STATUS = {True: "✓ complete", False: "✗ not yet"}


def _record_table(ctx) -> None:
    api = ctx.api
    jr = api.state.get_journal()
    checks = api.journal.core_checks(jr)
    st.markdown("##### What your saved lab bench record holds")
    rows = [{"check": name, "status": STATUS[ok], "labs behind it": ", ".join(BA.LAB_NAMES.get(g, g) for g in api.spec.groups[i])} for i, (name, ok) in enumerate(checks.items())]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    open_checks = [name for name, ok in checks.items() if not ok]
    if open_checks:
        st.warning("These checks are still open, so the bench cannot be committed yet: " + "; ".join(open_checks) + ". Finish the stages that record them (each is a stage with a 'lab bench' notice in its mission), then come back.")
    prov = BA.evidence_provenance(jr)
    P = lambda g: api.journal.gate_passed(jr, g)  # noqa: E731
    table = []
    for gid in ("snn_evaluate", "snn_tune", "lmu_judge", "spa_judge", "spatime_judge", "edge_judge"):
        if not P(gid):
            basis = "not recorded yet"
        elif prov[gid]["own"]:
            basis = "your own run (self-reported; the course cannot verify it)"
        else:
            basis = "the maintainer's reference result (interpretation credit only)"
        table.append({"lab": BA.LAB_NAMES[gid], "recorded": "yes" if P(gid) else "no", "how it was produced": basis})
    for gid in BA.FIXED_GATES:
        table.append({"lab": BA.LAB_NAMES[gid], "recorded": "yes" if P(gid) else "no", "how it was produced": "computed in the app from fixed teaching data" if P(gid) else "not recorded yet"})
    st.markdown("##### How each result was produced")
    st.dataframe(pd.DataFrame(table), hide_index=True)
    st.caption("Reference results can be committed, and the record keeps the difference: analysing a maintainer's run earns interpretation credit, never credit for having run the model or the benchmark. "
               "Nothing here can authenticate that a run happened on your machine.")
    ctx.api.state.observe(ctx.iid, "open_checks", len(open_checks))


def v_commit(ctx) -> None:
    _record_table(ctx)
    jr = ctx.api.state.get_journal()
    if ctx.api.journal.gate_passed(jr, BA.COMMIT):
        st.success("The lab bench record is committed: every check passes and the commit questions are answered from your own evidence.")
    ctx.api.base.artifact_panel(ctx.iid, "cc_lab_bench_labbook.json")


VIEWS = {"commit": v_commit}
render, is_complete = make_lab(VIEWS)
