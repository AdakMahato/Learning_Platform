"""Declarative stage form for UCS619: a stage is described in YAML as `display` items (static fixtures: markdown, table, bars, phasors, matrix)
and `blocks` (learner inputs). Blocks build the answer for the stage's gate (composite parts are matched by block name).

Block types: numeric {fields}, complex {complexes}, grid {rows, cols, complex}, choice {options}, multiselect {options}, classify {items, categories},
order {cards}, probe (ungraded choice with per-option feedback). Nothing is graded here; qc_gate does that. No value is ever repaired.
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from components.quantum_computing.qc_figures import show as qf_show

from components.quantum_computing import qc_amplitudes as qa
from components.quantum_computing import qc_figures as qf
from components.quantum_computing import qc_inputs, qc_models, qc_order


def _show(item, key):
    t = item["type"]
    if t == "markdown":
        st.markdown(item["text"])
    elif t == "table":
        cols = item["columns"]
        st.table({c: [row[i] for row in item["rows"]] for i, c in enumerate(cols)})
    elif t == "matrix":
        st.markdown("**" + item.get("label", "Matrix") + "**")
        st.table(item["rows"])
        if item.get("caption"):
            st.caption(item["caption"])
    elif t == "bars":
        fig = go.Figure(go.Bar(x=item["labels"], y=item["values"], marker_color="#4C78A8"))
        fig.update_layout(title=item["title"], xaxis_title=item.get("xaxis", "Outcome"), yaxis_title=item.get("yaxis", "Probability"), height=280, margin=dict(l=10, r=10, t=40, b=10))
        qf_show(fig, key=key)
        st.caption("Values: " + ", ".join(f"{l} = {v}" for l, v in zip(item["labels"], item["values"])))
    elif t == "phasors":
        amps = {n: complex(re, im) for n, (re, im) in item["amps"].items()}
        qf_show(qf.phasor_fig(amps, item.get("title", "Amplitudes in the complex plane")), key=key)
        for n, z in amps.items():
            s = qa.summarise(z)
            st.caption(f"{n} = {qa.format_complex(z)}: |{n}| = {s.modulus:.6g}, |{n}|^2 = {s.modulus_sq:.6g}")
    elif t == "info":
        st.info(item["text"])
    else:
        raise ValueError(f"unknown display type {t!r}")


def _numeric(stage, blk, k):
    texts, keys = {}, []
    for f, label in blk["fields"].items():
        kk = k(f"{blk['name']}_{f}")
        keys.append(kk)
        texts[f], _ = qc_inputs.real_field(label, kk)
    vals, _ = qc_inputs.parse_fields(texts, blk["fields"])
    return vals, len(vals) == len(blk["fields"]), keys


def _complexes(stage, blk, k):
    out, ok, keys = {}, True, []
    for f, label in blk["complexes"].items():
        kk = k(f"{blk['name']}_{f}")
        keys += [kk + "_re", kk + "_im"]
        p = qc_inputs.complex_field(label, kk)
        if p.ok:
            out[f + "_re"], out[f + "_im"] = p.value.real, p.value.imag
        else:
            ok = False
    return out, ok, keys


def _grid(stage, blk, k):
    out, ok, keys = {}, True, []
    st.write(blk.get("label", ""))
    base = blk.get("index_base", 1)                                                 # entry labels are one-based unless the stage states zero-based indices (index_base: 0)
    for i in range(blk["rows"]):
        cols = st.columns(blk["cols"])
        for j in range(blk["cols"]):
            kk = k(f"{blk['name']}_r{i}c{j}")
            with cols[j]:
                if blk.get("complex"):
                    p = qc_inputs.complex_field(f"entry ({i + base},{j + base})", kk)
                    keys += [kk + "_re", kk + "_im"]
                    if p.ok:
                        out[f"r{i}c{j}_re"], out[f"r{i}c{j}_im"] = p.value.real, p.value.imag
                    else:
                        ok = False
                else:
                    keys.append(kk)
                    _, p = qc_inputs.real_field(f"entry ({i + base},{j + base})", kk)
                    if p.ok:
                        out[f"r{i}c{j}"] = p.value
                    else:
                        ok = False
    return out, ok, keys


def _choice(stage, blk, k):
    kk = k(blk["name"])
    ch = st.radio(blk["prompt"], list(blk["options"]), format_func=lambda o: blk["options"][o], index=None, key=kk)
    return ch, ch is not None, [kk]


def _multiselect(stage, blk, k):
    chosen, keys = [], []
    st.write(blk["prompt"])
    for oid, label in blk["options"].items():
        kk = k(f"{blk['name']}_{oid}")
        keys.append(kk)
        if st.checkbox(label, key=kk):
            chosen.append(oid)
    return chosen, bool(chosen), keys


def _classify(stage, blk, k):
    ans, keys = {}, []
    st.write(blk.get("prompt", ""))
    for item, label in blk["items"].items():
        kk = k(f"{blk['name']}_{item}")
        keys.append(kk)
        ans[item] = st.radio(label, list(blk["categories"]), format_func=lambda c: blk["categories"][c], index=None, horizontal=True, key=kk)
    return ans, all(ans.values()), keys


def _order(stage, blk, k):
    cards = blk["cards"]
    st.write(blk.get("prompt", "Place the cards in order."))
    kk = k(f"{blk['name']}_order")
    shown = sorted(cards, key=lambda c: cards[c])                      # alphabetical: the display order never hints at the answer
    ans = qc_order.order_widget(cards, shown, kk)
    return ans, len(ans) == len(cards), qc_order.reset_keys(kk)


def _probe(stage, blk, k):
    kk = k("probe_" + blk["name"])
    ch = st.radio(blk["prompt"], list(blk["options"]), format_func=lambda o: blk["options"][o], index=None, key=kk)
    if ch and blk.get("feedback", {}).get(ch):
        st.info(blk["feedback"][ch])
    return None, True, []


# ---- dynamic labs referenced by `lab:` in a stage -------------------------------------------------------------------
def _lab_routing(stage, k):
    c1, c2 = st.columns(2)
    wk = c1.selectbox("Workload interaction pattern", list(qc_models.WORKLOADS), format_func=lambda w: qc_models.WORKLOADS[w][0], key=k("lab_w"))
    dev = c2.radio("Device connectivity", ["line", "all-to-all"], horizontal=True, key=k("lab_c"))
    name, pairs = qc_models.WORKLOADS[wk]
    n = qc_models.routing_burden(pairs, dev)
    st.metric("Estimated extra swaps (illustration)", n)
    st.write("Pairs that must interact: " + ", ".join(f"({a},{b})" for a, b in pairs) + f".  Device: {dev}.  Swaps = sum of (distance - 1) over pairs on a line; none on all-to-all.")
    swaps = [0 if dev == "all-to-all" else max(0, abs(a - b) - 1) for a, b in pairs]
    fig = go.Figure(go.Bar(x=[f"({a},{b})" for a, b in pairs], y=swaps, text=[str(v) for v in swaps], textposition="outside", marker_color="#4C78A8"))
    fig.update_yaxes(range=[0, max(swaps + [1]) + 1], dtick=1)
    fig.update_layout(title="Swaps needed per interacting pair", xaxis_title="Qubit pair", yaxis_title="Swaps", height=260, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=k("lab_fig"))
    st.caption("Fixed qubit order, no compiler: an illustration of why connectivity matters, not a prediction for a real device.")


def _lab_constraints(stage, k):
    need = st.checkbox("Require native nearest-neighbour edges", value=True, key=k("lab_need"))
    c = st.columns(2)
    ro = c[0].slider("Minimum readout fidelity", 0.95, 1.0, 0.990, 0.001, format="%.3f", key=k("lab_ro"))
    xt = c[1].slider("Maximum crosstalk", 0.0, 0.05, 0.012, 0.001, format="%.3f", key=k("lab_xt"))
    rows = []
    for n, pr in qc_models.PROFILES.items():
        r = qc_models.meets_workload(pr, need, ro, xt)
        rows.append([f"Profile {n}", pr["connectivity"], pr["f2q"], pr["readout"], pr["crosstalk"],
                     "PASS" if all(r.values()) else "FAIL: " + ", ".join({"connectivity": "link", "crosstalk": "xtalk"}.get(x, x) for x, v in r.items() if not v)])
    st.table({h: [r[i] for r in rows] for i, h in enumerate(["Profile", "Links", "2Q", "Readout", "Xtalk", "Meets all?"])})
    st.caption("Synthetic profiles (invented for this exercise). Links = connectivity, 2Q = two-qubit fidelity, Xtalk = crosstalk. The checker applies hard constraints; there is no single score.")



def _lab_benchmark(stage, k):
    base = {"cpu": ("CPU", 40.0), "gpu": ("GPU", 20.0), "spec": ("Specialised classical method", 8.0)}
    view = st.radio("View", ["circuit", "end"], format_func=lambda v: "Circuit time only" if v == "circuit" else "End-to-end (circuit + 90 s queue and setup)", horizontal=True, key=k("lab_view"))
    shown = [b for b in base if st.checkbox(f"Show baseline: {base[b][0]} ({base[b][1]:g} s)", value=True, key=k("lab_b_" + b))]
    q = 12.0 if view == "circuit" else 12.0 + 90.0
    labels = ["Quantum (" + ("circuit" if view == "circuit" else "end-to-end") + ")"] + [base[b][0] for b in shown]
    vals = [q] + [base[b][1] for b in shown]
    fig = go.Figure(go.Bar(x=labels, y=vals, marker_color=["#E45756"] + ["#4C78A8"] * len(shown)))
    fig.update_layout(title="Synthetic benchmark (same task, same stated quality)", xaxis_title="Method", yaxis_title="Time (s)", height=300, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=k("lab_fig"))
    st.write("Values: " + "; ".join(f"{l} = {v:g} s" for l, v in zip(labels, vals)) + ".")
    if shown:
        best = min(base[b][1] for b in shown)
        st.write(f"Quantum {q:g} s versus strongest SHOWN baseline {best:g} s: " + ("quantum is faster in this view." if q < best else "quantum is NOT faster in this view."))
    else:
        st.warning("With no baseline shown there is nothing to compare against.")
    st.caption("All numbers are synthetic and invented for this exercise.")


def _lab_metric_axes(stage, k):
    c1, c2 = st.columns(2)
    xs = c1.selectbox("Preview x-axis", ["Input / problem size", "Gate count", "Oracle queries", "Energy"], key=k("lab_x"))
    ys = c2.selectbox("Preview metric", ["End-to-end wall-clock time (s) at matched quality", "Gate count", "Query complexity (oracle calls)", "Energy (J)", "Solution quality"], key=k("lab_y"))
    fig = go.Figure()
    fig.update_layout(title="Empty axes: choose what to plot", xaxis_title=xs, yaxis_title=ys.split(" (")[0].split(" at ")[0], height=260, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=k("lab_fig"))
    support = {"End-to-end wall-clock time (s) at matched quality": "a practical-runtime claim", "Gate count": "a circuit-size claim (a proxy, not runtime)",
               "Query complexity (oracle calls)": "a theoretical query-complexity claim", "Energy (J)": "an energy claim (needs direct energy data)", "Solution quality": "a quality claim"}
    st.write(f"With y = {ys}, this graph could support {support[ys]}.")


def _lab_shots_cost(stage, k):
    c1, c2 = st.columns(2)
    p = c1.slider("Success probability p (set by the hardware error)", 0.0, 1.0, 0.75, 0.01, key=k("lab_p"))
    n = c2.select_slider("Shots N", [10, 100, 1000, 10000], value=1000, key=k("lab_n"))
    mean, sd = n * p, (n * p * (1 - p)) ** 0.5
    se = (p * (1 - p) / n) ** 0.5
    x = st.columns(4)
    x[0].metric("Expected successes N p", f"{mean:g}")
    x[1].metric("Count SD sqrt(N p (1-p))", f"{sd:.4g}")
    x[2].metric("SD of the estimate of p", f"{se:.4g}")
    x[3].metric("Relative cost (shots)", f"{n}")
    st.caption("Raising N shrinks the SD of the estimate of p like 1/sqrt(N) but costs N times the shot time. Changing the hardware error changes p itself. No observed count is implied.")


def _gate_done(mid, sid):
    """A gate counts as passed if this session holds evidence of a correct submission OR the platform's persisted mission_states already records the stage (a passed gate survives a reload)."""
    from components.quantum_computing import qc_content
    if st.session_state.get("qc_evidence", {}).get(sid):
        return True
    ids = [s["id"] for s in qc_content.load_mission(mid)["stages"]]
    try:
        return ids.index(sid) in set(st.session_state.get("mission_states", {}).get(mid, {}).get("completed_stages", ()))
    except ValueError:
        return False


