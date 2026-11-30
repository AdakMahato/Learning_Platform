"""Arc 5 repair lab (Mission 8, the capstone): open the docket, choose the model, step size and epoch budget, run bounded training, inspect the checkpoint, compare with the straight-line
baseline on the identical split, state the limitation and commit the labbook.

Views (capstone mode, each used by exactly one stage): hypothesis | model | rate | run | checkpoint | compare | limit | commit
Every view is a validated gate; the dossier and every completion check shown are recomputed from the learner's own evidence. Export/import covers ONLY the Arc 5 labbook and shows the
real storage state of the backend. Every number comes from cc5_model."""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc5_figures as F
from components.cognitive_computing import cc5_gates as gates
from components.cognitive_computing import cc5_journal as J
from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing import cc5_state as state
from components.cognitive_computing import cc5_ui as ui

MODES = ("capstone",)


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "capstone"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc5_repair_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _gate(gid: str, iid: str, context=None, after=None, custom_fields: tuple = ()) -> None:
    ui.render_gate(gid, iid, context=context, after_pass=after, custom_fields=custom_fields)


def _data() -> dict:
    return S.build_dataset(S.NOISY_ID)


def _base_line() -> tuple[float, float]:
    b = gates.cap_baseline()
    return b["w"], b["b"]


def _check_rows(jr: dict) -> list[dict]:
    return ui.check_rows(jr)


def dossier(jr: dict, iid: str = "dossier") -> None:
    st.markdown("##### Repair dossier")
    d = _data()
    base = gates.cap_baseline()
    st.markdown(f"**Task and split.** {d['label']} (`{S.NOISY_ID}`): 9 rows, 5 training (circles; gradients use these only) and 4 validation (diamonds; evaluation and checkpoint choice only). {S.FIDELITY}")
    st.markdown(f"**Baseline.** straight line ŷ = {base['w']:.4f}·x + {base['b']:.4f} fitted on the training rows: training loss {base['train_loss']:.5f}, validation loss {base['val_loss']:.5f}.")
    rec = jr.get("training_record")
    if rec:
        c = rec["config"]
        st.markdown(f"**Training run.** width {c['width']}, η = {c['lr']}, {c['epochs']} epochs, seed {c['seed']}; best checkpoint at epoch **{rec['best_epoch']}** (training {rec['best_train_loss']:.5f}, validation {rec['best_val_loss']:.5f}); "
                    f"final epoch {rec['final_epoch']}: training {rec['final_train_loss']:.5f}, validation {rec['final_val_loss']:.5f}.")
        r = gates.cap_for(jr)
        st.plotly_chart(F.curves_figure({"your run": r}, rec["best_epoch"], "Your run: training and validation loss"), key=_k(iid, "dc"))
        pred_net = M.predict(M.model_at(r, rec["best_epoch"]), d["x"])
        pred_base = [base["w"] * x + base["b"] for x in d["x"]]
        st.plotly_chart(F.fit_figure(d, {"network (best checkpoint)": M.model_at(r, rec["best_epoch"]), "straight-line baseline": (base["w"], base["b"])}, "Fit on the bench"), key=_k(iid, "df"))
        st.plotly_chart(F.residual_bars_figure(d, {"network": pred_net, "baseline": pred_base}), key=_k(iid, "dr"))
    else:
        st.caption("The training record appears once you have recorded a checkpoint.")
    cmp_ = jr.get("baseline_comparison")
    words = {"better": "better than", "worse": "worse than", "similar": "about the same as"}
    st.markdown("**Comparison.** " + (f"on the same validation rows the network is **{words[cmp_['verdict']]}** the baseline (network {cmp_['network_val_loss']:.5f} versus baseline {cmp_['baseline']['val_loss']:.5f})." if cmp_ else "not yet recorded"))
    lim = jr.get("limitations") or []
    st.markdown("**Claim and caveats.** " + (f"{lim[0]['claim']} Caveats: {', '.join(lim[0]['caveats'])}. Synthetic data; the output is not a probability and nothing here supports a deployment claim." if lim else "not yet recorded"))
    st.markdown("**Checks (recomputed from your evidence):**")
    ui.table(_check_rows(jr))


def _hypothesis(config: dict, iid: str) -> None:
    d = _data()
    bw, bb = _base_line()

    def ctx(jr):
        st.markdown("**The docket.** A prediction bench is misbehaving. You will train a small network, keep the checkpoint the validation rows prefer, compare it with a straight line and write down what the evidence supports.")
        st.plotly_chart(F.fit_figure(d, {"straight-line baseline": (bw, bb)}, "Task card: the noisy bench and its baseline"), key=_k(iid, "task"))

    _gate("m8_hypothesis", iid, ctx)


