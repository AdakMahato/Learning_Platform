"""The Cognitive Computing Sandbox page (course-owned renderer): six experiment tools over the pure models in ccx_sandbox_models, plus the existing Arc 1 playground. Every tool has a goal and scenario, bounded controls with defaults,
presets, reset, live numbers and a figure, formulas with step-by-step workings, a "what changed and why" read-out against the baseline, limits and provenance, and links to the matching concepts and missions.
Widget keys all start with `ccx_sb_`. Nothing here writes mission progress, labbook artifacts or any assessment state: tools are exploratory and unsaved."""

from __future__ import annotations

import math
from typing import Any, Callable

import streamlit as st

from components.cognitive_computing import ccx_atlas as A
from components.cognitive_computing import ccx_figures as F
from components.cognitive_computing import ccx_sandbox_models as SM

KEY_OPEN, KEY_Q = "ccx_sb_open", "ccx_sb_q"


def _k(tool: str, field: str) -> str:
    return f"ccx_sb_{tool}_{field}"


def _fmt(x: Any, n: int = 4) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x:.{n}g}"
    return str(x)


def _init(tool: str, defaults: dict[str, Any]) -> None:
    for f, v in defaults.items():
        st.session_state.setdefault(_k(tool, f), v)


def _set(tool: str, values: dict[str, Any]) -> None:
    for f, v in values.items():
        st.session_state[_k(tool, f)] = v


def _controls_header(tool: str, defaults: dict[str, Any], presets: dict[str, dict[str, Any]]) -> None:
    c1, c2, c3 = st.columns([3, 1, 1])
    name = c1.selectbox("Preset experiment", list(presets), key=_k(tool, "preset"))
    c2.button("Apply preset", key=_k(tool, "apply"), on_click=lambda: _set(tool, presets[st.session_state[_k(tool, "preset")]]))
    c3.button("Reset to defaults", key=_k(tool, "reset"), on_click=lambda: _set(tool, defaults))


def _changes(pairs: list[tuple[str, Any, Any]]) -> None:
    st.markdown("##### What changed, and why?")
    diffs = [f"- **{label}**: {_fmt(a)} in the baseline run, {_fmt(b)} now." for label, a, b in pairs if a != b]
    if diffs:
        st.markdown("Compared with the baseline run (the default settings):\n" + "\n".join(diffs))
        st.caption("Before moving the next control, predict which of these numbers will change and in which direction; then check.")
    else:
        st.markdown("Nothing differs from the baseline run. Move a control and watch which numbers change; the formulas above say why.")


def _links(concept_ids: list[str], missions: list[str]) -> None:
    st.markdown("##### Concepts and missions")
    by_id = {e["id"]: e for e in A.all_entries()}
    cols = st.columns(max(1, min(len(concept_ids), 3)))
    for i, cid in enumerate(concept_ids):
        if cid in by_id and cols[i % len(cols)].button("Concept: " + by_id[cid]["title"], key=f"ccx_sb_link_{cid}"):
            st.session_state["ccx_open"] = cid
            try:
                from components import layout
                st.switch_page(layout.CONCEPTS_PAGE_PATH)
            except Exception:
                st.info("Open the Concepts page from the sidebar to read it.")
    st.caption("Related missions: " + ", ".join(missions))


# ------------------------------------------------------------------------------------------------------------------------------------------------ tool 1
D1 = {"threshold": 35.0, "persistence": 1}
P1 = {"Baseline rule (35 deg C)": D1, "Low threshold (30.5 deg C)": {"threshold": 30.5, "persistence": 1}, "High threshold (38 deg C)": {"threshold": 38.0, "persistence": 1}, "Baseline + persistence of 2 readings": {"threshold": 35.0, "persistence": 2}}


