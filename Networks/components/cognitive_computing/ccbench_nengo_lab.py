"""Lab bench component `ccbench_nengo_lab` (views `tune`, `lmu`, `spa`, `spatime`): the four NengoDL selection laboratories (G1 tuning, G2 LMU, G3 SPA retrieval, G4 SPA with time).

Each page explains what the lab script trains and what is hand-set, offers a small NumPy explainer (no training), validates the JSON the lab script wrote (pasted, uploaded, or the maintainer's reference result),
recomputes every score from its predictions, shows the VALIDATION comparison, and hands the validated evidence to the gate through a hidden field. The held-out TEST outcome is shown only after the
gate has been passed. The Streamlit process never imports NengoDL, Nengo or TensorFlow, and nothing is trained here."""

from __future__ import annotations

import pathlib

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccbench_nengo as N
from components.cognitive_computing import ccbench_nengo_models as M
from components.cognitive_computing.ccbench_common import make_lab_hidden

LABS_DIR = pathlib.Path(__file__).resolve().parents[2] / "labs" / "nengodl"
REFERENCE = {"tune": "snn_tuning_reference.json", "lmu": "lmu_delay_memory_reference.json", "spa": "spa_retrieval_reference.json", "spatime": "spa_temporal_memory_reference.json", "spatune": "spa_temporal_tuning_reference.json"}
SCRIPT = {"tune": "snn_tuning.py", "lmu": "lmu_delay_memory.py", "spa": "spa_retrieval.py", "spatime": "spa_temporal_memory.py", "spatune": "spa_temporal_tuning.py"}
DEFAULT_CANDS = {"tune": "2@0.02,8@0.02,8@0.002", "lmu": "6@4,6@12,6@24", "spa": "3@0.001,5@0.001,5@0.003", "spatime": "96@10,192@10,96@30", "spatune": "0@30,288@30,288@10"}
CAND_FORMAT = {"tune": "neurons-per-channel@learning-rate", "lmu": "order@theta", "spa": "neurons-per-product@learning-rate", "spatime": "memory-neurons@tau-in-ms", "spatune": "extra-training-sequences@tau-in-ms"}
NAMES = ("C1", "C2", "C3")
COLORS = ("#1f77b4", "#d62728", "#2ca02c")
SYMBOLS = ("circle", "diamond", "square")
UNIT = {"class": "cases right", "choice": "cases right", "value": "mean squared error"}
FAULT = ["code 0 (look-alike of 1)", "code 1 (look-alike of 0)", "code 2 (look-alike of 3)", "code 3 (look-alike of 2)", "code 4", "code 5", "code 6", "code 7"]
SPLIT_TEXT = {"tune": "train 48 / validation 24 / test 24 (of 96)", "lmu": "train 120 / validation 40 / test 40 (of 200)", "spa": "train 120 / validation 40 / test 40 (of 200)",
              "spatime": "train 96 / validation 32 / test 32 (of 160)", "spatune": "train 96 (+ extra training sequences) / validation 32 / test 32 (of 160)"}
HAND_TRAINED = {
    "tune": [("Input pulses, LIF model, resting bias, synapse time constants, gain", "hand"), ("Neurons per channel and learning rate", "hand (the candidates being compared)"),
             ("Input-to-neuron weights", "trained by NengoDL"), ("Neuron-to-readout weights", "trained by NengoDL")],
    "lmu": [("Memory matrices A and B", "hand (from the LMU derivation, fixed)"), ("Order and memory horizon theta", "hand (the candidates being compared)"), ("16 hidden tanh units, the delay of 10 steps", "hand"),
            ("Weights input to hidden, memory to hidden, hidden to readout", "trained by NengoDL")],
    "spa": [("Vocabulary (`nengo.spa`), roles, bindings, 32 dimensions, neuron type", "hand"), ("Neurons per product ensemble and learning rate", "hand (the candidates being compared)"),
            ("Weights inside the circular-convolution network", "trained by NengoDL")],
    "spatime": [("Vocabulary, timeline, delays, distractor", "hand"), ("Memory neurons and the synaptic time constant tau", "hand (the candidates being compared)"),
                ("Weights of the memory and of the unbinding network", "trained by NengoDL")],
    "spatune": [("Vocabulary, timeline, delays, distractor, 96 memory neurons, learning rate, epochs", "hand (fixed for every candidate)"), ("Number of extra training sequences and the synaptic time constant tau", "hand (the candidates being compared)"),
                ("Weights of the memory and of the unbinding network", "trained by NengoDL")],
}


