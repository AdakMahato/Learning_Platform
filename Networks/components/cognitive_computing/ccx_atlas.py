"""Cognitive Computing concept atlas logic: loading, validation, search, filters, link resolution and the worked-example builders.
Pure Python (math only, no Streamlit, no numpy, no storage). The protected Arc 1 glossary (`courses/cognitive_computing/concepts.py`) is only READ here, never changed.
Every number in a worked example is computed here from the entry's `given`; nothing numeric is typed into the atlas text except where a test recomputes it."""

from __future__ import annotations

import math
import re
from typing import Any, Callable

from components.cognitive_computing import ccx_sandbox_models as SM
from courses.cognitive_computing import concept_atlas as ATLAS_DATA
from courses.cognitive_computing import concepts as GLOSSARY

DEPTHS = ("core", "extension", "partial")
DEPTH_LABEL = {"core": "Core", "extension": "Extension (teaching scale)", "partial": "Partial at teaching scale"}
SANDBOX_TOOLS = {"cc_sb_decision_threshold": "Decision Threshold Lab", "cc_sb_hopfield": "Hopfield Memory Lab", "cc_sb_gradient_descent": "Learning-Rate Lab", "cc_sb_recurrent_gradient": "Recurrent Gradient Lab",
                 "cc_sb_lif_neuron": "Leaky Neuron Lab", "cc_sb_bayes_fusion": "Evidence Fusion Lab"}
REQUIRED = ("id", "title", "aliases", "family", "arcs", "missions", "depth", "what", "why", "how", "example", "visual", "limits", "misconception", "prereqs", "related", "sandbox")
PLACEHOLDER_PATTERN = r"\b(todo|tbd|coming soon|lorem|placeholder|fixme)\b"
MISSION_ID_PATTERN = r"^CC(\d+)-M(\d+)$"


def has_placeholder(text: str) -> bool:
    return re.search(PLACEHOLDER_PATTERN, text, re.I) is not None


def _mission_arc(mission: str) -> int | None:
    m = re.match(MISSION_ID_PATTERN, mission or "")
    return int(m.group(1)) if m else None


def _f(x: float, n: int = 4) -> str:
    s = f"{x:.{n}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# ---------------------------------------------------------------------------------------------------------------------------------------------------------- worked examples
def _w_confusion(g):
    r = SM.decision_threshold(g["threshold"], g["persistence"])
    a, b = r["fault_window"]
    steps = [f"Rule: alarm when the last {r['persistence']} reading(s) are all >= {_f(r['threshold'])} deg C. Alarm readings (0-based index): {r['alarms']}.", f"The fault window is readings {a} to {b} ({b - a + 1} readings). Alarms inside it: {r['tp']} (true positives); alarms outside it: {r['fp']} (false positives).",
             f"Fault readings with no alarm: {r['fn']} (false negatives). Quiet readings with no alarm: {r['tn']} (true negatives). Check: {r['tp']} + {r['fp']} + {r['fn']} + {r['tn']} = {r['tp'] + r['fp'] + r['fn'] + r['tn']}."]
    steps.append(f"Precision = TP / (TP + FP) = {r['tp']} / {r['tp'] + r['fp']} = {_f(r['precision'])}." if r["precision"] is not None else "Precision is undefined: the rule never alarmed.")
    steps.append(f"Recall = TP / (TP + FN) = {r['tp']} / {r['tp'] + r['fn']} = {_f(r['recall'])}.")
    steps.append(f"Detection delay = first alarm inside the fault - fault start = {a + r['delay']} - {a} = {r['delay']} reading(s)." if r["delay"] is not None else "Detection delay: the fault was never detected.")
    return {"title": "Count the outcomes of a threshold rule", "given": [f"threshold = {_f(g['threshold'])} deg C, persistence = {g['persistence']}", "synthetic 20-reading temperature record with a fault in readings 8-13"], "steps": steps,
            "result": {"tp": r["tp"], "fp": r["fp"], "fn": r["fn"], "tn": r["tn"], "precision": r["precision"], "recall": r["recall"], "delay": r["delay"]}}


def _w_hopfield(g):
    r = SM.hopfield_recall(g["stored"], g["target"], g["flipped"])
    w = r["weights"]; i = r["flipped"][0] if r["flipped"] else 0
    cue = r["cue"]; h = sum(w[i][j] * cue[j] for j in range(8))
    pat = SM.HOPFIELD_PATTERNS[g["target"]]
    steps = [f"Weights: w_ij = (1/8) x sum over stored patterns of xi_i xi_j, zero diagonal. For example w_0,1 = {_f(w[0][1])} and w_0,4 = {_f(w[0][4])}.",
             f"Cue = pattern {g['target']} with unit(s) {r['flipped']} flipped: {_signs(cue)}.",
             f"Local field of unit {i}: h_{i} = sum_j w_{i}j s_j = {_f(h)}; the unit becomes {'+1' if h > 0 else ('-1' if h < 0 else 'unchanged')} (current {cue[i]:+d}).",
             f"Sweeping the units in order 0..7 reaches {_signs(r['final'])} after {r['sweeps']} sweep(s): {r['verdict']}.",
             f"Energy E = -sum_(i<j) w_ij s_i s_j goes from {_f(r['trace'][0]['energy'])} (cue) to {_f(r['trace'][-1]['energy'])} (final); the stored pattern's energy is {_f(r['e_target'])}."]
    return {"title": "Repair a damaged cue", "given": [f"stored patterns {', '.join(g['stored'])}; target {g['target']} = {_signs(pat)}"], "steps": steps,
            "result": {"local_field": h, "final": r["final"], "energy_cue": r["trace"][0]["energy"], "energy_final": r["trace"][-1]["energy"], "sweeps": r["sweeps"]}}


