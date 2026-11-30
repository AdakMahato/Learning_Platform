"""Lab bench component `ccbench_speech_lab` (view `speech`): the spoken-digit analytics laboratory of CC15-M7 (stage CC15-M7-B1).

The learner listens to real recordings (Free Spoken Digit Dataset, CC BY-SA 4.0) with the label hidden until asked for, sees the waveform and a real time-frequency (spectrogram) picture, follows the
feature extraction of one frame step by step, chooses a feature family and a simple classifier, and sees every consequence on the validation clips. The held-out TEST clips and their diagnostics are shown only
after the gate has been passed. Every number comes from `ccbench_speech`; nothing is trained by an external library and no learner audio is collected."""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccbench_speech as S
from components.cognitive_computing.ccbench_common import make_lab

SYMBOLS = ("circle", "diamond", "square", "x", "triangle-up", "star")
ROLE_TEXT = {"fit": "fitting clip (used to build the model)", "validation": "validation clip (used to choose the configuration)"}


def _config_controls(ctx) -> dict:
    st.markdown("##### Build a model")
    c1, c2 = st.columns(2)
    family = ctx.radio("family", "Feature family", list(S.FAMILIES), index=S.FAMILIES.index("mfcc"), horizontal=False, format_func=lambda f: S.FAMILY_LABEL[f])
    slices = int(ctx.select("slices", "Time slices the clip is averaged into", list(S.SLICES), index=S.SLICES.index(4)))
    bands = 16
    if family != "energy_zcr":
        bands = int(ctx.select("bands", "Mel bands", list(S.BANDS), index=S.BANDS.index(16)))
    standardise = ctx.checkbox("standardise", "Standardise every feature with the mean and deviation of the fitting clips", True)
    classifier = ctx.radio("classifier", "Classifier", list(S.CLASSIFIERS), horizontal=True, format_func=lambda c: {"centroid": "Nearest class centroid", "knn": "k nearest neighbours"}[c])
    k = 3
    if classifier == "knn":
        k = int(ctx.select("k", "k (neighbours that vote)", list(S.K_VALUES), index=S.K_VALUES.index(3)))
    return S.validate_config({"family": family, "slices": slices, "bands": bands, "standardise": standardise, "classifier": classifier, "k": k})


def _clip_choices() -> list[dict]:
    """Fit and validation recordings in a fixed, label-blind order (sorted by their content hash)."""
    return sorted(S.clips("fit") + S.clips("validation"), key=lambda f: f["sha256"])


def _waveform_figure(x, name: str) -> go.Figure:
    t = [i / S.SR for i in range(len(x))]
    fig = go.Figure(go.Scatter(x=t, y=x, mode="lines", line=dict(color="#1f77b4", width=1), name="amplitude"))
    fig.update_layout(title=f"Waveform of clip (label hidden): {len(x)} samples at {S.SR} Hz = {len(x) / S.SR:.3f} s", xaxis_title="time (s)", yaxis_title="amplitude (full scale = 1)", height=240,
                      margin=dict(l=10, r=10, t=50, b=40), showlegend=False)
    return fig


def _spectrogram_figure(x) -> go.Figure:
    p = S.power_spectrogram(x)
    z = [[math.log10(v + 1e-12) for v in row] for row in p.T.tolist()]
    n_fr = p.shape[0]
    times = [(s * S.HOP + S.FRAME / 2) / S.SR for s in range(n_fr)]
    freqs = [k * S.SR / S.NFFT for k in range(p.shape[1])]
    fig = go.Figure(go.Heatmap(z=z, x=times, y=freqs, colorscale="Viridis", colorbar=dict(title="log10 power")))
    fig.update_layout(title="Spectrogram: power at each frequency and time (25 ms frames every 10 ms, pre-emphasis, Hamming window, 256-point FFT)", xaxis_title="time of the frame centre (s)", yaxis_title="frequency (Hz)",
                      height=300, margin=dict(l=10, r=10, t=60, b=40))
    return fig