# ================================================================ common page parts ===================================================================================
def _run_steps(lab: N.Lab) -> str:
    k = lab.key
    return (f"# 1. In your optional Python 3.10 NengoDL environment (NOT the course's own environment; see labs/nengodl/README.md):\n"
            f"python labs/nengodl/{SCRIPT[k]} --out {lab.key}_result.json\n\n"
            f"# 2. Optional: change the candidates ({CAND_FORMAT[k]}, 2 or 3 of them) or the training length (at most {N.MAX_EPOCHS} epochs):\n"
            f"python labs/nengodl/{SCRIPT[k]} --out {lab.key}_result.json --candidates {DEFAULT_CANDS[k]} --epochs 8\n\n"
            f"# 3. Paste the contents of {lab.key}_result.json below (or upload the file).")


def _what_trained(lab: N.Lab) -> None:
    st.markdown("##### What is hand-set and what is trained")
    st.dataframe(pd.DataFrame(HAND_TRAINED[lab.key], columns=["part", "set by"]), hide_index=True)
    st.markdown("##### Run it")
    st.code(_run_steps(lab), language="bash")
    st.caption(f"Split: {SPLIT_TEXT[lab.key]}; the roles never overlap and the page recomputes them from the case ids. Every candidate trains on the training cases only; the validation cases choose; the selected candidate is trained "
               "again and scored once on the test cases. A run takes from about fifteen seconds to a minute on a laptop CPU (yours will differ). The course app does not import NengoDL, Nengo or TensorFlow.")


def _source(ctx, lab: N.Lab):
    """The result the learner supplies: (raw text or None, source note). Own run by default; the reference result only on request."""
    choice = ctx.radio("source", "Which result do you want to evaluate?", ["My own run (paste or upload the JSON)", "The maintainer's reference result (analysis only; interpretation credit, not credit for running NengoDL)"],
                       horizontal=False)
    if choice.startswith("My own"):
        up = st.file_uploader(f"Upload {lab.key}_result.json", type=["json"], key=ctx.k("upload"))
        pasted = st.text_area(f"... or paste the contents of {lab.key}_result.json here", key=ctx.k("paste"), height=140, max_chars=60_000)
        if up is not None:
            return up.getvalue(), "Source: uploaded file."
        if pasted.strip():
            return pasted, "Source: pasted text."
        return None, ""
    try:
        return (LABS_DIR / "reference" / REFERENCE[lab.key]).read_text(encoding="utf-8"), "Source: the reference result shipped with the course (generated by the lab script in the approved environment)."
    except OSError:
        st.error("The reference result file is not available in this checkout.")
        return None, ""


def _accepted(ctx, lab: N.Lab):
    """Validate the supplied result, publish its evidence lines to the hidden gate field, and return (data, note, fresh) or None when nothing is accepted yet."""
    raw, note = _source(ctx, lab)
    key = f"{ctx.iid}__evidence"
    if raw is not None:
        res = N.validate_result(lab, raw)
        if res["ok"]:
            lines = N.to_evidence(lab, res["data"])
            back = N.from_evidence(lab, lines)                         # what the gate will see: the evidence round trip, so the page and the keys agree
            if back["ok"]:
                data = back["data"]
                st.session_state[key] = lines
                return data, note, res["data"]
        else:
            st.error("This result was not accepted:")
            for m in res["errors"]:
                st.markdown(f"- {m}")
    stored = ctx.api.journal.gate_answers(ctx.api.state.get_journal(), lab.gate).get("evidence") if ctx.api.state.is_gate_instance_complete(ctx.iid) else None
    back = N.from_evidence(lab, stored) if stored else None
    if back and back["ok"]:
        st.session_state[key] = stored
        return back["data"], "Showing the accepted result stored when you passed this stage.", None
    st.session_state[key] = None
    st.info("No result accepted yet. Run the script, then paste or upload its JSON, or choose the reference result.")
    return None