def tool_threshold() -> None:
    t = "threshold"; _init(t, D1 | {"preset": list(P1)[0]})
    _controls_header(t, D1, P1)
    th = st.slider("Alarm threshold (deg C)", 28.0, 40.0, step=0.5, key=_k(t, "threshold"), help="The rule alarms when a reading is at or above this value. Lower values catch more of the fault and raise more false alarms.")
    k = st.slider("Readings in a row needed (persistence)", 1, 5, key=_k(t, "persistence"), help="Require this many consecutive readings at or above the threshold before alarming: fewer false alarms, later detection.")
    try:
        r, base = SM.decision_threshold(th, k), SM.decision_threshold(**D1)
    except ValueError as e:
        st.error(f"Invalid setting: {e}"); return
    a, b = r["fault_window"]
    m = st.columns(4)
    m[0].metric("True positives", r["tp"]); m[1].metric("False positives", r["fp"]); m[2].metric("False negatives (missed)", r["fn"]); m[3].metric("True negatives", r["tn"])
    m = st.columns(3)
    m[0].metric("Precision", _fmt(r["precision"], 3), help="TP / (TP + FP); n/a if there were no alarms"); m[1].metric("Recall", _fmt(r["recall"], 3), help="TP / (TP + FN)"); m[2].metric("Detection delay (readings)", _fmt(r["delay"]), help="first alarm inside the fault minus the fault start; n/a if never detected")
    st.plotly_chart(F.threshold_figure(r), width="stretch", key=_k(t, "fig"))
    st.caption(f"In words: alarms at readings {r['alarms'] or 'none'}; the true fault covers readings {a} to {b}. {r['tp']} alarms fall inside it and {r['fp']} outside it; {r['fn']} fault readings raise no alarm.")
    with st.expander("How the numbers arise (formulas and workings)"):
        st.markdown("Alarm at reading i when the last *persistence* readings are all >= the threshold. Precision = TP / (TP + FP). Recall = TP / (TP + FN). Delay = first alarm inside the fault - fault start (reading 8).")
        for step in A._w_confusion({"threshold": th, "persistence": k})["steps"]:
            st.markdown("- " + step)
    _changes([("False positives", base["fp"], r["fp"]), ("Missed fault readings", base["fn"], r["fn"]), ("Detection delay", base["delay"], r["delay"]), ("Precision", base["precision"], r["precision"]), ("Recall", base["recall"], r["recall"])])
    st.caption("Limits and provenance: a synthetic 20-reading temperature record with one fault window (readings 8-13) and one harmless spike (reading 3). Counts from 20 readings illustrate the trade-off; they are not performance estimates.")
    _links(["confusion_outcomes"], ["CC0-M3", "CC0-M4"])


# ------------------------------------------------------------------------------------------------------------------------------------------------ tool 2
D2 = {"store_b": True, "target": "A", "flipped": [0]}
P2 = {"Repair one flipped unit (A and B stored)": D2, "Half the units flipped": {"store_b": True, "target": "A", "flipped": [0, 1, 2, 3]}, "Every unit flipped (the inverse of A)": {"store_b": False, "target": "A", "flipped": list(range(8))}, "No damage": {"store_b": True, "target": "A", "flipped": []}}