def _model(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        w = st.slider("Hidden width", 1, 8, int(cfg["width"]), 1, key=_k(iid, "width"))
        n = 3 * w + 1
        st.markdown(f"A width-{w} network has **{n} parameters** (W, b, V of size {w}, and c) for **5** training rows.")
        r = gates.cap_run(w, S.LR_DEFAULT, 200)
        st.plotly_chart(F.curves_figure({f"width {w} (η 0.1, 200 epochs)": r}, None, "Capacity preview", show_best=False), key=_k(iid, "prev"))

    _gate("m8_model", iid, ctx, custom_fields=("width",))


def _rate(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        lr = st.slider("Learning rate η", S.LR_RANGE[0], S.LR_RANGE[1], float(cfg["lr"]), 0.001, key=_k(iid, "lr"), format="%.3f")
        d = _data()
        runs = {f"η = {e:g}": M.train(d, {"width": cfg["width"], "lr": e, "epochs": 50, "seed": S.SEED_DEFAULT}) for e in (0.01, 0.1, lr)}
        st.plotly_chart(F.curves_figure(runs, 50, f"50-epoch previews for width {cfg['width']}", show_best=False), key=_k(iid, "prev"))

    _gate("m8_rate", iid, ctx, custom_fields=("lr",))


def _run(config: dict, iid: str) -> None:
    def ctx(jr):
        cfg = gates.cap_cfg(jr)
        ep = st.slider("Epoch budget", 1, S.EPOCH_MAX, int(cfg["epochs"]), 1, key=_k(iid, "epochs"))
        st.markdown(f"Training settings: width {cfg['width']}, η = {cfg['lr']}, **{ep}** epochs, seed {S.SEED_DEFAULT}. Gradient rows: r0, r2, r4, r6, r8. Validation rows r1, r3, r5, r7 only evaluate.")

    def after(jr):
        r = gates.cap_for(jr)
        st.plotly_chart(F.curves_figure({"your run": r}, None, "Your bounded run", show_best=False), key=_k(iid, "cur"))

    _gate("m8_run", iid, ctx, after, custom_fields=("epochs",))


def _checkpoint(config: dict, iid: str) -> None:
    def ctx(jr):
        r = gates.cap_for(jr)
        e = st.slider("Open a saved epoch", 0, r["final_epoch"], min(10, r["final_epoch"]), 1, key=_k(iid, "e"))
        h = r["history"][e]
        st.plotly_chart(F.curves_figure({"your run": r}, e, "Your run (best marker shown after you answer)", show_best=False), key=_k(iid, "cur"))
        ui.table([{"epoch": e, "training loss": round(h["train_loss"], 5), "validation loss": round(h["val_loss"], 5)}])

    def after(jr):
        r = gates.cap_for(jr)
        st.plotly_chart(F.curves_figure({"your run": r}, r["best_epoch"], "Best-validation checkpoint"), key=_k(iid, "cur2"))

    _gate("m8_checkpoint", iid, ctx, after)


def _compare(config: dict, iid: str) -> None:
    d = _data()

    def ctx(jr):
        r = gates.cap_for(jr)
        base = gates.cap_baseline()
        show = st.multiselect("Models on the axes", ["network (best checkpoint)", "straight-line baseline"], default=["network (best checkpoint)", "straight-line baseline"], key=_k(iid, "show"))
        models = {}
        if "network (best checkpoint)" in show:
            models["network (best checkpoint)"] = M.model_at(r, r["best_epoch"])
        if "straight-line baseline" in show:
            models["straight-line baseline"] = (base["w"], base["b"])
        st.plotly_chart(F.fit_figure(d, models, "Same rows, same axes"), key=_k(iid, "fit"))
        ui.table([{"model": "baseline (training rows)", "training loss": round(base["train_loss"], 5), "validation loss": "see your answer"}, {"model": "network (best checkpoint)", "training loss": round(r["history"][r["best_epoch"]]["train_loss"], 5), "validation loss": "see your answer"}])

    def after(jr):
        r = gates.cap_for(jr)
        base = gates.cap_baseline()
        pred_net = M.predict(M.model_at(r, r["best_epoch"]), d["x"])
        st.plotly_chart(F.residual_bars_figure(d, {"network": pred_net, "baseline": [base["w"] * x + base["b"] for x in d["x"]]}), key=_k(iid, "res"))

    _gate("m8_compare", iid, ctx, after)


def _limit(config: dict, iid: str) -> None:
    def ctx(jr):
        r = gates.cap_for(jr)
        base = gates.cap_baseline()
        ui.table([{"evidence": "network validation loss (best checkpoint)", "value": round(r["history"][r["best_epoch"]]["val_loss"], 5)}, {"evidence": "baseline validation loss", "value": round(base["val_loss"], 5)},
                  {"evidence": "rows", "value": "5 training / 4 validation, synthetic"}])

    _gate("m8_limit", iid, ctx)


def _commit(config: dict, iid: str) -> None:
    def after(jr):
        st.success("Labbook committed: " + ("stage **arc5_error_trail_baseline** reached." if jr.get("current_stage") == J.STAGE_FINAL else "stage not yet reached - check the list below."), icon="✅")
        ui.table(_check_rows(jr))
        ui.artifact_panel(iid, "cc5_error_trail_labbook.json")

    _gate("m8_commit", iid, lambda jr: dossier(jr, iid), after)


_VIEWS = {("capstone", "hypothesis"): _hypothesis, ("capstone", "model"): _model, ("capstone", "rate"): _rate, ("capstone", "run"): _run, ("capstone", "checkpoint"): _checkpoint,
          ("capstone", "compare"): _compare, ("capstone", "limit"): _limit, ("capstone", "commit"): _commit}
