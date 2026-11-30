"""Lab bench, the NengoDL laboratories that TUNE a model (G1 tuning, G2 LMU, G3 SPA retrieval, G4 SPA with time): fixtures, splits, the strict result contract, compact evidence lines and the answer keys.
Pure Python (no Streamlit, no NengoDL, no TensorFlow). The models are trained by the scripts in `labs/nengodl/` in the optional Python 3.10 environment; the app only validates what they report and
recomputes every number from the predictions against its own copy of the task.

THE PROTOCOL common to the four labs (see labs/nengodl/lab_common.py): every candidate is trained on the training cases only and scored on the validation cases; the candidate with the best
validation score is selected (ties: fewer trainable parameters, then the one listed first); only the selected configuration is trained again and scored ONCE on the untouched test cases. The result lists
each candidate's validation predictions and the selected model's test predictions - never the other candidates' test predictions - so the file itself cannot be used to choose on the test cases.

TRUST. A result file is self-reported evidence. This module checks that it is well formed, consistent with the course's own fixture and internally consistent, and recomputes the scores; it cannot prove that
NengoDL ran, or ran on the learner's machine. Unknown keys, unknown versions, booleans for numbers, NaN / Infinity, duplicate keys, wrong ids and inconsistent claims are refused with a named reason. The
lab bench record stores only short evidence lines (never the file), validated again on every load."""

from __future__ import annotations

import hashlib
import math
import random
import re
from dataclasses import dataclass
from typing import Any, Callable

from components.cognitive_computing import ccbench_snn as SNN
from components.cognitive_computing import ccbench_snn_contract as SC

def _match(pattern, text):
    """re.match with ASCII-only classes: digit and word classes must not accept other scripts' digits or letters in stored evidence."""
    return re.match(pattern, text, re.ASCII)


TIE_COUNT = 1
TIE_MSE = 5e-4
MAX_EPOCHS = 12
OBJECTIVE = {"class": "validation correct cases (higher is better)", "choice": "validation correct cases (higher is better)", "value": "validation mean squared error (lower is better)"}
TIE_BREAK = "ties go to the candidate with fewer trainable parameters, then to the one listed first"
MODES = SC.MODES
TRACE_STEPS = (0, 10, 20, 30, 40, 50, 60, 70, 80, 89)
FIXED_NOTE = "Synthetic teaching task generated from a fixed seed; every number comes from the lab script's own run in the optional environment."


# ================================================================ fixtures ================================================================================================
def lmu_cases(seed: int = 5) -> list[dict]:
    rnd = random.Random(seed)
    out = []
    for i in range(200):
        f1 = 1 + int(rnd.random() * 3)
        f2 = 1 + int(rnd.random() * 3)
        p1 = int(rnd.random() * 360)
        p2 = int(rnd.random() * 360)
        a2 = 20 + int(rnd.random() * 41)
        out.append({"id": i, "f1": f1, "f2": f2, "p1": p1, "p2": p2, "a2": a2})
    return out


LMU_T, LMU_DELAY = 30, 10


def lmu_wave(c: dict) -> list[float]:
    return [math.sin(2 * math.pi * c["f1"] * t / LMU_T + math.radians(c["p1"])) + c["a2"] / 100 * math.sin(2 * math.pi * c["f2"] * t / LMU_T + math.radians(c["p2"])) for t in range(LMU_T)]


def lmu_truth(c: dict) -> float:
    return lmu_wave(c)[LMU_T - 1 - LMU_DELAY]


def lmu_hash(cases) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['f1']},{c['f2']},{c['p1']},{c['p2']},{c['a2']}" for c in cases).encode("ascii")).hexdigest()


def mod5_split(n: int) -> tuple[list[int], list[int], list[int]]:
    ids = range(n)
    return [i for i in ids if i % 5 in (0, 1, 2)], [i for i in ids if i % 5 == 3], [i for i in ids if i % 5 == 4]


def spa_cases(seed: int = 11) -> list[dict]:
    rnd = random.Random(seed)
    out = []
    for i in range(200):
        a = int(rnd.random() * 8)
        b = int(rnd.random() * 7)
        if b >= a:
            b += 1
        q = int(rnd.random() * 2)
        out.append({"id": i, "a": a, "b": b, "q": q, "truth": a if q == 0 else b})
    return out


def spa_hash(cases) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['a']},{c['b']},{c['q']}" for c in cases).encode("ascii")).hexdigest()


def spa_tags(c: dict) -> tuple[str, ...]:
    return ("hard (a look-alike answer exists)" if c["truth"] < 4 else "easy",)