def tool_hopfield() -> None:
    t = "hopfield"; _init(t, D2 | {"preset": list(P2)[0]})
    _controls_header(t, D2, P2)
    store_b = st.toggle("Also store pattern B (adds crosstalk between memories)", key=_k(t, "store_b"))
    stored = ["A", "B"] if store_b else ["A"]
    if st.session_state[_k(t, "target")] not in stored:
        st.session_state[_k(t, "target")] = "A"
    target = st.radio("Pattern to damage and recall", stored, key=_k(t, "target"), horizontal=True)
    flipped = st.multiselect("Units to flip in the cue (0-7)", list(range(8)), key=_k(t, "flipped"), help="Flipping a unit changes its sign in the cue. Eight flips give the exact inverse of the pattern.")
    try:
        r = SM.hopfield_recall(stored, target, flipped)
    except ValueError as e:
        st.error(f"Invalid setting: {e}"); return
    base = SM.hopfield_recall(["A", "B"], "A", [0])
    st.markdown(f"Pattern A = {A._signs(SM.HOPFIELD_PATTERNS['A'])}, pattern B = {A._signs(SM.HOPFIELD_PATTERNS['B'])} (orthogonal, 8 units).")
    m = st.columns(3)
    m[0].metric("Outcome", r["verdict"]); m[1].metric("Sweeps until stable", r["sweeps"]); m[2].metric("Energy: cue to final", f"{r['trace'][0]['energy']:.3g} to {r['trace'][-1]['energy']:.3g}")
    st.markdown(f"Cue {A._signs(r['cue'])} -> final {A._signs(r['final'])}; units still different from {target}: {r['hamming_to'][target]}.")
    st.plotly_chart(F.hopfield_figure(r), width="stretch", key=_k(t, "fig"))
    st.caption("In words: energy never rises during the updates; a stable state is reached when a whole sweep changes nothing. The dotted line is the energy of the stored pattern.")
    with st.expander("How the numbers arise (formulas and workings)"):
        st.markdown("Weights w_ij = (1/8) x sum over stored patterns of xi_i xi_j (zero diagonal). Local field h_i = sum_j w_ij s_j; unit i takes the sign of h_i (it keeps its value if h_i = 0). Energy E = -sum_(i<j) w_ij s_i s_j.")
        if flipped:
            w = r["weights"]; i = r["flipped"][0]; h = sum(w[i][j] * r["cue"][j] for j in range(8))
            st.markdown(f"- Unit {i} in the cue is {r['cue'][i]:+d}; its local field is h_{i} = {h:.4g}, so it becomes {'+1' if h > 0 else ('-1' if h < 0 else 'unchanged')} when it is updated first in its turn.")
        for tr in r["trace"]:
            st.markdown(f"- Sweep {tr['sweep']}: state {A._signs(tr['state'])}, energy {tr['energy']:.4g}.")
    _changes([("Outcome", base["verdict"], r["verdict"]), ("Sweeps until stable", base["sweeps"], r["sweeps"]), ("Final energy", base["trace"][-1]["energy"], r["trace"][-1]["energy"])])
    st.caption("Limits and provenance: eight units and two hand-chosen orthogonal patterns; capacity is tiny, and the inverse of a stored pattern is also stable. Not a model of biological memory.")
    _links(["hopfield_memory", "boltzmann_temperature"], ["CC2-M1", "CC2-M3", "CC2-M4", "CC2-M5"])


# ------------------------------------------------------------------------------------------------------------------------------------------------ tool 3
D3 = {"eta": 0.1, "a": 2.0, "c": 3.0, "theta0": 0.0, "steps": 12}
P3 = {"Steady convergence (eta 0.1)": D3, "Overshoot and settle (eta 0.75)": D3 | {"eta": 0.75}, "Never settles (eta 1.0)": D3 | {"eta": 1.0}, "Divergence (eta 1.2)": D3 | {"eta": 1.2}}


def tool_gradient() -> None:
    t = "gradient"; _init(t, D3 | {"preset": list(P3)[0]})
    _controls_header(t, D3, P3)
    eta = st.slider("Learning rate eta", 0.01, 1.5, step=0.01, key=_k(t, "eta"), help="Step length. For this loss the safe limit is 2 / a.")
    a = st.slider("Curvature a (how steep the bowl is)", 0.5, 4.0, step=0.5, key=_k(t, "a"))
    c = st.slider("Minimum c (the best parameter value)", -5.0, 5.0, step=0.5, key=_k(t, "c"))
    th0 = st.slider("Starting value theta_0", -8.0, 8.0, step=0.5, key=_k(t, "theta0"))
    steps = st.slider("Number of steps", 1, 40, key=_k(t, "steps"))
    try:
        r, base = SM.gradient_descent(eta, a, c, th0, steps), SM.gradient_descent(**D3)
    except ValueError as e:
        st.error(f"Invalid setting: {e}"); return
    rows = r["rows"]
    m = st.columns(3)
    m[0].metric("Shrink factor per step (1 - eta a)", _fmt(r["factor"], 4)); m[1].metric("Final theta", _fmt(rows[-1]["theta"], 5)); m[2].metric("Final loss", _fmt(rows[-1]["loss"], 4))
    st.markdown(f"**Verdict:** {r['kind']}. Stable learning rates for this curvature: eta < 2 / a = {r['stable_eta_limit']:.4g}.")
    c1, c2 = st.columns(2)
    c1.plotly_chart(F.theta_figure(r), width="stretch", key=_k(t, "fig1")); c2.plotly_chart(F.gradient_figure({f"eta = {eta:g}": r}), width="stretch", key=_k(t, "fig2"))
    st.caption(f"In words: starting at theta = {th0:g} the parameter moves to {rows[-1]['theta']:.5g} after {steps} step(s) against a minimum at {c:g}; the loss goes from {rows[0]['loss']:.4g} to {rows[-1]['loss']:.4g}.")
    with st.expander("How the numbers arise (formulas and workings)"):
        st.markdown("Loss L(theta) = 0.5 a (theta - c)^2; gradient g = a (theta - c); step theta' = theta - eta g. Each step multiplies the distance to c by (1 - eta a), so theta_t = c - (c - theta_0)(1 - eta a)^t.")
        for step in A._w_gradient({"eta": eta, "a": a, "c": c, "theta0": th0, "steps": steps})["steps"]:
            st.markdown("- " + step)
        st.dataframe([{"t": x["t"], "theta": round(x["theta"], 6), "gradient": round(x["gradient"], 6), "loss": round(x["loss"], 6)} for x in rows], width="stretch", hide_index=True)
    _changes([("Shrink factor", base["factor"], r["factor"]), ("Final theta", base["rows"][-1]["theta"], rows[-1]["theta"]), ("Final loss", base["rows"][-1]["loss"], rows[-1]["loss"])])
    st.caption("Limits and provenance: a one-parameter quadratic bowl with exact gradients; real losses have many parameters, noise and no such tidy formula. Not trained on data.")
    _links(["gradient_step"], ["CC5-M2", "CC5-M4"])


