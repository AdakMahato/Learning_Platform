"""Lab bench component `ccbench_snn_lab` (views `encode` and `train`): the CLO3 spiking-classifier laboratory of CC7-M7.

`encode` simulates the two sensor neurons of the temporal-order task with real LIF dynamics and compares a rate code with a latency code on the TRAINING cases only. `train` explains the NengoDL
run that happens outside the app (the Streamlit process never imports NengoDL or TensorFlow), validates the JSON that the lab script wrote (pasted, uploaded, or the maintainer's reference result), recomputes
every metric from its predictions and lets the learner judge two designs on the held-out cases. The page hands the validated evidence to the gate through a hidden field."""

from __future__ import annotations

import pathlib

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from components.cognitive_computing import ccbench_snn as S
from components.cognitive_computing import ccbench_snn_contract as C
from components.cognitive_computing.ccbench_common import make_lab_hidden

CLASS_NAMES = {0: "bearing fault (vibration first)", 1: "seal leak (temperature first)"}
CODE_LABELS = {"Rate code: count each neuron's spikes": "rate", "Latency code: first-spike step of V minus that of T": "latency"}
REFERENCE_PATH = pathlib.Path(__file__).resolve().parents[2] / "labs" / "nengodl" / "reference" / "snn_temporal_order_reference.json"
SYMBOL = {0: "circle", 1: "diamond"}
COLOR = {0: "#1f77b4", 1: "#d62728"}


# =============================================================== encode ==============================================================================================
def _case_figure(i: int, gain: float) -> go.Figure:
    e = S.encode_case(i, gain)
    t = list(range(S.STEPS))
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.55, 0.45], vertical_spacing=0.1, subplot_titles=("Input currents from the two sensors", "Spikes of the two sensor neurons"))
    fig.add_scatter(x=t, y=e["current_v"], mode="lines", name="V: vibration current", line=dict(color="#1f77b4", width=3), row=1, col=1)
    fig.add_scatter(x=t, y=e["current_t"], mode="lines", name="T: temperature current", line=dict(color="#d62728", width=3, dash="dash"), row=1, col=1)
    fig.add_hline(y=1.0, line=dict(color="#555555", dash="dot"), annotation_text="current of 1 = threshold level", annotation_position="top right", row=1, col=1)
    fig.add_scatter(x=e["spikes_v"], y=[1] * len(e["spikes_v"]), mode="markers", name="V neuron spikes", marker=dict(symbol="line-ns-open", size=16, color="#1f77b4", line=dict(width=2)), row=2, col=1)
    fig.add_scatter(x=e["spikes_t"], y=[0] * len(e["spikes_t"]), mode="markers", name="T neuron spikes", marker=dict(symbol="diamond-open", size=9, color="#d62728", line=dict(width=2)), row=2, col=1)
    fig.update_yaxes(title_text="current (units; > 1 can fire)", row=1, col=1)
    fig.update_yaxes(tickvals=[0, 1], ticktext=["T neuron", "V neuron"], range=[-0.6, 1.6], row=2, col=1)
    fig.update_xaxes(title_text="time (ms; 1 step = 1 ms)", row=2, col=1)
    fig.update_layout(height=430, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.22))
    return fig


