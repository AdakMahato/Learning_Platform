"""Pure engine for Cognitive Computing Arc 4 (no Streamlit, no Plotly): a bounded deterministic educational variant of Cascade-Correlation.

What is kept from the historical algorithm: start with no hidden units; score candidate hidden units by the magnitude of the covariance between the
candidate's activation and the current residual error; install the best candidate; FREEZE its incoming weights; allow later candidates to read the raw
input AND every earlier hidden activation; refit the output connections.

What is simplified (and said so wherever it is shown): candidate incoming weights are tuned by a bounded deterministic coordinate search, not by
gradient ascent / Quickprop; the output connections are refitted by ordinary (unregularised) least squares on the training rows.

Rules enforced here: candidates and the output fit see TRAINING rows only (validation rows are evaluated, never fitted); an audition never changes the
active model; an install adds exactly one hidden unit; installed incoming weights are immutable; every loop is bounded; all randomness is a local
generator seeded from named settings. Functions take and return plain JSON-safe dicts/lists so a model snapshot can be stored and replayed."""

from __future__ import annotations

import copy
import json
import math
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from components.cognitive_computing import cc4_scenarios as S

Model = dict[str, Any]
Data = dict[str, Any]


class FrozenWeightError(ValueError):
    """Raised on any attempt to change the incoming weights or bias of an installed hidden unit."""


# --- settings (explicit, validated, hashable) ---------------------------------------------------------------------------------------------------------------------------

def _finite(name: str, v: Any) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {v!r}")
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite, got {v!r}")
    return f


def _integer(name: str, v: Any) -> int:
    f = _finite(name, v)
    if f != int(f):
        raise ValueError(f"{name} must be a whole number, got {v!r}")
    return int(f)


@dataclass(frozen=True)
class SearchConfig:
    pool_size: int = S.POOL_DEFAULT
    seed: int = S.SEED_DEFAULT
    bound: float = S.BOUND_DEFAULT
    start_range: float = S.START_RANGE
    step0: float = S.STEP0
    min_step: float = S.MIN_STEP
    max_evals: int = S.MAX_EVALS
    score_threshold: float = S.SCORE_THRESHOLD

    def validate(self) -> "SearchConfig":
        lo, hi = S.POOL_RANGE
        if not (lo <= _integer("pool_size", self.pool_size) <= hi):
            raise ValueError(f"pool_size must be between {lo} and {hi}, got {self.pool_size!r}")
        _integer("seed", self.seed)
        b = _finite("bound", self.bound)
        if not (0 < b <= S.BOUND_MAX):
            raise ValueError(f"bound must be in (0, {S.BOUND_MAX}], got {self.bound!r}")
        if not (0 < _finite("start_range", self.start_range) <= b):
            raise ValueError("start_range must be positive and no larger than bound")
        s0, ms = _finite("step0", self.step0), _finite("min_step", self.min_step)
        if not (0 < ms <= s0 <= b):
            raise ValueError("steps must satisfy 0 < min_step <= step0 <= bound")
        if not (1 <= _integer("max_evals", self.max_evals) <= 20000):
            raise ValueError(f"max_evals must be between 1 and 20000, got {self.max_evals!r}")
        if _finite("score_threshold", self.score_threshold) < 0:
            raise ValueError("score_threshold must be non-negative")
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GrowthConfig:
    max_units: int = S.MAX_UNITS_DEFAULT
    patience: int = S.PATIENCE_DEFAULT
    error_target: float = S.ERROR_TARGET_DEFAULT
    min_improvement: float = S.MIN_IMPROVEMENT

    def validate(self) -> "GrowthConfig":
        lo, hi = S.MAX_UNITS_RANGE
        if not (lo <= _integer("max_units", self.max_units) <= hi):
            raise ValueError(f"max_units must be between {lo} and {hi}, got {self.max_units!r}")
        lo, hi = S.PATIENCE_RANGE
        if not (lo <= _integer("patience", self.patience) <= hi):
            raise ValueError(f"patience must be between {lo} and {hi}, got {self.patience!r}")
        lo, hi = S.ERROR_TARGET_RANGE
        if not (lo <= _finite("error_target", self.error_target) <= hi):
            raise ValueError(f"error_target must be between {lo} and {hi}, got {self.error_target!r}")
        if _finite("min_improvement", self.min_improvement) < 0:
            raise ValueError("min_improvement must be non-negative")
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# --- data checks --------------------------------------------------------------------------------------------------------------------------------------------------------