# ------------------------------------------------------------------------------------------------------------------------------------------------ tool 4
D4 = {"w": 0.5, "u": 1.0, "steps": 10}
P4 = {"Plain memory loss (w 0.5)": D4, "Strong recurrence (w 1.0)": D4 | {"w": 1.0}, "Negative recurrence (w -0.9)": D4 | {"w": -0.9}, "No recurrence (w 0)": D4 | {"w": 0.0}}


def tool_recurrent() -> None:
    t = "recurrent"; _init(t, D4 | {"preset": list(P4)[0]})
    _controls_header(t, D4, P4)
    w = st.slider("Recurrent weight w", -1.5, 1.5, step=0.05, key=_k(t, "w"), help="How strongly the previous state feeds the next one.")
    u = st.slider("Input weight u", 0.2, 2.0, step=0.1, key=_k(t, "u"))
    T = st.slider("Sequence length T (steps)", 2, 30, key=_k(t, "steps"))
    try:
        r, base = SM.recurrent_gradient(w, u, T), SM.recurrent_gradient(**D4)
    except ValueError as e:
        st.error(f"Invalid setting: {e}"); return
    m = st.columns(3)
    m[0].metric(f"Final state h_{T}", _fmt(r["h"][-1], 4)); m[1].metric(f"|dh_{T}/dh_1|", f"{r['magnitude']:.3g}"); m[2].metric("Verdict", r["kind"])
    c1, c2 = st.columns(2)
    c1.plotly_chart(F.recurrent_figure({f"w = {w:g}": r}), width="stretch", key=_k(t, "fig1")); c2.plotly_chart(F.cumulative_product_figure(r), width="stretch", key=_k(t, "fig2"))
    st.caption(f"In words: an input of 1 arrives at step 1 and the state decays to {r['h'][-1]:.4g} by step {T}; the first input's influence on the last state is a product of {len(r['factors'])} factors with magnitude {r['magnitude']:.3g}.")
    with st.expander("How the numbers arise (formulas and workings)"):
        st.markdown("h_t = tanh(w h_(t-1) + u x_t) with x_1 = 1 and 0 afterwards, h_0 = 0. dh_t/dh_(t-1) = w (1 - h_t^2). The influence of h_1 on h_T is the product of these factors for t = 2..T.")
        for step in A._w_vanishing({"w": w, "u": u, "steps": T})["steps"]:
            st.markdown("- " + step)
    _changes([("Final state", base["h"][-1], r["h"][-1]), ("Gradient magnitude", base["magnitude"], r["magnitude"]), ("Verdict", base["kind"], r["kind"])])
    st.caption("Limits and provenance: one tanh unit and an impulse input; real networks multiply matrices, and gates (LSTM/GRU) change the factors. The product is checked against a finite-difference run in the tests.")
    _links(["recurrent_state", "vanishing_gradient"], ["CC3-M2", "CC3-M3", "CC6-M3"])