def _candidate_table(lab: N.Lab, data: dict) -> pd.DataFrame:
    rows = []
    for c in data["candidates"]:
        row = {"candidate": c["name"] + (" (selected)" if c["name"] == data["selected"] else ""), **{k.replace("_", " "): v for k, v in c["params"].items()}, "learning rate": c["lr"], "epochs": c["epochs"],
               "trainable parameters" if lab.key in ("tune", "lmu") else "neurons (reported by the script)": c["complexity"],
               f"untrained, validation ({UNIT[lab.kind]})": c["untrained"], f"VALIDATION ({UNIT[lab.kind]})": c["val_score"], f"training ({UNIT[lab.kind]})": c["train"]}
        if lab.has_activity:
            row["mean spikes per validation case"] = c["activity"]
        if lab.reported_mse:
            row["validation squared error before training (reported by the script)"] = c["umse"]
            row["validation squared error after training (reported by the script)"] = c["vmse"]
        rows.append(row)
    return pd.DataFrame(rows)


def _plot_loss(data: dict) -> go.Figure:
    fig = go.Figure()
    for k, c in enumerate(data["candidates"]):
        fig.add_scatter(x=list(range(1, len(c["loss"]) + 1)), y=c["loss"], mode="lines+markers", name=c["name"], line=dict(color=COLORS[k], dash=("solid", "dash", "dot")[k]), marker=dict(symbol=SYMBOLS[k], size=8))
    fig.update_layout(title="Training loss per epoch (training cases only)", xaxis_title="epoch", yaxis_title="loss", height=290, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def _plot_validation(lab: N.Lab, data: dict) -> go.Figure:
    fig = go.Figure()
    names = [c["name"] for c in data["candidates"]]
    fig.add_bar(x=names, y=[c["untrained"] for c in data["candidates"]], name="untrained", marker=dict(color="#bbbbbb", pattern=dict(shape="/")))
    fig.add_bar(x=names, y=[c["val_score"] for c in data["candidates"]], name="trained, VALIDATION", marker=dict(color=[COLORS[i] for i in range(len(names))]))
    fig.update_layout(barmode="group", title=f"Validation comparison ({UNIT[lab.kind]}; the selection looks only at this)", yaxis_title=UNIT[lab.kind], height=300, margin=dict(l=10, r=10, t=60, b=40),
                      legend=dict(orientation="h", y=-0.3))
    return fig


def _wilson_text(k: float, n: int) -> str:
    lo, hi = N.wilson(int(k), n)
    return f"{lo:.3f} to {hi:.3f}"


# ================================================================ per-lab validation detail and test reveal ===============================================================
def _detail(ctx, lab: N.Lab, data: dict) -> None:
    names = [c["name"] for c in data["candidates"]]
    pick = ctx.select("inspect", "Candidate to inspect", names, index=names.index(data["selected"]))
    c = N._cand(data, pick)
    truth = N.truth_map(lab, data["seed"])
    st.caption(f"Candidate {pick}: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in c["params"].items()) + f", learning rate {c['lr']}, {c['epochs']} epochs, {c['seconds']:g} s as reported.")
    if lab.kind == "value":
        ids = sorted(c["val"])
        fig = go.Figure()
        fig.add_scatter(x=[truth[i] for i in ids], y=[c["val"][i] for i in ids], mode="markers", name="validation sequences", marker=dict(size=8, color=COLORS[names.index(pick)], symbol=SYMBOLS[names.index(pick)]))
        fig.add_scatter(x=[-1.5, 1.5], y=[-1.5, 1.5], mode="lines", name="perfect recall", line=dict(color="#555555", dash="dot"))
        fig.update_layout(title=f"Candidate {pick}: recalled value against the true value, validation sequences", xaxis_title="true input 10 steps ago", yaxis_title="model output", height=330,
                          margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
        ctx.chart(fig, "valscatter")
        return
    rows = []
    if lab.tags is not None:
        by = {x["id"]: x for x in lab.cases(data["seed"])}
        cs = N.condition_scores(lab, c["val"], data["seed"])
        kinds = N.TIME_CONDITIONS if lab.key in ("spatime", "spatune") else None
        if lab.key == "spa":
            hard = [i for i in c["val"] if by[i]["truth"] < 4]
            easy = [i for i in c["val"] if by[i]["truth"] >= 4]
            rows = [{"kind of validation case": "hard (answer has a look-alike twin)", "cases": len(hard), "right": sum(c["val"][i] == truth[i] for i in hard)},
                    {"kind of validation case": "easy", "cases": len(easy), "right": sum(c["val"][i] == truth[i] for i in easy)}]
        else:
            rows = [{"kind of validation case": k, "cases": cs[k][1], "right": cs[k][0]} for k in kinds]
        for r in rows:
            r["fraction right"] = round(r["right"] / r["cases"], 3) if r["cases"] else None
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        cm = [[0, 0], [0, 0]]
        for i, p in c["val"].items():
            cm[truth[i]][p] += 1
        st.dataframe(pd.DataFrame(cm, index=["true 0 (bearing fault)", "true 1 (seal leak)"], columns=["predicted 0", "predicted 1"]))
    ids = sorted(c["valm"])
    if ids:
        if lab.kind == "class":
            toward = {i: (c["valm"][i] if truth[i] == 1 else -c["valm"][i]) for i in ids}
        else:
            toward = {i: (c["valm"][i] if c["val"][i] == truth[i] else -c["valm"][i]) for i in ids}
        fig = go.Figure()
        fig.add_scatter(x=[str(i) for i in ids], y=[toward[i] for i in ids], mode="markers", marker=dict(size=9, color=COLORS[names.index(pick)], symbol=SYMBOLS[names.index(pick)]), name="validation cases")
        fig.add_hline(y=0, line=dict(color="#555555", dash="dot"), annotation_text="below 0: wrong", annotation_position="bottom right")
        fig.update_layout(title=f"Candidate {pick}: margin toward the true answer, per validation case (below 0 = wrong)", xaxis_title="validation case id", yaxis_title="margin", height=300,
                          margin=dict(l=10, r=10, t=60, b=40))
        ctx.chart(fig, "valmargin")


def _baseline_block(lab: N.Lab) -> None:
    base = N.memoryless_baseline(5)
    st.markdown("##### What a model with no memory can do")
    st.dataframe(pd.DataFrame([{"predictor": "straight line through the CURRENT input (fitted on the training sequences)", "slope": round(base["slope"], 4), "intercept": round(base["intercept"], 4),
                                "validation mean squared error": round(base["linear_val_mse"], 4)},
                               {"predictor": "always the training mean", "slope": 0.0, "intercept": round(base["train_mean"], 4), "validation mean squared error": round(base["mean_val_mse"], 4)}]), hide_index=True)
    st.caption("The target is the input 10 steps ago and the memoryless predictor sees only the last input. Closed-form least squares on the 120 training sequences; scored on the 40 validation sequences. "
               "A trained model that does much better than this has used its memory.")


def _data_effect_block(data: dict) -> None:
    """C1 and C2 differ only in the number of extra training sequences: put their validation numbers side by side (the squared errors are the script's own, self-reported)."""
    c1, c2 = N._cand(data, "C1"), N._cand(data, "C2")
    st.markdown("##### The pair that isolates the effect of training data (validation only)")
    rows = []
    for c, label in ((c1, "C1: the 96 training sequences only"), (c2, f"C2: the same, plus {c2['params']['extra_cases']} extra training sequences")):
        rows.append({"candidate": label, "validation right before training": int(c["untrained"]), "validation right after training": int(c["val_score"]), "training sequences right (of 96), after training": int(c["train"]),
                     "squared error before (reported)": c["umse"], "squared error after (reported)": c["vmse"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("Everything but the number of extra training sequences is the same for C1 and C2. The squared error is the quantity the optimiser minimises; the course cannot recompute it from the file, so it is shown as the script reported it. "
               "Training accuracy near 96 of 96 with a validation score that did not rise is the signature of fitting the training sequences rather than the task.")


def _overfit_demo(ctx) -> None:
    st.markdown("##### Why more data can matter: a tiny overfitting demonstration (not your result)")
    n = int(ctx.slider("odata", "Training points", 6, 60, 12, 1))
    deg = int(ctx.slider("odeg", "Polynomial degree", 1, 9, 9, 1))
    r = M.overfit_demo(n, deg)
    fig = go.Figure()
    fig.add_scatter(x=r["x"], y=r["y"], mode="markers", name="training points (noisy)", marker=dict(symbol="circle", size=9, color="#1f77b4"))
    fig.add_scatter(x=r["grid"], y=r["fit"], mode="lines", name=f"fitted curve (degree {r['degree_used']})", line=dict(color="#d62728", dash="dash", width=3))
    fig.add_scatter(x=r["grid"], y=[math_sin(v) for v in r["grid"]], mode="lines", name="the true curve sin(2 pi x)", line=dict(color="#555555", dash="dot"))
    fig.update_layout(title="A flexible fit to few points", xaxis_title="x", yaxis_title="y", yaxis_range=[-2.5, 2.5], height=300, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "overfit")
    c1, c2 = st.columns(2)
    c1.metric("Error on the training points", f"{r['train_mse']:.4f}")
    c2.metric("Error on 200 fresh points", f"{r['val_mse']:.4f}")
    st.caption("Raise the degree with few points: the error on the training points falls toward zero while the error on fresh points grows. Add points at the same degree and the two errors come together. "
               "The G4 optimiser has the same difficulty in a different form: many trainable weights, 96 sequences.")
    ctx.api.state.observe(ctx.iid, "overfit_gap", round(r["val_mse"] - r["train_mse"], 3))


def math_sin(v: float) -> float:
    import math
    return math.sin(2 * math.pi * v)


def _test_reveal(ctx, lab: N.Lab, data: dict) -> None:
    f = data["final"]
    sel = N._cand(data, data["selected"])
    st.markdown("##### The one test result (revealed because you passed the validation questions)")
    truth = N.truth_map(lab, data["seed"])
    n_test = len(f["preds"])
    cols = st.columns(3)
    if lab.kind == "value":
        base = N.memoryless_baseline(5)
        cols[0].metric(f"Selected {data['selected']}: test mean squared error", f"{f['score']:.4f}")
        cols[1].metric("Its validation error", f"{sel['val_score']:.4f}")
        cols[2].metric("Memoryless predictor, test error", f"{base['linear_test_mse']:.4f}")
        st.caption("The test error is the error of the already-selected model on sequences that were never used to choose or train. It is one number from 40 sequences: the squared errors of single sequences vary a lot.")
    else:
        cols[0].metric(f"Selected {data['selected']}: test score", f"{int(f['score'])} of {n_test}")
        cols[1].metric("Its validation score", f"{int(sel['val_score'])} of {len(sel['val'])}")
        cols[2].metric("95 % Wilson interval for the test accuracy", _wilson_text(f["score"], n_test))
        st.caption("The test cases were scored once, after the selection. The Wilson interval shows how much a score on this few cases can move; the gap between the validation and the test score is expected to be of that size.")
    extra = [("trainable parameters" if lab.key in ("tune", "lmu") else "neurons (reported by the script)", sel["complexity"])]
    if lab.has_activity:
        extra.append(("mean spikes per test case (activity, not energy)", f["activity"]))
    if f["margins"]:
        right = [f["margins"][i] for i in f["margins"] if f["preds"][i] == truth[i]]
        wrong = [f["margins"][i] for i in f["margins"] if f["preds"][i] != truth[i]]
        extra.append(("mean margin of right answers", round(sum(right) / len(right), 3) if right else "none"))
        extra.append(("mean margin of wrong answers", round(sum(wrong) / len(wrong), 3) if wrong else "none"))
    st.dataframe(pd.DataFrame(extra, columns=["also reported", "value"]), hide_index=True)
    if lab.tags is not None:
        cs = N.condition_scores(lab, f["preds"], data["seed"])
        rows = [{"condition": k, "cases": v[1], "right": v[0]} for k, v in cs.items() if (lab.key in ("spatime", "spatune") and k in N.TIME_CONDITIONS) or lab.key not in ("spatime", "spatune")]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    tie = N.tied_with_best(lab, data)
    if tie > 1:
        st.warning(f"{tie} candidates shared the best validation score: the validation cases could not separate them, and the tie-break chose the smaller model. A test score does not settle which design is better.")
    elif not N.separated(lab, data):
        st.info("The best candidate led the runner-up narrowly on validation; that lead is within what a few cases can change, so treat the choice as provisional.")


def _trace_chart(ctx, data: dict, fresh) -> None:
    """The time-indexed trace: from the accepted evidence when it was stored with it (recomputed and re-validated on every load), else from the file supplied in this session, else an explanation."""
    fin = data["final"]
    if fresh and fresh["final"].get("trace"):
        tr, tid, source = fresh["final"]["trace"], fresh["final"]["trace_id"], "Read from the result file you supplied in this session."
    elif fin.get("trace"):
        tr, tid, source = fin["trace"], fin["trace_id"], "Reconstructed from the compact evidence stored when you passed this stage (values to the nearest thousandth)."
    else:
        st.caption("The time-indexed trace is not in the evidence stored for this stage: it was accepted before traces were stored. Supply the result file again (paste or upload it above) to see the trace; nothing else changes.")
        return
    fig = go.Figure()
    fig.add_scatter(x=[r["t"] for r in tr], y=[r["memory_sim"] for r in tr], mode="lines+markers", name="memory: similarity to the stored code", line=dict(color="#1f77b4"), marker=dict(symbol="circle", size=8))
    fig.add_scatter(x=[r["t"] for r in tr], y=[r["output_sim"] for r in tr], mode="lines+markers", name="unbinding output: similarity to the correct code", line=dict(color="#d62728", dash="dash"),
                    marker=dict(symbol="diamond", size=8))
    fig.update_layout(title=f"Test sequence {tid} (long delay, with distractor): similarity to the correct code through the timeline", xaxis_title="time step (1 step = 1 ms)",
                      yaxis_title="cosine similarity", height=330, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "trace")
    st.caption(source + " Reported by the lab script (one held-out sequence, ten time points). The memory content decays through the delay; the query in the last steps lets the output recover only as far as the memory still holds the code.")


def _analyse(ctx, lab: N.Lab, data: dict, note: str, fresh) -> None:
    mode = "run reported by you (self-reported)" if data["mode"] == "local_nengodl" else "maintainer reference result (analysis only)"
    st.success(f"Result accepted: {mode}. {note}")
    v = data["versions"]
    st.caption(f"Reported environment: Python {v['python']}, NumPy {v['numpy']}, Nengo {v['nengo']}, NengoDL {v['nengo_dl']}, TensorFlow {v['tensorflow']}; seed {data['seed']}; run time {data['seconds']:g} s as measured by the script on its own host "
               "(the course cannot verify this).")
    st.markdown("##### Candidates compared on the VALIDATION cases")
    st.dataframe(_candidate_table(lab, data), hide_index=True)
    st.caption(f"Selection rule (written into the file before training): {N.OBJECTIVE[lab.kind]}; {N.TIE_BREAK}.")
    ctx.chart(_plot_validation(lab, data), "validation")
    ctx.chart(_plot_loss(data), "loss")
    if lab.key == "lmu":
        _baseline_block(lab)
    if lab.key == "spatune":
        _data_effect_block(data)
    _detail(ctx, lab, data)
    if ctx.api.state.is_gate_instance_complete(ctx.iid):
        _test_reveal(ctx, lab, data)
        if lab.key == "spatime":
            _trace_chart(ctx, data, fresh)
    else:
        st.info("The test result is not shown yet: answer the validation questions below first. The test cases were not used for anything above.")


def _train_view(ctx, key: str, intro) -> None:
    lab = N.LABS[key]
    intro(ctx)
    _what_trained(lab)
    got = _accepted(ctx, lab)
    if got is not None:
        data, note, fresh = got
        _analyse(ctx, lab, data, note, fresh)


# ================================================================ explainers ==========================================================================================
def _tune_intro(ctx) -> None:
    st.markdown("##### Selection-rule practice (no training)")
    st.caption("The lab script picks a candidate by a fixed rule: highest validation score, ties to the smaller model, then to the first listed. Try the rule on scores you choose - it is the same function the page uses for your result.")
    c = st.columns(3)
    scores = [int(c[k].number_input(f"Validation score of {n} (of 24)", 0, 24, (20, 22, 22)[k], 1, key=ctx.k(f"practice_{k}"))) for k, n in enumerate(("A", "B", "C"))]
    sizes = (12, 48, 48)
    pick = N.select(N.LABS["tune"], [{"name": n, "val_score": s, "complexity": w} for n, s, w in zip(("A", "B", "C"), scores, sizes)])
    best = max(scores)
    tied = [n for n, s in zip(("A", "B", "C"), scores) if s == best]
    st.markdown(f"Sizes: A 12 weights, B 48, C 48. Best score **{best}** is held by {', '.join(tied)}; the rule selects **{pick}**" +
                (" because the tie goes to the smaller model (and to the one listed first when the sizes are equal too)." if len(tied) > 1 else " because it is the only best."))
    ctx.api.state.observe(ctx.iid, "practice_pick", pick)


def _lmu_intro(ctx) -> None:
    st.markdown("##### The LMU memory, computed (no training)")
    cases = N.lmu_cases(5)
    _tr, val, _te = N.LABS["lmu"].split()
    n = ctx.select("seq", "Validation sequence", list(range(len(val))), index=0)
    c = cases[val[n]]
    u = N.lmu_wave(c)
    theta = float(ctx.slider("theta", "Memory horizon theta (steps)", 2, 40, 12, 1))
    order = int(ctx.slider("order", "Order (Legendre coefficients)", 1, 12, 6, 1))
    w = M.lmu_window(u, order, theta)
    rec = M.recall_error(u, order, theta)
    fig = go.Figure()
    fig.add_scatter(x=w["steps"], y=w["truth"], mode="lines+markers", name="input", line=dict(color="#555555"), marker=dict(symbol="circle", size=6))
    ins = [k for k in w["steps"] if w["inside"][k]]
    fig.add_scatter(x=ins, y=[w["decoded"][k] for k in ins], mode="lines+markers", name="decoded from the memory (inside the horizon)", line=dict(color="#d62728", dash="dash"), marker=dict(symbol="diamond", size=7))
    fig.add_scatter(x=[len(u) - 1 - M.RECALL_LAG], y=[rec["target"]], mode="markers", name="recall target (step 19)", marker=dict(symbol="star", size=16, color="#000000"))
    fig.add_vline(x=len(u) - 1 - theta, line=dict(color="#2ca02c", dash="dot"), annotation_text="edge of the memory horizon", annotation_position="top left")
    fig.update_layout(title="What the memory holds of the input sequence at the end (outside the horizon the decode is meaningless and is not drawn)", xaxis_title="step of the input", yaxis_title="value",
                      height=340, margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "lmu")
    c1, c2, c3 = st.columns(3)
    c1.metric("Recall target (input 10 steps ago)", f"{rec['target']:.3f}")
    c2.metric("Decoded from the memory", f"{rec['decoded']:.3f}" if rec["inside"] else "outside the horizon")
    c3.metric("Absolute error", f"{rec['abs_error']:.4f}" if rec["inside"] else "not held")
    if not rec["inside"]:
        st.warning(f"A horizon of {theta:g} steps does not reach back 10.5 steps: the target is not in the memory, so no readout from it can recall it.")
    st.caption("m is the memory state, m(t+1) = A m(t) + B u(t) with A and B from the LMU derivation (zero-order hold). The decode is u(t - lag) = sum of P_i(lag / theta) m_i with shifted Legendre polynomials P_i. "
               "This is the memory alone with no learning; a trained model reads it through learned weights.")
    ctx.api.state.observe(ctx.iid, "recall_inside", rec["inside"])


def _spa_intro(ctx) -> None:
    st.markdown("##### Binding and unbinding, computed (no neurons, no training)")
    voc = M.vocabulary()
    c = st.columns(3)
    a = FAULT.index(c[0].selectbox("Code stored at role 0", FAULT, index=0, key=ctx.k("a")))
    b_opts = [f for i, f in enumerate(FAULT) if i != a]
    b = FAULT.index(c[1].selectbox("Code stored at role 1", b_opts, index=min(3, len(b_opts) - 1), key=ctx.k("b")))
    q = int(ctx.radio("query", "Query role", [0, 1], index=0, format_func=lambda x: f"role {x}"))
    noise = float(ctx.slider("noise", "Noise on the stored vector (relative size)", 0.0, 1.0, 0.0, 0.05))
    r = M.retrieve(voc, a, b, q, noise)
    fig = go.Figure()
    fig.add_bar(x=[f"code {i}" for i in range(8)], y=r["cos"], marker=dict(color=["#d62728" if i == r["truth"] else "#1f77b4" for i in range(8)], pattern=dict(shape=["x" if i == r["truth"] else "" for i in range(8)])),
                text=[f"{x:.2f}" for x in r["cos"]], textposition="auto")
    fig.update_layout(title="Cosine similarity of the unbound output to each fault code (hatched red = the code that was stored at the queried role)", yaxis_title="cosine similarity", height=300,
                      margin=dict(l=10, r=10, t=60, b=40), showlegend=False)
    ctx.chart(fig, "spa")
    st.markdown(f"Answer by the nearest-pointer rule: **code {r['answer']}**; stored at role {q}: **code {r['truth']}**; margin (top minus runner-up) **{r['margin']:.3f}**.")
    if r["answer"] != r["truth"]:
        st.warning("Wrong answer. Increase the noise or choose look-alike codes (0 with 1, 2 with 3) to see when this happens.")
    st.caption("T = ROLE0 (*) code_a + ROLE1 (*) code_b, normalised; the output is T (*) inverse(ROLE_q), an exact FFT calculation. Nengo's CircularConvolution does the same with neurons, approximately, and NengoDL trains the weights inside it. "
               "This teaching vocabulary has the same construction as the lab's (32 dimensions, look-alike pairs) but it is not the lab's `nengo.spa` vocabulary, and nothing shown here comes from your run.")
    ctx.api.state.observe(ctx.iid, "spa_answer", r["answer"])


def _spatime_intro(ctx) -> None:
    st.markdown("##### A leaky store through a delay (illustration, no training)")
    voc = M.vocabulary()
    delay = 20 if ctx.radio("delay", "Delay before the query", ["20 ms", "60 ms"], index=0).startswith("20") else 60
    dist = ctx.checkbox("dist", "A distractor pair is written into the same store half-way through the delay", False)
    tau = float(ctx.slider("tau", "Leak time constant of the store (ms)", 5, 100, 30, 5))
    r = M.leaky_trace(voc, delay, dist, tau)
    fig = go.Figure()
    fig.add_scatter(x=r["t_ms"], y=r["original"], mode="lines+markers", name="stored pair (code 4 at role 0): weight", line=dict(color="#1f77b4"), marker=dict(symbol="circle", size=5))
    if dist:
        fig.add_scatter(x=r["t_ms"], y=r["distractor"], mode="lines+markers", name="distractor pair: weight", line=dict(color="#d62728", dash="dash"), marker=dict(symbol="diamond", size=5))
    fig.update_layout(title="How much of each written pair the store still holds (relative weight)", xaxis_title="time since the pair was written (ms)", yaxis_title="relative weight", height=290,
                      margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.3))
    ctx.chart(fig, "leaky")
    st.markdown(f"At the query the original pair has weight **{r['s_orig']:.3f}**" + (f" and the distractor **{r['s_dist']:.3f}**" if dist else "") +
                f", on top of a fixed noise floor. Unbinding role 0 answers **code {r['answer']}** (the stored code is 4); margin **{r['margin']:.3f}**.")
    if r["answer"] != r["truth"]:
        st.warning("Wrong answer: with this delay and leak the stored pair no longer dominates, or the distractor outweighs it.")
    st.caption("An illustration with an assumed exponential leak, an exact FFT unbinding and a fixed noise floor: it shows why delay and a distractor matter. The real memory in the lab is a spiking-free recurrent Nengo ensemble "
               "whose time constant and size your candidates vary; its numbers come only from your run.")
    ctx.api.state.observe(ctx.iid, "leak_answer", r["answer"])


# ================================================================ views ===============================================================================================
def v_tune(ctx) -> None:
    _train_view(ctx, "tune", _tune_intro)


def v_lmu(ctx) -> None:
    _train_view(ctx, "lmu", _lmu_intro)


def v_spa(ctx) -> None:
    _train_view(ctx, "spa", _spa_intro)


def v_spatime(ctx) -> None:
    _train_view(ctx, "spatime", _spatime_intro)


def _spatune_intro(ctx) -> None:
    _overfit_demo(ctx)


def v_spatune(ctx) -> None:
    _train_view(ctx, "spatune", _spatune_intro)


VIEWS = {"tune": v_tune, "lmu": v_lmu, "spa": v_spa, "spatime": v_spatime, "spatune": v_spatune}
render, is_complete = make_lab_hidden(VIEWS)
