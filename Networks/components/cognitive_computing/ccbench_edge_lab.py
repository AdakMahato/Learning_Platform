"""Lab bench component `ccbench_edge_lab` (view `latency`): the measured-latency laboratory of CC15-M8 (stage CC15-M8-B1).

The Streamlit process does NOT time anything and never pretends that its own speed is the learner's device: the benchmark is `labs/edge_ai/latency_benchmark.py`, run by the learner on the machine of their
choice (or analysed from the maintainer's reference result). This page explains what is timed, lets the learner explore the model facts and a timing-summary workbench on a FIXED hypothetical scenario, validates
the result file, and hands its evidence to the gate through a hidden field. The learner's measured latencies, the Pareto plots and the run-to-run variation are shown only after the gate has been passed."""

from __future__ import annotations

import math
import pathlib

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccbench_edge as E
from components.cognitive_computing.ccbench_common import make_lab_hidden

REFERENCE_PATH = pathlib.Path(__file__).resolve().parents[2] / "labs" / "edge_ai" / "reference" / "latency_reference.json"
SYMBOL = {"dense_numpy_f64": "circle", "zeroed_numpy_f64": "circle-open", "dense_python_f64": "square", "quant_python_int8": "diamond", "sparse_python_f64": "triangle-up"}
DASH = {"dense_numpy_f64": "solid", "zeroed_numpy_f64": "dash", "dense_python_f64": "dot", "quant_python_int8": "dashdot", "sparse_python_f64": "longdash"}
COLOR = {"dense_numpy_f64": "#1f77b4", "zeroed_numpy_f64": "#17becf", "dense_python_f64": "#7f7f7f", "quant_python_int8": "#d62728", "sparse_python_f64": "#2ca02c"}
RUN_STEPS = """# 1. Any Python 3.10+ with NumPy (the course's own environment is fine; nothing to install):
python labs/edge_ai/latency_benchmark.py --out latency_result.json

# 2. Optional: more or fewer recorded blocks (10 to 30) or warm-up blocks (1 to 20):
python labs/edge_ai/latency_benchmark.py --out latency_result.json --blocks 30 --warmup 5

# 3. On an edge device, declare it (a label you choose; the course cannot verify it):
python labs/edge_ai/latency_benchmark.py --out latency_result.json --target edge --target-label "Raspberry Pi 4"

# 4. Paste the contents of latency_result.json below (or upload the file)."""


def _facts_table() -> pd.DataFrame:
    rows = []
    for v in E.VARIANTS:
        f, fid = E.facts(v), E.fidelity(v)
        rows.append({"implementation": E.VARIANT_TEXT[v], "stored bytes": f["size_bytes"], "non-zero weights (of 16)": E.nonzero_weights(v), "multiply-adds per example": f["macs_per_example"],
                     "largest output difference from dense 64-bit": round(fid["max_abs_error"], 5), "mean squared error against the target": round(fid["mse_vs_target"], 6)})
    return pd.DataFrame(rows)


def _explain(ctx) -> None:
    st.markdown("##### What is timed, and what is not")
    st.markdown(f"One **block** = one call that evaluates the same {E.N_EXAMPLES} inputs. The script reads the clock with `time.perf_counter_ns()` before and after the call; only the difference means anything. "
                "Warm-up blocks run first and are not recorded; the recorded blocks rotate the order of the five implementations; nothing but the call is inside the timed region (no imports, no training, no printing, no file access). "
                "**Per-example latency** in this lab is always the *average* derived from a block (median block time / 256), never a measured single-request time, and **p95** is the 95th percentile of block times, not of single requests.")
    st.markdown("##### The five implementations: what they store, do and get wrong (computed here, not measured)")
    st.dataframe(_facts_table(), hide_index=True)
    st.caption("Stored bytes count the numbers that must be kept: weights at their width, one 8-byte scale per 8-bit tensor, biases as 8-byte floats. A smaller file or fewer multiply-adds is not by itself a faster program - "
               "the timings decide, and they depend on the machine. Fewer stored numbers can also cost accuracy: see the last two columns.")


def _prune_explorer(ctx) -> None:
    st.markdown("##### Pruning explorer: what a loop that really skips pruned weights still has to do")
    k = int(ctx.slider("prune", "Weights set to zero (smallest magnitudes first)", 0, 16, 4, 1))
    r = E.prune_k(k)
    c = st.columns(4)
    c[0].metric("Non-zero weights", r["nonzero"])
    c[1].metric("Hidden units still evaluated", r["units_evaluated"])
    c[2].metric("Multiply-adds per example", r["macs"])
    c[3].metric("Largest output change", f"{r['max_abs_error']:.4f}")
    st.caption("A hidden unit is skipped when its input weight or its output weight is zero (a zero input weight leaves a constant that is folded into the output bias once). "
               "Zeros in a dense NumPy array are still multiplied, so the NumPy version with zeroed weights does the same work as the dense one. At 25 % (4 weights) the lab's pruned model still tracks the dense one; beyond 6 the output collapses.")
    ctx.api.state.observe(ctx.iid, "prune_k", k)