# ------------------------------------------------------------------------------------------------------------------------------------------------ tool 5
D5 = {"alpha": 0.9, "v_th": 0.6, "current": 1.0, "steps": 40, "refractory": 0}
P5 = {"Regular spiking (default)": D5, "Stronger input (I = 2)": D5 | {"current": 2.0}, "Input below threshold (I = 0.5)": D5 | {"current": 0.5}, "Refractory pause of 3 steps": D5 | {"refractory": 3}, "Fast leak (alpha 0.5)": D5 | {"alpha": 0.5}}


def tool_lif() -> None:
    t = "lif"; _init(t, D5 | {"preset": list(P5)[0]})
    _controls_header(t, D5, P5)
    alpha = st.slider("Leak factor alpha (fraction of voltage kept each step)", 0.0, 0.99, step=0.01, key=_k(t, "alpha"))
    th = st.slider("Threshold", 0.1, 2.0, step=0.05, key=_k(t, "v_th"))
    cur = st.slider("Input current I (normalised)", 0.0, 3.0, step=0.05, key=_k(t, "current"))
    ref = st.slider("Refractory steps after a spike", 0, 10, key=_k(t, "refractory"))
    T = st.slider("Steps simulated", 5, 100, key=_k(t, "steps"))
    try:
        r, base = SM.lif_neuron(alpha, th, cur, T, ref), SM.lif_neuron(**D5)
    except ValueError as e:
        st.error(f"Invalid setting: {e}"); return
    m = st.columns(4)
    m[0].metric("Spikes", len(r["spikes"])); m[1].metric("Rate (spikes per step)", _fmt(r["rate"], 3)); m[2].metric("First spike at step", _fmt(r["first_spike"])); m[3].metric("Intervals between spikes", ", ".join(map(str, r["intervals"][:6])) or "n/a")
    if not r["can_fire"]:
        st.warning(f"The input I = {cur:g} is below the threshold {th:g}: the voltage can only approach I from below, so this neuron never fires however long you wait.")
    st.plotly_chart(F.lif_figure(r), width="stretch", key=_k(t, "fig"))
    st.caption(f"In words: the voltage rises towards the input value {cur:g}; each time it reaches {th:g} the neuron spikes and resets to 0. Spikes at steps {r['spikes'] or 'none'}.")
    with st.expander("How the numbers arise (formulas and workings)"):
        st.markdown("v_t = alpha v_(t-1) + (1 - alpha) I (exact leak). From rest v_t = I (1 - alpha^t). A spike occurs when v_t >= threshold (equality fires); then v resets to 0 and integration pauses for the refractory steps. Rate = spikes / steps.")
        if cur > th:
            st.markdown(f"- First crossing: t = ceil(ln(1 - {th:g}/{cur:g}) / ln({alpha:g})) = ceil({math.log(1 - th / cur) / math.log(alpha):.4g}) = {math.ceil(math.log(1 - th / cur) / math.log(alpha))}." if 0 < alpha < 1 else "- With alpha = 0 the voltage jumps straight to I and the first step spikes.")
        st.markdown(f"- Spikes at {r['spikes']}; rate = {len(r['spikes'])} / {T} = {r['rate']:.4g}.")
    _changes([("Spike count", len(base["spikes"]), len(r["spikes"])), ("Rate", base["rate"], r["rate"]), ("First spike", base["first_spike"], r["first_spike"])])
    st.caption("Limits and provenance: normalised teaching units, a computational model rather than a biological or hardware claim. The same convention as the Arc 7 missions; spike times are checked against the course engine in the tests.")
    _links(["lif_neuron", "rate_vs_timing"], ["CC7-M2", "CC7-M3", "CC7-M4", "CC7-M5"])


# ------------------------------------------------------------------------------------------------------------------------------------------------ tool 6
D6 = {"prior": 0.05, "present": ["vibration", "heat", "report"], "double": [], "cfa": 1.0, "cmiss": 9.0}
P6 = {"All three pieces of evidence": D6, "No evidence yet": D6 | {"present": []}, "One alarm only": D6 | {"present": ["vibration"]}, "Counting one alarm twice (a mistake)": D6 | {"double": ["vibration"]}, "A costly false alarm": D6 | {"cfa": 20.0}}