def _feature_figure(gain: float, code: str) -> go.Figure:
    train = S.split_ids()[0]
    cents = S.centroids(gain, code)
    fig = go.Figure()
    if code == "rate":
        for lab in (0, 1):
            rows = [(S.features(i, gain, "rate"), i) for i in train if S.case(i)["label"] == lab]
            fig.add_scatter(x=[r[0][0] + (0.06 if lab else -0.06) for r in rows], y=[r[0][1] + (0.06 if lab else -0.06) for r in rows], mode="markers", name=f"class {lab}: {CLASS_NAMES[lab]}",
                            marker=dict(symbol=SYMBOL[lab], size=9, color=COLOR[lab], opacity=0.8))
            fig.add_scatter(x=[cents[lab][0]], y=[cents[lab][1]], mode="markers", name=f"centroid of class {lab}", marker=dict(symbol="star", size=17, color=COLOR[lab], line=dict(width=2, color="#000000")))
        fig.update_layout(title="Rate code: spike counts of the two neurons, 72 training cases (classes offset slightly so overlapping points can be seen)", xaxis_title="spikes of the vibration neuron (count)",
                          yaxis_title="spikes of the temperature neuron (count)")
    else:
        for lab in (0, 1):
            vals = [S.features(i, gain, "latency")[0] for i in train if S.case(i)["label"] == lab]
            fig.add_histogram(x=vals, name=f"class {lab}: {CLASS_NAMES[lab]}", marker=dict(color=COLOR[lab], pattern=dict(shape="/" if lab else "")), opacity=0.7, xbins=dict(size=5))
        fig.update_layout(barmode="overlay", title="Latency code: first-spike step of V minus first-spike step of T, 72 training cases", xaxis_title="V first-spike step minus T first-spike step (ms; negative = vibration first)",
                          yaxis_title="training cases")
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def _worked_trace(ctx) -> None:
    st.markdown("##### Worked trace: one LIF neuron under a constant current")
    J = float(ctx.select("trace_j", "Constant current J", [1.2, 1.5, 2.0, 2.5], index=3))
    a = S.math.exp(-S.DT / S.TAU_RC)
    first = S.first_spike_step(J)
    st.markdown(f"**Givens.** J = {J:g}, step 1 ms, membrane time constant 20 ms, threshold 1, start from rest (v = 0).  \n"
                f"**Definition.** Each step the gap to J shrinks by the factor a = e^(-0.001 / 0.02) = e^(-0.05) = **{a:.6f}**.  \n"
                f"**Equation.** After n steps v_n = J x (1 - a^n).  \n"
                f"**First spike.** J x (1 - a^n) > 1  <=>  a^n < 1 - 1/J = {1 - 1 / J:.4f}  <=>  n > ln(J / (J - 1)) / 0.05 = {S.math.log(J / (J - 1)) / 0.05:.2f}, so the first spike is on step **n = {first}**.")
    sim = S.lif_run([J] * 60)
    rows = []
    for n in range(1, 26):
        v = S.v_after(J, n)
        rows.append({"step n": n, "a^n": a ** n, "v_n = J (1 - a^n)": v, "simulated value": sim["v"][n - 1] if n <= (sim["spikes"][0] if sim["spikes"] else 99) else float("nan"), "above 1?": "yes" if v > 1 else "no"})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(f"Sanity check: v_n stays below J = {J:g} and rises toward it; the simulated value (nengo's step) equals J x (1 - a^n) until the first spike, then the neuron resets to 0. "
               "Try it: choose a larger J and watch the first spike come earlier - that is how a LIF neuron reports intensity as latency.")


def v_encode(ctx) -> None:
    train = S.split_ids()[0]
    k = ctx.slider("case", "Training case number", 0, len(train) - 1, 0, 1)
    gain = float(ctx.slider("gain", "Gain (pulse amplitude to input current)", 0.5, 4.0, 1.0, 0.1))
    code = CODE_LABELS[ctx.radio("code", "Code used for the classifier", list(CODE_LABELS), horizontal=False)]
    i = train[k]
    c = S.case(i)
    e = S.encode_case(i, gain)
    st.markdown("##### The case")
    st.dataframe(pd.DataFrame([{"case id": i, "true class": f"{c['label']}: {CLASS_NAMES[c['label']]}", "V pulse starts (ms)": c["v_on"], "T pulse starts (ms)": c["t_on"], "V amplitude (% of nominal)": c["v_amp"],
                                "T amplitude (% of nominal)": c["t_amp"], "V spikes": len(e["spikes_v"]), "T spikes": len(e["spikes_t"]),
                                "V first-spike step": e["spikes_v"][0] if e["spikes_v"] else "none", "T first-spike step": e["spikes_t"][0] if e["spikes_t"] else "none"}]), hide_index=True)
    ctx.chart(_case_figure(i, gain), "case")
    if not e["spikes_v"] and not e["spikes_t"]:
        st.info("At this gain the currents never exceed the threshold level of 1, so both neurons stay silent: nothing is encoded. Raise the gain.")
    res = S.train_accuracy(gain, code)
    c1, c2 = st.columns(2)
    c1.metric("Training accuracy (not held out)", f"{res['correct']} of {res['n']}")
    c2.metric("Training cases with no spikes at all", res["silent"])
    ctx.chart(_feature_figure(gain, code), "features")
    cents = res["centroids"]
    st.caption("Class centroids (training means): " + "; ".join(f"class {lab}: " + ", ".join(f"{v:.2f}" for v in cents[lab]) for lab in (0, 1)) + ". A case goes to the nearer centroid; a tie goes to class 0. "
               "These are training-set numbers from a hand-set rule: they show what each code carries, not how well anything generalises.")
    _worked_trace(ctx)


