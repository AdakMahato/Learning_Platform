"""Streamlit renderer for UCS619 stages. Course-owned; reads YAML content, grades with qc_gate, models from qc_models.

State: st.session_state["qc_attempts"][stage_id] -> GateAttempts; "qc_evidence" -> {stage_id: True} for passed gates only.
Exploration widgets never write evidence. (Mapping to shared mission progress is deferred to course registration.)
"""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st

from components.quantum_computing.qc_figures import show as qf_show

from components.quantum_computing import qc_amplitudes as qa
from components.quantum_computing.qc_form_ui import render_form
from components.quantum_computing import qc_content, qc_figures as qf, qc_inputs, qc_interference as qi_, qc_math, qc_models, qc_order
from components.quantum_computing.qc_gate import GateAttempts

BADGE = {"G": "Assessed gate", "F": "Formative (no credit)", "O": "Optional", "H": "Handoff"}


def _attempts(stage) -> GateAttempts:
    store = st.session_state.setdefault("qc_attempts", {})
    if stage["id"] not in store:
        store[stage["id"]] = GateAttempts(stage["gate"])
    return store[stage["id"]]


def _k(stage, name):
    return f"qc_{stage['id']}_{name}"


def passed_gates() -> set[str]:
    return {k for k, v in st.session_state.get("qc_attempts", {}).items() if v.passed}


def _numeric_diagnostics(gate, answer):
    """Specific-wrong-value feedback for every numeric (sub)gate that failed."""
    from components.quantum_computing.qc_gate import diagnose_numeric
    out = {}
    if gate["kind"] == "numeric" and isinstance(answer, dict):
        out.update(diagnose_numeric(gate, answer))
    elif gate["kind"] == "composite" and isinstance(answer, dict):
        for pn, ps in gate["parts"].items():
            if ps["kind"] == "numeric" and isinstance(answer.get(pn), dict):
                out.update({f"{pn}.{f}": m for f, m in diagnose_numeric(ps, answer[pn]).items()})
    return out


def _echo_feedback(stage, att):
    """Item-level feedback for classify/multiselect parts: names exactly which item or option the learner placed wrongly and where, without revealing the key."""
    it, res, ans = stage["interaction"], att.last, att.last_answer
    if it.get("kind") != "form" or res is None or not isinstance(ans, (dict, list)):
        return []
    blocks = {b["name"]: b for b in it.get("blocks", []) if b["type"] != "probe"}
    single = ans if len(blocks) == 1 else None
    msgs = []
    for f in res.failed:
        part, _, item = f.partition(":") if ":" in f else (next(iter(blocks)) if len(blocks) == 1 else "", "", f)
        blk = blocks.get(part)
        if not blk:
            continue
        a = ans.get(part) if (isinstance(ans, dict) and len(blocks) > 1) else ans
        if blk["type"] == "classify" and isinstance(a, dict) and item in blk["items"] and a.get(item):
            msgs.append(f"\"{blk['items'][item]}\" is placed under \"{blk['categories'][a[item]]}\". Compare that category's description with the item again.")
        elif blk["type"] == "multiselect" and item in blk["options"]:
            msgs.append(f"\"{blk['options'][item]}\" is selected, but it does not belong with the correct choices here. Check it against the definitions in the stage.")
    return msgs


def _gate_footer(stage, answer, ready: bool, reset_keys: list[str]):
    att = _attempts(stage)
    c1, c2, c3 = st.columns(3)
    if c1.button("Submit answer", key=_k(stage, "submit"), disabled=not ready):
        att.submit(answer)
        if att.passed:
            st.session_state.setdefault("qc_evidence", {})[stage["id"]] = True
    if c2.button("Reveal worked solution", key=_k(stage, "reveal"), disabled=not att.can_reveal()):
        att.reveal()
    if c3.button("Reset", key=_k(stage, "reset")):
        for rk in reset_keys:
            st.session_state.pop(rk, None)
        st.session_state.get("qc_attempts", {}).pop(stage["id"], None)
        st.session_state.get("qc_evidence", {}).pop(stage["id"], None)
        st.rerun()
    res = att.last
    if res is None:
        st.caption("Not yet checked.")
    elif res.passed:
        st.success("Correct. " + (res.message or ""))
        if stage["gate"].get("pass_note"):
            st.markdown("**Rationale.** " + stage["gate"]["pass_note"])
    else:
        st.error(res.message or "Not yet correct.")
        if res.failed:
            st.caption("Check: " + ", ".join(res.failed))
        g = stage["gate"]
        ans = att.last_answer
        picks = [ans] if isinstance(ans, str) else ([v for v in ans.values() if isinstance(v, str)] if isinstance(ans, dict) else [])
        for pick in picks:
            if pick in g.get("wrong_feedback", {}):
                st.warning(g["wrong_feedback"][pick])
        for f in res.failed:
            if f in g.get("item_feedback", {}):
                st.warning(g["item_feedback"][f])
        for m_ in _echo_feedback(stage, att):
            st.warning(m_)
        for fld, msg in _numeric_diagnostics(g, att.last_answer).items():
            st.warning(f"{fld}: {msg}")
        if g.get("misconception"):
            st.caption("Common misconception: " + g["misconception"])
        for i, h in enumerate(att.hints_visible(), 1):
            st.info(f"Hint {i}: {h}")
    if att.revealed:
        st.markdown("**Worked solution** (revealing does not pass the gate)\n\n" + stage["gate"]["reveal"])
    elif att.passed:
        st.caption("Passed gates can be reviewed with Reveal worked solution.")