def _feature_figure(vec, names: list[str]) -> go.Figure:
    fig = go.Figure(go.Bar(x=list(range(len(vec))), y=list(vec), marker=dict(color="#1f77b4", pattern=dict(shape="/")), hovertext=names))
    fig.update_layout(title=f"Feature vector of this clip ({len(vec)} numbers; hover for the name of each)", xaxis_title="feature number", yaxis_title="value (as used by the classifier)", height=260,
                      margin=dict(l=10, r=10, t=50, b=40), showlegend=False)
    return fig


def _confusion_figure(conf, title: str) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=conf, x=[str(d) for d in S.DIGITS], y=[str(d) for d in S.DIGITS], text=[[str(v) for v in r] for r in conf], texttemplate="%{text}", colorscale=[[0, "#f2e6c9"], [1, "#7a1f2b"]],
                               showscale=False, hoverinfo="skip"))
    fig.update_yaxes(autorange="reversed", title="true digit")
    fig.update_xaxes(title="predicted digit")
    fig.update_layout(title=title, height=380, margin=dict(l=10, r=10, t=50, b=40))
    return fig


def _recall_figure(recall: list[float], n_per: int, title: str) -> go.Figure:
    fig = go.Figure(go.Bar(x=[str(d) for d in S.DIGITS], y=recall, marker=dict(color="#555555", pattern=dict(shape="x")), text=[f"{r:.2f}" for r in recall], textposition="outside"))
    fig.update_layout(title=title, xaxis_title="true digit", yaxis_title="share recognised", yaxis=dict(range=[0, 1.12]), height=260, margin=dict(l=10, r=10, t=50, b=40), showlegend=False)
    return fig


# ================================================================ sections ================================================================================================
def _provenance() -> None:
    m = S.manifest()
    with st.expander("The recordings: source, licence and what was kept", expanded=False):
        st.markdown(f"**Source.** {m['dataset']}, {m['source_url']} - tag `{m['upstream_tag']}` (commit `{m['upstream_commit'][:12]}`), retrieved {m['retrieval_date']}. "
                    f"**Licence.** {m['license']} ({m['license_url']}). **Changes.** None: the 300 files are byte-identical to the upstream files and are checked against their SHA-256 every time they are read. "
                    "**Share-alike.** Anyone who redistributes these recordings must keep the attribution and the same licence (see `ATTRIBUTION.md` beside them). "
                    "**Subset.** 10 digits x 3 speakers x 10 recordings: 180 to fit the model, 60 to choose between models, 60 kept back to report. "
                    "**Split.** By recording index, following the upstream convention (indices 0-4 are its test set, 5-49 its training pool): fitting = indices 10-15, validation = 5-6, test = 0-1. "
                    "The same three voices are in every group, so this is *not* a test on a new speaker.")


def _listen(ctx) -> tuple[dict, object]:
    st.markdown("##### Listen and look (the label is hidden)")
    choices = _clip_choices()
    n = int(ctx.slider("clip", "Recording number", 0, len(choices) - 1, 0, 1))
    f = choices[n]
    raw = S.raw_bytes(f["name"])
    x = S.load_clip(f["name"])
    st.audio(raw, format="audio/wav")
    c1, c2, c3 = st.columns(3)
    c1.metric("Length", f"{len(x) / S.SR:.3f} s")
    c2.metric("Samples", len(x))
    c3.metric("Frames of 200 samples every 80", S.n_frames(len(x)))
    show = ctx.checkbox("reveal", "Show the label of this recording", False)
    st.markdown(f"**Label:** digit **{f['digit']}**, speaker {f['speaker']}, recording index {f['index']} - {ROLE_TEXT[f['role']]}." if show else "**Label:** hidden. Listen first, then tick the box to check yourself.")
    ctx.chart(_waveform_figure(x, f["name"]), "wave")
    ctx.chart(_spectrogram_figure(x), "spec")
    st.caption("The spectrogram is the real time-frequency picture of this recording: bright = more power at that frequency and time. Each column is one 25 ms frame; the frame centres are 10 ms apart.")
    return f, x