def _workbench(ctx) -> None:
    st.markdown("##### Timing-summary workbench (a hypothetical scenario, not a measurement)")
    vals = list(E.SCENARIO_BLOCKS)
    i = int(ctx.select("block", "Block to change", list(range(len(vals))), index=3, format_func=lambda n: f"block {n + 1}"))
    new = int(ctx.number("blockval", "Its time (ns)", 1000, 5_000_000_000, vals[i], 1000))
    vals[i] = new
    med, p95 = E.percentile(vals, 0.5), E.percentile(vals, 0.95)
    mean = sum(vals) / len(vals)
    c = st.columns(4)
    c[0].metric("Median block (us)", f"{med / 1000:.2f}")
    c[1].metric("Mean block (us)", f"{mean / 1000:.2f}")
    c[2].metric("p95 of block times (us)", f"{p95 / 1000:.2f}")
    c[3].metric("Average per example, from the median (ns)", f"{med / E.N_EXAMPLES:.1f}")
    st.markdown(f"**Worked through.** Sorted block times: {', '.join(str(v) for v in sorted(vals))} ns. With n = {len(vals)} blocks the median is the mean of the 4th and 5th: ({sorted(vals)[3]} + {sorted(vals)[4]}) / 2 = **{med:g} ns**. "
                f"The 95th percentile sits at position (n - 1) x 0.95 = {(len(vals) - 1) * 0.95:.2f} of the sorted list (counting from 0), by linear interpolation between neighbours: **{p95:g} ns**. "
                f"Per example: {med:g} / {E.N_EXAMPLES} = **{med / E.N_EXAMPLES:.1f} ns**. Sanity check: the median lies between the smallest and the largest time.")
    st.caption("Make block 4 slower and slower: the median barely moves, the mean follows, and the p95 follows the slow block. That is why the lab reports the median and says what its p95 is a percentile of.")
    ctx.api.state.observe(ctx.iid, "scenario_med", med)


def _source(ctx):
    choice = ctx.radio("source", "Which result do you want to use?", ["My own run (paste or upload the JSON)", "The maintainer's reference result (analysis only; interpretation credit, not credit for running the benchmark)"],
                       horizontal=False)
    if choice.startswith("My own"):
        up = st.file_uploader("Upload latency_result.json", type=["json"], key=ctx.k("upload"))
        pasted = st.text_area("... or paste the contents of latency_result.json here", key=ctx.k("paste"), height=140, max_chars=E.MAX_BYTES)
        if up is not None:
            return up.getvalue(), "Source: uploaded file."
        if pasted.strip():
            return pasted, "Source: pasted text."
        return None, ""
    try:
        return REFERENCE_PATH.read_text(encoding="utf-8"), "Source: the reference result shipped with the course (generated by the script on the maintainer's machine)."
    except OSError:
        st.error("The reference result file is not available in this checkout.")
        return None, ""


def _accepted(ctx):
    raw, note = _source(ctx)
    key = f"{ctx.iid}__evidence"
    if raw is not None:
        res = E.validate_result(raw)
        if res["ok"]:
            lines = E.to_evidence(res["data"])
            back = E.from_evidence(lines)
            if back["ok"]:
                st.session_state[key] = lines
                return back["data"], note
        else:
            st.error("This result was not accepted:")
            for m in res["errors"]:
                st.markdown(f"- {m}")
    stored = ctx.api.journal.gate_answers(ctx.api.state.get_journal(), "edge_judge").get("evidence") if ctx.api.state.is_gate_instance_complete(ctx.iid) else None
    back = E.from_evidence(stored) if stored else None
    if back and back["ok"]:
        st.session_state[key] = stored
        return back["data"], "Showing the accepted result stored when you passed this stage."
    st.session_state[key] = None
    st.info("No result accepted yet. Run the script, then paste or upload its JSON, or choose the reference result.")
    return None


def _host_line(data: dict) -> str:
    e = data["env"]
    label = e["target_label"] if e["target"] == "edge" else "a general host"
    return (f"{e['system']} {e['machine']}, {e['processor']}, {e['cpu_count']} logical CPUs, Python {e['python']}, NumPy {e['numpy']}; run declared as: **{label}** "
            f"({'a label chosen by the runner and not verified by the course' if e['target'] == 'edge' else 'a general-purpose machine, not an edge device'}).")