def _signs(v):
    return "(" + ", ".join("+" if x > 0 else "-" for x in v) + ")"


def _w_boltzmann(g):
    E = g["energies"]; steps, res = [], {}
    for T in g["temperatures"]:
        q = [math.exp(-e / T) for e in E]; Z = sum(q); P = [x / Z for x in q]
        steps.append(f"T = {_f(T)}: q = exp(-E/T) = {[_f(x) for x in q]}; Z = {_f(Z)}; P = q / Z = {[_f(x) for x in P]}.")
        res[T] = P
    steps.append("Lower T concentrates probability on the lowest-energy state; higher T spreads it out. The energies never changed.")
    return {"title": "From energies to probabilities", "given": [f"energies {E}"], "steps": steps, "result": {"P": res}}


def _w_recurrent(g):
    r = SM.recurrent_gradient(g["w"], g["u"], g["steps"])
    steps = [f"h_1 = tanh(w h_0 + u x_1) = tanh({_f(g['w'])} x 0 + {_f(g['u'])} x 1) = {_f(r['h'][1])}."]
    for t in range(2, g["steps"] + 1):
        steps.append(f"h_{t} = tanh({_f(g['w'])} x h_{t - 1}) = tanh({_f(g['w'] * r['h'][t - 1])}) = {_f(r['h'][t])}  (the input is 0 from step 2).")
    return {"title": "Carry a state forward", "given": [f"w = {_f(g['w'])}, u = {_f(g['u'])}, input 1 then zeros, h_0 = 0"], "steps": steps, "result": {"h": r["h"]}}


def _w_cascade(g):
    v, e = g["v"], g["e"]; n = len(v); vb, eb = sum(v) / n, sum(e) / n
    prods = [(a - vb) * (b - eb) for a, b in zip(v, e)]
    return {"title": "Score a candidate unit", "given": [f"activations v = {v}", f"residuals e = {e}"],
            "steps": [f"Means: mean v = {_f(vb)}, mean e = {_f(eb)}.", f"Centred products (v - mean v)(e - mean e) = {[_f(x) for x in prods]}.", f"S = |sum| = |{_f(sum(prods))}| = {_f(abs(sum(prods)))}."], "result": {"S": abs(sum(prods))}}


def _w_gradient(g):
    r = SM.gradient_descent(g["eta"], g["a"], g["c"], g["theta0"], g["steps"]); rows = r["rows"]
    steps = [f"L(theta) = 0.5 a (theta - c)^2 with a = {_f(g['a'])}, c = {_f(g['c'])}; gradient g = a (theta - c).", f"At theta_0 = {_f(rows[0]['theta'])}: g = {_f(rows[0]['gradient'])}, loss = {_f(rows[0]['loss'])}.",
             f"Step: theta_1 = theta_0 - eta g = {_f(rows[0]['theta'])} - {_f(g['eta'])} x ({_f(rows[0]['gradient'])}) = {_f(rows[1]['theta'])}.",
             f"Each step multiplies the distance to the minimum by (1 - eta a) = {_f(r['factor'])}, so theta_t = c - (c - theta_0)({_f(r['factor'])})^t; at t = {g['steps']} theta = {_f(rows[-1]['theta'], 5)}.", f"Verdict: {r['kind']}; the largest stable learning rate for this curvature is 2 / a = {_f(r['stable_eta_limit'])}."]
    return {"title": "One gradient step and the whole run", "given": [f"eta = {_f(g['eta'])}, a = {_f(g['a'])}, c = {_f(g['c'])}, theta_0 = {_f(g['theta0'])}"], "steps": steps, "result": {"theta": [x["theta"] for x in rows], "factor": r["factor"], "g0": rows[0]["gradient"]}}


def _w_backprop(g):
    x, w, v, t = g["x"], g["w"], g["v"], g["t"]
    a = w * x; h = math.tanh(a); y = v * h; L = 0.5 * (y - t) ** 2
    dy = y - t; dv = dy * h; dh = dy * v; da = dh * (1 - h * h); dw = da * x
    return {"title": "Gradients by the chain rule", "given": [f"x = {_f(x)}, w = {_f(w)}, v = {_f(v)}, target t = {_f(t)}; y = v tanh(w x), L = 0.5 (y - t)^2"],
            "steps": [f"Forward: a = w x = {_f(a)}; h = tanh(a) = {_f(h)}; y = v h = {_f(y)}; L = {_f(L)}.", f"Backward: dL/dy = y - t = {_f(dy)}.", f"dL/dv = dL/dy x h = {_f(dv)}; dL/dh = dL/dy x v = {_f(dh)}.",
                      f"dL/da = dL/dh x (1 - h^2) = {_f(dh)} x {_f(1 - h * h)} = {_f(da)}.", f"dL/dw = dL/da x x = {_f(dw)}."], "result": {"loss": L, "dv": dv, "dw": dw}}