def time_cases(seed: int = 13) -> list[dict]:
    rnd = random.Random(seed)
    out = []
    for i in range(160):
        a = int(rnd.random() * 8)
        b = int(rnd.random() * 7)
        if b >= a:
            b += 1
        c = int(rnd.random() * 6)
        for used in sorted((a, b)):
            if c >= used:
                c += 1
        q = int(rnd.random() * 2)
        out.append({"id": i, "a": a, "b": b, "c": c, "q": q, "delay": 20 if i % 2 == 0 else 60, "distractor": (i // 2) % 2 == 1, "truth": a if q == 0 else b})
    return out


def time_split() -> tuple[list[int], list[int], list[int]]:
    ids = range(160)
    return [i for i in ids if i // 4 < 24], [i for i in ids if 24 <= i // 4 < 32], [i for i in ids if i // 4 >= 32]


def time_hash(cases) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['a']},{c['b']},{c['c']},{c['q']},{c['delay']},{int(c['distractor'])}" for c in cases).encode("ascii")).hexdigest()


def time_tags(c: dict) -> tuple[str, ...]:
    return (f"{'short' if c['delay'] == 20 else 'long'} delay, {'with' if c['distractor'] else 'no'} distractor",)


TIME_CONDITIONS = ("short delay, no distractor", "short delay, with distractor", "long delay, no distractor", "long delay, with distractor")


def time_trace_id(cases) -> int:
    return next(c["id"] for c in cases if c["id"] in time_split()[2] and c["delay"] == 60 and c["distractor"])


def tune_split() -> tuple[list[int], list[int], list[int]]:
    ids = range(SNN.N_CASES)
    return [i for i in ids if i % 8 in (0, 5, 6, 7)], [i for i in ids if i % 8 in (3, 4)], [i for i in ids if i % 8 in (1, 2)]


def tune_hash(cases) -> str:
    return SNN.fixture_sha256(cases)


# ================================================================ lab registry ============================================================================================
@dataclass(frozen=True)
class Lab:
    key: str
    lab_id: str
    schema: str
    task_id: str
    gate: str
    kind: str                                              # class | choice | value
    cases: Callable[[int], list[dict]]
    split: Callable[[], tuple[list[int], list[int], list[int]]]
    sha: Callable[[list], str]
    truth: Callable[[dict], Any]
    params: dict                                           # name -> (lo, hi) whole numbers
    lr: tuple[float, float]
    complexity: Callable[[dict], int | None]               # analytic parameter count, or None when only the script can know it
    seeds: tuple[int, ...] = (3,)
    n_choices: int = 2
    tags: Callable[[dict], tuple[str, ...]] | None = None
    final_extra: tuple[str, ...] = ()
    has_activity: bool = False
    reported_mse: bool = False                             # each candidate also reports its validation squared error before and after training (self-reported, not recomputable)
    pair_rule: bool = False                                # C1 has no extra training data and C2 differs from C1 only by having some
    title: str = ""


def _seed_cases(f: Callable[[], list[dict]]) -> Callable[[int], list[dict]]:
    return lambda seed: f()


LABS: dict[str, Lab] = {
    "tune": Lab("tune", "cc7_snn_tuning", "ccbench.snntune.v1", "temporal_order_tuning_v1", "snn_tune", "class", SNN.make_cases, tune_split, tune_hash, lambda c: c["label"],
                {"neurons_per_channel": (1, 16)}, (1e-4, 0.1), lambda p: 6 * p["neurons_per_channel"], seeds=tuple(range(0, 10)), n_choices=2, final_extra=("activity",), has_activity=True,
                title="Tune Before You Test"),
    "lmu": Lab("lmu", "cc8_lmu_delay_memory", "ccbench.lmu.v1", "delayed_recall_v1", "lmu_judge", "value", lambda seed: lmu_cases(5), lambda: mod5_split(200), lmu_hash, lmu_truth,
               {"order": (1, 12), "theta": (1, 64)}, (1e-4, 0.1), lambda p: 32 + 16 * p["order"], title="Remember the Input from Ten Steps Ago"),
    "spa": Lab("spa", "cc5_spa_retrieval", "ccbench.spa.v1", "role_filler_retrieval_v1", "spa_judge", "choice", lambda seed: spa_cases(11), lambda: mod5_split(200), spa_hash, lambda c: c["truth"],
               {"neurons_per_product": (1, 12)}, (1e-5, 0.1), lambda p: None, n_choices=8, tags=spa_tags, title="Optimise a Semantic-Pointer Memory"),
    "spatime": Lab("spatime", "cc6_spa_temporal_memory", "ccbench.spatime.v1", "delayed_role_query_v1", "spatime_judge", "choice", lambda seed: time_cases(13), time_split, time_hash, lambda c: c["truth"],
                   {"memory_neurons": (32, 256), "tau_ms": (5, 100)}, (1e-5, 0.1), lambda p: None, n_choices=8, tags=time_tags, final_extra=("trace_id", "trace"), title="Hold a Memory Through Time"),
}
LABS["spatune"] = Lab("spatune", "cc6_spa_data_effect", "ccbench.spatimetune.v1", "delayed_role_query_data_v1", "spatune_judge", "choice", lambda seed: time_cases(13), time_split, time_hash, lambda c: c["truth"],
                      {"extra_cases": (0, 480), "tau_ms": (5, 100)}, (1e-5, 0.1), lambda p: 368, n_choices=8, tags=time_tags, reported_mse=True, pair_rule=True, title="Give the Optimiser Enough Data")
BY_LAB_ID = {l.lab_id: l for l in LABS.values()}
CAND_KEYS = {"name", "params", "epochs", "learning_rate", "loss", "untrained_val_score", "train_score", "val_score", "complexity", "activity", "seconds", "val_rows"}


def lab_by_gate(gate: str) -> Lab:
    return next(l for l in LABS.values() if l.gate == gate)


def split_sizes(lab: Lab) -> tuple[int, int, int]:
    return tuple(len(x) for x in lab.split())


def truth_map(lab: Lab, seed: int) -> dict[int, Any]:
    return {c["id"]: lab.truth(c) for c in lab.cases(seed)}


# ================================================================ scoring and selection ===================================================================================
def score(lab: Lab, preds: dict[int, Any], truth: dict[int, Any]) -> float:
    """Correct cases (class, choice) or mean squared error (value) of `preds` against `truth`."""
    if lab.kind == "value":
        return sum((preds[i] - truth[i]) ** 2 for i in preds) / len(preds)
    return float(sum(1 for i in preds if preds[i] == truth[i]))


def select(lab: Lab, cands: list[dict]) -> str:
    """The protocol's choice among candidates (each with `name`, `val` score and `complexity`): best validation score, ties to fewer parameters, then the first listed."""
    best = None
    for c in cands:
        if best is None:
            best = c
            continue
        d = c["val_score"] - best["val_score"]
        if lab.kind == "value":
            better = d < -TIE_MSE - 1e-9 or (abs(d) <= TIE_MSE + 1e-9 and c["complexity"] < best["complexity"])        # scores are 4-decimal numbers: a gap of exactly 0.0005 is a tie
        else:
            better = d > 0 or (d == 0 and c["complexity"] < best["complexity"])
        if better:
            best = c
    return best["name"]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    return SNN.wilson(k, n, z)


def condition_scores(lab: Lab, preds: dict[int, int], seed: int) -> dict[str, tuple[int, int]]:
    """{tag: (correct, total)} over the cases in `preds` (the choice labs' per-condition breakdown)."""
    by = {c["id"]: c for c in lab.cases(seed)}
    out: dict[str, list[int]] = {}
    for i, p in preds.items():
        for t in lab.tags(by[i]):
            row = out.setdefault(t, [0, 0])
            row[0] += int(p == lab.truth(by[i]))
            row[1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


def memoryless_baseline(seed: int = 5) -> dict[str, float]:
    """The best straight-line predictor of the target from the CURRENT input (the last step) alone, fitted on the training sequences (closed form) and scored on the test sequences, plus the
    train-mean predictor. This is what a model with no memory can do."""
    lab = LABS["lmu"]
    cases = {c["id"]: c for c in lab.cases(seed)}
    train, _val, test = lab.split()
    xs = [lmu_wave(cases[i])[-1] for i in train]
    ys = [lmu_truth(cases[i]) for i in train]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    b = my - a * mx
    out = {"slope": a, "intercept": b, "train_mean": my}
    for name, ids in (("val", _val), ("test", test)):
        tx = [lmu_wave(cases[i])[-1] for i in ids]
        ty = [lmu_truth(cases[i]) for i in ids]
        out[f"linear_{name}_mse"] = sum((a * x + b - y) ** 2 for x, y in zip(tx, ty)) / len(ty)
        out[f"mean_{name}_mse"] = sum((my - y) ** 2 for y in ty) / len(ty)
    return out


# ================================================================ the result contract =====================================================================================
def _validate_rows(lab: Lab, rows: Any, ids: list[int], where: str, truth: dict, errs: list[str], with_margin_sign: bool) -> tuple[dict, dict] | None:
    start = len(errs)
    if not isinstance(rows, list) or len(rows) != len(ids):
        errs.append(f"{where} must hold exactly {len(ids)} rows, one per case of that split")
        return None
    keys = {"id", "pred"} if lab.kind == "value" else {"id", "pred", "margin"}
    preds: dict[int, Any] = {}
    margins: dict[int, float] = {}
    seen = []
    for k, r in enumerate(rows):
        if not SC._keys(r, keys, f"{where}[{k}]", errs):
            continue
        i = SC._int(r["id"], 0, 10_000, f"{where}[{k}].id", errs)
        if lab.kind == "value":
            p = SC._num(r["pred"], -10.0, 10.0, f"{where}[{k}].pred", errs)
            if i is None or p is None:
                continue
            preds[i] = round(p, 4)                                         # scored as reported (4 decimals); the stored evidence keeps hundredths
        else:
            p = SC._int(r["pred"], 0, lab.n_choices - 1, f"{where}[{k}].pred", errs)
            m = SC._num(r["margin"], -SC.MAX_MARGIN, SC.MAX_MARGIN, f"{where}[{k}].margin", errs) if lab.kind == "class" else SC._num(r["margin"], 0.0, 2.5, f"{where}[{k}].margin", errs)
            if i is None or p is None or m is None:
                continue
            if lab.kind == "class" and (1 if m > 0 else 0) != p:
                errs.append(f"{where}[{k}]: pred {p} does not match the sign of margin {m:g} (pred is 1 exactly when the margin is positive)")
            preds[i], margins[i] = p, round(m, 2)
        seen.append(i)
    if len(errs) > start:
        return None
    if sorted(seen) != sorted(ids) or len(set(seen)) != len(seen):
        errs.append(f"{where} must cover each case of its split exactly once (duplicate, missing or foreign ids found)")
        return None
    if seen != ids:
        errs.append(f"{where} must list the cases in id order")
        return None
    return preds, margins


def _check_score(lab: Lab, claimed: Any, real: float, what: str, errs: list[str]) -> None:
    if lab.kind == "value":
        x = SC._num(claimed, 0.0, 100.0, what, errs)
        if x is not None and abs(x - real) > 2e-4:
            errs.append(f"{what} is {x:g} but the predictions give {real:.4f}")
    else:
        x = SC._int(claimed, 0, 10_000, what, errs)
        if x is not None and x != int(real):
            errs.append(f"{what} is {x} but the predictions give {int(real)}")


def validate_result(lab: Lab, raw: Any) -> dict[str, Any]:
    errs: list[str] = []
    try:
        obj = SC.parse_json(raw)
    except ValueError as e:
        return {"ok": False, "errors": [str(e)], "data": None}
    top = {"schema", "lab_id", "task_id", "execution_mode", "seed", "fixture_sha256", "split", "versions", "run", "selection", "candidates", "selected", "final"}
    if not SC._keys(obj, top, "the file", errs):
        return {"ok": False, "errors": errs[:8], "data": None}
    if obj["schema"] != lab.schema:
        errs.append(f"schema must be {lab.schema!r}")
    if obj["lab_id"] != lab.lab_id:
        errs.append(f"lab_id must be {lab.lab_id!r}: this file belongs to a different lab")
    if obj["task_id"] != lab.task_id:
        errs.append(f"task_id must be {lab.task_id!r}")
    if obj["execution_mode"] not in MODES:
        errs.append(f"execution_mode must be one of {', '.join(MODES)}")
    seed = SC._int(obj["seed"], 0, 999, "seed", errs)
    versions = SC._check_versions(obj["versions"], errs)
    ntr, nva, nte = split_sizes(lab)
    sp = obj["split"]
    if SC._keys(sp, {"train_n", "val_n", "test_n"}, "split", errs) and (sp["train_n"], sp["val_n"], sp["test_n"]) != (ntr, nva, nte):
        errs.append(f"split must be train_n {ntr}, val_n {nva} and test_n {nte}")
    run = obj["run"]
    seconds = host = None
    if SC._keys(run, {"seconds", "host"}, "run", errs):
        seconds = SC._num(run["seconds"], 0.001, 3600.0, "run.seconds", errs)
        host = run["host"]
        if not isinstance(host, str) or not _match(SC.HOST_RE, host):
            errs.append("run.host must be short printable text")
    sel = obj["selection"]
    if SC._keys(sel, {"objective", "tie_break"}, "selection", errs) and (sel["objective"], sel["tie_break"]) != (OBJECTIVE[lab.kind], TIE_BREAK):
        errs.append("selection must state this lab's objective and tie-break exactly (it may not be changed)")
    if seed is None or errs:
        return {"ok": False, "errors": errs[:8], "data": None}
    cases = lab.cases(seed)
    if obj["fixture_sha256"] != lab.sha(cases):
        errs.append("fixture_sha256 does not match this course's fixture for that seed: the file was produced for a different task or seed")
        return {"ok": False, "errors": errs[:8], "data": None}
    truth = truth_map(lab, seed)
    train_ids, val_ids, test_ids = lab.split()
    cands = obj["candidates"]
    if not isinstance(cands, list) or not 2 <= len(cands) <= 3:
        return {"ok": False, "errors": errs + ["candidates must hold 2 or 3 configurations"], "data": None}
    out = []
    for k, c in enumerate(cands):
        where = f"candidates[{k}]"
        if not SC._keys(c, CAND_KEYS | ({"untrained_val_mse", "val_mse"} if lab.reported_mse else set()), where, errs):
            continue
        start = len(errs)
        if c["name"] != f"C{k + 1}":
            errs.append(f"{where}.name must be C{k + 1} (candidates are listed in order)")
        params = c["params"]
        pv: dict[str, int] = {}
        if SC._keys(params, set(lab.params), f"{where}.params", errs):
            for pn, (lo, hi) in lab.params.items():
                v = SC._int(params[pn], lo, hi, f"{where}.params.{pn}", errs)
                if v is not None:
                    pv[pn] = v
        epochs = SC._int(c["epochs"], 1, MAX_EPOCHS, f"{where}.epochs", errs)
        lr = SC._num(c["learning_rate"], lab.lr[0], lab.lr[1], f"{where}.learning_rate", errs)
        losses: list[float] = []
        if not isinstance(c["loss"], list) or (epochs is not None and len(c["loss"]) != epochs):
            errs.append(f"{where}.loss must be a list with one value per epoch")
        else:
            for j, v in enumerate(c["loss"]):
                x = SC._num(v, 0.0, 1000.0, f"{where}.loss[{j}]", errs)
                if x is not None:
                    losses.append(x)
        if lab.kind == "value":
            untrained = SC._num(c["untrained_val_score"], 0.0, 100.0, f"{where}.untrained_val_score", errs)
            train = SC._num(c["train_score"], 0.0, 100.0, f"{where}.train_score", errs)
        else:
            untrained = SC._int(c["untrained_val_score"], 0, nva, f"{where}.untrained_val_score", errs)
            train = SC._int(c["train_score"], 0, ntr, f"{where}.train_score", errs)
        cx = SC._int(c["complexity"], 1, 1_000_000, f"{where}.complexity", errs)
        if cx is not None and len(pv) == len(lab.params):
            expect = lab.complexity(pv)
            if expect is not None and cx != expect:
                errs.append(f"{where}.complexity is {cx} but these settings have {expect} trainable weights")
            if lab.key == "spatime" and cx < pv["memory_neurons"]:
                errs.append(f"{where}.complexity cannot be smaller than the number of memory neurons")
        umse = vmse = None
        if lab.reported_mse:
            umse = SC._num(c["untrained_val_mse"], 0.0, 2.0, f"{where}.untrained_val_mse", errs)
            vmse = SC._num(c["val_mse"], 0.0, 2.0, f"{where}.val_mse", errs)
        act = SC._num(c["activity"], 0.0, 5000.0, f"{where}.activity", errs)
        if act is not None and not lab.has_activity and act != 0.0:
            errs.append(f"{where}.activity must be 0 for this lab")
        secs = SC._num(c["seconds"], 0.0, 3600.0, f"{where}.seconds", errs)
        got = _validate_rows(lab, c["val_rows"], val_ids, f"{where}.val_rows", truth, errs, True)
        real = None
        if got is not None:
            real = score(lab, got[0], truth)
            _check_score(lab, c["val_score"], real, f"{where}.val_score", errs)
        if len(errs) > start or got is None:
            out.append(None)
            continue
        out.append({"name": c["name"], "params": pv, "epochs": epochs, "lr": lr, "loss": [round(x, 4) for x in losses], "untrained": untrained, "train": train, "complexity": cx, "activity": round(act, 3),
                    "seconds": round(secs, 2), "val": got[0], "valm": got[1], "val_score": real, "umse": umse, "vmse": vmse})
    if lab.pair_rule and all(out) and not errs:
        a, b = out[0]["params"], out[1]["params"]
        if a["extra_cases"] != 0 or b["extra_cases"] == 0 or b["tau_ms"] != a["tau_ms"]:
            errs.append("candidates must start with C1 = no extra training sequences and C2 = the same tau with extra sequences (the pair that isolates the effect of data)")
    fin = obj["final"]
    fkeys = {"rows", "score", "seconds"} | set(lab.final_extra)
    final = None
    if SC._keys(fin, fkeys, "final", errs):
        got = _validate_rows(lab, fin["rows"], test_ids, "final.rows", truth, errs, True)
        fs = SC._num(fin["seconds"], 0.0, 3600.0, "final.seconds", errs)
        if got is not None:
            real = score(lab, got[0], truth)
            _check_score(lab, fin["score"], real, "final.score", errs)
            extra: dict[str, Any] = {}
            if "activity" in lab.final_extra:
                extra["activity"] = SC._num(fin["activity"], 0.0, 5000.0, "final.activity", errs)
            if "trace" in lab.final_extra:
                tid = time_trace_id(cases)
                if fin["trace_id"] != tid or isinstance(fin["trace_id"], bool):
                    errs.append(f"final.trace_id must be {tid}")
                tr = fin["trace"]
                if not isinstance(tr, list) or len(tr) != len(TRACE_STEPS):
                    errs.append(f"final.trace must hold {len(TRACE_STEPS)} time points")
                else:
                    rows = []
                    for j, r in enumerate(tr):
                        if SC._keys(r, {"t", "memory_sim", "output_sim"}, f"final.trace[{j}]", errs):
                            t = SC._int(r["t"], 0, 1000, f"final.trace[{j}].t", errs)
                            ms = SC._num(r["memory_sim"], -1.5, 1.5, f"final.trace[{j}].memory_sim", errs)
                            os_ = SC._num(r["output_sim"], -1.5, 1.5, f"final.trace[{j}].output_sim", errs)
                            if t != TRACE_STEPS[j]:
                                errs.append(f"final.trace[{j}].t must be {TRACE_STEPS[j]}")
                            rows.append({"t": t, "memory_sim": ms, "output_sim": os_})
                    extra["trace"] = rows
                    if len(rows) == len(TRACE_STEPS) and got[0].get(tid) == truth.get(tid) and rows[-1]["output_sim"] < 0:
                        errs.append("final.trace disagrees with the accepted result: a right answer cannot end with a negative similarity to the right code")
                extra["trace_id"] = tid
            if not errs:
                final = {"preds": got[0], "margins": got[1], "score": real, "seconds": round(fs, 2), **extra}
    names = [c["name"] for c in out if c]
    if all(out) and not errs:
        chosen = select(lab, [{"name": c["name"], "val_score": c["val_score"], "complexity": c["complexity"]} for c in out])
        if obj["selected"] != chosen:
            errs.append(f"selected is {obj['selected']!r} but the protocol (best validation score, then fewer parameters, then first listed) selects {chosen!r}")
    if errs or not all(out) or final is None:
        return {"ok": False, "errors": errs[:8], "data": None}
    return {"ok": True, "errors": [], "data": {"lab": lab.key, "mode": obj["execution_mode"], "seed": seed, "versions": versions, "seconds": round(seconds, 2), "host": host,
                                                "candidates": out, "selected": obj["selected"], "final": final}}


# ================================================================ compact evidence lines ==================================================================================
def _f(x: float) -> str:
    return f"{x:g}"


def _hundredths(preds: dict[int, Any], ids: list[int]) -> str:
    return ",".join(str(int(round(float(preds[i]) * 100))) for i in ids)


def to_evidence(lab: Lab, data: dict) -> list[str]:
    v = data["versions"]
    _tr, val_ids, test_ids = lab.split()
    lines = [f"NB1|{lab.key}|{data['mode']}|s{data['seed']}|py{v['python']}|np{v['numpy']}|ne{v['nengo']}|nd{v['nengo_dl']}|tf{v['tensorflow']}|{_f(data['seconds'])}s"]

    def pred_string(preds, ids):
        if lab.kind == "value":
            return _hundredths(preds, ids)
        return "".join(str(preds[i]) for i in ids)
    for c in data["candidates"]:
        ps = ";".join(f"{k}={v}" for k, v in c["params"].items())
        mse = f"|m{c['umse']:.5f}|v{c['vmse']:.5f}" if lab.reported_mse else ""
        lines.append(f"K|{c['name']}|{ps}|e{c['epochs']}|lr{_f(c['lr'])}|u{_f(c['untrained'])}|t{_f(c['train'])}|c{c['complexity']}|a{_f(c['activity'])}|s{_f(c['seconds'])}{mse}")
        lines.append(f"L|{c['name']}|" + ",".join(f"{x:.3f}" for x in c["loss"]))
        lines.append(f"V|{c['name']}|{pred_string(c['val'], val_ids)}")
        if lab.kind != "value":
            lines.append(f"W|{c['name']}|{_hundredths(c['valm'], val_ids)}")
    fin = data["final"]
    lines.append(f"F|{data['selected']}|{pred_string(fin['preds'], test_ids)}")
    if lab.kind != "value":
        lines.append(f"G|{data['selected']}|{_hundredths(fin['margins'], test_ids)}")
    lines.append(f"Z|{_f(fin['seconds'])}|{_f(fin.get('activity', 0.0))}")
    if "trace" in lab.final_extra and fin.get("trace"):
        lines.append(trace_line(fin["trace_id"], fin["trace"]))
    return lines


_NUM = r"[0-9.e+\-]+"


def trace_line(trace_id: int, trace: list[dict]) -> str:
    """The time-indexed trace of the one fixed test sequence as a compact line: Q|<sequence id>|<memory>,<output>;... in thousandths of a cosine, one pair per fixed time point. It is read back
    only through `parse_trace_line`, which re-checks it against the accepted result on every load; it never carries any credit."""
    return f"Q|{trace_id}|" + ";".join(f"{int(round(r['memory_sim'] * 1000))},{int(round(r['output_sim'] * 1000))}" for r in trace)


def parse_trace_line(line: str, lab: "Lab", cases: list[dict], final_preds: dict[int, Any], truth: dict[int, Any]) -> tuple[int, list[dict]]:
    """Validate a stored trace line: the fixed sequence id, exactly one pair per fixed time point, whole thousandths within +-1.5, and agreement with the accepted result - when the model's answer for that
    sequence was right, its output at the last time point must be at least as similar to the right code as to nothing (cosine >= 0). Raises ValueError otherwise."""
    m = _match(r"^Q\|(\d{1,4})\|((?:-?\d{1,4},-?\d{1,4})(?:;-?\d{1,4},-?\d{1,4}){%d})$" % (len(TRACE_STEPS) - 1), line)
    if not m:
        raise ValueError("the stored trace line is malformed")
    tid = int(m.group(1))
    if tid != time_trace_id(cases):
        raise ValueError("the stored trace belongs to a different test sequence")
    rows = []
    for t, pair in zip(TRACE_STEPS, m.group(2).split(";")):
        a, b = (int(x) for x in pair.split(","))
        if abs(a) > 1500 or abs(b) > 1500:
            raise ValueError("a stored trace value is out of range")
        rows.append({"t": t, "memory_sim": a / 1000, "output_sim": b / 1000})
    if final_preds.get(tid) == truth.get(tid) and rows[-1]["output_sim"] < 0:
        raise ValueError("the stored trace disagrees with the accepted result")
    return tid, rows


def from_evidence(lab: Lab, lines: Any) -> dict[str, Any]:
    """Parse and re-validate stored evidence lines: the same ranges, the same split ids, the same selection rule and the same recomputed scores as `validate_result`."""
    bad = lambda msg: {"ok": False, "errors": [msg], "data": None}  # noqa: E731
    if not isinstance(lines, list) or not 6 <= len(lines) <= 20 or not all(isinstance(x, str) and len(x) <= 200 for x in lines):
        return bad("the stored result evidence is missing or malformed")
    m = _match(rf"^NB1\|(\w+)\|(local_nengodl|reference_run)\|s(\d{{1,3}})\|py([0-9A-Za-z.+\-]+)\|np([0-9A-Za-z.+\-]+)\|ne([0-9A-Za-z.+\-]+)\|nd([0-9A-Za-z.+\-]+)\|tf([0-9A-Za-z.+\-]+)\|({_NUM})s$", lines[0])
    if not m or m.group(1) != lab.key:
        return bad("the stored result header is malformed or belongs to a different lab")
    mode, seed = m.group(2), int(m.group(3))
    versions = dict(zip(("python", "numpy", "nengo", "nengo_dl", "tensorflow"), m.groups()[3:8]))
    errs: list[str] = []
    for k, want in SC.APPROVED.items():
        s = versions[k]
        ok = s == want if want.count(".") == 2 and not want.endswith(".") else s.startswith(want)
        if not ok:
            errs.append(f"stored version {k} {s!r} is not an approved version")
    try:
        seconds = float(m.group(9))
    except ValueError:
        seconds = -1.0
    if not 0.001 <= seconds <= 3600 or not math.isfinite(seconds):
        errs.append("stored run time is out of range")
    if errs:
        return {"ok": False, "errors": errs, "data": None}
    cases = lab.cases(seed)
    truth = truth_map(lab, seed)
    _tr, val_ids, test_ids = lab.split()
    per = 3 if lab.kind == "value" else 4
    trace_raw = None
    if "trace" in lab.final_extra and lines and lines[-1].startswith("Q|"):
        trace_raw, lines = lines[-1], lines[:-1]                  # optional (absent from results stored before the trace was persisted)
    body = lines[1:-3] if lab.kind != "value" else lines[1:-2]
    tail = lines[-3:] if lab.kind != "value" else lines[-2:]
    if len(body) % per or not 2 <= len(body) // per <= 3:
        return bad("the stored evidence must describe two or three candidates")

    def decode(spec: str, ids: list[int], margins: str | None):
        if lab.kind == "value":
            vals = spec.split(",")
            if len(vals) != len(ids):
                raise ValueError("wrong number of predictions")
            preds = {i: int(v) / 100 for i, v in zip(ids, vals)}
            if not all(abs(p) <= 10 for p in preds.values()):
                raise ValueError("a prediction is out of range")
            return preds, {}
        if len(spec) != len(ids) or not spec.isdigit() or any(int(ch) >= lab.n_choices for ch in spec):
            raise ValueError("predictions are malformed")
        preds = {i: int(ch) for i, ch in zip(ids, spec)}
        ms = margins.split(",") if margins else []
        if len(ms) != len(ids):
            raise ValueError("wrong number of margins")
        marg = {i: int(x) / 100 for i, x in zip(ids, ms)}
        lim = SC.MAX_MARGIN if lab.kind == "class" else 2.5
        if any(abs(x) > lim for x in marg.values()) or (lab.kind == "choice" and any(x < 0 for x in marg.values())):
            raise ValueError("a margin is out of range")
        if lab.kind == "class" and any(abs(marg[i]) >= 0.01 and (1 if marg[i] > 0 else 0) != preds[i] for i in ids):
            raise ValueError("a stored margin disagrees with its prediction")
        return preds, marg
    cands = []
    for k in range(len(body) // per):
        chunk = body[k * per:(k + 1) * per]
        km = _match(rf"^K\|(C[1-3])\|([a-z_]+=\d+(?:;[a-z_]+=\d+)*)\|e(\d+)\|lr({_NUM})\|u({_NUM})\|t({_NUM})\|c(\d+)\|a({_NUM})\|s({_NUM})(?:\|m({_NUM})\|v({_NUM}))?$", chunk[0])
        if not km or km.group(1) != f"C{k + 1}":
            return bad(f"stored candidate line {k + 1} is malformed")
        name = km.group(1)
        try:
            params = {kv.split("=")[0]: int(kv.split("=")[1]) for kv in km.group(2).split(";")}
            epochs, lr, untrained, train, cx, act, secs = int(km.group(3)), float(km.group(4)), float(km.group(5)), float(km.group(6)), int(km.group(7)), float(km.group(8)), float(km.group(9))
            if (km.group(10) is not None) != lab.reported_mse:
                raise ValueError("the stored squared errors do not match this lab")
            umse, vmse = (float(km.group(10)), float(km.group(11))) if lab.reported_mse else (None, None)
            if lab.reported_mse and not (0.0 <= umse <= 2.0 and 0.0 <= vmse <= 2.0):
                raise ValueError("a stored squared error is out of range")
            if not chunk[1].startswith(f"L|{name}|") or not chunk[2].startswith(f"V|{name}|") or (lab.kind != "value" and not chunk[3].startswith(f"W|{name}|")):
                raise ValueError("a stored line belongs to a different candidate")
            loss = [float(x) for x in chunk[1].split("|", 2)[2].split(",")]
            preds, marg = decode(chunk[2].split("|", 2)[2], val_ids, chunk[3].split("|", 2)[2] if lab.kind != "value" else None)
        except (ValueError, IndexError) as e:
            return bad(f"candidate {name}: {e}")
        e2: list[str] = []
        if set(params) != set(lab.params):
            e2.append("parameters do not match this lab")
        else:
            for pn, (lo, hi) in lab.params.items():
                SC._int(params[pn], lo, hi, pn, e2)
            exp = lab.complexity(params)
            if exp is not None and cx != exp:
                e2.append("complexity does not match the parameters")
        SC._int(epochs, 1, MAX_EPOCHS, "epochs", e2)
        SC._num(lr, lab.lr[0], lab.lr[1], "learning rate", e2)
        SC._num(act, 0.0, 5000.0, "activity", e2)
        SC._num(secs, 0.0, 3600.0, "seconds", e2)
        if len(loss) != epochs or not all(math.isfinite(x) and 0 <= x <= 1000 for x in loss):
            e2.append("loss values are out of range")
        if lab.kind != "value" and not (0 <= untrained <= len(val_ids) and 0 <= train <= len(lab.split()[0]) and untrained == int(untrained) and train == int(train)):
            e2.append("score counts are out of range")
        if e2:
            return bad(f"candidate {name}: " + "; ".join(e2))
        cands.append({"name": name, "params": params, "epochs": epochs, "lr": lr, "loss": [round(x, 4) for x in loss], "untrained": untrained, "train": train, "complexity": cx, "activity": round(act, 3),
                      "seconds": round(secs, 2), "val": preds, "valm": marg, "val_score": score(lab, preds, truth), "umse": umse, "vmse": vmse})
    fm = _match(r"^F\|(C[1-3])\|(.+)$", tail[0])
    zm = _match(rf"^Z\|({_NUM})\|({_NUM})$", tail[-1])
    if not fm or not zm or (lab.kind != "value" and not tail[1].startswith(f"G|{fm.group(1)}|")):
        return bad("the stored final lines are malformed")
    try:
        fpreds, fmarg = decode(fm.group(2), test_ids, tail[1].split("|", 2)[2] if lab.kind != "value" else None)
        fsecs, fact = float(zm.group(1)), float(zm.group(2))
    except ValueError as e:
        return bad(f"final: {e}")
    chosen = select(lab, [{"name": c["name"], "val_score": c["val_score"], "complexity": c["complexity"]} for c in cands])
    if lab.pair_rule and (cands[0]["params"]["extra_cases"] != 0 or cands[1]["params"]["extra_cases"] == 0 or cands[1]["params"]["tau_ms"] != cands[0]["params"]["tau_ms"]):
        return bad("the stored candidates are not the pair that isolates the effect of data")
    if fm.group(1) != chosen:
        return bad("the stored selection disagrees with the protocol")
    final = {"preds": fpreds, "margins": fmarg, "score": score(lab, fpreds, truth), "seconds": round(fsecs, 2), "activity": fact}
    if trace_raw is not None:
        try:
            final["trace_id"], final["trace"] = parse_trace_line(trace_raw, lab, cases, fpreds, truth)
        except ValueError as e:
            return bad(f"final: {e}")
    return {"ok": True, "errors": [], "data": {"lab": lab.key, "mode": mode, "seed": seed, "versions": versions, "seconds": round(seconds, 2), "host": "", "candidates": cands, "selected": chosen,
                                                "final": final}}


# ================================================================ the numbers the gates ask for ===========================================================================
def _cand(data: dict, name: str) -> dict:
    return next(c for c in data["candidates"] if c["name"] == name)


def best_validation(lab: Lab, data: dict) -> float:
    vals = [c["val_score"] for c in data["candidates"]]
    return min(vals) if lab.kind == "value" else max(vals)


def tied_with_best(lab: Lab, data: dict) -> int:
    b = best_validation(lab, data)
    tol = TIE_MSE + 1e-9 if lab.kind == "value" else 0
    return sum(1 for c in data["candidates"] if abs(c["val_score"] - b) <= tol)


def separated(lab: Lab, data: dict) -> bool:
    """True when the best validation score is clearly ahead of every other candidate (two or more cases, or a squared error under half of the next best)."""
    scores = sorted((c["val_score"] for c in data["candidates"]), reverse=(lab.kind != "value"))
    if lab.kind == "value":
        return scores[0] <= 0.5 * scores[1]
    return scores[0] - scores[1] >= 2


def conditions(lab: Lab, data: dict) -> dict[str, tuple[int, int]]:
    return condition_scores(lab, data["final"]["preds"], data["seed"])


def hardest_condition(data: dict) -> str:
    lab = LABS["spatime"]
    scores = conditions(lab, data)
    worst = min(scores[c][0] / scores[c][1] for c in TIME_CONDITIONS)
    return next(c for c in TIME_CONDITIONS if abs(scores[c][0] / scores[c][1] - worst) < 1e-12)


# ================================================================ gate option texts (single source for the content and the keys) ===========================================
TUNE_VERDICT = {"clear": "One candidate is clearly best: it leads the others by two or more validation cases",
                "tie": "The best validation score is shared, and the tie-break chose the candidate with fewer weights",
                "narrow": "The best candidate leads by a single case, which the validation cases cannot separate from the runner-up"}
TUNE_WHY = ["Choosing on the test cases would leak information about them into the model, so its test score would be optimistic", "The test cases are too few to be useful",
            "Validation cases are always easier than test cases", "A test score cannot be computed before a model is selected"]
LMU_SHORT = ["A memory horizon shorter than the delay no longer holds the input that must be recalled, so the model does little better than one without memory", "A short horizon makes the model overfit",
             "The order was too high", "A short horizon always trains faster and therefore scores better"]
LMU_TRAINED = ["Weights from the input to the hidden layer", "Weights from the memory state to the hidden layer", "Weights from the hidden layer to the readout", "The memory matrices A and B", "The memory horizon theta and the order"]
SPA_READ = ["The fault code whose pointer is most similar (highest cosine) to the output vector; the margin is the gap to the runner-up", "The output element with the largest value",
            "The fault code with the most neurons", "Whichever code was stored first in the memory"]
SPA_HARDER = {"hard": "The hard cases (a look-alike answer exists)", "easy": "The easy cases", "equal": "They score equally"}
TIME_WHY = ["The memory leaks: the stored pointer decays and is blurred by later events, so the longer the delay and the more events, the less of the original binding survives",
            "Longer delays make the cue harder to read", "The query role changes during a long delay", "Recurrent connections cannot store anything"]
TIME_HARDEST = [c.capitalize() for c in TIME_CONDITIONS]


TUNE_EXPECT = ["About the same as the validation score, or a little lower; choosing the best of several candidates on validation makes the validation score slightly optimistic",
               "Higher than the validation score, because the model is trained again", "Exactly the validation score, because the same cases are used", "It cannot be predicted at all"]
LMU_EXPECT = ["About as good as the validation error, or somewhat worse: the winner was chosen for having a low validation error, which flatters it a little",
              "Always better than the validation error", "Exactly equal to the validation error", "Unrelated to the validation error"]
SPA_EXPECT = ["About the same as the validation score, or a little lower, and the hard cases are the likeliest to be missed",
              "Higher than the validation score, because the test cases are easier", "Exactly equal to the validation score", "Always perfect after training"]
TIME_EXPECT = ["About the same as the validation score, or a little lower; the long-delay cases with a distractor are the likeliest to be missed",
               "Higher than the validation score for every condition", "Exactly equal to the validation score", "Unrelated to the validation score"]
SPATUNE_WHY = ["The optimiser fits the 96 training sequences (accuracy near 100 %) without improving on new ones, so validation accuracy can stay flat or fall while the training loss improves",
               "The optimiser ignores the memory time constant, so training can only make the model worse", "Validation sequences are always harder than training sequences, so accuracy must fall",
               "A lower loss always means more correct answers, so a fall in validation accuracy can only be measurement noise"]
SPATUNE_CLAIM = ["It is evidence about the amount of training data for this task, network and seed; other seeds would show how stable it is, and the test score only reports",
                 "Because the selected candidate has the best validation score, it will also have the best test score", "The test sequences show which amount of training data is best, so they may be used to choose it",
                 "One run proves that more training data always improves every memory model"]
EXPECT = {"tune": TUNE_EXPECT, "lmu": LMU_EXPECT, "spa": SPA_EXPECT, "spatime": TIME_EXPECT, "spatune": TIME_EXPECT}


def val_conditions(lab: Lab, data: dict) -> dict[str, tuple[int, int]]:
    return condition_scores(lab, _cand(data, data["selected"])["val"], data["seed"])


def answer_keys(lab: Lab, data: dict) -> dict[str, tuple]:
    """{field id: (mode, key, tolerance)} for every result-dependent gate field, recomputed from the validated evidence. Only VALIDATION quantities are asked for: the final-test outcome is not an
    input to any gate and is shown only after the gate is passed. Choice keys are returned as the option text; the gate normalises them."""
    sel = _cand(data, data["selected"])
    seed = data["seed"]
    n_val = len(sel["val"])
    if lab.key == "tune":
        lo, _hi = wilson(int(sel["val_score"]), n_val)
        verdict = "clear" if separated(lab, data) else "tie" if tied_with_best(lab, data) > 1 else "narrow"
        return {"val_best": ("num", float(best_validation(lab, data)), 0.0), "tied_count": ("num", float(tied_with_best(lab, data)), 0.0),
                "selected_neurons": ("num", float(sel["params"]["neurons_per_channel"]), 0.0), "selected_weights": ("num", float(sel["complexity"]), 0.0),
                "val_wilson_low": ("num", lo, 0.002), "verdict": ("str", TUNE_VERDICT[verdict], 0.0)}
    if lab.key == "lmu":
        base = memoryless_baseline(5)
        return {"val_best": ("num", best_validation(lab, data), 5e-4), "selected_theta": ("num", float(sel["params"]["theta"]), 0.0), "selected_order": ("num", float(sel["params"]["order"]), 0.0),
                "baseline_val_mse": ("num", base["linear_val_mse"], 5e-4), "ratio_val": ("num", best_validation(lab, data) / base["linear_val_mse"], 0.02)}
    by = {c["id"]: c for c in lab.cases(seed)}
    if lab.key == "spa":
        hard = [i for i in sel["val"] if by[i]["truth"] < 4]
        easy = [i for i in sel["val"] if by[i]["truth"] >= 4]
        hc = sum(sel["val"][i] == by[i]["truth"] for i in hard)
        ec = sum(sel["val"][i] == by[i]["truth"] for i in easy)
        ha, ea = hc / len(hard), ec / len(easy)
        harder = "equal" if abs(ha - ea) < 1e-12 else "hard" if ha < ea else "easy"
        return {"val_best": ("num", float(best_validation(lab, data)), 0.0), "selected_neurons": ("num", float(sel["params"]["neurons_per_product"]), 0.0),
                "gain": ("num", float(sel["val_score"] - sel["untrained"]), 0.0), "val_hard_total": ("num", float(len(hard)), 0.0), "val_hard_correct": ("num", float(hc), 0.0),
                "harder": ("str", SPA_HARDER[harder], 0.0)}
    if lab.key == "spatime":
        cs = val_conditions(lab, data)
        worst = min(cs[c][0] / cs[c][1] for c in TIME_CONDITIONS)
        hardest = next(c for c in TIME_CONDITIONS if abs(cs[c][0] / cs[c][1] - worst) < 1e-12)
        return {"val_best": ("num", float(best_validation(lab, data)), 0.0), "selected_tau": ("num", float(sel["params"]["tau_ms"]), 0.0), "gain": ("num", float(sel["val_score"] - sel["untrained"]), 0.0),
                "val_long_dist": ("num", float(cs["long delay, with distractor"][0]), 0.0), "val_short_clean": ("num", float(cs["short delay, no distractor"][0]), 0.0),
                "hardest": ("str", hardest.capitalize(), 0.0)}
    if lab.key == "spatune":
        c1, c2 = _cand(data, "C1"), _cand(data, "C2")
        return {"val_best": ("num", float(best_validation(lab, data)), 0.0), "selected_extra": ("num", float(sel["params"]["extra_cases"]), 0.0), "selected_tau": ("num", float(sel["params"]["tau_ms"]), 0.0),
                "gain": ("num", float(sel["val_score"] - sel["untrained"]), 0.0), "val_c1": ("num", float(c1["val_score"]), 0.0), "data_effect": ("num", float(c2["val_score"] - c1["val_score"]), 0.0)}
    raise KeyError(lab.key)