def tool_fusion() -> None:
    t = "fusion"; _init(t, D6 | {"preset": list(P6)[0]})
    _controls_header(t, D6, P6)
    prior = st.slider("Prior probability of a fault", 0.01, 0.5, step=0.01, key=_k(t, "prior"))
    present = st.multiselect("Evidence observed", list(SM.EVIDENCE_ITEMS), key=_k(t, "present"), format_func=lambda k: f"{SM.EVIDENCE_ITEMS[k][0]} (likelihood ratio {SM.EVIDENCE_ITEMS[k][1]:g})")
    st.session_state[_k(t, "double")] = [d for d in st.session_state[_k(t, "double")] if d in present]
    dbl = st.multiselect("Count this evidence twice (a deliberate mistake)", present, key=_k(t, "double"), format_func=lambda k: SM.EVIDENCE_ITEMS[k][0])
    c1, c2 = st.columns(2)
    cfa = c1.number_input("Cost of a false alarm", 0.1, 100.0, step=0.5, key=_k(t, "cfa")); cmiss = c2.number_input("Cost of a miss", 0.1, 100.0, step=0.5, key=_k(t, "cmiss"))
    try:
        r, base = SM.evidence_fusion(prior, present, dbl, cfa, cmiss), SM.evidence_fusion(0.05, D6["present"])
    except ValueError as e:
        st.error(f"Invalid setting: {e}"); return
    m = st.columns(3)
    m[0].metric("Posterior probability of a fault", _fmt(r["posterior"], 4)); m[1].metric("Posterior odds", _fmt(r["posterior_odds"], 4)); m[2].metric("Decision", "act" if r["act"] else "do not act", help=f"Act when P >= cost of a false alarm / (cost of a false alarm + cost of a miss) = {r['decision_threshold']:.4g}")
    st.plotly_chart(F.fusion_figure(r), width="stretch", key=_k(t, "fig"))
    st.caption(f"In words: the probability starts at the prior {prior:g} and each piece of evidence multiplies the odds; it ends at {r['posterior']:.4g}, {'above' if r['act'] else 'below'} the action threshold {r['decision_threshold']:.4g}.")
    if r["double_counted"]:
        st.warning("Counting the same evidence twice inflates the odds: the posterior is higher than the evidence justifies.")
    with st.expander("How the numbers arise (formulas and workings)"):
        st.markdown("Odds = p / (1 - p). Posterior odds = prior odds x product of likelihood ratios (independent evidence). Posterior p = odds / (1 + odds). Expected cost of acting = (1 - p) x cost of a false alarm; of ignoring = p x cost of a miss; act when acting is cheaper, i.e. p >= c_fa / (c_fa + c_miss).")
        st.markdown(f"- Prior odds = {prior:g} / {1 - prior:g} = {r['prior_odds']:.5g}.")
        for s in r["steps"]:
            st.markdown(f"- x {s['lr']:g} ({SM.EVIDENCE_ITEMS[s['item']][0]}{', counted again' if s['double'] else ''}): {s['odds_before']:.5g} -> {s['odds_after']:.5g}.")
        st.markdown(f"- Posterior = {r['posterior_odds']:.5g} / (1 + {r['posterior_odds']:.5g}) = {r['posterior']:.5g}; expected cost of acting {r['expected_cost_act']:.4g}, of ignoring {r['expected_cost_ignore']:.4g}.")
    _changes([("Posterior probability", base["posterior"], r["posterior"]), ("Decision", base["act"], r["act"])])
    st.caption("Limits and provenance: the likelihood ratios 4, 3 and 2.5 are declared teaching values, not estimated from data; the multiplication assumes the evidence is conditionally independent given the fault. Costs are illustrative.")
    _links(["bayes_rule"], ["CC9-M4", "CC9-M8", "CC15-M8"])