def _w_checkpoint(g):
    tr, va = g["train"], g["val"]; k = min(range(len(va)), key=lambda i: va[i])
    return {"title": "Choose the checkpoint", "given": [f"training loss {tr}", f"validation loss {va}"],
            "steps": [f"Training loss falls every epoch (to {_f(tr[-1])} at epoch {len(tr)}).", f"Validation loss is lowest at epoch {k + 1}: {_f(va[k])}; afterwards it rises to {_f(va[-1])}.", f"Choose epoch {k + 1}, not the last epoch."],
            "result": {"best_epoch": k + 1, "best_val": va[k]}, "chart": {"kind": "line", "title": "Training and validation loss", "xlabel": "epoch", "ylabel": "loss", "x": list(range(1, len(tr) + 1)), "series": {"training": tr, "validation": va}}}


def _w_vanishing(g):
    r = SM.recurrent_gradient(g["w"], g["u"], g["steps"])
    return {"title": "Multiply the per-step factors", "given": [f"w = {_f(g['w'])}, u = {_f(g['u'])}, T = {g['steps']}"],
            "steps": [f"h = {[_f(x) for x in r['h'][1:]]}.", f"Factors w (1 - h_t^2) for t = 2..{g['steps']}: {[_f(x) for x in r['factors']]}.", f"Product = dh_{g['steps']}/dh_1 = {_f(r['product'], 8)} (magnitude {r['magnitude']:.3g}).", f"Verdict: the first input {r['kind']}."],
            "result": {"product": r["product"]}}


def _w_gru(g):
    z, h, c = g["z"], g["h_prev"], g["candidate"]; vals = [h]
    for _ in range(g["steps"]):
        h = (1 - z) * h + z * c; vals.append(h)
    steps = [f"h_new = (1 - z) h_prev + z candidate; with z = {_f(z)}, h_prev = {_f(g['h_prev'])}, candidate = {_f(c)}: h_1 = {_f(vals[1])}."] + [f"After {k} step(s): h = {_f(vals[k])} = {_f(1 - z)}^{k} x {_f(g['h_prev'])}." for k in range(2, g["steps"] + 1)]
    other = [g["h_prev"] * (1 - 0.5) ** k for k in range(g["steps"] + 1)]
    return {"title": "How much memory a gate keeps", "given": [f"z = {_f(z)}, h_prev = {_f(g['h_prev'])}, candidate = {_f(c)}"], "steps": steps, "result": {"h": vals},
            "chart": {"kind": "line", "title": "Memory kept after k steps (candidate 0)", "xlabel": "steps", "ylabel": "h", "x": list(range(g["steps"] + 1)), "series": {f"z = {_f(z)}": vals, "z = 0.5": other}}}


def _w_lif(g):
    r = SM.lif_neuron(g["alpha"], g["v_th"], g["current"], g["steps"])
    t_star = math.ceil(math.log(1 - g["v_th"] / g["current"]) / math.log(g["alpha"])) if g["current"] > g["v_th"] else None
    steps = [f"v_t = alpha v_(t-1) + (1 - alpha) I = {_f(g['alpha'])} v_(t-1) + {_f(1 - g['alpha'])} x {_f(g['current'])}.", f"From rest the voltage is I (1 - alpha^t): t = 1 gives {_f(r['voltage'][0])}, t = 2 gives {_f(r['voltage'][1])}."]
    if t_star:
        steps.append(f"It first reaches the threshold {_f(g['v_th'])} at t = ceil(ln(1 - th/I) / ln alpha) = ceil({_f(math.log(1 - g['v_th'] / g['current']) / math.log(g['alpha']), 3)}) = {t_star}.")
    steps.append(f"Spikes at steps {r['spikes']} (intervals {r['intervals']}); rate = {len(r['spikes'])} / {g['steps']} = {_f(r['rate'])}.")
    return {"title": "When does the neuron first fire?", "given": [f"alpha = {_f(g['alpha'])}, threshold = {_f(g['v_th'])}, current = {_f(g['current'])}, {g['steps']} steps"], "steps": steps, "result": {"first_spike": r["first_spike"], "spikes": r["spikes"], "rate": r["rate"]}}


def _w_codes(g):
    W = g["window"]; out, steps = {}, []
    for name in ("train_a", "train_b"):
        s = g[name]; isi = [b - a for a, b in zip(s, s[1:])]
        steps.append(f"{name}: spikes at {s}: rate = {len(s)} / {W} = {_f(len(s) / W)}; first-spike latency = {s[0]}; intervals = {isi}.")
        out[name] = {"rate": len(s) / W, "latency": s[0], "intervals": isi}
    steps.append("The rates are equal, so a rate decoder cannot tell the two trains apart; first-spike latency can.")
    return {"title": "Same rate, different timing", "given": [f"window = {W} steps", f"train A {g['train_a']}, train B {g['train_b']}"], "steps": steps, "result": out}