# =============================================================== train ===============================================================================================
RUN_STEPS = """# 1. In your optional Python 3.10 NengoDL environment (NOT the course's own environment; see labs/nengodl/README.md):
python labs/nengodl/snn_temporal_order.py --out snn_result.json

# 2. Optional: change the design choice (A and B neurons per channel), the training length or the drive:
python labs/nengodl/snn_temporal_order.py --out snn_result.json --neurons-a 4 --neurons-b 16 --epochs 8 --gain 3.0 --seed 3

# 3. Paste the contents of snn_result.json below (or upload the file)."""


def _plot_confusion(data: dict) -> go.Figure:
    fig = make_subplots(rows=1, cols=2, subplot_titles=[f"Configuration {c['name']} ({c['neurons']} neurons per channel)" for c in data["configs"]], horizontal_spacing=0.18)
    for k in (0, 1):
        m = C.config_summary(data, k)["confusion"]
        fig.add_trace(go.Heatmap(z=m, x=["predicted 0", "predicted 1"], y=["true 0", "true 1"], text=[[str(v) for v in r] for r in m], texttemplate="%{text}", showscale=False, colorscale=[[0, "#f2e6c9"], [1, "#7a1f2b"]],
                                 zmin=0, zmax=12, hoverinfo="skip"), row=1, col=k + 1)
        fig.update_yaxes(autorange="reversed", row=1, col=k + 1)
    fig.update_layout(title="Held-out confusion matrices (rows: true class, columns: predicted class; the numbers are cases)", height=300, margin=dict(l=10, r=10, t=80, b=30))
    return fig


def _plot_loss(data: dict) -> go.Figure:
    fig = go.Figure()
    for k, (col, dash, sym) in enumerate((("#1f77b4", "solid", "circle"), ("#d62728", "dash", "diamond"))):
        c = data["configs"][k]
        fig.add_scatter(x=list(range(1, len(c["loss"]) + 1)), y=c["loss"], mode="lines+markers", name=f"{c['name']}: {c['neurons']} neurons per channel", line=dict(color=col, dash=dash), marker=dict(symbol=sym, size=8))
    fig.update_layout(title="Training loss per epoch (cross-entropy on the last 10 ms of the readout; training cases only)", xaxis_title="epoch", yaxis_title="loss", height=300, margin=dict(l=10, r=10, t=60, b=40),
                      legend=dict(orientation="h", y=-0.3))
    return fig


def _plot_margins(data: dict) -> go.Figure:
    labels = {c["id"]: c["label"] for c in S.make_cases(data["seed"])}
    ids = S.split_ids()[1]
    fig = go.Figure()
    for k, (col, sym) in enumerate((("#1f77b4", "circle"), ("#d62728", "diamond"))):
        c = data["configs"][k]
        ys = [(c["margins"][i] if labels[i] == 1 else -c["margins"][i]) for i in ids]
        fig.add_scatter(x=[str(i) for i in ids], y=ys, mode="markers", name=f"{c['name']}: {c['neurons']} neurons per channel", marker=dict(symbol=sym, size=9, color=col))
    fig.add_hline(y=0, line=dict(color="#555555", dash="dot"), annotation_text="below 0: wrong class", annotation_position="bottom right")
    fig.update_layout(title="Held-out margin toward the true class, per case (larger = more confident; below 0 = misclassified)", xaxis_title="held-out case id", yaxis_title="margin (readout difference, signed toward the truth)",
                      height=320, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.35))
    return fig


def _plot_spikes(data: dict) -> go.Figure:
    fig = go.Figure()
    for k, pattern in enumerate(("", "/")):
        c = data["configs"][k]
        fig.add_bar(x=[f"{c['name']} ({c['neurons']} per channel)"], y=[c["spikes"]], name=c["name"], marker=dict(color=("#1f77b4", "#d62728")[k], pattern=dict(shape=pattern)), text=[f"{c['spikes']:g}"], textposition="auto")
    fig.update_layout(title="Mean spikes per held-out case (an activity count, not an energy measurement)", yaxis_title="spikes per case", height=280, margin=dict(l=10, r=10, t=60, b=40), showlegend=False)
    return fig