def _lab_qc0_summary(stage, k):
    from components.quantum_computing import qc_content
    rows, missing = [], []
    for mid in [f"QC0-M{i}" for i in range(1, 8)] + ["QC0-M8"]:
        gates = [s["id"] for s in qc_content.load_mission(mid)["stages"] if s["cls"] == "G"]
        got = [g for g in gates if _gate_done(mid, g)]
        missing += [g for g in gates if not _gate_done(mid, g)]
        rows.append([mid, f"{len(got)} of {len(gates)}"])
    st.table({"Mission": [r[0] for r in rows], "Gates passed": [r[1] for r in rows]})
    if missing:
        st.warning("Arc 0 is not complete yet. Gates still to pass: " + ", ".join(missing))
    else:
        st.success("Arc 0 complete: every assessed gate, including the synthesis gate, has been passed from a submitted answer.")
    st.caption("Completion is earned only from passed gates. Revisit any mission from the Learn page.")


LABS = {"routing": _lab_routing, "constraints": _lab_constraints, "benchmark": _lab_benchmark, "metric_axes": _lab_metric_axes, "shots_cost": _lab_shots_cost, "qc0_summary": _lab_qc0_summary}


def _rubric(stage, blk, k):
    ans, keys = {}, []
    st.write(blk.get("prompt", ""))
    for name, slot in blk["slots"].items():
        kk = k(f"{blk['name']}_{name}")
        keys.append(kk)
        ans[name] = st.radio(slot["label"], list(slot["tiles"]), format_func=lambda t, sl=slot: sl["tiles"][t], index=None, key=kk)
    return ans, all(ans.values()), keys