# ------------------------------------------------------------------------------------------------------------------------------------------------ catalogue and page
TOOLS: dict[str, dict[str, Any]] = {
    "cc_sb_decision_threshold": {"title": "Decision Threshold Lab", "icon": "🚨", "level": "Beginner", "arcs": "Arc 0", "goal": "Move a threshold and a persistence rule and watch false alarms, missed faults and detection delay trade against each other.", "render": tool_threshold},
    "cc_sb_hopfield": {"title": "Hopfield Memory Lab", "icon": "🧩", "level": "Intermediate", "arcs": "Arc 2", "goal": "Damage a stored pattern, let the network settle, and see when it repairs the memory, lands on its inverse or gets stuck.", "render": tool_hopfield},
    "cc_sb_gradient_descent": {"title": "Learning-Rate Lab", "icon": "⛰️", "level": "Beginner", "arcs": "Arc 5", "goal": "Change the learning rate and the curvature of a loss bowl and watch gradient descent converge, overshoot or diverge.", "render": tool_gradient},
    "cc_sb_recurrent_gradient": {"title": "Recurrent Gradient Lab", "icon": "🔁", "level": "Intermediate", "arcs": "Arcs 3 and 6", "goal": "Send an impulse through a recurrent unit and see how the influence of the first input on the last state vanishes or survives.", "render": tool_recurrent},
    "cc_sb_lif_neuron": {"title": "Leaky Neuron Lab", "icon": "⚡", "level": "Beginner", "arcs": "Arc 7", "goal": "Tune leak, threshold, input and refractory pause of a leaky integrate-and-fire neuron and read its voltage, spikes and rate.", "render": tool_lif},
    "cc_sb_bayes_fusion": {"title": "Evidence Fusion Lab", "icon": "🧮", "level": "Intermediate", "arcs": "Arcs 9 and 16", "goal": "Combine independent pieces of evidence by multiplying likelihood ratios, see the decision change with costs, and see what double counting does.", "render": tool_fusion},
}


def _catalogue(course) -> None:
    st.title("🧪 Cognitive Computing Sandbox")
    st.caption("Experiment freely. Nothing here is graded or saved: sandbox tools never change your mission progress, lab bench record or depth record.")
    q = st.text_input("Search tools", key=KEY_Q, placeholder="for example: spike, learning rate, evidence").strip().lower()
    shown = {k: v for k, v in TOOLS.items() if not q or q in (v["title"] + " " + v["goal"] + " " + v["arcs"] + " " + v["level"]).lower()}
    extra = []
    try:
        from components.visualization_registry import get_sandbox_categories
        extra = [e for c in get_sandbox_categories(course) for e in c["entries"] if not q or q in (e["title"] + " " + e["description"]).lower()]
    except Exception:
        extra = []
    st.markdown(f"**{len(shown) + len(extra)} tool{'s' if len(shown) + len(extra) != 1 else ''}**")
    if not shown and not extra:
        st.info("No tools match that search. Clear it to see all Cognitive Computing tools.")
        return
    for tid, v in shown.items():
        c1, c2 = st.columns([3, 2])
        c1.markdown(f"**{v['icon']} {v['title']}**  \n{v['arcs']} · {v['level']}"); c1.caption(v["goal"])
        if c2.button("Open " + v["title"], key=f"ccx_sb_open_{tid}"):
            st.session_state[KEY_OPEN] = tid; st.rerun()
    for e in extra:
        c1, c2 = st.columns([3, 2])
        c1.markdown(f"**{e['icon']} {e['title']}**  \nArc 1 · {e['level']} (existing tool)"); c1.caption(e["description"])
        if c2.button("Open " + e["title"], key=f"ccx_sb_open_{e['id']}"):
            st.session_state[KEY_OPEN] = e["id"]; st.rerun()


def render_sandbox(course) -> None:
    st.session_state.setdefault(KEY_OPEN, None); st.session_state.setdefault(KEY_Q, "")
    tid = st.session_state[KEY_OPEN]
    if tid is None:
        _catalogue(course); return
    if st.button("← All sandbox tools", key="ccx_sb_back"):
        st.session_state[KEY_OPEN] = None; st.rerun()
    if tid in TOOLS:
        v = TOOLS[tid]
        st.title(f"{v['icon']} {v['title']}")
        st.markdown(f"**Goal.** {v['goal']}")
        st.info("This is a sandbox: explore freely. Your settings are not saved and no mission progress changes.")
        v["render"](); return
    try:
        from components.visualization_registry import get_sandbox_entry, render_visualization
        e = get_sandbox_entry(course, tid)
    except Exception:
        e = None
    if e is None:
        st.session_state[KEY_OPEN] = None; st.rerun(); return
    st.title(f"{e['icon']} {e['title']}"); st.caption(e["description"])
    render_visualization(e["component_id"], {**e.get("config", {}), "instance_id": f"sandbox_{e['id']}"})