def _analyse(ctx, data: dict, source_note: str) -> None:
    mode = "run reported by you (self-reported)" if data["mode"] == "local_nengodl" else "maintainer reference result (analysis only)"
    st.success(f"Result accepted: {mode}. {source_note}")
    v = data["versions"]
    st.caption(f"Reported environment: Python {v['python']}, NumPy {v['numpy']}, Nengo {v['nengo']}, NengoDL {v['nengo_dl']}, TensorFlow {v['tensorflow']}; seed {data['seed']}; run time {data['seconds']:g} s as measured by the script on its own host "
               f"(the course cannot verify this).")
    rows = []
    for k, cfg in enumerate(data["configs"]):
        m = C.config_summary(data, k)
        rows.append({"configuration": cfg["name"], "neurons per channel": cfg["neurons"], "epochs": cfg["epochs"], "learning rate": cfg["lr"], "training cases right (of 72)": cfg["train"],
                     "untrained, training cases right": cfg["untrained"], "held-out right (of 24)": m["correct"], "balanced accuracy": m["balanced_accuracy"], "mean margin toward truth": m["mean_margin"],
                     "95 % Wilson interval for accuracy": f"{m['wilson'][0]:.3f} to {m['wilson'][1]:.3f}", "mean spikes per held-out case": cfg["spikes"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    ctx.chart(_plot_confusion(data), "confusion")
    ctx.chart(_plot_loss(data), "loss")
    ctx.chart(_plot_margins(data), "margins")
    ctx.chart(_plot_spikes(data), "spikes")
    st.caption("Only 24 held-out cases were used, once, to report. Their Wilson interval is wide even for a perfect score, and one split from one synthetic task says nothing about real stations. "
               "Spikes per case are an activity count, not a measurement of energy.")


def v_train(ctx) -> None:
    iid = ctx.iid
    st.markdown("##### What is hand-set and what is trained")
    st.dataframe(pd.DataFrame({"part": ["Input pulses (onsets, 20 ms length, amplitudes)", "LIF neuron model (membrane constant 20 ms, threshold 1, refractory 2 ms), resting bias", "Synapse time constants (input 5 ms, readout 30 ms)",
                                       "Input-to-neuron weights", "Neuron-to-readout weights"],
                               "set by": ["hand (the task)", "hand", "hand", "trained by NengoDL", "trained by NengoDL"]}), hide_index=True)
    st.markdown("##### Run it")
    st.code(RUN_STEPS, language="bash")
    st.caption("The script trains two designs on the 72 training cases (about ten seconds on a laptop CPU in the author's run; yours will differ), reports their predictions on the 24 held-out cases and measures its own run time. "
               "It never touches the held-out cases while training. The course app does not import NengoDL or TensorFlow.")
    choice = ctx.radio("source", "Which result do you want to evaluate?", ["My own run (paste or upload the JSON)", "The maintainer's reference result (analysis only; interpretation credit, not credit for running NengoDL)"], horizontal=False)
    own = choice.startswith("My own")
    raw, note = None, ""
    if own:
        up = st.file_uploader("Upload snn_result.json", type=["json"], key=ctx.k("upload"))
        pasted = st.text_area("... or paste the contents of snn_result.json here", key=ctx.k("paste"), height=140, max_chars=C.MAX_BYTES)
        if up is not None:
            raw, note = up.getvalue(), "Source: uploaded file."
        elif pasted.strip():
            raw, note = pasted, "Source: pasted text."
    else:
        try:
            raw, note = REFERENCE_PATH.read_text(encoding="utf-8"), "Source: the reference result shipped with the course (generated by the lab script in the approved environment)."
        except OSError:
            st.error("The reference result file is not available in this checkout.")
    key = f"{iid}__evidence"
    data = None
    if raw is not None:
        res = C.validate_result(raw)
        if res["ok"]:
            lines = C.to_evidence(res["data"])
            back = C.from_evidence(lines)                       # what the gate will see: the evidence round trip, so the page and the keys agree
            if back["ok"]:
                data = back["data"]
                data["seconds"] = res["data"]["seconds"]
                st.session_state[key] = lines
        else:
            st.error("This result was not accepted:")
            for m in res["errors"]:
                st.markdown(f"- {m}")
    if data is None:
        stored = ctx.api.journal.gate_answers(ctx.api.state.get_journal(), "snn_evaluate").get("evidence") if ctx.api.state.is_gate_instance_complete(iid) else None
        back = C.from_evidence(stored) if stored else None
        if back and back["ok"]:
            data = back["data"]
            st.session_state[key] = stored
            note = "Showing the accepted result stored when you passed this stage."
        else:
            st.session_state[key] = None
            st.info("No result accepted yet. Run the script, then paste or upload its JSON, or choose the reference result.")
            return
    _analyse(ctx, data, note)


VIEWS = {"encode": v_encode, "train": v_train}
render, is_complete = make_lab_hidden(VIEWS)