def _worked_frame(ctx, f: dict, x) -> None:
    st.markdown("##### Worked calculation: one frame of this clip")
    n_fr = S.n_frames(len(x))
    j = int(ctx.slider("frame", "Frame number", 0, n_fr - 1, min(5, n_fr - 1), 1))
    s0 = j * S.HOP
    fr = x[s0:s0 + S.FRAME]
    ms = float((fr ** 2).mean())
    crossings = int(sum(1 for a, b in zip(fr[1:], fr[:-1]) if (a < 0) != (b < 0)))
    le = math.log(ms + S.LOG_FLOOR)
    series = S.frame_series(x)
    st.markdown(f"**Givens.** The clip has n = {len(x)} samples at {S.SR} Hz. A frame is {S.FRAME} samples ({S.FRAME * 1000 // S.SR} ms) and the hop is {S.HOP} samples ({S.HOP * 1000 // S.SR} ms).  \n"
                f"**Number of frames.** 1 + floor((n - {S.FRAME}) / {S.HOP}) = 1 + floor({len(x) - S.FRAME} / {S.HOP}) = **{n_fr}**; the last partial frame is dropped.  \n"
                f"**Frame {j}.** It covers samples {s0} to {s0 + S.FRAME - 1}, that is {s0 / S.SR * 1000:.0f} ms to {(s0 + S.FRAME) / S.SR * 1000:.0f} ms.  \n"
                f"**Energy.** mean square = (sum of the {S.FRAME} squared samples) / {S.FRAME} = {float((fr ** 2).sum()):.6f} / {S.FRAME} = **{ms:.3e}**; log energy = ln(mean square + 1e-10) = **{le:.3f}**.  \n"
                f"**Zero crossings.** Neighbouring samples of opposite sign: **{crossings}** of {S.FRAME - 1} pairs, so the rate is {crossings}/{S.FRAME - 1} = **{crossings / (S.FRAME - 1):.4f}**.")
    ok = math.isclose(le, float(series["log_energy"][j]), abs_tol=1e-9) and math.isclose(crossings / (S.FRAME - 1), float(series["zcr"][j]), abs_tol=1e-12)
    st.caption(("Sanity check passed: the hand calculation equals the value the pipeline computes for this frame. " if ok else "Sanity check FAILED: the hand calculation differs from the pipeline. ") +
               "A frame in a quiet stretch has a very negative log energy; a hissing sound such as the 's' of 'six' has many zero crossings, a low vowel few.")
    ctx.api.state.observe(ctx.iid, "worked_frame", j)


def _model_panel(ctx, f: dict, cfg: dict) -> None:
    key_cfg = cfg
    dim = S.feature_dim(cfg["family"], cfg["slices"], cfg["bands"] if cfg["family"] != "energy_zcr" else 16)
    names = S.feature_names(cfg["family"], cfg["slices"], cfg["bands"] if cfg["family"] != "energy_zcr" else 16)
    st.markdown(f"**This configuration:** {S.FAMILY_LABEL[cfg['family']]}; {cfg['slices']} time slices; " + (f"{cfg['bands']} mel bands; " if cfg["family"] != "energy_zcr" else "") +
                ("standardised; " if cfg["standardise"] else "NOT standardised; ") + ("nearest centroid." if cfg["classifier"] == "centroid" else f"{cfg['k']} nearest neighbours.") + f" Each clip becomes {dim} numbers.")
    role_rows = S.clips(f["role"])
    idx = next(i for i, r in enumerate(role_rows) if r["name"] == f["name"])
    x_row = S.feature_matrix(cfg, f["role"])[idx]
    ctx.chart(_feature_figure(x_row, names), "features")
    p = S.predict_matrix(key_cfg, f["role"])
    pred, margin = int(p["pred"][idx]), float(p["margin"][idx])
    if cfg["classifier"] == "centroid":
        rows = [{"digit": d, "distance to its centroid": float(p["scores"][idx][d])} for d in S.DIGITS]
        st.dataframe(pd.DataFrame(rows).sort_values("distance to its centroid"), hide_index=True)
        st.markdown(f"Predicted digit: **{pred}**. Distance margin (second-nearest minus nearest): **{margin:.3f}** - a small margin means the clip sits almost as close to another class.")
    else:
        votes = p["scores"][idx]
        st.dataframe(pd.DataFrame([{"digit": d, "votes": int(votes[d])} for d in S.DIGITS if votes[d] > 0]), hide_index=True)
        st.markdown(f"Predicted digit: **{pred}** with {int(max(votes))} of {cfg['k']} votes (confidence {margin:.2f}).")
    if f["role"] == "fit":
        st.info("This recording is one of the fitting clips, so the model has already seen it: its prediction is not evidence of anything. Move to a validation recording for an honest check.")
    ctx.api.state.observe(ctx.iid, "pred", pred)