def _w_window(g):
    r = g["dt"] / g["theta"]; m = 0.0; vals = [m]
    for _ in range(g["steps"]):
        m = m + r * (g["u"] - m); vals.append(m)
    steps = [f"dt / theta = {_f(g['dt'])} / {_f(g['theta'])} = {_f(r)}; update m' = m + (dt/theta)(u - m)."] + [f"Step {k}: m = {_f(vals[k - 1])} + {_f(r)} x ({_f(g['u'])} - {_f(vals[k - 1])}) = {_f(vals[k], 6)}." for k in range(1, g["steps"] + 1)]
    xs = list(range(0, g["steps"] + 4)); mm = 0.0; ys = [0.0]
    for _ in xs[1:]:
        mm = mm + r * (g["u"] - mm); ys.append(mm)
    return {"title": "One-dimensional window update", "given": [f"theta = {_f(g['theta'])} s, dt = {_f(g['dt'])} s, u = {_f(g['u'])}, m_0 = 0"], "steps": steps, "result": {"m": vals},
            "chart": {"kind": "line", "title": "State m for a constant input", "xlabel": "step", "ylabel": "m", "x": xs, "series": {"m": ys}}}


def _w_bayes(g):
    r = SM.evidence_fusion(g["prior"], g["items"])
    steps = [f"Prior odds = {_f(g['prior'])} / (1 - {_f(g['prior'])}) = {_f(r['prior_odds'], 5)}."] + [f"x likelihood ratio of '{SM.EVIDENCE_ITEMS[s['item']][0]}' ({_f(s['lr'])}): odds {_f(s['odds_before'], 5)} -> {_f(s['odds_after'], 5)}." for s in r["steps"]]
    steps.append(f"Posterior = odds / (1 + odds) = {_f(r['posterior_odds'], 5)} / {_f(1 + r['posterior_odds'], 5)} = {_f(r['posterior'], 5)}.")
    return {"title": "Update belief by multiplying likelihood ratios", "given": [f"prior {_f(g['prior'])}; likelihood ratios are declared teaching values: " + ", ".join(f"{k} = {_f(v[1])}" for k, v in SM.EVIDENCE_ITEMS.items())], "steps": steps, "result": {"posterior": r["posterior"], "odds": r["posterior_odds"]}}


def _w_cpt(g):
    pf, paf, panf = g["p_f"], g["p_a_f"], g["p_a_nf"]; joint = pf * paf; pa = joint + (1 - pf) * panf
    return {"title": "Joint, marginal and conditional from two tables", "given": [f"P(F) = {_f(pf)}, P(A | F) = {_f(paf)}, P(A | not F) = {_f(panf)} (illustrative)"],
            "steps": [f"Joint P(F, A) = P(F) P(A | F) = {_f(pf)} x {_f(paf)} = {_f(joint, 5)}.", f"Marginal P(A) = P(F, A) + P(not F) P(A | not F) = {_f(joint, 5)} + {_f(1 - pf)} x {_f(panf)} = {_f(pa, 5)}.", f"Conditional P(F | A) = P(F, A) / P(A) = {_f(joint, 5)} / {_f(pa, 5)} = {_f(joint / pa, 5)}."],
            "result": {"joint": joint, "marginal": pa, "posterior": joint / pa}}


def _w_cond_indep(g):
    fo, fno, af, anf = g["p_f_o"], g["p_f_no"], g["p_a_f"], g["p_a_nf"]
    a_o = af * fo + anf * (1 - fo); a_no = af * fno + anf * (1 - fno)
    return {"title": "Check P(A | O) against P(A | F, O)", "given": [f"chain O -> F -> A; P(F | O) = {_f(fo)}, P(F | not O) = {_f(fno)}, P(A | F) = {_f(af)}, P(A | not F) = {_f(anf)} (illustrative)"],
            "steps": [f"P(A | O) = P(A | F) P(F | O) + P(A | not F) P(not F | O) = {_f(af)} x {_f(fo)} + {_f(anf)} x {_f(1 - fo)} = {_f(a_o)}.", f"P(A | not O) = {_f(af)} x {_f(fno)} + {_f(anf)} x {_f(1 - fno)} = {_f(a_no)}: A depends on O when F is unknown ({_f(a_o)} vs {_f(a_no)}).",
                      f"Given F the graph gives P(A | F, O) = P(A | F) = {_f(af)} for either value of O: once F is known, O adds nothing."], "result": {"p_a_o": a_o, "p_a_no": a_no, "p_a_f_o": af}}


def _w_similarity(g):
    s, w = g["s"], g["w"]; c = [a * b for a, b in zip(s, w)]
    return {"title": "Combine feature similarities", "given": [f"similarities {s}", f"weights {w} (sum {_f(sum(w))})"], "steps": [f"Contributions w_i s_i = {[_f(x) for x in c]}.", f"S = sum = {_f(sum(c))}."], "result": {"S": sum(c)},
            "chart": {"kind": "bar", "title": "Weighted contribution of each feature", "x": [f"feature {i + 1}" for i in range(len(s))], "y": c, "xlabel": "feature", "ylabel": "w_i x s_i"}}


def _w_analogy(g):
    src, tgt, m = g["source"], {tuple(t) for t in g["target"]}, g["mapping"]
    kept = [t for t in src if (m[t[0]], t[1], m[t[2]]) in tgt]
    return {"title": "Score a mapping by preserved relations", "given": [f"source {src}", f"target {g['target']}", f"mapping {m}"],
            "steps": [f"Map each source triple: {[(m[a], r, m[b]) for a, r, b in src]}.", f"Preserved (present in the target): {len(kept)} of {len(src)}.", f"Score = {len(kept)} / {len(src)} = {_f(len(kept) / len(src))}."], "result": {"kept": len(kept), "total": len(src)}}