def _board_select(stage, it):
    choice = st.radio(it["prompt"], list(it["options"]), format_func=lambda k: it["options"][k], index=None, key=_k(stage, "pick"))
    if choice:
        st.info(it["board"][choice])
    st.caption(it.get("note", ""))


def _order_cards(stage, it):
    cards, init = it["cards"], it["initial"]
    st.write("Place the cards in the order the information flows (first card = start). Choose a card, place it, then use Move up / Move down to fix the order; everything works from the keyboard.")
    kk = _k(stage, "order")
    answer = qc_order.order_widget(cards, list(init), kk)
    keys = qc_order.reset_keys(kk)
    ready = len(answer) == len(init)
    _gate_footer(stage, list(answer), ready, keys)
    att = st.session_state.get("qc_attempts", {}).get(stage["id"])
    if att and att.passed:
        st.markdown(" -> ".join(cards[c] for c in answer))
    elif att and att.last is not None and stage["gate"].get("report") == "links" and isinstance(att.last_answer, list):
        ok_links = set(att.last.confirmed)
        marks = [f"{cards[a]}  **{'OK' if f'{a}>{b}' in ok_links else 'NOT SUPPORTED'}**  {cards[b]}" for a, b in zip(att.last_answer, att.last_answer[1:])]
        st.markdown("Your chain, link by link:\n\n" + "\n".join("- " + m for m in marks))


def _search_toy(stage, it):
    n = st.slider("Number of candidates N", it["n_min"], it["n_max"], it["n_default"], key=_k(stage, "n"))
    m = qc_models.classical_scan(n)
    a, b = st.columns(2)
    a.metric("Mean classical checks (N+1)/2", f"{float(m['mean']):g}")
    b.metric("Worst-case classical checks N", m["worst"])
    st.caption("A quantum-search claim for this toy must still state: the oracle, number of oracle calls, number of marked items, success probability and overhead. No wall-clock speed-up is claimed.")
    cl = it["classify"]
    st.write(cl["prompt"])
    got = {}
    for item in cl["items"]:
        got[item] = st.radio(item, list(cl["categories"]), format_func=lambda c: cl["categories"][c], index=None, horizontal=True, key=_k(stage, "cl_" + item))
    if all(got.values()):
        wrong = [i for i, v in got.items() if v != cl["items"][i]]
        if wrong:
            st.warning("Revisit: " + ", ".join(wrong))
        else:
            st.success("All labels match.")
    st.caption(it.get("note", ""))


def _predict(stage, it):
    ch = st.radio(it["question"], list(it["options"]), format_func=lambda k: it["options"][k], index=None, key=_k(stage, "choice"))
    st.select_slider(it["confidence_label"], [1, 2, 3, 4, 5], value=3, key=_k(stage, "conf"))
    if ch:
        st.info(it["reflect"][ch])
    st.caption(it["note"])


def _evidence_card(stage, it):
    view = st.radio("View", ["algorithm_only", "end_to_end"], format_func=lambda v: "Algorithm-only" if v == "algorithm_only" else "End-to-end", horizontal=True, key=_k(stage, "view"))
    for row in qc_models.evidence_rows(it["card"], it["algorithm_only_rows"], it["end_to_end_rows"], view):
        st.write("- " + row)
    st.write(it["prompt"])
    keys, chosen = [], []
    for oid, label in it["options"].items():
        kk = _k(stage, "opt_" + oid)
        keys.append(kk)
        if st.checkbox(label, key=kk):
            chosen.append(oid)
    keys.append(_k(stage, "view"))
    _gate_footer(stage, chosen, bool(chosen), keys)


def _classify_cards(stage, it):
    keys, ans = [], {}
    for item, label in it["items"].items():
        kk = _k(stage, "cl_" + item)
        keys.append(kk)
        ans[item] = st.radio(label, list(it["categories"]), format_func=lambda c: it["categories"][c], index=None, horizontal=True, key=kk)
    _gate_footer(stage, ans, all(ans.values()), keys)


# ------------------------------------------------------------------------------------------------ QC0-M2 renderers
def _count_fig(title, labels, observed, expected):
    """Observed counts as bars, expected counts as separate diamond markers (never overwritten)."""
    fig = go.Figure()
    fig.add_bar(x=labels, y=observed, name="Observed count (this seeded run)", marker_color="#4C78A8")
    fig.add_scatter(x=labels, y=expected, mode="markers", name="Expected count N*p (theory)", marker=dict(symbol="diamond", size=14, color="#E45756", line=dict(width=1, color="black")))
    fig.update_layout(title=title, xaxis_title="Outcome", yaxis_title="Count", height=320, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.3))
    return fig


def _experiment_panel(stage, p0, n, seed, label):
    ex = qc_models.bernoulli_experiment(p0, n, seed)
    st.caption("Classical Bernoulli probability experiment (ordinary classical randomness; not a quantum state).")
    c = st.columns(5)
    c[0].metric("Theory P(0)", f"{p0:.2f}")
    c[1].metric("Trials N", n)
    c[2].metric("Expected zeros", f"{ex['expected'][0]:g}")
    c[3].metric("Observed zeros", ex["observed"][0])
    c[4].metric("Empirical frequency of 0", f"{ex['frequency'][0]:.3f}")
    qf_show(_count_fig(label + " histogram", ["0", "1"], list(ex["observed"]), list(ex["expected"])), key=_k(stage, "fig_" + label))
    st.table({"Outcome": ["0", "1"], "Theory P": [f"{ex['theory'][0]:.4f}", f"{ex['theory'][1]:.4f}"], "Expected": [f"{ex['expected'][0]:g}", f"{ex['expected'][1]:g}"],
              "Observed": list(ex["observed"]), "Freq.": [f"{ex['frequency'][0]:.4f}", f"{ex['frequency'][1]:.4f}"]})
    st.caption("Table columns: theory probability, expected count, observed count and empirical frequency (observed / shots).")
    st.caption(f"Seed {seed}, SplitMix64-v1 (non-cryptographic). 95% Wilson interval for P(0) estimated from this run: [{ex['wilson0'][0]:.3f}, {ex['wilson0'][1]:.3f}]. It estimates the unknown probability; it is not a statement about the exact theory value.")
    return ex