def _validation(ctx, cfg: dict) -> None:
    ev = S.evaluate(cfg, "validation")
    st.markdown("##### How this configuration does on the 60 validation clips")
    c1, c2 = st.columns(2)
    c1.metric("Validation clips right", f"{ev['correct']} of {ev['n']}")
    c2.metric("Features per clip", S.feature_dim(cfg["family"], cfg["slices"], cfg["bands"] if cfg["family"] != "energy_zcr" else 16))
    ctx.chart(_confusion_figure(ev["confusion"], "Validation confusion matrix (rows: true digit, columns: predicted digit; numbers are clips)"), "confusion")
    ctx.chart(_recall_figure(ev["recall"], 6, "Share of each digit's validation clips recognised (6 per digit)"), "recall")
    p = S.predict_matrix(cfg, "validation")
    names = [c["name"] for c in S.clips("validation")]
    wrong = [i for i in range(ev["n"]) if ev["pred"][i] != S.labels("validation")[i]]
    if wrong:
        med = sorted(float(m) for m in p["margin"])[len(p["margin"]) // 2]
        rows = [{"recording": names[i], "true digit": int(S.labels("validation")[i]), "predicted": ev["pred"][i], "margin": round(float(p["margin"][i]), 3),
                 "reading": "confident error (margin above the median of all clips)" if p["margin"][i] > med else "borderline (small margin: the model was unsure)"} for i in wrong]
        st.markdown("**Misclassified validation clips.** A confident error is a real model failure; a borderline one is uncertainty that a different feature set or a few more examples might resolve.")
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        st.success("No validation clip is misclassified by this configuration.")
    ctx.api.state.observe(ctx.iid, "val_correct", ev["correct"])


def _fixed_table(ctx) -> None:
    st.markdown("##### Six fixed configurations, chosen the same way")
    rows = [{"configuration": r["text"], "features per clip": r["dim"], "validation clips right (of 60)": r["correct"]} for r in S.validation_table()]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(f"Selection rule, fixed before looking at any test clip: {S.SELECT_RULE}. Every number above uses the fitting clips to build the model and the validation clips to score it.")


def _test_reveal(ctx, cfg: dict) -> None:
    best = S.select_config()
    st.markdown("##### The held-out test clips (revealed because you passed the validation questions)")
    ev = S.evaluate(S.CONFIGS[best], "test")
    val = S.evaluate(S.CONFIGS[best], "validation")
    lo, hi = _wilson(ev["correct"], ev["n"])
    c = st.columns(3)
    c[0].metric(f"Selected configuration {best}: test clips right", f"{ev['correct']} of {ev['n']}")
    c[1].metric("Its validation clips right", f"{val['correct']} of {val['n']}")
    c[2].metric("95 % Wilson interval for test accuracy", f"{lo:.3f} to {hi:.3f}")
    ctx.chart(_confusion_figure(ev["confusion"], f"Test confusion matrix of configuration {best}"), "tconfusion")
    ctx.chart(_recall_figure(ev["recall"], 6, f"Share of each digit's test clips recognised, configuration {best} (6 per digit)"), "trecall")
    p = S.predict_matrix(S.CONFIGS[best], "test")
    names = [c["name"] for c in S.clips("test")]
    truth = S.labels("test")
    wrong = [i for i in range(ev["n"]) if ev["pred"][i] != truth[i]]
    if wrong:
        st.dataframe(pd.DataFrame([{"recording": names[i], "true digit": int(truth[i]), "predicted": ev["pred"][i], "margin": round(float(p["margin"][i]), 3)} for i in wrong]), hide_index=True)
    own = S.evaluate(cfg, "test")
    st.caption(f"Your current controls would score {own['correct']} of {own['n']} on the test clips. That number is shown for comparison only: choosing a configuration because of it would use the test clips to select, which is exactly what they must not do. "
               "The gap between validation and test is of the size the Wilson interval allows for 60 clips; all three speakers were also in the fitting clips, so this does not measure performance on a new voice.")


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def v_speech(ctx) -> None:
    try:
        S.manifest()
    except S.SpeechDataError as e:
        st.error(f"The recordings cannot be used: {e}")
        return
    _provenance()
    try:
        f, x = _listen(ctx)
        _worked_frame(ctx, f, x)
        cfg = _config_controls(ctx)
        _model_panel(ctx, f, cfg)
        _validation(ctx, cfg)
        _fixed_table(ctx)
    except S.SpeechDataError as e:
        st.error(f"A recording failed its integrity check: {e}")
        return
    if ctx.api.state.is_gate_instance_complete(ctx.iid):
        _test_reveal(ctx, cfg)
    else:
        st.info("The test clips are not used or shown yet: answer the validation questions below first.")


# ================================================================ the speaker-disjoint comparison (CC15-M7-B2) ====================================================================
ROLE_NAME = {"fit": "fitting clips", "validation": "validation clips", "test": "recording-split test clips", "speaker_test": "unseen-speaker test clips"}
PREDICTIONS = ["Lower than on the recording-split test", "About the same", "Higher than on the recording-split test"]


def _split_table() -> pd.DataFrame:
    rows = []
    for r in S.speaker_table():
        rows.append({"speaker": r["speaker"], "published description": r["metadata"], **{ROLE_NAME[k]: r[k] for k in S.ALL_ROLES}})
    return pd.DataFrame(rows)


def _recall_compare_figure(a: list[float], b: list[float]) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=[str(d) for d in S.DIGITS], y=a, name="recording-split test (same voices as the fitting clips)", marker=dict(color="#1f77b4", pattern=dict(shape="/")))
    fig.add_bar(x=[str(d) for d in S.DIGITS], y=b, name="unseen speakers", marker=dict(color="#d62728", pattern=dict(shape="x")))
    fig.update_layout(barmode="group", title="Share of each digit recognised: same voices against unseen voices", xaxis_title="true digit", yaxis_title="share recognised", yaxis=dict(range=[0, 1.05]), height=320,
                      margin=dict(l=10, r=10, t=60, b=40), legend=dict(orientation="h", y=-0.35))
    return fig