def _w_revise(g):
    dx, dy, op = g["dx"], g["dy"], g["op"]; ok = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "!=": lambda a, b: a != b}[op]
    keep = [a for a in dx if any(ok(a, b) for b in dy)]
    return {"title": "revise(x, y)", "given": [f"D(x) = {dx}, D(y) = {dy}, constraint x {op} y"],
            "steps": [f"x = {a}: supported by some y in {dy}? {'yes' if a in keep else 'no'}." for a in dx] + [f"D(x) after revise = {keep}; {len(dx) - len(keep)} value(s) removed. Because D(x) changed, x's other neighbours must be re-checked."], "result": {"dx": keep},
            "chart": {"kind": "bar", "title": "Values left in D(x)", "x": ["before", "after"], "y": [len(dx), len(keep)], "xlabel": "state", "ylabel": "values in D(x)"}}


def _w_voc(g):
    nets = {k: b - c for k, (b, c) in g["options"].items()}; best = max(nets, key=nets.get)
    steps = [f"Option {k}: benefit {_f(b)} - cost {_f(c)} = {_f(nets[k])}." for k, (b, c) in g["options"].items()]
    steps.append(f"Spend on {best} (net {_f(nets[best])})" + ("; stop before any option with a negative net value." if any(v < 0 for v in nets.values()) else "."))
    return {"title": "Net value of a computation", "given": [f"options (benefit, cost): {g['options']}"], "steps": steps, "result": {"net": nets, "best": best},
            "chart": {"kind": "bar", "title": "Net value of each option", "x": list(nets), "y": list(nets.values()), "xlabel": "reasoning option", "ylabel": "benefit - cost"}}


_ATTR = (("round", "square"), ("big", "small"))


def _covers(h, x):
    return all(hv == "?" or hv == xv for hv, xv in zip(h, x))


def _w_version_space(g):
    ex = [(tuple(x), lab) for x, lab in g["examples"]]; space = [h for h in [(a, b) for a in _ATTR[0] + ("?",) for b in _ATTR[1] + ("?",)]]; steps, sizes = [], []
    for x, lab in ex:
        space = [h for h in space if _covers(h, x) == lab]; sizes.append(len(space))
        steps.append(f"Example {x} is {'positive' if lab else 'negative'}: {len(space)} of 9 hypotheses remain" + (f": {space}" if len(space) <= 4 else "") + ".")
    steps.append(f"Final version space: {space}" + (" - S and G coincide." if len(space) == 1 else "."))
    return {"title": "Shrink the version space", "given": [f"attributes shape in {_ATTR[0]}, size in {_ATTR[1]}; '?' matches anything; 9 conjunctive hypotheses"], "steps": steps, "result": {"sizes": sizes, "space": space},
            "chart": {"kind": "bar", "title": "Hypotheses left after each example", "x": [f"after example {i + 1}" for i in range(len(sizes))], "y": sizes, "xlabel": "examples seen", "ylabel": "hypotheses consistent"}}


_LEX = {"I": ["NP"], "saw": ["V"], "the": ["Det"], "man": ["N"], "telescope": ["N"], "park": ["N"], "hill": ["N"], "with": ["P"], "in": ["P"], "on": ["P"]}
_BIN = {("NP", "VP"): ["S"], ("V", "NP"): ["VP"], ("VP", "PP"): ["VP"], ("Det", "N"): ["NP"], ("NP", "PP"): ["NP"], ("P", "NP"): ["PP"]}


def count_parses(tokens: list[str]) -> int:
    """CYK parse counting with the small grammar S->NP VP, VP->V NP | VP PP, NP->Det N | NP PP | I, PP->P NP."""
    n = len(tokens); chart = [[{} for _ in range(n + 1)] for _ in range(n + 1)]
    for i, tok in enumerate(tokens):
        for c in _LEX[tok]:
            chart[i][i + 1][c] = chart[i][i + 1].get(c, 0) + 1
    for span in range(2, n + 1):
        for i in range(0, n - span + 1):
            j = i + span
            for k in range(i + 1, j):
                for b, nb in chart[i][k].items():
                    for c, nc in chart[k][j].items():
                        for a in _BIN.get((b, c), []):
                            chart[i][j][a] = chart[i][j].get(a, 0) + nb * nc
    return chart[0][n].get("S", 0)


_SENT = {1: "I saw the man with the telescope", 2: "I saw the man with the telescope in the park", 3: "I saw the man with the telescope in the park on the hill"}


def _w_ambiguity(g):
    counts = {n: count_parses(_SENT[n].split()) for n in g["phrases"]}
    steps = [f"'{_SENT[n]}' has {counts[n]} parse tree(s) ({n} prepositional phrase(s))." for n in g["phrases"]] + ["Each phrase can attach to the nearest noun or to the verb phrase; the counts 2, 5, 14 are the Catalan numbers."]
    return {"title": "Count the parses", "given": ["grammar: S -> NP VP; VP -> V NP | VP PP; NP -> Det N | NP PP | I; PP -> P NP"], "steps": steps, "result": counts,
            "chart": {"kind": "bar", "title": "Parses against prepositional phrases", "x": [f"{n} PP" for n in g["phrases"]], "y": [counts[n] for n in g["phrases"]], "xlabel": "prepositional phrases", "ylabel": "number of parses"}}