def _results(ctx, data: dict, note: str) -> None:
    local = data["mode"] == "local_benchmark"
    st.success(f"Result accepted: {'run reported by you (self-reported, not verified by the course)' if local else 'maintainer reference result (analysis only)'}. {note}")
    st.caption(f"{data['blocks']} recorded blocks and {data['warmup']} warm-up blocks per implementation; timer overhead measured by the script: {data['overhead']} ns. Host: " + _host_line(data))
    if not ctx.api.state.is_gate_instance_complete(ctx.iid):
        st.info("The file is well formed, its fixture is the course's, and every summary recomputes from its raw block times. The timings themselves are shown after you answer the questions below, "
                "which use a fixed scenario and the fixed network, not your machine.")
        return
    st.markdown("##### Your result (revealed because you passed the questions)")
    base = next(v for v in data["variants"] if v["id"] == "dense_python_f64")["summary"]["median_ns"]
    rows = []
    for v in data["variants"]:
        s, sp = v["summary"], v["spread"]
        f, fid = E.facts(v["id"]), E.fidelity(v["id"])
        rows.append({"implementation": E.VARIANT_TEXT[v["id"]], "median block (us)": round(s["median_ns"] / 1000, 2), "p95 of block times (us)": round(s["p95_ns"] / 1000, 2), "min to max (us)": f"{s['min_ns'] / 1000:.1f} to {s['max_ns'] / 1000:.1f}",
                     "average per example (ns)": s["per_example_median_ns"], "IQR of blocks (us)": round(sp["iqr_ns"] / 1000, 2), "variation (CV)": f"{sp['cv'] * 100:.1f} %", "times the Python dense median": round(s["median_ns"] / base, 2),
                     "stored bytes": f["size_bytes"], "largest output difference": round(fid["max_abs_error"], 5)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    fig = go.Figure()
    for v in data["variants"]:
        fig.add_scatter(x=[v["summary"]["per_example_median_ns"]], y=[E.facts(v["id"])["size_bytes"]], mode="markers+text", text=[E.SHORT[v["id"]]], textposition="top center", name=E.SHORT[v["id"]],
                        marker=dict(symbol=SYMBOL[v["id"]], size=14, color=COLOR[v["id"]], line=dict(width=2, color="#000000")))
    fig.update_layout(title="Size against measured average latency per example (lower left is better; log scale for latency)", xaxis_title="average latency per example (ns, from the median block)", yaxis_title="stored bytes",
                      xaxis_type="log", yaxis_range=[0, 260], height=360, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "pareto_size")
    fig = go.Figure()
    for v in data["variants"]:
        fig.add_scatter(x=[v["summary"]["per_example_median_ns"]], y=[E.fidelity(v["id"])["max_abs_error"]], mode="markers+text", text=[E.SHORT[v["id"]]], textposition="top center", name=E.SHORT[v["id"]],
                        marker=dict(symbol=SYMBOL[v["id"]], size=14, color=COLOR[v["id"]], line=dict(width=2, color="#000000")))
    fig.update_layout(title="Fidelity against measured latency (lower left is better): speed bought with accuracy shows up as a high point", xaxis_title="average latency per example (ns)",
                      yaxis_title="largest difference from the dense 64-bit output", xaxis_type="log", yaxis_range=[-0.02, 0.11], height=360, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "pareto_fid")
    fig = go.Figure()
    for v in data["variants"]:
        fig.add_scatter(x=list(range(1, len(v["samples"]) + 1)), y=[s / 1000 for s in v["samples"]], mode="lines+markers", name=E.SHORT[v["id"]], line=dict(color=COLOR[v["id"]], dash=DASH[v["id"]]),
                        marker=dict(symbol=SYMBOL[v["id"]], size=6))
    fig.update_layout(title="Every recorded block: run-to-run variation (the order of the implementations rotated from block to block)", xaxis_title="recorded block", yaxis_title="block time (us)", yaxis_type="log",
                      height=340, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "blocks")
    st.markdown("**Read it carefully.** Measured runtime (seconds on this machine, for this tiny network, in Python), the estimated energy proxy of the energy lab (EU: assumed per-operation costs, not joules) and physical energy are three different things; "
                "none of them stands in for another. A speed-up here does not carry over to another device, a larger model or a compiled kernel - repeat the run on the device you care about and compare the *shape* of the results. "
                "A smaller stored size and fewer multiply-adds did not by themselves make a program faster, and a zeroed NumPy array did the same work as the dense one.")


def v_latency(ctx) -> None:
    _explain(ctx)
    _prune_explorer(ctx)
    _workbench(ctx)
    st.markdown("##### Run it on the machine you care about")
    st.code(RUN_STEPS, language="bash")
    st.caption("The script needs only Python and NumPy, finishes in a few seconds and writes a JSON file with the raw block times, the host description and the model facts. The course app does not time anything itself and "
               "its own speed says nothing about your device.")
    got = _accepted(ctx)
    if got is not None:
        _results(ctx, *got)


VIEWS = {"latency": v_latency}
render, is_complete = make_lab_hidden(VIEWS)