def _speaker_reveal(ctx, cfg: dict) -> None:
    best = S.select_config()
    st.markdown("##### Both evaluations side by side (revealed because you passed the questions)")
    cmp_ = S.compare_modes(best)
    rec, spk = cmp_["record"], cmp_["speaker"]
    c = st.columns(3)
    c[0].metric(f"Configuration {best}: recording-split test", f"{rec['correct']} of {rec['n']}")
    c[1].metric(f"Configuration {best}: unseen speakers", f"{spk['correct']} of {spk['n']}")
    diff = 100 * (spk["correct"] / spk["n"] - rec["correct"] / rec["n"])
    c[2].metric("Difference (percentage points)", f"{diff:+.1f}")
    st.markdown(f"95 % Wilson intervals: recording split **{rec['wilson'][0]:.3f} to {rec['wilson'][1]:.3f}**, unseen speakers **{spk['wilson'][0]:.3f} to {spk['wilson'][1]:.3f}**. "
                f"The configuration was chosen on the {cmp_['validation']['n']} development validation clips before any unseen-speaker clip was scored; the unseen-speaker clips were used for nothing else.")
    st.dataframe(pd.DataFrame([{"speaker": r["speaker"], "clips right": r["correct"], "clips": r["n"], "share": round(r["correct"] / r["n"], 3)} for r in spk["per_speaker"]]), hide_index=True)
    ctx.chart(_recall_compare_figure(rec["recall"], spk["recall"]), "recallcmp")
    c1, c2 = st.columns(2)
    with c1:
        ctx.chart(_confusion_figure(rec["confusion"], f"Recording-split test, configuration {best}"), "confrec")
    with c2:
        ctx.chart(_confusion_figure(spk["confusion"], f"Unseen speakers, configuration {best}"), "confspk")
    names = [f["name"] for f in S.clips(S.SPEAKER_ROLE)]
    truth = S.labels(S.SPEAKER_ROLE)
    wrong = [i for i in range(spk["n"]) if spk["pred"][i] != truth[i]]
    if wrong:
        st.markdown("**Unseen-speaker clips the model got wrong**")
        st.dataframe(pd.DataFrame([{"recording": names[i], "true digit": int(truth[i]), "predicted": spk["pred"][i]} for i in wrong]), hide_index=True)
    guess = st.session_state.get(ctx.k("predict"))
    if guess:
        observed = "lower" if diff < -1e-9 else "higher" if diff > 1e-9 else "equal"
        st.caption(f"You expected: {guess.lower()}. Observed: {observed} ({diff:+.1f} points). Your expectation is not graded.")
    if cfg != S.CONFIGS[best]:
        own = S.compare_modes("your controls", cfg)
        st.caption(f"Your current controls: recording split {own['record']['correct']} of {own['record']['n']}, unseen speakers {own['speaker']['correct']} of {own['speaker']['n']}. This is shown for comparison only: "
                   "choosing a configuration because of an unseen-speaker score would turn those speakers into selection data.")
    st.markdown("**Reading the difference.** Ten digits and three new voices: with 90 clips each result has a wide interval, and the difference between the two modes is evidence about these three voices only. "
                "A drop from the recording split to unseen speakers measures how much the model relied on the voices it had already heard; no drop would not show robustness to accents, other speakers, noise or continuous speech. "
                "All six speakers in this dataset are male and four of them speak with a non-American accent (the published descriptions are in the table above).")
    ctx.api.state.observe(ctx.iid, "revealed", 1)