def _lab_arc_summary(stage, k):
    from components.quantum_computing import qc_content
    a = stage["interaction"]["lab_args"]
    rows, missing = [], []
    for mid in [f"{a['arc']}-M{i}" for i in range(1, 9)]:
        gates = [s["id"] for s in qc_content.load_mission(mid)["stages"] if s["cls"] == "G"]
        got = [g for g in gates if _gate_done(mid, g)]
        missing += [g for g in gates if not _gate_done(mid, g)]
        rows.append([mid, f"{len(got)} of {len(gates)}"])
    st.table({"Mission": [r[0] for r in rows], "Gates passed": [r[1] for r in rows]})
    if missing:
        st.warning(f"{a['arc']} is not complete yet. Gates still to pass: " + ", ".join(missing))
    else:
        st.success(f"{a['arc']} complete: every assessed gate, including the final calibration, has been passed from a submitted answer.")
    st.caption("Completion is earned only from passed gates.")


from components.quantum_computing import qc_labs_qc1  # noqa: E402

LABS.update(qc_labs_qc1.LABS)
from components.quantum_computing import qc_labs_qc2  # noqa: E402

LABS.update({"qc2_" + n: f for n, f in qc_labs_qc2.LABS.items()})
from components.quantum_computing import qc_labs_qc3  # noqa: E402