def _w_tfidf(g):
    docs, term = g["docs"], g["term"]; N = len(docs)
    dfs = {}
    for d in docs:
        for t in set(d):
            dfs[t] = dfs.get(t, 0) + 1
    tf = docs[0].count(term); df = dfs[term]; idf = math.log(N / df)
    chart_x = [f"in {k}" for k in range(1, N + 1)]; chart_y = [math.log(N / k) for k in range(1, N + 1)]
    return {"title": "Weight a word by tf and idf", "given": [f"{N} tiny sentences {docs}"],
            "steps": [f"tf('{term}') in sentence 1 = {tf}.", f"df('{term}') = {df} of {N} sentences, so idf = ln({N} / {df}) = {_f(idf)}.", f"tf-idf = tf x idf = {tf} x {_f(idf)} = {_f(tf * idf)}.", f"'alarm' appears in all {N} sentences: idf = ln({N}/{N}) = 0, so it carries no weight."],
            "result": {"idf": idf, "tfidf": tf * idf, "df": df}, "chart": {"kind": "bar", "title": f"idf by how many of {N} sentences contain the word", "x": chart_x, "y": chart_y, "xlabel": "sentences containing the word", "ylabel": f"idf = ln({N} / df)"}}


def _w_zscore(g):
    w, x, th = g["window"], g["x"], g["threshold"]; n = len(w); mu = sum(w) / n; sd = math.sqrt(sum((a - mu) ** 2 for a in w) / n); z = (x - mu) / sd
    return {"title": "Flag a reading by z-score", "given": [f"window {w}, new reading {_f(x)}, threshold {_f(th)}"],
            "steps": [f"Mean = {_f(mu)}; population standard deviation = sqrt({_f(sum((a - mu) ** 2 for a in w) / n)}) = {_f(sd)}.", f"z = (x - mean) / sd = ({_f(x)} - {_f(mu)}) / {_f(sd)} = {_f(z)}.", f"|z| = {_f(abs(z))} {'>=' if abs(z) >= th else '<'} {_f(th)}: {'flag' if abs(z) >= th else 'no flag'}."],
            "result": {"z": z, "flag": abs(z) >= th}, "chart": {"kind": "line", "title": "Window and the new reading", "xlabel": "reading", "ylabel": "value", "x": list(range(1, n + 2)), "series": {"reading": w + [x], "window mean": [mu] * (n + 1)}}}


def _w_naive(g):
    s, k = g["series"], g["train"]; last = s[k - 1]; test = s[k:]; errs = [abs(v - last) for v in test]
    return {"title": "Naive forecast and its error", "given": [f"series {s}; train = first {k}, test = the rest"],
            "steps": [f"Naive forecast: repeat the last training value, {_f(last)}, for every test reading.", f"Absolute errors: {[_f(e) for e in errs]}.", f"MAE = {_f(sum(errs))} / {len(errs)} = {_f(sum(errs) / len(errs))}."], "result": {"mae": sum(errs) / len(errs)},
            "chart": {"kind": "line", "title": "Series and the naive forecast on the test part", "xlabel": "time index", "ylabel": "value", "x": list(range(1, len(s) + 1)), "series": {"actual": s, "naive forecast": [None] * k + [last] * len(test)}}}


def count_regions(grid: list[list[float]], threshold: float) -> list[int]:
    h, w = len(grid), len(grid[0]); seen = [[False] * w for _ in range(h)]; areas = []
    for r in range(h):
        for c in range(w):
            if grid[r][c] >= threshold and not seen[r][c]:
                stack, area = [(r, c)], 0; seen[r][c] = True
                while stack:
                    y, x = stack.pop(); area += 1
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and not seen[ny][nx] and grid[ny][nx] >= threshold:
                            seen[ny][nx] = True; stack.append((ny, nx))
                areas.append(area)
    return areas


def _w_regions(g):
    out = {t: count_regions(g["grid"], t) for t in g["thresholds"]}
    return {"title": "Threshold, then count connected regions", "given": [f"grid {g['grid']}, 4-connectivity"],
            "steps": [f"Threshold {_f(t)}: {len(a)} region(s) with areas {a}." for t, a in out.items()] + ["Lowering the threshold admits dimmer pixels that can join separate regions."], "result": out}


def _w_recall(g):
    ranks = g["ranks"]; ks = [1, 2, 3, 5]; rec = {k: sum(r <= k for r in ranks) / len(ranks) for k in ks}
    return {"title": "Candidate recall at k", "given": [f"rank of the right answer for each of {len(ranks)} questions: {ranks}"],
            "steps": [f"k = {k}: {sum(r <= k for r in ranks)} of {len(ranks)} questions have the right answer in the top {k}: recall = {_f(rec[k])}." for k in ks] + ["No ranking stage can recover an answer that was never proposed: recall at k bounds the accuracy at k."], "result": rec,
            "chart": {"kind": "bar", "title": "Candidate recall at k", "x": [f"k = {k}" for k in ks], "y": [rec[k] for k in ks], "xlabel": "candidates kept", "ylabel": "recall"}}