def validate_dataset(d: Data) -> Data:
    """Reject malformed rows or splits (lengths, non-finite values, binary targets, a train/validation split that is empty, overlapping or incomplete)."""
    try:
        n = len(d["x"])
        if not (len(d["t"]) == len(d["split"]) == len(d["ids"]) == n) or n < 4:
            raise ValueError("x, t, split and ids must have the same length (at least 4 rows)")
        if not all(math.isfinite(float(v)) for v in list(d["x"]) + list(d["t"])):
            raise ValueError("rows must be finite numbers")
        if any(float(v) not in (0.0, 1.0) for v in d["t"]):
            raise ValueError("targets must be 0 or 1")
        tr, va = list(d["train"]), list(d["val"])
        if not tr or not va or set(tr) & set(va) or sorted(tr + va) != list(range(n)):
            raise ValueError("train and validation indices must be non-empty, disjoint and cover every row")
        if any(d["split"][i] != "train" for i in tr) or any(d["split"][i] != "val" for i in va):
            raise ValueError("split labels disagree with the train/validation indices")
    except (KeyError, TypeError) as e:
        raise ValueError(f"malformed dataset: {e!r}")
    return d


def _xt(data: Data, split: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    idx = list(range(len(data["x"]))) if split is None else list(data["train" if split == "train" else "val"])
    return np.asarray([data["x"][i] for i in idx], float), np.asarray([data["t"][i] for i in idx], float)


# --- building blocks -----------------------------------------------------------------------------------------------------------------------------------------------------

def tanh_walk(x: float, w: float, b: float) -> dict[str, float]:
    """One candidate activation on one row, term by term: the input contribution, the bias, the pre-activation and the output."""
    contrib = w * x
    pre = contrib + b
    return {"x": x, "w": w, "b": b, "contribution": contrib, "pre": pre, "v": math.tanh(pre)}


def signals(hidden: list[dict], x: np.ndarray) -> np.ndarray:
    """U = [x, h1, ..., hk]: the raw input then each installed hidden activation, computed in installation order (each unit reads x and every earlier unit)."""
    cols = [np.asarray(x, float)]
    for u in hidden:
        U = np.column_stack(cols)
        w = np.asarray(u["w"], float)
        if w.shape != (U.shape[1],):
            raise ValueError(f"unit {u.get('id')} has {w.size} incoming weights but sees {U.shape[1]} signals")
        cols.append(np.tanh(U @ w + float(u["b"])))
    return np.column_stack(cols)


def columns(hidden: list[dict]) -> list[str]:
    return ["1", "x"] + [u["id"] for u in hidden]


def design(hidden: list[dict], x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    return np.column_stack([np.ones_like(x), signals(hidden, x)])


def lstsq_fit(phi: np.ndarray, t: np.ndarray) -> tuple[list[float], int]:
    """beta* = argmin ||phi beta - t||^2 by numpy.linalg.lstsq (no regulariser). Returns (coefficients, numerical rank)."""
    if not (np.all(np.isfinite(phi)) and np.all(np.isfinite(t))):
        raise ValueError("non-finite values in the design matrix or target")
    beta, _res, rank, _sv = np.linalg.lstsq(phi, t, rcond=None)
    return [float(b) for b in beta], int(rank)


def make_model(data: Data, hidden: list[dict] | tuple = ()) -> Model:
    """A model = frozen hidden units + output coefficients refitted on the TRAINING rows."""
    validate_dataset(data)
    hidden = [copy.deepcopy(u) for u in hidden]
    xt, tt = _xt(data, "train")
    phi = design(hidden, xt)
    beta, rank = lstsq_fit(phi, tt)
    return {"dataset_id": data["id"], "units": len(hidden), "hidden": hidden, "columns": columns(hidden), "beta": beta, "rank": rank, "n_columns": phi.shape[1],
            "rank_deficient": rank < phi.shape[1]}


def with_output(model: Model, beta) -> Model:
    """A copy whose output coefficients are set by hand (an 'altered' model for comparison; not a fit). Hidden units are untouched."""
    beta = [float(b) for b in beta]
    if len(beta) != len(model["beta"]) or not all(math.isfinite(b) for b in beta):
        raise ValueError(f"expected {len(model['beta'])} finite output coefficients")
    out = copy.deepcopy(model)
    out["beta"], out["altered"] = beta, True
    return out


def predict(model: Model, x) -> np.ndarray:
    return design(model["hidden"], np.asarray(x, float)) @ np.asarray(model["beta"], float)


def rows(model: Model, data: Data) -> list[dict]:
    """Per-row evidence: score, residual (target - score) and the 0.5 class convention, always shown beside the score."""
    xs = np.asarray(data["x"], float)
    yhat = predict(model, xs)
    return [{"id": data["ids"][i], "x": float(xs[i]), "t": int(data["t"][i]), "split": data["split"][i], "score": float(yhat[i]), "residual": float(data["t"][i] - yhat[i]),
             "class": int(yhat[i] >= 0.5), "snapshot": int(model["units"])} for i in range(len(xs))]


def mse(model: Model, data: Data, split: str) -> float:
    x, t = _xt(data, split)
    return float(np.mean((t - predict(model, x)) ** 2))


def complexity(model: Model) -> int:
    """Explicit complexity: output coefficients plus every hidden unit's incoming weights and bias."""
    return len(model["beta"]) + sum(len(u["w"]) + 1 for u in model["hidden"])


def metrics(model: Model, data: Data) -> dict[str, Any]:
    return {"units": model["units"], "train_mse": mse(model, data, "train"), "val_mse": mse(model, data, "val"), "complexity": complexity(model), "rank": model["rank"],
            "n_columns": model["n_columns"], "rank_deficient": model["rank_deficient"]}


def fit_baseline(data: Data) -> Model:
    return make_model(data, ())


def baseline_terms(data: Data) -> dict[str, float]:
    """The hand-checkable pieces of the zero-hidden-unit fit (training rows): beta0 = mean(t) when mean(x) = 0 is checked, beta1 = sum((x-xbar)(t-tbar)) / sum((x-xbar)^2)."""
    x, t = _xt(data, "train")
    xb, tb = float(x.mean()), float(t.mean())
    sxt, sxx = float(np.sum((x - xb) * (t - tb))), float(np.sum((x - xb) ** 2))
    b1 = sxt / sxx
    return {"n": len(x), "mean_x": xb, "mean_t": tb, "sum_xt": float(np.sum(x * t)), "sum_xx": float(np.sum(x * x)), "sxt": sxt, "sxx": sxx, "beta1": b1, "beta0": tb - b1 * xb}


# --- covariance score ---------------------------------------------------------------------------------------------------------------------------------------------------

def cov_table(v, e) -> dict[str, Any]:
    """The guided calculation: means, centred values, centred products, their sum, and the absolute score S = |sum (v - vbar)(e - ebar)|. NOT Pearson's r."""
    v, e = np.asarray(v, float), np.asarray(e, float)
    if v.shape != e.shape or v.ndim != 1 or v.size < 2:
        raise ValueError("activation and residual vectors must be 1-D, equal length, at least 2 values")
    if not (np.all(np.isfinite(v)) and np.all(np.isfinite(e))):
        raise ValueError("non-finite values in the covariance inputs")
    vb, eb = float(v.mean()), float(e.mean())
    prods = (v - vb) * (e - eb)
    total = float(prods.sum())
    return {"v": v.tolist(), "e": e.tolist(), "v_mean": vb, "e_mean": eb, "v_centred": (v - vb).tolist(), "e_centred": (e - eb).tolist(), "products": prods.tolist(),
            "sum": total, "score": abs(total)}


def cov_score(v, e) -> float:
    return cov_table(v, e)["score"]


def centred_cosine(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a - a.mean(), b - b.mean()
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    return 0.0 if na < S.FLAT_EPS or nb < S.FLAT_EPS else float(a @ b / (na * nb))


# --- candidate search ---------------------------------------------------------------------------------------------------------------------------------------------------

def _objective(p: np.ndarray, U: np.ndarray, e: np.ndarray) -> float:
    v = np.tanh(U @ p[:-1] + p[-1])
    if float(v.max() - v.min()) < S.FLAT_EPS:
        return 0.0
    return float(abs(np.sum((v - v.mean()) * (e - e.mean()))))


def coordinate_search(U: np.ndarray, e: np.ndarray, start, cfg: SearchConfig) -> dict[str, Any]:
    """Bounded deterministic coordinate/pattern search maximising the covariance score. Parameters are [w_x, w_H1, ..., b]. Per parameter, in index order:
    try +step, accept only a strict improvement; otherwise try -step, accept only a strict improvement. A full pass with no improvement halves the step.
    Stops when the step falls below min_step or after max_evals objective evaluations. Candidates are clipped to [-bound, bound]."""
    lim = cfg.bound
    p = np.clip(np.asarray(start, float), -lim, lim)
    best, evals, step, passes, stop = _objective(p, U, e), 1, cfg.step0, 0, "min_step"
    while step >= cfg.min_step:
        improved = False
        for i in range(len(p)):
            for d in (step, -step):
                if evals >= cfg.max_evals:
                    return {"p": p, "score": best, "evals": evals, "passes": passes, "stop": "max_evals"}
                q = p.copy()
                q[i] = float(np.clip(q[i] + d, -lim, lim))
                if q[i] == p[i]:
                    continue
                s = _objective(q, U, e)
                evals += 1
                if s > best:
                    p, best, improved = q, s, True
                    break
        passes += 1
        if not improved:
            step /= 2.0
    return {"p": p, "score": best, "evals": evals, "passes": passes, "stop": stop}


def candidate_starts(k: int, cfg: SearchConfig, n_params: int) -> np.ndarray:
    """Deterministic starts from a LOCAL generator seeded by (seed, installed-unit count); the global RNG is never touched."""
    rng = np.random.default_rng([int(cfg.seed), int(k)])
    return rng.uniform(-cfg.start_range, cfg.start_range, size=(cfg.pool_size, n_params))


def make_candidate(model: Model, data: Data, w, b: float, cid: str = "C?", cfg: SearchConfig | None = None, **extra) -> dict[str, Any]:
    """A candidate with the given incoming parameters, scored against the model's current TRAINING residuals. Does not touch the model."""
    cfg = (cfg or SearchConfig()).validate()
    w = [float(v) for v in w]
    if len(w) != 1 + model["units"] or not all(math.isfinite(v) for v in w + [float(b)]):
        raise ValueError(f"a candidate needs {1 + model['units']} finite incoming weights (x and every installed unit) and a finite bias")
    xt, tt = _xt(data, "train")
    e = tt - predict(model, xt)
    U = signals(model["hidden"], xt)
    vt = np.tanh(U @ np.asarray(w) + b)
    flat = float(vt.max() - vt.min()) < S.FLAT_EPS
    score = 0.0 if flat else cov_score(vt, e)
    allx = np.asarray(data["x"], float)
    vall = np.tanh(signals(model["hidden"], allx) @ np.asarray(w) + b)
    out = {"id": cid, "w": w, "b": float(b), "score": float(score), "flat": bool(flat), "below_threshold": bool(score < cfg.score_threshold), "activation": vall.tolist(),
           "train_activation": vt.tolist()}
    out.update(extra)
    return out


def audition(model: Model, data: Data, cfg: SearchConfig | None = None) -> dict[str, Any]:
    """Run the candidate pool against the model's current training residuals. Pure: the active model is not modified (and the result proves it)."""
    cfg = (cfg or SearchConfig()).validate()
    validate_dataset(data)
    snapshot_before = json.dumps(model, sort_keys=True)
    allx = np.asarray(data["x"], float)
    pred_before = predict(model, allx).tolist()
    xt, tt = _xt(data, "train")
    e = tt - predict(model, xt)
    U = signals(model["hidden"], xt)
    starts = candidate_starts(model["units"], cfg, U.shape[1] + 1)
    cands = []
    for i in range(cfg.pool_size):
        res = coordinate_search(U, e, starts[i], cfg)
        c = make_candidate(model, data, res["p"][:-1], res["p"][-1], f"C{i + 1}", cfg, start=[float(s) for s in starts[i]], evals=int(res["evals"]), passes=int(res["passes"]),
                           search_stop=res["stop"])
        cands.append(c)
    order = sorted(range(len(cands)), key=lambda i: (-round(cands[i]["score"], S.TIE_DECIMALS), cands[i]["id"]))          # deterministic tie-break: higher score (equal to TIE_DECIMALS places = tie), then stable ID
    for rank, i in enumerate(order, start=1):
        cands[i]["rank"] = rank
    ranked = [cands[i] for i in order]
    for j, c in enumerate(ranked):                                    # a near-duplicate of a better-ranked, non-constant candidate
        c["duplicate_of"] = None
        if c["flat"]:
            continue
        for better in ranked[:j]:
            if not better["flat"] and abs(centred_cosine(c["train_activation"], better["train_activation"])) > S.DUPLICATE_R:
                c["duplicate_of"] = better["id"]
                break
    top = ranked[0]
    viable = (not top["flat"]) and (not top["below_threshold"])
    pred_after = predict(model, allx).tolist()
    return {"stage": model["units"], "config": cfg.to_dict(), "residual_train": e.tolist(), "train_ids": [data["ids"][i] for i in data["train"]], "candidates": cands,
            "ranking": [c["id"] for c in ranked], "winner": top["id"] if viable else None, "viable": bool(viable),
            "active_before": pred_before, "active_after": pred_after,
            "predictions_unchanged": bool(pred_before == pred_after and snapshot_before == json.dumps(model, sort_keys=True))}


def candidate_by_id(pool: dict, cid: str) -> dict[str, Any]:
    for c in pool["candidates"]:
        if c["id"] == cid:
            return c
    raise KeyError(f"no candidate {cid!r} in this pool")


# --- installation, freezing, refit --------------------------------------------------------------------------------------------------------------------------------

def install(model: Model, data: Data, cand: dict, allow_degenerate: bool = False) -> Model:
    """Install ONE candidate: returns a NEW model with exactly one more hidden unit (incoming weights frozen) and output coefficients refitted by least
    squares on the training rows. A constant or below-threshold candidate is refused unless a diagnostic explicitly allows it."""
    if not allow_degenerate and (cand.get("flat") or cand.get("below_threshold")):
        raise ValueError(f"candidate {cand.get('id')} is degenerate or below the score threshold; 'do not install' is the correct outcome")
    if len(cand["w"]) != 1 + model["units"]:
        raise ValueError("candidate does not match the current topology")
    k = model["units"]
    unit = {"id": f"H{k + 1}", "w": [float(v) for v in cand["w"]], "b": float(cand["b"]), "frozen": True, "candidate_id": cand.get("id"), "score": float(cand["score"]),
            "installed_at": k + 1, "inputs": ["x"] + [u["id"] for u in model["hidden"]]}
    return make_model(data, model["hidden"] + [unit])


def set_incoming(model: Model, unit_id: str, index: int, value: float) -> None:
    """Any attempt to change an installed unit's incoming weight (index < len(w)) or bias (index == len(w)) is rejected; the model is left untouched."""
    for u in model["hidden"]:
        if u["id"] == unit_id:
            raise FrozenWeightError(f"{unit_id}'s incoming weights and bias are frozen after installation; build a clone to experiment")
    raise KeyError(f"no installed unit {unit_id!r}")


def edit_in_clone(model: Model, data: Data, unit_id: str, index: int, value: float) -> Model:
    """The only way to 'edit' a frozen weight: an isolated clone (output coefficients refitted on its own frozen features). The original is unchanged."""
    clone = copy.deepcopy(model)
    for u in clone["hidden"]:
        if u["id"] == unit_id:
            if not (0 <= index <= len(u["w"])) or not math.isfinite(float(value)):
                raise ValueError("index/value out of range")
            if index < len(u["w"]):
                u["w"][index] = float(value)
            else:
                u["b"] = float(value)
            out = make_model(data, clone["hidden"])
            out["clone_of_snapshot"] = model["units"]
            return out
    raise KeyError(f"no installed unit {unit_id!r}")


def frozen_diff(current: Model, reference: Model) -> list[dict[str, Any]]:
    """Every installed incoming parameter in `current` that differs from the stored `reference` snapshot (should be empty)."""
    diffs = []
    ref = {u["id"]: u for u in reference["hidden"]}
    for u in current["hidden"]:
        r = ref.get(u["id"])
        if r is None:
            continue
        for i, (a, b) in enumerate(zip(u["w"], r["w"])):
            if a != b:
                diffs.append({"unit": u["id"], "param": f"w[{i}]", "stored": b, "current": a})
        if u["b"] != r["b"]:
            diffs.append({"unit": u["id"], "param": "b", "stored": r["b"], "current": u["b"]})
    return diffs


def frozen_ok(current: Model, reference: Model) -> bool:
    return not frozen_diff(current, reference) and [u["id"] for u in current["hidden"][: len(reference["hidden"])]] == [u["id"] for u in reference["hidden"]]


def repair(current: Model, reference: Model, data: Data) -> Model:
    """Restore the stored frozen parameters of `reference`'s units (refitting outputs on them); later units, if any, are dropped."""
    return make_model(data, reference["hidden"])


def trial_install(model: Model, data: Data, cand: dict) -> dict[str, Any]:
    """What would installing `cand` do? The score, the actual training improvement and the validation change are three DIFFERENT numbers."""
    after = install(model, data, cand, allow_degenerate=True)
    b, a = metrics(model, data), metrics(after, data)
    return {"candidate": cand["id"], "score": cand["score"], "train_before": b["train_mse"], "train_after": a["train_mse"], "train_improvement": b["train_mse"] - a["train_mse"],
            "val_before": b["val_mse"], "val_after": a["val_mse"], "val_change": a["val_mse"] - b["val_mse"], "model": after, "rank_deficient": after["rank_deficient"]}


def sign_reversed(cand: dict, model: Model, data: Data) -> dict[str, Any]:
    """The same candidate with every incoming parameter negated: tanh is odd, so its activation is the exact negative and its absolute score is equal."""
    return make_candidate(model, data, [-v for v in cand["w"]], -cand["b"], cand["id"] + "-")


def constant_candidate(model: Model, data: Data) -> dict[str, Any]:
    w = [0.0] * (1 + model["units"])
    return make_candidate(model, data, w, S.CONSTANT_CAND["b"], "Cflat")


def duplicate_candidate(cand: dict, model: Model, data: Data) -> dict[str, Any]:
    w = [v + S.DUP_NUDGE for v in cand["w"]]
    return make_candidate(model, data, w, cand["b"] + S.DUP_NUDGE, cand["id"] + "'")


# --- growth ---------------------------------------------------------------------------------------------------------------------------------------------------------

def grow(data: Data, search: SearchConfig | None = None, growth: GrowthConfig | None = None) -> dict[str, Any]:
    """Deterministic bounded growth. Snapshot 0 is the zero-hidden-unit baseline. Each round: audition -> (stop if no viable candidate) -> install the winner ->
    record. Stops, in this order of checking, on: error target reached (validation MSE <= target), max units, patience (installs without a validation
    improvement of more than min_improvement), or no viable candidate. The best checkpoint is the snapshot with the lowest validation MSE (earliest on ties)."""
    search, growth = (search or SearchConfig()).validate(), (growth or GrowthConfig()).validate()
    validate_dataset(data)
    model = fit_baseline(data)
    m0 = metrics(model, data)
    snaps = [{"index": 0, "units": 0, "model": model, "installed": None, "candidate_score": None, "train_improvement": None, "val_change": None, **m0}]
    pools: list[dict] = []
    best_val, stale, stop = m0["val_mse"], 0, None
    while True:
        if snaps[-1]["val_mse"] <= growth.error_target:
            stop = "error_target"
            break
        if model["units"] >= growth.max_units:
            stop = "max_units"
            break
        pool = audition(model, data, search)
        pools.append(pool)
        if not pool["viable"]:
            stop = "no_viable_candidate"
            break
        win = candidate_by_id(pool, pool["winner"])
        new = install(model, data, win)
        mn, prev = metrics(new, data), snaps[-1]
        snaps.append({"index": len(snaps), "units": new["units"], "model": new, "installed": new["hidden"][-1]["id"], "candidate_score": win["score"],
                      "train_improvement": prev["train_mse"] - mn["train_mse"], "val_change": mn["val_mse"] - prev["val_mse"], **mn})
        if mn["val_mse"] < best_val - growth.min_improvement:
            best_val, stale = mn["val_mse"], 0
        else:
            stale += 1
        model = new
        if stale >= growth.patience and snaps[-1]["val_mse"] > growth.error_target:
            stop = "patience"
            break
    best = min(range(len(snaps)), key=lambda i: (round(snaps[i]["val_mse"], 12), i))
    for i, s in enumerate(snaps):
        s["is_best"] = i == best
    inv = all(snaps[i + 1]["train_mse"] <= snaps[i]["train_mse"] + S.TOL for i in range(len(snaps) - 1))
    return {"dataset_id": data["id"], "search": search.to_dict(), "growth": growth.to_dict(), "snapshots": snaps, "pools": pools, "best_index": best, "stop_reason": stop,
            "train_mse_non_increasing": bool(inv)}


STOP_TEXT = {"error_target": "the validation-MSE target was reached", "max_units": "the maximum number of hidden units was reached",
             "patience": "validation error had not improved for the allowed number of installations", "no_viable_candidate": "no candidate was viable, so nothing more was installed"}


def final_model(run: dict) -> Model:
    return run["snapshots"][-1]["model"]


def snapshot_rows(run: dict) -> list[dict[str, Any]]:
    """The growth table without the model objects (JSON-friendly)."""
    keys = ("index", "units", "installed", "candidate_score", "train_improvement", "val_change", "train_mse", "val_mse", "complexity", "rank", "is_best")
    return [{k: s[k] for k in keys} for s in run["snapshots"]]