LABS.update({"qc3_" + n: f for n, f in qc_labs_qc3.LABS.items()})
LABS["arc_summary"] = _lab_arc_summary


BLOCKS = {"numeric": _numeric, "complex": _complexes, "grid": _grid, "choice": _choice, "multiselect": _multiselect, "classify": _classify, "order": _order, "rubric": _rubric}


def render_form(stage, it, gate_footer, k):
    if it.get("lab"):
        LABS[it["lab"]](stage, k)
        if stage["cls"] == "G":
            st.caption("The lab above is for exploring. Its example may differ from the task: the values you are assessed on are the ones stated in the task text and answer fields below.")
    for n, item in enumerate(it.get("display", [])):
        _show(item, k(f"disp{n}"))
    answers, ready, keys = {}, True, []
    for blk in it.get("blocks", []):
        if blk["type"] == "probe":
            _probe(stage, blk, k)
            continue
        if blk["type"] not in BLOCKS:
            raise ValueError(f"{stage['id']}: unknown block type {blk['type']!r}")
        a, r, kk = BLOCKS[blk["type"]](stage, blk, k)
        answers[blk["name"]] = a
        ready = ready and r
        keys += kk
    if it.get("note"):
        st.caption(it["note"])
    if "gate" in stage:
        if stage["gate"]["kind"] != "composite":
            answers = next(iter(answers.values()))
        gate_footer(stage, answers, ready, keys)
