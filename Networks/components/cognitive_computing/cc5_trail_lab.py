"""Arc 5 trail lab (Missions 5-7): backpropagation through a tiny network, reading training histories and checkpoints, and the three bad teachers.

Modes / views (each used by exactly one mission stage):
  backprop : hidden | outdelta | hiddendelta | gradV | gradW | update | oracle | explain
  training : pair | checkpoint | overfit | regularise | split | rules | repro | verdict
  failures : flatline | oscillator | memoriser | leaky | silent | nan | repair | caution
Gate views show only givens before the gate passes; computed results appear afterwards. Every number comes from cc5_model."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Any

import streamlit as st

from components.cognitive_computing import cc5_figures as F
from components.cognitive_computing import cc5_gates as gates
from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing import cc5_state as state
from components.cognitive_computing import cc5_ui as ui

MODES = ("backprop", "training", "failures")
BP2 = S.BP2


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "backprop"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc5_trail_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after)


@lru_cache(maxsize=128)
def _train(dataset_id: str, width: int, lr: float, epochs: int, seed: int, l2: float = 0.0, patience: int | None = None) -> dict:
    return M.train(S.build_dataset(dataset_id), {"width": width, "lr": lr, "epochs": epochs, "seed": seed, "l2": l2, "patience": patience})


def _fix_table() -> None:
    ui.table([{"symbol": k, "value": v} for k, v in (("x", BP2["x"]), ("W", BP2["W"]), ("b", BP2["bh"]), ("V", BP2["V"]), ("c", BP2["c"]), ("target t", BP2["t"]), ("η", BP2["eta"]))])


def _givens2() -> dict:
    return {"x": BP2["x"], "W": BP2["W"], "b": BP2["bh"], "V": BP2["V"], "c": BP2["c"]}


def _vals2(b: dict) -> dict:
    return {**_givens2(), "z": b["z"], "h": b["h"], "yhat": b["yhat"], "L": b["loss"]}


def _local2(b: dict) -> dict:
    return {("x", "z"): BP2["W"], ("W", "z"): BP2["x"], ("b", "z"): 1.0, ("z", "h"): b["tanh_prime"], ("h", "yhat"): BP2["V"], ("V", "yhat"): b["h"], ("c", "yhat"): 1.0, ("yhat", "L"): b["e"]}


def _back2(b: dict) -> dict:
    return {"L": 1.0, "yhat": b["d_yhat"], "h": b["d_h"], "z": b["delta"], "W": b["d_W"], "b": b["d_bh"], "V": b["d_V"], "c": b["d_c"]}


def _graph(iid: str, name: str, values, local=None, backward=None, highlight=None, title=None) -> None:
    kw = {"title": title} if title else {}
    st.plotly_chart(F.graph_figure(values, local, backward, highlight, **kw), key=_k(iid, name))


# =================================================================================== backprop (Mission 5) ======================================================================
def _hidden(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        _graph(iid, "g", _givens2(), title="A tiny network: givens only")
        _fix_table()
        st.latex(r"z=Wx+b,\;h=\tanh z,\;\hat y=Vh+c")

    _gate("m5_hidden", iid, ctx, lambda jr: _graph(iid, "g2", _vals2(b), title="Forward values"))


def _outdelta(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        _graph(iid, "g", {**_givens2(), "h": b["h"], "yhat": b["yhat"]}, highlight="yhat", title="Forward pass known; start the backward pass at the output")
        st.markdown(f"Forward values from the previous stage: h = **{b['h']:.4f}**, ŷ = **{b['yhat']:.4f}**, target t = {BP2['t']}.")
        st.latex(r"\frac{\partial L}{\partial\hat y}=\hat y-t,\quad\frac{\partial L}{\partial V}=\frac{\partial L}{\partial\hat y}\,h,\quad\frac{\partial L}{\partial c}=\frac{\partial L}{\partial\hat y}")

    _gate("m5_outdelta", iid, ctx, lambda jr: _graph(iid, "g2", _vals2(b), backward={"L": 1.0, "yhat": b["d_yhat"], "V": b["d_V"], "c": b["d_c"]}, highlight="yhat", title="Backward sensitivities at the output"))


def _hiddendelta(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        _graph(iid, "g", {**_givens2(), "h": b["h"], "yhat": b["yhat"]}, highlight="h", title="Trace the output error back to the hidden unit")
        st.markdown(f"Known: ∂L/∂ŷ = **{b['d_yhat']:.4f}**, h = **{b['h']:.4f}**, V = {BP2['V']}.")
        st.latex(r"\frac{\partial L}{\partial h}=\frac{\partial L}{\partial\hat y}V,\qquad\delta=\frac{\partial L}{\partial h}(1-h^2)")

    _gate("m5_hiddendelta", iid, ctx, lambda jr: _graph(iid, "g2", _vals2(b), local=_local2(b), backward=_back2(b), highlight="z", title="Backward sensitivities through the hidden unit"))


def _gradv(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        st.markdown(f"Known: output delta ∂L/∂ŷ = **{b['d_yhat']:.4f}**, hidden activation h = **{b['h']:.4f}**.")
        st.latex(r"\frac{\partial L}{\partial V}=\;?")
        _graph(iid, "g", {**_givens2(), "h": b["h"], "yhat": b["yhat"]}, highlight="V", title="Gradient for the hidden-to-output weight")

    _gate("m5_gradV", iid, ctx, lambda jr: st.plotly_chart(F.heat_figure(b["g"], "Gradients known so far: V and c"), key=_k(iid, "heat")))


def _gradw(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        st.markdown(f"Known: output delta ∂L/∂ŷ = **{b['d_yhat']:.4f}**, V = {BP2['V']}, h = **{b['h']:.4f}**, input x = {BP2['x']}. Rebuild the hidden delta, then use it.")
        st.latex(r"\delta=\frac{\partial L}{\partial\hat y}\,V\,(1-h^2),\qquad\frac{\partial L}{\partial W}=\delta\,x,\qquad\frac{\partial L}{\partial b}=\delta")
        _graph(iid, "g", {**_givens2(), "z": b["z"], "h": b["h"]}, highlight="W", title="Gradient for the input-side weight")

    _gate("m5_gradW", iid, ctx, lambda jr: st.plotly_chart(F.heat_figure(b["g"], "Per-parameter gradient table (all four)"), key=_k(iid, "heat")))


def _update(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        ui.table([{"parameter": n, "old": v, "gradient": round(g, 4)} for n, v, g in (("W", BP2["W"], b["g"]["W"][0]), ("b", BP2["bh"], b["g"]["bh"][0]), ("V", BP2["V"], b["g"]["V"][0]), ("c", BP2["c"], b["g"]["c"]))])
        st.latex(r"\theta'=\theta-\eta\,g,\qquad\eta=0.1")

    def after(jr):
        n = b["new"]
        ui.table([{"parameter": nm, "old": o, "new": round(nv, 5)} for nm, o, nv in (("W", BP2["W"], n["W"][0]), ("b", BP2["bh"], n["bh"][0]), ("V", BP2["V"], n["V"][0]), ("c", BP2["c"], n["c"]))])
        st.markdown(f"Sample loss before **{b['loss']:.5f}**, after **{b['loss_new']:.5f}**.")

    _gate("m5_update", iid, ctx, after)


def _oracle(config: dict, iid: str) -> None:
    t = gates.oracle_table()

    def ctx(jr):
        rows = []
        for k in ("dW", "dbh", "dV", "dc"):
            rows.append({"gradient": k, "oracle": f"{t['ref'][k]:.12f}", "run A": f"{t['run_a'][k]:.12f}", "run B": f"{t['run_b'][k]:.12f}", "|A − oracle|": f"{abs(t['run_a'][k] - t['ref'][k]):.1e}", "|B − oracle|": f"{abs(t['run_b'][k] - t['ref'][k]):.1e}"})
        ui.table(rows)
        st.caption("The oracle is an independent scalar-loop calculation that never calls the trainer.")

    _gate("m5_oracle", iid, ctx)


def _explain(config: dict, iid: str) -> None:
    b = gates.bp2()
    par = st.selectbox("Highlight a parameter's path", ["V", "c", "W", "b"], key=_k(iid, "par"))
    hl = {"V": "V", "c": "c", "W": "W", "b": "b"}[par]

    def ctx(jr):
        _graph(iid, "g", _vals2(b), highlight=hl, title=f"Path from the loss back to {par}")

    def after(jr):
        steps = {"V": "∂L/∂ŷ · h", "c": "∂L/∂ŷ", "W": "∂L/∂ŷ · V · tanh′ · x", "b": "∂L/∂ŷ · V · tanh′"}
        ui.table([{"parameter": p, "factors multiplied": s} for p, s in steps.items()])

    _gate("m5_explain", iid, ctx, after)


# =================================================================================== training (Mission 6) ======================================================================
def _runs3() -> dict[str, dict]:
    return {"A steady": gates.run_for("steady"), "B memoriser": gates.run_for("memoriser"), "C slow": gates.run_for("slow")}


def _pair(config: dict, iid: str) -> None:
    runs = _runs3()
    pick = st.radio("Run", list(runs), index=1, key=_k(iid, "run"), horizontal=True)

    def ctx(jr):
        st.plotly_chart(F.curves_figure({pick: runs[pick]}, None, f"{pick}: training (solid) and validation (dashed) loss", show_best=False), key=_k(iid, "cur"))
        ui.table([{"run": n, "dataset": r["dataset_id"], "width": r["config"]["width"], "η": r["config"]["lr"], "epochs": r["config"]["epochs"]} for n, r in runs.items()])

    def after(jr):
        st.plotly_chart(F.curves_figure(runs, None, "All three runs"), key=_k(iid, "cur2"))

    _gate("m6_pair", iid, ctx, after)


def _checkpoint(config: dict, iid: str) -> None:
    r = gates.run_for("memoriser")
    e = st.slider("Checkpoint cursor (epoch)", 0, 400, 100, 1, key=_k(iid, "e"))

    def ctx(jr):
        st.plotly_chart(F.curves_figure({"B memoriser": r}, e, "Learning curve with a checkpoint cursor", show_best=False), key=_k(iid, "cur"))
        h = r["history"][e]
        st.markdown(f"Epoch **{e}**: training loss {h['train_loss']:.5f}, validation loss {h['val_loss']:.5f}.")

    def after(jr):
        st.plotly_chart(F.curves_figure({"B memoriser": r}, r["best_epoch"], "Best-validation checkpoint marked"), key=_k(iid, "cur2"))

    _gate("m6_checkpoint", iid, ctx, after)


def _overfit(config: dict, iid: str) -> None:
    width = st.select_slider("Hidden width", options=[1, 2, 3, 4, 6, 8], value=8, key=_k(iid, "w"))
    epochs = st.select_slider("Epoch budget", options=[25, 50, 100, 200, 400], value=400, key=_k(iid, "ep"))
    r = _train(S.NOISY_ID, int(width), 0.2, int(epochs), S.SEED_DEFAULT)

    def ctx(jr):
        st.plotly_chart(F.curves_figure({f"w={width}": r}, None, "Noisy training targets: growing capacity", show_best=False), key=_k(iid, "cur"))
        d = S.build_dataset(S.NOISY_ID)
        st.plotly_chart(F.fit_figure(d, {"final model": r["params_by_epoch"][-1]}, "Final fit: it can bend through the noise"), key=_k(iid, "fit"))
        st.caption("The gate reads run B (width 8, η = 0.2, 400 epochs).")

    _gate("m6_overfit", iid, ctx)


def _regularise(config: dict, iid: str) -> None:
    lam = st.select_slider("Penalty λ", options=[0.0, 0.005, 0.01, 0.02, 0.05], value=0.0, key=_k(iid, "lam"))
    r = _train(S.NOISY_ID, 8, 0.2, 400, S.SEED_DEFAULT, float(lam))

    def ctx(jr):
        st.plotly_chart(F.curves_figure({f"λ={lam:g}": r}, None, "Training objective parts for run B with a penalty", show_best=False), key=_k(iid, "cur"))
        st.latex(r"L_{\text{total}}=\underbrace{\frac1{2N}\sum(\hat y-t)^2}_{\text{data loss}}+\underbrace{\frac\lambda2\Big(\sum W^2+\sum V^2\Big)}_{\text{penalty}}")
        state.observe(iid, "lam", lam)

    def after(jr):
        h = r["history"][-1]
        ui.table([{"λ": lam, "data loss": round(h["train_loss"], 5), "penalty": round(h["total_loss"] - h["train_loss"], 5), "total": round(h["total_loss"], 5), "validation loss": round(h["val_loss"], 5)}])

    _gate("m6_regularise", iid, ctx, after)


def _split(config: dict, iid: str) -> None:
    d = S.build_dataset(S.NOISY_ID)
    pick = st.multiselect("Rows you would use to compute gradients", d["ids"], default=[d["ids"][i] for i in d["train"]], key=_k(iid, "rows"))

    def ctx(jr):
        ui.table([{"row": d["ids"][i], "x": d["x"][i], "role": "training" if d["split"][i] == "train" else "validation"} for i in range(len(d["ids"]))])
        bad = [r for r in pick if d["split"][d["ids"].index(r)] == "val"]
        st.markdown("Your selection " + (f"**leaks validation rows: {', '.join(bad)}**" if bad else "contains training rows only") + ".")

    _gate("m6_split", iid, ctx)


def _rules(config: dict, iid: str) -> None:
    p = st.select_slider("Patience", options=[5, 10, 20, 50, 100], value=20, key=_k(iid, "p"))
    r = _train(S.NOISY_ID, 8, 0.2, 400, S.SEED_DEFAULT, 0.0, int(p))

    def ctx(jr):
        st.plotly_chart(F.curves_figure({f"patience {p}": r}, None, "Run B with a patience rule (best and stop markers shown after you answer)", show_best=False), key=_k(iid, "cur"))
        st.caption("The gate reads patience 20. Patience p means: stop when the best validation loss is p epochs old.")

    def after(jr):
        st.plotly_chart(F.curves_figure({f"patience {p}": r}, r["stop_epoch"], f"Stopped at epoch {r['stop_epoch']}; best checkpoint at epoch {r['best_epoch']}"), key=_k(iid, "cur2"))

    _gate("m6_rules", iid, ctx, after)


def _fingerprint(r: dict) -> str:
    return hashlib.sha256(json.dumps([round(h["val_loss"], 12) for h in r["history"]]).encode()).hexdigest()[:10]


def _repro(config: dict, iid: str) -> None:
    seed = st.select_slider("Seed", options=[1, 2, 3], value=S.SEED_DEFAULT, key=_k(iid, "seed"))
    a = _train(S.DATASET_ID, 3, 0.1, 200, int(seed))
    b = _train(S.DATASET_ID, 3, 0.1, 200, int(seed))

    def ctx(jr):
        ui.table([{"run": "first", "settings": f"width 3 · η 0.1 · 200 epochs · seed {seed} · {S.DATASET_ID}", "fingerprint of the validation curve": _fingerprint(a)},
                  {"run": "second (same settings)", "settings": f"width 3 · η 0.1 · 200 epochs · seed {seed} · {S.DATASET_ID}", "fingerprint of the validation curve": _fingerprint(b)}])
        st.markdown("Fingerprints match." if _fingerprint(a) == _fingerprint(b) else "Fingerprints differ.")
        state.observe(iid, "seed", seed)

    _gate("m6_repro", iid, ctx)


def _verdict(config: dict, iid: str) -> None:
    runs = _runs3()

    def ctx(jr):
        ui.table([{"run": n, "best epoch": r["best_epoch"], "validation at best": f"{r['history'][r['best_epoch']]['val_loss']:.5f}", "final training": f"{r['history'][-1]['train_loss']:.5f}", "final validation": f"{r['history'][-1]['val_loss']:.5f}"}
                  for n, r in runs.items()])
        st.caption("Four validation rows, five training rows, one split, one seed.")

    _gate("m6_verdict", iid, ctx)


# =================================================================================== failures (Mission 7) ======================================================================
def _flatline(config: dict, iid: str) -> None:
    def ctx(jr):
        sat = M.gradient_magnitudes(M.sat_params(), S.SATURATED["x"], S.SATURATED["t"])
        ok = M.gradient_magnitudes(M.bp_params(), S.BP["x"], S.BP["t"])
        c = st.columns(2)
        c[0].plotly_chart(F.magnitude_figure(sat, "Failed run (W = 6, b = 1)"), key=_k(iid, "m1"))
        c[1].plotly_chart(F.magnitude_figure(ok, "Healthy network (Mission 3 fixture)"), key=_k(iid, "m2"))

    _gate("m7_flatline", iid, ctx)


def _oscillator(config: dict, iid: str) -> None:
    eta = st.select_slider("Replay rate", options=[0.35, 0.175, 0.1], value=0.35, key=_k(iid, "eta"))

    def ctx(jr):
        st.plotly_chart(F.sandbox_figure((eta,), 8, f"Error against step (η = {eta:g})"), key=_k(iid, "sb"))
        st.caption("Single-sample problem from Mission 4. The gate counts the sign changes of the η = 0.35 trace over 6 steps.")

    _gate("m7_oscillator", iid, ctx)


def _memoriser(config: dict, iid: str) -> None:
    a, b = gates.run_for("steady"), gates.run_for("memoriser")

    def ctx(jr):
        c = st.columns(2)
        c[0].plotly_chart(F.curves_figure({"A steady": a}, None, "Model card A", show_best=False), key=_k(iid, "ca"))
        c[1].plotly_chart(F.curves_figure({"B memoriser": b}, None, "Model card B", show_best=False), key=_k(iid, "cb"))
        st.plotly_chart(F.fit_figure(S.build_dataset(S.NOISY_ID), {"A final": a["params_by_epoch"][-1], "B final": b["params_by_epoch"][-1], "B best checkpoint": b["params_by_epoch"][b["best_epoch"]]}, "Fits on the noisy bench"), key=_k(iid, "fit"))

    _gate("m7_memoriser", iid, ctx)


def _leaky(config: dict, iid: str) -> None:
    def ctx(jr):
        st.plotly_chart(F.flow_figure(None), key=_k(iid, "flow"))
        ui.table([{"edge": i, "flow": t} for i, t in gates._EDGES])

    _gate("m7_leaky", iid, ctx, lambda jr: st.plotly_chart(F.flow_figure("e2", "The invalid edge, marked"), key=_k(iid, "flow2")))


def _silent(config: dict, iid: str) -> None:
    b = gates.bp2()

    def ctx(jr):
        st.plotly_chart(F.arrows_figure(b["g"], M.corrupt_gradient(b["g"])), key=_k(iid, "arr"))
        st.caption("Expected = the independent oracle's gradient; observed = what a faulty run returned. Both are for the Mission 5 network (η = 0.1).")

    _gate("m7_silent", iid, ctx)


def _nan(config: dict, iid: str) -> None:
    c = st.columns(3)
    width = c[0].number_input("width", value=3.0, key=_k(iid, "w"), format="%.0f")
    lr = c[1].number_input("learning rate", value=0.1, key=_k(iid, "lr"), format="%.4f")
    ep = c[2].number_input("epochs", value=200.0, key=_k(iid, "ep"), format="%.0f")

    def ctx(jr):
        for name, v in (("width", width), ("lr", lr), ("epochs", ep)):
            msg = M.validate_setting(name, v)
            (st.warning if msg else st.success)(f"{name} = {v:g}: " + (f"refused - {msg}" if msg else "accepted"))
        st.caption("A refused setting shows a safe message and never starts training. Try your own values before you answer.")
        state.observe(iid, "try", (width, lr, ep))

    _gate("m7_nan", iid, ctx)


def _repair(config: dict, iid: str) -> None:
    def ctx(jr):
        ui.table([{"symptom": s, "first test": t} for s, t in (("flat loss, saturated unit", "print the gradient magnitude per layer"), ("error flips sign each step", "plot the error against step"), ("training ≪ validation loss", "plot both curves and the gap"),
                                                             ("validation too good", "list the rows each gradient used"))])

    _gate("m7_repair", iid, ctx)


def _caution(config: dict, iid: str) -> None:
    b = gates.run_for("memoriser")

    def ctx(jr):
        ui.table([{"evidence": "best validation epoch", "value": b["best_epoch"]}, {"evidence": "validation loss at best", "value": round(b["history"][b["best_epoch"]]["val_loss"], 5)},
                  {"evidence": "final validation loss", "value": round(b["history"][-1]["val_loss"], 5)}, {"evidence": "training rows / validation rows", "value": "5 / 4"}])

    _gate("m7_caution", iid, ctx)


_VIEWS = {("backprop", "hidden"): _hidden, ("backprop", "outdelta"): _outdelta, ("backprop", "hiddendelta"): _hiddendelta, ("backprop", "gradV"): _gradv, ("backprop", "gradW"): _gradw, ("backprop", "update"): _update,
          ("backprop", "oracle"): _oracle, ("backprop", "explain"): _explain, ("training", "pair"): _pair, ("training", "checkpoint"): _checkpoint, ("training", "overfit"): _overfit,
          ("training", "regularise"): _regularise, ("training", "split"): _split, ("training", "rules"): _rules, ("training", "repro"): _repro, ("training", "verdict"): _verdict,
          ("failures", "flatline"): _flatline, ("failures", "oscillator"): _oscillator, ("failures", "memoriser"): _memoriser, ("failures", "leaky"): _leaky, ("failures", "silent"): _silent,
          ("failures", "nan"): _nan, ("failures", "repair"): _repair, ("failures", "caution"): _caution}