def _numeric_fields(stage, fields, prefix="f_"):
    texts, keys = {}, []
    for f, label in fields.items():
        kk = _k(stage, prefix + f)
        keys.append(kk)
        texts[f], _ = qc_inputs.real_field(label, kk)
    vals, _errs = qc_inputs.parse_fields(texts, fields)
    return vals, (len(vals) == len(fields)), keys


def _knowledge_probe(stage, it):
    sc = it["scenarios"]
    ch = st.radio(it["prompt"], list(sc), format_func=lambda k: sc[k]["label"], index=None, key=_k(stage, "sc"))
    if ch:
        a, b = st.columns(2)
        a.info("**Physical value**\n\n" + sc[ch]["physical"])
        b.info("**Observer's knowledge**\n\n" + sc[ch]["knowledge"])
    st.caption(it["note"])


def _bernoulli_lab(stage, it):
    sk = _k(stage, "seed")
    st.session_state.setdefault(sk, it["seed"])
    c1, c2 = st.columns(2)
    p = c1.slider("Exploration: P(0)", 0.0, 1.0, it["p_default"], it["p_step"], key=_k(stage, "p"))
    n = c2.select_slider("Trials N", it["n_options"], value=it["n_default"], key=_k(stage, "n"))
    b1, b2 = st.columns(2)
    if b1.button("New sample (next seed)", key=_k(stage, "new")):
        st.session_state[sk] += 1
        st.rerun()
    if b2.button("Reset controls (seed unchanged)", key=_k(stage, "resetctl")):
        for kk in ("p", "n"):
            st.session_state.pop(_k(stage, kk), None)
        st.rerun()
    _experiment_panel(stage, p, n, st.session_state[sk], "Exploration")
    st.divider()
    st.markdown("**Assessed question** (fixed fixture: P(0) = %.2f, N = %d)" % (it["fixture"]["p0"], it["fixture"]["n"]))
    st.write(it["prompt"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    _gate_footer(stage, vals, ok, keys)


def _prob_fig(pr, title="Z-basis outcome probabilities"):
    fig = go.Figure(go.Bar(x=["0", "1"], y=list(pr), marker_color="#4C78A8"))
    fig.update_layout(title=title, xaxis_title="Outcome", yaxis_title="Probability", yaxis_range=[0, 1], height=260, margin=dict(l=10, r=10, t=40, b=10))
    return fig


def _state_match(stage, it):
    names = [e["label"] for e in it["examples"]]
    pick = st.selectbox("Explore a state", names, key=_k(stage, "ex"))
    ex = it["examples"][names.index(pick)]
    amps = [complex(r, i) for r, i in ex["amps"]]
    st.write("Amplitudes: alpha = %s, beta = %s" % tuple(f"{a.real:.4f}{a.imag:+.4f}i" for a in amps))
    try:
        pr = qc_math.born_probabilities(amps)
        st.write("Z probabilities: P(0) = %.4f, P(1) = %.4f (sum %.4f)" % (pr[0], pr[1], sum(pr)))
        qf_show(_prob_fig(pr), key=_k(stage, "pf"))
    except qc_math.QCMathError as e:
        st.error(f"Not a valid state: {e} (squared norm {sum(abs(a) ** 2 for a in amps):.4f}). The course never repairs it silently.")
    st.divider()
    st.markdown("**Assessed state:** " + it["fixture"]["label"])
    ch = st.radio(it["prompt"], list(it["choices"]), format_func=lambda k: it["choices"][k], index=None, key=_k(stage, "choice"))
    _gate_footer(stage, ch, ch is not None, [_k(stage, "choice")])


def _amp_fig(psi):
    fig = go.Figure()
    for name, a, col in (("alpha", psi[0], "#4C78A8"), ("beta", psi[1], "#E45756")):
        fig.add_scatter(x=[0, a.real], y=[0, a.imag], mode="lines+markers+text", text=["", name], textposition="top center", name=name, line=dict(color=col, width=3))
    fig.update_layout(title="Amplitudes in the complex plane", xaxis_title="Real part", yaxis_title="Imaginary part", xaxis_range=[-1.1, 1.1], yaxis_range=[-1.1, 1.1], height=320, yaxis_scaleanchor="x", margin=dict(l=10, r=10, t=40, b=10))
    return fig


def _model_switcher(stage, it):
    model = st.radio("Model", list(it["models"]), format_func=lambda m: it["models"][m], horizontal=True, key=_k(stage, "model"))
    p = st.slider("P(0) for the classical bit and the qubit", 0.0, 1.0, it["p_default"], 0.01, key=_k(stage, "p"))
    phi_name = st.selectbox("Relative phase phi (qubit only; a preview of Arc 3)", list(it["phase_presets"]), key=_k(stage, "phi"))
    phi = it["phase_presets"][phi_name]
    m = qc_models.three_models(p, phi)[model]
    st.write("Z probabilities: P(0) = %.4f, P(1) = %.4f" % m["z"])
    qf_show(_prob_fig(m["z"], title=f"Z-basis outcome probabilities for the {it['models'][model]}"), key=_k(stage, "zhist"))
    if model == "qubit":
        psi = m["amplitudes"]
        st.write("Amplitudes: alpha = %.4f, beta = %.4f%+.4fi, relative phase phi = %s" % (psi[0].real, psi[1].real, psi[1].imag, phi_name))
        qf_show(_amp_fig(psi), key=_k(stage, "amp"))
        st.caption("Changing phi rotates beta but leaves P(0), P(1) unchanged. Another basis can detect it (Arc 3).")
    else:
        st.info("This model has no amplitude pair and therefore no relative phase parameter.")
    st.divider()
    st.write(it["prompt_numeric"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    st.write(it["prompt_phase"])
    ph = {}
    for mk, ml in it["models"].items():
        kk = _k(stage, "ph_" + mk)
        keys.append(kk)
        ph[mk] = st.radio(ml, list(it["phase_options"]), format_func=lambda o: it["phase_options"][o], index=None, horizontal=True, key=kk)
    _gate_footer(stage, {"probs": vals, "phase": ph}, ok and all(ph.values()), keys)


def _shots_lab(stage, it):
    sk = _k(stage, "seed")
    st.session_state.setdefault(sk, it["seed"])
    n = st.select_slider("Shots N", it["shots"], value=100, key=_k(stage, "n"))
    if st.button("New sample (next seed)", key=_k(stage, "new")):
        st.session_state[sk] += 1
        st.rerun()
    _experiment_panel(stage, it["p0"], n, st.session_state[sk], "Shots")
    rf = it["reflect"]
    ch = st.radio(rf["prompt"], list(rf["options"]), format_func=lambda k: rf["options"][k], index=None, key=_k(stage, "reflect"))
    if ch:
        st.info(rf["feedback"][ch])
    st.caption(it["note"])


# ------------------------------------------------------------------------------------------------ QC0-M3 renderers
def _amp_text(label, s):
    return f"{label} = {qa.format_complex(s.z)}:  Re = {s.real:.6g},  Im = {s.imag:.6g},  |{label}| = {s.modulus:.6g},  |{label}|^2 = {s.modulus_sq:.6g},  phase = " + ("undefined (zero amplitude)" if s.phase is None else f"{s.phase:.6g} rad ({s.phase_deg:.6g} deg)")


def _phasor_lab(stage, it):
    deg = st.radio("Rotate the unit phasor", it["angles"], format_func=lambda d: f"{d} degrees", horizontal=True, key=_k(stage, "deg"))
    s = qa.summarise(qa.unit_phasor(deg))
    qf_show(qf.phasor_fig({"z": s.z}, f"Unit phasor at {deg} degrees"), key=_k(stage, "fig"))
    st.write(_amp_text("z", s))
    q = it["question"]
    ch = st.radio(q["prompt"], list(q["options"]), format_func=lambda k: q["options"][k], index=None, key=_k(stage, "q"))
    if ch:
        st.info(q["feedback"][ch])
    st.caption(it["note"])


def _magnitude_lab(stage, it):
    c1, c2 = st.columns(2)
    r = c1.slider("Magnitude r", 0.0, 1.0, it["r_default"], it["r_step"], key=_k(stage, "r"))
    pname = c2.selectbox("Phase phi (exact preset)", list(it["phases"]), index=list(it["phases"]).index(it["phase_default"]), key=_k(stage, "phi"))
    two = st.checkbox("Two-outcome normalized example (show the complementary probability)", key=_k(stage, "two"))
    if st.button("Reset controls", key=_k(stage, "resetctl")):
        for kk in ("r", "phi", "two"):
            st.session_state.pop(_k(stage, kk), None)
        st.rerun()
    s = qa.summarise(qa.from_polar(r, it["phases"][pname]))
    m = st.columns(3)
    m[0].metric("Magnitude |alpha|", f"{s.modulus:.4g}")
    m[1].metric("Probability |alpha|^2", f"{s.modulus_sq:.4g}")
    if two:
        m[2].metric("Other outcome 1 - |alpha|^2", f"{1 - s.modulus_sq:.4g}")
    qf_show(qf.phasor_fig({"alpha": s.z}, "Amplitude alpha"), key=_k(stage, "fig"))
    st.write(_amp_text("alpha", s))
    st.caption("Change only the phase and the arrow turns, but |alpha|^2 does not change.")
    st.divider()
    st.caption("The explorer above starts from its own example. The values you are assessed on are the ones in the assessed fixture below.")
    st.markdown("**Assessed fixture:** " + it["fixture_text"])
    st.write(it["prompt"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    ph = st.radio(it["phase_prompt"], list(it["phase_options"]), format_func=lambda k: it["phase_options"][k], index=None, horizontal=True, key=_k(stage, "ph"))
    keys.append(_k(stage, "ph"))
    _gate_footer(stage, {"nums": vals, "phase": ph}, ok and ph is not None, keys)


def _budget_lab(stage, it):
    ka, kb, kr = _k(stage, "a"), _k(stage, "b"), _k(stage, "repaired")
    st.session_state.setdefault(ka, it["defaults"]["a"])
    st.session_state.setdefault(kb, it["defaults"]["b"])
    c1, c2 = st.columns(2)
    with c1:
        _, pa = qc_inputs.real_field("Magnitude of alpha", ka)
    with c2:
        _, pb = qc_inputs.real_field("Magnitude of beta", kb)
    if st.button("Reset inputs", key=_k(stage, "resetin")):
        for kk in (ka, kb, kr):
            st.session_state.pop(kk, None)
        st.rerun()
    cur = None
    if pa.ok and pb.ok:
        try:
            cur = qa.pair_from_magnitudes(pa.value, pb.value)
        except ValueError as e:
            st.error(str(e))
    if cur is not None:
        b = qa.budget(cur)
        qf_show(qf.budget_fig(b, ["|alpha|^2", "|beta|^2"]), key=_k(stage, "fig"))
        label = {"under": "UNDER budget", "normalized": "NORMALIZED", "over": "OVER budget"}[b.status]
        st.write(f"**{label}.** |alpha|^2 = {b.contributions[0]:.6g}, |beta|^2 = {b.contributions[1]:.6g}, total = {b.total:.6g}" + (
            f", deficit = {-b.delta:.6g}" if b.status == "under" else (f", excess = {b.delta:.6g}" if b.status == "over" else "")))
        st.caption("Nothing is changed for you: your inputs stay exactly as typed until you press Apply repair.")
        if st.button("Apply repair", key=_k(stage, "apply")):
            try:
                st.session_state[kr] = {"orig": cur, "rep": qa.repair(cur)}
            except ValueError as e:
                st.session_state.pop(kr, None)
                st.error(str(e))
        snap = st.session_state.get(kr)
        if snap:
            if snap["orig"] != cur:
                st.warning("Your inputs changed after this repair. Press Apply repair again to repair the current values.")
            rp = snap["rep"]
            st.markdown("**Repair applied** - " + rp.operation)
            st.table({"": ["Original", "Repaired copy"], "alpha": [f"{rp.before[0].real:.6g}", f"{rp.after[0].real:.6g}"], "beta": [f"{rp.before[1].real:.6g}", f"{rp.after[1].real:.6g}"],
                      "|alpha|^2 + |beta|^2": [f"{rp.before_budget.total:.6g}", f"{rp.after_budget.total:.6g}"], "Status": [rp.before_budget.status, rp.after_budget.status]})
            st.caption(f"Correction factor: {rp.factor:.12g}. The ratio between the two outcomes is unchanged.")
    elif pa.ok and pb.ok:
        pass
    st.divider()
    st.markdown("**Assessed pair:** (0.6, 0.6)")
    st.write(it["prompt"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    st.write(it["explain_prompt"])
    ex = {}
    for sn, sl in it["explain_slots"].items():
        kk = _k(stage, "ex_" + sn)
        keys.append(kk)
        ex[sn] = st.radio(sl["label"], list(sl["tiles"]), format_func=lambda tkey, sl=sl: sl["tiles"][tkey], index=None, key=kk)
    keys += [ka, kb, kr]
    _gate_footer(stage, {"nums": vals, "explain": ex}, ok and all(ex.values()), keys)


def _phase_compare(stage, it):
    a0, a1 = it.get("demo", [1 / math.sqrt(2), 1 / math.sqrt(2)])                 # exploration state: may differ from the assessed |+> / |-> pair
    plain = abs(a0 - a1) < 1e-12
    ph = st.radio("Relative phase of the second component", ["0", "pi"], format_func=lambda v: ("0  (state |+>)" if v == "0" else "pi  (state |->)") if plain else ("0  (plus sign)" if v == "0" else "pi  (minus sign)"), horizontal=True, key=_k(stage, "ph"))
    sign = 1 if ph == "0" else -1
    psi = [complex(a0), complex(sign * a1)]
    pr = qc_math.born_probabilities(psi)
    name = "(|0> %s |1>)/sqrt(2)" % ("+" if sign > 0 else "-") if plain else "%g|0> %s %g|1>" % (a0, "+" if sign > 0 else "-", a1)
    st.write("State: %s.  Amplitudes: %.4f, %+.4f.  Z probabilities: P(0) = %.4f, P(1) = %.4f." % (name, psi[0].real, psi[1].real, pr[0], pr[1]))
    qf_show(_prob_fig(pr), key=_k(stage, "pf"))
    st.info("Preview: another measurement basis can distinguish |+> and |->. That is Arc 3.")
    st.divider()
    st.write(it["prompt"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    stm = st.radio(it["statement_prompt"], list(it["statements"]), format_func=lambda k: it["statements"][k], index=None, key=_k(stage, "stm"))
    keys.append(_k(stage, "stm"))
    _gate_footer(stage, {"nums": vals, "statement": stm}, ok and stm is not None, keys)


def _entered_panel(label, p):
    if p.ok:
        s = qa.summarise(p.value)
        st.caption(_amp_text(label, s))
    return p


def _amplitude_lab(stage, it):
    c1, c2 = st.columns(2)
    am = c1.selectbox("Magnitude of alpha", it["alpha_magnitudes"], index=it["alpha_magnitudes"].index(it["alpha_default"]), key=_k(stage, "am"))
    pn = c2.selectbox("Phase preset for beta", list(it["phases"]), index=list(it["phases"]).index(it["phase_default"]), key=_k(stage, "pn"))
    alpha = complex(am, 0)
    beta = qa.from_polar(math.sqrt(max(0.0, 1 - am * am)), it["phases"][pn])
    sa, sb = qa.summarise(alpha), qa.summarise(beta)
    st.write("Formula pane: |alpha|^2 = alpha x conj(alpha) = (%s)(%s) = %.6g;   |beta|^2 = beta x conj(beta) = (%s)(%s) = %.6g;   total = %.6g" % (
        qa.format_complex(alpha), qa.format_complex(alpha.conjugate()), sa.modulus_sq, qa.format_complex(beta), qa.format_complex(beta.conjugate()), sb.modulus_sq, sa.modulus_sq + sb.modulus_sq))
    qf_show(qf.phasor_fig({"alpha": alpha, "beta": beta}, "alpha and beta in the complex plane"), key=_k(stage, "fig"))
    st.caption("The beta phase changes its arrow, never the probabilities above.")
    if st.button("Reset exploration", key=_k(stage, "resetex")):
        for kk in ("am", "pn"):
            st.session_state.pop(_k(stage, kk), None)
        st.rerun()
    st.divider()
    st.caption("The explorer above starts from its own example. The values you are assessed on are the ones in the assessed fixture below.")
    st.markdown("**Assessed fixture:** " + it["fixture_text"])
    st.write(it["prompt_amps"])
    ka, kb = _k(stage, "alpha"), _k(stage, "beta")
    pa = qc_inputs.complex_field("alpha", ka)
    _entered_panel("alpha", pa)
    pb = qc_inputs.complex_field("beta", kb)
    _entered_panel("beta", pb)
    if pa.ok and pb.ok:
        qf_show(qf.phasor_fig({"alpha (entered)": pa.value, "beta (entered)": pb.value}, "Your entered amplitudes"), key=_k(stage, "fig2"))
    st.write(it["prompt_probs"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    keys += [ka + "_re", ka + "_im", kb + "_re", kb + "_im"]
    amps = {"a_re": pa.value.real, "a_im": pa.value.imag, "b_re": pb.value.real, "b_im": pb.value.imag} if (pa.ok and pb.ok) else {}
    _gate_footer(stage, {"amps": amps, "probs": vals}, pa.ok and pb.ok and ok, keys)


# ------------------------------------------------------------------------------------------------ QC0-M4 renderers
def _which_path(stage, it):
    info = st.toggle(it["toggle_label"], key=_k(stage, "info"))
    if info:
        st.warning("Which-path information available. " + it["with_info"])
    else:
        st.success("No which-path information. " + it["without_info"])
    q = it["question"]
    ch = st.radio(q["prompt"], list(q["options"]), format_func=lambda k: q["options"][k], index=None, key=_k(stage, "q"))
    if ch:
        st.info(q["feedback"][ch])
    st.caption(it["note"])


def _interference_lab(stage, it):
    ph = it["phases"]
    names = list(ph)
    c1, c2 = st.columns(2), st.columns(2)                                           # two rows of two controls: four controls in one row are cramped at tablet width
    m1 = c1[0].slider("Path 1 magnitude", 0.0, 1.0, float(it["a1"]["mag"]), 0.01, key=_k(stage, "m1"))
    p1 = c1[1].selectbox("Path 1 phase", names, index=names.index(it["a1"]["phase"]), key=_k(stage, "p1"))
    m2 = c2[0].slider("Path 2 magnitude", 0.0, 1.0, float(it["a2"]["mag"]), 0.01, key=_k(stage, "m2"))
    p2 = c2[1].selectbox("Path 2 phase", names, index=names.index(it["a2"]["phase"]), key=_k(stage, "p2"))
    if st.button("Reset controls", key=_k(stage, "resetctl")):
        for kk in ("m1", "p1", "m2", "p2"):
            st.session_state.pop(_k(stage, kk), None)
        st.rerun()
    a1, a2 = qa.from_polar(m1, ph[p1]), qa.from_polar(m2, ph[p2])
    r = qi_.interfere(a1, a2)
    x = st.columns(3)
    x[0].metric("Total amplitude |A|", f"{abs(r['A']):.4g}")
    x[1].metric("Coherent probability |A|^2", f"{r['p_coherent']:.4g}")
    x[2].metric("Classical sum P1 + P2 (not the coherent rule)", f"{r['p_incoherent']:.4g}")
    qf_show(qf.sum_fig(a1, a2), key=_k(stage, "fig"))
    st.write(f"a1 = {qa.format_complex(a1)},  a2 = {qa.format_complex(a2)},  A = a1 + a2 = {qa.format_complex(r['A'])},  |A|^2 = {r['p_coherent']:.6g}.  Relative phase of a2 to a1: " + (
        "undefined (a path amplitude is zero)" if qi_.relative_phase(a1, a2) is None else f"{qi_.relative_phase(a1, a2):.6g} rad."))
    if it.get("banner"):
        st.info(it["banner"])
    st.divider()
    st.caption("The explorer above starts from its own example. The values you are assessed on are the ones in the assessed fixture below.")
    st.markdown("**Assessed fixture:** " + it["fixture_text"])
    st.write(it["prompt"])
    ka = _k(stage, "A")
    pa = qc_inputs.complex_field("Total amplitude A", ka)
    if pa.ok:
        st.caption(_amp_text("A", qa.summarise(pa.value)))
    texts = {"p": qc_inputs.real_field(it["p_label"], _k(stage, "f_p"))[0]}
    vals, errs = qc_inputs.parse_fields(texts, {"p": it["p_label"]})
    keys = [ka + "_re", ka + "_im", _k(stage, "f_p")]
    nums = {"A_re": pa.value.real, "A_im": pa.value.imag, **vals} if (pa.ok and "p" in vals) else {}
    answer, ready = {"nums": nums}, bool(nums)
    if it.get("choice"):
        ch = it["choice"]
        pick = st.radio(ch["prompt"], list(ch["options"]), format_func=lambda k: ch["options"][k], index=None, key=_k(stage, "choice"))
        keys.append(_k(stage, "choice"))
        answer["choice"] = pick
        ready = ready and pick is not None
    _gate_footer(stage, answer, ready, keys)


def _coh_vs_incoh(stage, it):
    ph = it["phases"]
    names = list(ph)
    model = st.radio("Model", ["coherent", "incoherent"], format_func=lambda m: "Coherent alternatives (amplitudes add first)" if m == "coherent" else "Incoherent, mutually exclusive alternatives (probabilities add)", key=_k(stage, "model"))
    pn = st.selectbox("Relative phase of path 2", names, key=_k(stage, "rel"))
    a1, a2 = complex(it["mag"], 0), qa.from_polar(it["mag"], ph[pn])
    r = qi_.interfere(a1, a2)
    shown = r["p_coherent"] if model == "coherent" else r["p_incoherent"]
    st.metric("Selected-event probability in this model", f"{shown:.6g}")
    fig = go.Figure(go.Bar(x=["Coherent |a1 + a2|^2", "Incoherent P1 + P2"], y=[r["p_coherent"], r["p_incoherent"]], marker_color=["#4C78A8", "#E45756"]))
    fig.update_layout(title="Selected-event probability by model", yaxis_title="Probability", yaxis_range=[0, 1], height=280, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=_k(stage, "fig"))
    st.write(f"a1 = {qa.format_complex(a1)}, a2 = {qa.format_complex(a2)}: coherent |a1 + a2|^2 = {r['p_coherent']:.6g}; incoherent {r['p_path1']:.6g} + {r['p_path2']:.6g} = {r['p_incoherent']:.6g}. The incoherent value never depends on the phase.")
    st.caption("Selected-event illustration only, not a complete interferometer output distribution.")
    st.divider()
    st.caption("The explorer above starts from its own example. The values you are assessed on are the ones in the assessed fixture below.")
    st.markdown("**Assessed fixture:** " + it["fixture_text"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    ch = it["choice"]
    pick = st.radio(ch["prompt"], list(ch["options"]), format_func=lambda k: ch["options"][k], index=None, key=_k(stage, "choice"))
    keys.append(_k(stage, "choice"))
    _gate_footer(stage, {"nums": vals, "choice": pick}, ok and pick is not None, keys)


# ------------------------------------------------------------------------------------------------ QC0-M5 renderers
def _single_shot(stage, it):
    kc = _k(stage, "count")
    n = st.session_state.get(kc, 0)
    c1, c2 = st.columns(2)
    if c1.button("Run one shot", key=_k(stage, "run")):
        st.session_state[kc] = n + 1
        st.rerun()
    if c2.button("Clear record", key=_k(stage, "clear")):
        st.session_state[kc] = 0
        st.rerun()
    us = qc_math.splitmix64_uniforms(it["seed"], n)
    outs = [0 if u < it["p0"] else 1 for u in us]
    if outs:
        st.metric("Latest single outcome", outs[-1])
        st.write("Your record (one outcome per shot): " + ", ".join(str(o) for o in outs))
        st.write(f"Shots so far: {n}.  Zeros: {outs.count(0)}, ones: {outs.count(1)}.  One shot cannot tell you the probability.")
    else:
        st.caption("No shot yet. Press Run one shot.")
    st.caption(it["note"])


def _repeated_shots(stage, it):
    sk = _k(stage, "seed")
    st.session_state.setdefault(sk, it["seed"])
    pr = it["predict"]
    ch = st.radio(pr["prompt"], list(pr["options"]), format_func=lambda k: pr["options"][k], index=None, key=_k(stage, "pred"))
    if ch:
        st.info(pr["feedback"][ch])
    n = st.select_slider("Shots N", it["shots"], value=100, key=_k(stage, "n"))
    expert = st.toggle("Expert mode: set the seed", key=_k(stage, "expert"))
    if expert:
        st.session_state[sk] = int(st.number_input("Seed (non-negative integer)", min_value=0, value=int(st.session_state[sk]), step=1, key=_k(stage, "seedin")))
    if st.button("New sample (next seed)", key=_k(stage, "new")):
        st.session_state[sk] += 1
        st.rerun()
    _experiment_panel(stage, it["p0"], n, st.session_state[sk], "Repeated shots")
    st.caption("Each shot is a fresh preparation followed by one measurement. " + it["note"])


def _theory_vs_sample(stage, it):
    r = it["report"]
    st.markdown(f"**Report:** source with theory p0 = {r['p0']}, N = {r['n']} shots, observed k0 = {r['k0']} zeros and k1 = {r['k1']} ones.")
    fig = go.Figure(go.Bar(x=["0", "1"], y=[r["k0"], r["k1"]], marker_color="#4C78A8", name="Observed count"))
    fig.update_layout(title="Observed counts in the report", xaxis_title="Outcome", yaxis_title="Count", height=260, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=_k(stage, "fig"))
    st.table({"Quantity": ["Theory p0", "Observed k0", "Observed k1"], "Value": [str(r["p0"]), str(r["k0"]), str(r["k1"])]})
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    ch = it["choice"]
    pick = st.radio(ch["prompt"], list(ch["options"]), format_func=lambda k: ch["options"][k], index=None, key=_k(stage, "choice"))
    keys.append(_k(stage, "choice"))
    _gate_footer(stage, {"nums": vals, "choice": pick}, ok and pick is not None, keys)


def _repeat_measure(stage, it):
    sk = _k(stage, "seed")
    st.session_state.setdefault(sk, it["seed"])
    if st.button("New first measurement (next seed)", key=_k(stage, "new")):
        st.session_state[sk] += 1
        st.rerun()
    prep = it.get("prep")                                                         # exploration preparation (may differ from the assessed |+>)
    psi0 = [complex(x) for x in prep["amps"]] if prep else qc_math.KET_PLUS
    pname = prep["label"] if prep else "|+>"
    p0_ = qc_math.born_probabilities(psi0)[0]
    u = qc_math.splitmix64_uniforms(st.session_state[sk], 1)[0]
    first = 0 if u < p0_ else 1
    basis = [qc_math.KET0, qc_math.KET1][first]
    p, post = qc_math.post_measurement_state(psi0, basis)
    branch = st.radio("What happens next?", ["same", "fresh"], format_func=lambda b: "Measure the same system again (no reset)" if b == "same" else f"Reset and re-prepare {pname}", horizontal=True, key=_k(stage, "branch"))
    st.markdown(f"1. Prepare {pname}.\n2. Measure Z: outcome **{first}** (probability {p:.2f}).\n3. Ideal post-measurement state: |{first}> = ({post[0].real:.0f}, {post[1].real:.0f}).")
    pr = qc_math.born_probabilities(post if branch == "same" else psi0)
    st.write(("Second Z measurement on the SAME system" if branch == "same" else f"Fresh {pname} preparation") + f": P(0) = {pr[0]:.4f}, P(1) = {pr[1]:.4f}.")
    qf_show(_prob_fig(pr), key=_k(stage, "pf"))
    st.divider()
    st.caption("The explorer above starts from its own example. The values you are assessed on are the ones in the assessed fixture below.")
    st.markdown("**Assessed fixture:** " + it["fixture_text"])
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    _gate_footer(stage, vals, ok, keys)


def _same_stats(stage, it):
    names = list(it["states"])
    c1, c2 = st.columns(2)
    a = c1.selectbox("State A", names, index=0, format_func=lambda k: it["states"][k]["label"], key=_k(stage, "A"))
    b = c2.selectbox("State B", names, index=1, format_func=lambda k: it["states"][k]["label"], key=_k(stage, "B"))
    res = {}
    for name, key in (("A", a), ("B", b)):
        amps = [complex(r, i) for r, i in it["states"][key]["amps"]]
        res[name] = qc_math.born_probabilities(amps)
        st.write(f"State {name} {it['states'][key]['label']}: amplitudes {qa.format_complex(amps[0], 4)}, {qa.format_complex(amps[1], 4)}; Z probabilities {res[name][0]:.4f}, {res[name][1]:.4f}.")
    if a == b:
        st.info("You picked the same state twice.")
    elif all(abs(x - y) < 1e-9 for x, y in zip(res["A"], res["B"])):
        st.warning("Identical Z statistics, different states. Relative phase is NOT identified by this measurement alone.")
    qf_show(_prob_fig(res["A"]), key=_k(stage, "pa"))
    pr = it["predict"]
    ch = st.radio(pr["prompt"], list(pr["options"]), format_func=lambda k: pr["options"][k], index=None, key=_k(stage, "pred"))
    if ch:
        st.info(pr["feedback"][ch])
    st.caption(it["note"])


def _report_interpret(stage, it):
    r = it["report"]
    st.markdown(f"**Report:** p0 = {r['p0']}, N = {r['n']}, observed k0 = {r['k0']}, k1 = {r['k1']}.")
    vals, ok, keys = _numeric_fields(stage, it["fields"])
    st.write(it["prompt_statements"])
    chosen = []
    for sid, label in it["statements"].items():
        kk = _k(stage, "st_" + sid)
        keys.append(kk)
        if st.checkbox(label, key=kk):
            chosen.append(sid)
    _gate_footer(stage, {"nums": vals, "interp": chosen}, ok and bool(chosen), keys)


RENDER = {"board_select": _board_select, "order_cards": _order_cards, "search_toy": _search_toy, "predict": _predict,
          "evidence_card": _evidence_card, "classify_cards": _classify_cards, "knowledge_probe": _knowledge_probe,
          "bernoulli_lab": _bernoulli_lab, "state_match": _state_match, "model_switcher": _model_switcher, "shots_lab": _shots_lab,
          "phasor_lab": _phasor_lab, "magnitude_lab": _magnitude_lab, "budget_lab": _budget_lab, "phase_compare": _phase_compare, "amplitude_lab": _amplitude_lab,
          "which_path": _which_path, "interference_lab": _interference_lab, "coh_vs_incoh": _coh_vs_incoh,
          "single_shot": _single_shot, "repeated_shots": _repeated_shots, "theory_vs_sample": _theory_vs_sample, "repeat_measure": _repeat_measure,
          "same_stats": _same_stats, "report_interpret": _report_interpret,
          "form": lambda stage, it: render_form(stage, it, _gate_footer, lambda n: _k(stage, n))}


def render_stage(stage: dict, show_heading: bool = True) -> None:
    if show_heading:
        st.subheader(f"{stage['id']} - {stage['title']}")
    st.caption(f"{stage['id']} - {BADGE[stage['cls']]}")
    st.markdown(stage["teaching"])
    kind = stage["interaction"]["kind"]
    if kind not in RENDER:
        raise qc_content.ContentError(f"{stage['id']}: no renderer for interaction kind {kind!r}")
    RENDER[kind](stage, stage["interaction"])


def render_mission(mission_id: str) -> None:
    data = qc_content.load_mission(mission_id)
    st.title(f"{data['mission']['id']}: {data['mission']['title']}")
    st.write(data["mission"]["entry"])
    for s in data["stages"]:
        with st.container(border=True):
            render_stage(s)
    gates = [s["id"] for s in data["stages"] if s["cls"] == "G"]
    done = [g for g in gates if g in passed_gates()]
    st.progress(len(done) / len(gates), text=f"Mission gates passed: {len(done)} of {len(gates)}")
    if len(done) == len(gates):
        st.success("All assessed gates passed. Mission exit: " + data["mission"]["exit"])