def _w_abstain(g):
    m, c, ths = g["margins"], g["correct"], g["thresholds"]; rows = {}
    for t in ths:
        ans = [ok for mm, ok in zip(m, c) if mm >= t]; rows[t] = (len(ans) / len(m), (sum(ans) / len(ans)) if ans else None, len(ans), sum(ans))
    steps = [f"Answer when margin >= {_f(t)}: {rows[t][2]} of {len(m)} answered (coverage {_f(rows[t][0])}), {rows[t][3]} correct (accuracy {_f(rows[t][1]) if rows[t][1] is not None else 'n/a'})." for t in ths]
    steps.append("Raising the threshold buys accuracy with coverage; with six questions the accuracy is very uncertain.")
    return {"title": "Trade coverage for accuracy", "given": [f"margins {m}", f"correct {c}"], "steps": steps, "result": {t: {"coverage": rows[t][0], "accuracy": rows[t][1]} for t in ths},
            "chart": {"kind": "line", "title": "Coverage and accuracy against the margin threshold", "xlabel": "margin threshold", "ylabel": "fraction", "x": list(ths), "series": {"coverage": [rows[t][0] for t in ths], "accuracy among answered": [rows[t][1] for t in ths]}}}


def _w_quantise(g):
    w = g["weights"]; qmax = 2 ** (g["bits"] - 1) - 1; scale = max(abs(x) for x in w) / qmax
    q = [round(x / scale) for x in w]; what = [a * scale for a in q]; err = [abs(a - b) for a, b in zip(w, what)]
    return {"title": "Quantise to integers and measure the error", "given": [f"weights {w}, {g['bits']} bits"],
            "steps": [f"scale = max|w| / {qmax} = {_f(max(abs(x) for x in w))} / {qmax} = {_f(scale, 6)}.", f"q = round(w / scale) = {q}.", f"w_hat = q x scale = {[_f(x, 6) for x in what]}.", f"|w - w_hat| = {[_f(x, 6) for x in err]}."], "result": {"q": q, "err": err},
            "chart": {"kind": "bar", "title": "Rounding error per weight", "x": [f"w = {_f(x)}" for x in w], "y": err, "xlabel": "weight", "ylabel": "|w - w_hat|"}}


def _w_energy(g):
    d, s = g["macs"] * g["mac_cost"], g["events"] * g["event_cost"]
    return {"title": "Add up a proxy cost", "given": [f"{g['macs']} multiply-accumulates at {_f(g['mac_cost'])} EU; {g['events']} spike events at {_f(g['event_cost'])} EU (assumed, illustrative)"],
            "steps": [f"Dense: {g['macs']} x {_f(g['mac_cost'])} = {_f(d)} EU.", f"Spiking: {g['events']} x {_f(g['event_cost'])} = {_f(s)} EU.", "These are normalised units under stated assumptions: change a cost and the ranking can change. They are not joules."], "result": {"dense": d, "spiking": s},
            "chart": {"kind": "bar", "title": "Proxy cost of two designs (EU)", "x": ["dense", "spiking"], "y": [d, s], "xlabel": "design", "ylabel": "proxy cost (EU)"}}


WORKED: dict[str, Callable[[dict], dict]] = {"confusion": _w_confusion, "hopfield": _w_hopfield, "boltzmann": _w_boltzmann, "recurrent": _w_recurrent, "cascade_score": _w_cascade, "gradient": _w_gradient, "backprop": _w_backprop,
                                              "checkpoint": _w_checkpoint, "vanishing": _w_vanishing, "gru_mix": _w_gru, "lif": _w_lif, "codes": _w_codes, "window_d1": _w_window, "bayes": _w_bayes, "cpt": _w_cpt,
                                              "cond_indep": _w_cond_indep, "similarity": _w_similarity, "analogy": _w_analogy, "revise": _w_revise, "voc": _w_voc, "version_space": _w_version_space,
                                              "ambiguity": _w_ambiguity, "tfidf": _w_tfidf, "zscore": _w_zscore, "naive_mae": _w_naive, "regions": _w_regions, "recall_at_k": _w_recall, "abstain": _w_abstain,
                                              "quantise": _w_quantise, "energy": _w_energy}


def worked_example(entry: dict[str, Any]) -> dict[str, Any] | None:
    spec = entry.get("worked")
    if not spec:
        return None
    return WORKED[spec["kind"]](spec["given"])


# ---------------------------------------------------------------------------------------------------------------------------------------------------------- atlas, glossary and links
def atlas_entries() -> list[dict[str, Any]]:
    return [dict(e, source="atlas") for e in ATLAS_DATA.ATLAS]


def glossary_entries() -> list[dict[str, Any]]:
    """The protected Arc 1 glossary, read-only, normalised to the atlas field names so the page can list both."""
    out = []
    for c in GLOSSARY.CONCEPTS:
        out.append({"id": c["id"], "title": c["name"], "aliases": list(c.get("aliases", [])), "family": "neural_basics", "arcs": [1],
                    "missions": list(c.get("activities", [])), "depth": "core", "what": c["short_description"], "why": c.get("why_it_matters", ""), "how": list(c.get("key_ideas", [])), "example": "", "worked": None, "visual": None, "limits": [],
                    "misconception": c.get("misconception", ""), "prereqs": [], "related": list(c.get("related", [])), "sandbox": (c.get("sandbox_tools") or [None])[0], "source": "glossary"})
    return out