def v_speaker(ctx) -> None:
    try:
        S.manifest()
    except S.SpeechDataError as e:
        st.error(f"The recordings cannot be used: {e}")
        return
    _provenance()
    st.markdown("##### Two ways to test the same model")
    st.markdown("**Recording split.** The model hears the clips of three speakers (jackson, nicolas, theo); it is tested on *other recordings of the same three voices*. "
                "**Unseen speakers.** It is tested on 90 recordings of three speakers (george, lucas, yweweler) whose voices were never in the fitting or validation clips and were never used to choose anything. "
                "Everything about the model - features, standardisation, classifier, and which configuration is selected - is decided on the development speakers' validation clips alone.")
    st.dataframe(_split_table(), hide_index=True)
    try:
        cfg = _config_controls(ctx)
        _validation(ctx, cfg)
        _fixed_table(ctx)
    except S.SpeechDataError as e:
        st.error(f"A recording failed its integrity check: {e}")
        return
    ctx.radio("predict", "Before you answer: how do you expect the accuracy on unseen speakers to compare with the recording-split test? (not graded; kept for this session)", PREDICTIONS, index=1, horizontal=False)
    if ctx.api.state.is_gate_instance_complete(ctx.iid):
        _speaker_reveal(ctx, cfg)
    else:
        st.info("The unseen-speaker clips are not scored or shown yet: answer the questions below first. They test what the two evaluations measure, not a result.")


VIEWS = {"speech": v_speech, "speaker": v_speaker}
render, is_complete = make_lab(VIEWS)