def families() -> list[dict[str, Any]]:
    return [{"id": "neural_basics", "label": "Neural basics (Arc 1 glossary)", "arcs": [1]}] + [dict(f) for f in ATLAS_DATA.FAMILIES]


def all_entries() -> list[dict[str, Any]]:
    order = {f["id"]: i for i, f in enumerate(families())}
    return sorted(glossary_entries() + atlas_entries(), key=lambda e: (order.get(e.get("family"), 99), min(e.get("arcs") or [99]), str(e.get("title", ""))))


def mission_ids() -> set[str]:
    from core.course_loader import load_course
    return set(load_course("cognitive_computing").mission_order)


def validate(entries: list[dict[str, Any]] | None = None, missions: set[str] | None = None) -> list[str]:
    """Return a list of human-readable problems (empty list = valid). Never raises on malformed data."""
    entries = all_entries() if entries is None else entries
    missions = mission_ids() if missions is None else missions
    issues, seen = [], set()
    fams = {f["id"] for f in families()}
    ids = {e.get("id") for e in entries if isinstance(e, dict)}
    for e in entries:
        if not isinstance(e, dict):
            issues.append(f"entry is not a mapping: {e!r}"); continue
        eid = e.get("id", "<no id>")
        if eid in seen:
            issues.append(f"{eid}: duplicate id")
        seen.add(eid)
        if e.get("source") == "atlas":
            for k in REQUIRED:
                if k not in e:
                    issues.append(f"{eid}: missing field {k}")
        for k in ("title", "what"):
            if not str(e.get(k, "")).strip():
                issues.append(f"{eid}: blank {k}")
        if e.get("source") == "atlas":
            for k in ("why", "example", "misconception"):
                if not str(e.get(k, "")).strip():
                    issues.append(f"{eid}: blank {k}")
            if not e.get("how"):
                issues.append(f"{eid}: no 'how it works' steps")
            if not e.get("limits"):
                issues.append(f"{eid}: no assumptions/limitations")
        if e.get("family") not in fams:
            issues.append(f"{eid}: unknown family {e.get('family')!r}")
        if e.get("depth") not in DEPTHS:
            issues.append(f"{eid}: depth must be one of {DEPTHS}")
        if e.get("depth") in ("partial", "extension") and not str(e.get("partial_note", "")).strip() and e.get("source") == "atlas":
            issues.append(f"{eid}: a {e.get('depth')} entry needs a partial_note")
        if not e.get("missions") and not e.get("arcs"):
            issues.append(f"{eid}: no arc or mission mapping")
        for m in e.get("missions", []):
            if m not in missions:
                issues.append(f"{eid}: mission {m} does not exist")
        for k in ("prereqs", "related"):
            for r in e.get(k, []):
                if r not in ids:
                    issues.append(f"{eid}: {k} id {r!r} does not exist")
        sb = e.get("sandbox")
        if sb and sb not in SANDBOX_TOOLS and e.get("source") == "atlas":
            issues.append(f"{eid}: sandbox {sb!r} is not a Cognitive Computing sandbox tool")
        text = " ".join(str(e.get(k, "")) for k in ("title", "what", "why", "example", "misconception")) + " ".join(map(str, e.get("how", []) + e.get("limits", [])))
        if has_placeholder(text):
            issues.append(f"{eid}: placeholder text found")
        if e.get("worked") and e["worked"].get("kind") not in WORKED:
            issues.append(f"{eid}: unknown worked-example kind {e['worked'].get('kind')!r}")
    return issues


# ---------------------------------------------------------------------------------------------------------------------------------------------------------- search and filters
def _haystack(e: dict[str, Any]) -> str:
    parts = [e.get("title", ""), " ".join(e.get("aliases", [])), e.get("what", ""), e.get("why", ""), " ".join(e.get("how", [])), e.get("example", ""), " ".join(e.get("limits", [])), e.get("misconception", "")]
    return " ".join(parts).lower()


def search(entries: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Every word of the query must occur in the entry's title, aliases or explanation text; title and alias hits rank first."""
    words = [w for w in re.split(r"\s+", (query or "").strip().lower()) if w]
    if not words:
        return list(entries)
    hits = []
    for e in entries:
        hay = _haystack(e)
        if all(w in hay for w in words):
            head = (e.get("title", "") + " " + " ".join(e.get("aliases", []))).lower()
            hits.append((0 if all(w in head for w in words) else 1, e))
    return [e for _, e in sorted(hits, key=lambda t: t[0])]


def filter_entries(entries: list[dict[str, Any]], family: str | None = None, arc: int | None = None, depth: str | None = None, query: str = "") -> list[dict[str, Any]]:
    def in_arc(e):
        if arc is None:
            return True
        if arc in (e.get("arcs") or []):
            return True
        return any(_mission_arc(m) == arc for m in (e.get("missions") or []))
    out = [e for e in entries if (not family or e.get("family") == family) and in_arc(e) and (not depth or e.get("depth") == depth)]
    return search(out, query)


def mission_title_map() -> dict[str, str]:
    from core.course_loader import load_course
    from core.mission_loader import load_mission
    course = load_course("cognitive_computing")
    return {m: load_mission(course.id, m).title for m in course.mission_order}
