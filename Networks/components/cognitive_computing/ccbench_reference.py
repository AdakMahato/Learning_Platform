"""Independent oracle for the lab bench: plain Python (no NumPy, no cc5/ccbench engine code), written from the definitions only. It receives the teacher's parameters as plain lists
(`params`) so it checks the pruning and error arithmetic, not the training."""

from __future__ import annotations

import math

TOL = 1.5


def target(x: float) -> float:
    return 0.5 + 0.25 * math.sin(math.pi * x) + 0.08 * math.cos(2 * math.pi * x)


def predict(params: dict, x: float) -> float:
    return sum(v * math.tanh(w * x + b) for w, b, v in zip(params["W"], params["bh"], params["V"])) + params["c"]


def mse(params: dict, xs, ts) -> float:
    return sum((predict(params, x) - t) ** 2 for x, t in zip(xs, ts)) / len(xs)


def prune_weights(params: dict, k: int) -> dict:
    """Remove the k smallest |w| among W then V entries; equal values go in flat order (W0..W7, V0..V7)."""
    flat = [(abs(w), 0, i) for i, w in enumerate(params["W"])] + [(abs(v), 1, i) for i, v in enumerate(params["V"])]
    flat.sort()
    out = {"W": list(params["W"]), "bh": list(params["bh"]), "V": list(params["V"]), "c": params["c"]}
    for _a, layer, i in flat[:k]:
        (out["W"] if layer == 0 else out["V"])[i] = 0.0
    return out


def prune_units(params: dict, m: int) -> dict:
    score = [abs(w) + abs(v) for w, v in zip(params["W"], params["V"])]
    order = sorted(range(len(score)), key=lambda j: (score[j], j))
    out = {"W": list(params["W"]), "bh": list(params["bh"]), "V": list(params["V"]), "c": params["c"]}
    for j in order[:m]:
        out["W"][j] = out["bh"][j] = out["V"][j] = 0.0
    return out


def safe_percent(params: dict, val_x, val_t, step: int = 2, n: int = 16) -> float:
    base = mse(params, val_x, val_t)
    best = 0.0
    for k in range(0, n + 1, step):
        if mse(prune_weights(params, k), val_x, val_t) <= TOL * base:
            best = max(best, 100.0 * k / n)
    return best


def layer_after_pruning(W, x, k: int):
    cells = sorted((abs(w), i, j) for i, row in enumerate(W) for j, w in enumerate(row))
    drop = {(i, j) for _a, i, j in cells[:k]}
    return [sum((0.0 if (i, j) in drop else w) * v for j, (w, v) in enumerate(zip(row, x))) for i, row in enumerate(W)]


# ================================================================ quantization ============================================================================
from fractions import Fraction


def q_range(bits: int) -> int:
    return 2 ** (bits - 1) - 1


def quantize(ws, bits: int, range_setting: float = 1.0, mode: str = "away"):
    """Symmetric per-tensor quantization in exact rational arithmetic. Returns (scale, codes, reconstructed). An all-zero tensor has scale 1 and codes 0."""
    top = max(abs(w) for w in ws)
    if top == 0:
        return 1.0, [0] * len(ws), [0.0] * len(ws)
    s = Fraction(top) * Fraction(range_setting).limit_denominator(1000) / q_range(bits)
    codes = []
    for w in ws:
        r = Fraction(w) / s
        if mode == "away":
            n = int((abs(r) + Fraction(1, 2)).__floor__())                       # floor(|r| + 1/2): a tie rounds up in magnitude
            n = -n if r < 0 else n
        else:
            n = round(r)                                                          # Python's round of a Fraction is half-to-even
        codes.append(max(-q_range(bits), min(q_range(bits), n)))
    return float(s), codes, [float(s * c) for c in codes]


def quantized_params(params: dict, bits: int, range_setting: float = 1.0, mode: str = "away") -> dict:
    return {"W": quantize(params["W"], bits, range_setting, mode)[2], "bh": list(params["bh"]), "V": quantize(params["V"], bits, range_setting, mode)[2], "c": params["c"]}


def storage(bits: int, n_weights: int = 16) -> int:
    return n_weights * bits + 2 * 32


# ================================================================ rule extraction ==========================================================================
def teacher_alarm(v: float, t: float) -> int:
    pre = [(3.0 * v + 2.0 * t - 2.6), (5.0 * v - 1.0 * t - 1.5), (-1.0 * v + 4.0 * t - 1.2)]
    out = 1.4 * math.tanh(pre[0]) + 0.5 * math.tanh(pre[1]) + 0.5 * math.tanh(pre[2]) - 0.7
    return 1 if out >= 0 else 0


def true_alarm(v: float, t: float) -> int:
    return 1 if 0.6 * v + 0.4 * t >= 0.55 else 0


def grid(first: float, step: float, n: int):
    return [(round(first + step * i, 10), round(first + step * j, 10)) for i in range(n) for j in range(n)]


def min_extraction_errors(points, labels, cuts, budget: int) -> int:
    """Fewest teacher disagreements any rule set of at most `budget` boxes can reach (each box takes the majority teacher label; a tie costs the same either way)."""
    memo: dict = {}

    def best(idx: tuple, vb: tuple, tb: tuple, k: int) -> int:
        key = (idx, vb, tb, k)
        if key in memo:
            return memo[key]
        pos = sum(labels[i] for i in idx)
        res = min(pos, len(idx) - pos)
        if k >= 2 and res > 0:
            for axis, lo, hi in ((0, vb[0], vb[1]), (1, tb[0], tb[1])):
                for c in cuts:
                    if not lo < c < hi:
                        continue
                    left = tuple(i for i in idx if points[i][axis] < c)
                    right = tuple(i for i in idx if points[i][axis] >= c)
                    vl, vr = ((vb[0], c), (c, vb[1])) if axis == 0 else (vb, vb)
                    tl, tr = ((tb[0], c), (c, tb[1])) if axis == 1 else (tb, tb)
                    for k1 in range(1, k):
                        res = min(res, best(left, vl, tl, k1) + best(right, vr, tr, k - k1))
        memo[key] = res
        return res

    return best(tuple(range(len(points))), (0.0, 1.0), (0.0, 1.0), budget)


def rule_list_predict(rule_boxes, p) -> int:
    """`rule_boxes` = [(alarm, (vlo, vhi), (tlo, thi)), ...] - the boxes partition the square, so exactly one fires."""
    hits = [a for a, (vl, vh), (tl, th) in rule_boxes if vl <= p[0] < vh and tl <= p[1] < th]
    assert len(hits) == 1, (p, hits)
    return int(hits[0])


# ================================================================ energy proxy =============================================================================
def energy_baseline():
    macs = 64 * 32
    return {"macs": macs, "dense_32": macs * 1.0, "dense_8bit": macs * 0.25, "pruned": macs * 0.5 * 1.0, "spiking": 30 * 32 * 0.3, "break_even_vs_dense": macs * 1.0 / (30 * 32), "break_even_vs_8bit": macs * 0.25 / (30 * 32)}


def energy_costs(e_mac8: float = 0.25, e_event: float = 0.3, spikes: int = 30, pruned: float = 0.5, skip_zeros: bool = True) -> dict:
    """Per-inference proxy cost (EU) of the four configurations for the 64 x 32 layer; the 32-bit multiply-accumulate is the unit (1.0 EU)."""
    macs = 64 * 32
    return {"dense_32": macs * 1.0, "dense_8bit": macs * e_mac8, "pruned": (macs * (1 - pruned) if skip_zeros else macs) * 1.0, "spiking": spikes * 32 * e_event}


# ================================================================ CLO3 spiking classifier ==================================================================
import hashlib
import random


def snn_cases(seed: int = 3) -> list[tuple]:
    """(id, class, v_onset, t_onset, v_percent, t_percent) for the 96 cases, written from the task description: the class-0 order is V then T, the class-1 order T then V."""
    rnd = random.Random(seed)
    table = []
    for i in range(96):
        first_on = 15 + int(rnd.random() * 9) - 4
        second_on = 55 + int(rnd.random() * 9) - 4
        pct_first = 90 + int(rnd.random() * 21)
        pct_second = 90 + int(rnd.random() * 21)
        if i % 2 == 0:
            table.append((i, 0, first_on, second_on, pct_first, pct_second))
        else:
            table.append((i, 1, second_on, first_on, pct_second, pct_first))
    return table


def snn_test_ids() -> list[int]:
    return [i for i in range(96) if i % 8 in (1, 2)]


def snn_sha256(table: list[tuple]) -> str:
    return hashlib.sha256(";".join(",".join(str(v) for v in row) for row in table).encode()).hexdigest()


def lif_voltage_closed_form(J: float, n: int, tau: float = 0.02, dt: float = 0.001) -> float:
    """v after n steps of constant current J from rest (no spike yet): J (1 - exp(-n dt / tau))."""
    return J * (1 - math.exp(-n * dt / tau))


def lif_first_spike_closed_form(J: float, tau: float = 0.02, dt: float = 0.001):
    """Smallest n with J (1 - exp(-n dt / tau)) > 1, i.e. n > (tau / dt) ln(J / (J - 1)); None when J <= 1."""
    if J <= 1:
        return None
    return math.floor((tau / dt) * math.log(J / (J - 1))) + 1


def snn_confusion(pairs) -> list[list[int]]:
    """pairs of (true, predicted) -> [[true0 pred0, true0 pred1], [true1 pred0, true1 pred1]]."""
    grid = [[0, 0], [0, 0]]
    for t, p in pairs:
        grid[t][p] += 1
    return grid


def wilson_lower(k: int, n: int) -> float:
    p, z = k / n, 1.96
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def reference_result_ok(obj) -> bool:
    """A deliberately short second implementation of the acceptance rules: exact key sets, types, test ids, margin signs. Used to cross-check the production validator on a corpus."""
    if not isinstance(obj, dict) or set(obj) != {"schema", "lab_id", "task_id", "execution_mode", "seed", "fixture_sha256", "split", "versions", "run", "configs"}:
        return False
    if obj["schema"] != "ccbench.snn.v1" or obj["lab_id"] != "cc7_snn_temporal_order" or obj["task_id"] != "temporal_order_v1" or obj["execution_mode"] not in ("local_nengodl", "reference_run"):
        return False
    if type(obj["seed"]) is not int or not 0 <= obj["seed"] <= 999 or obj["fixture_sha256"] != snn_sha256(snn_cases(obj["seed"])) or obj["split"] != {"train_n": 72, "test_n": 24}:
        return False
    v = obj["versions"]
    if not isinstance(v, dict) or v.get("nengo") != "3.2.0" or v.get("nengo_dl") != "3.6.0" or not str(v.get("tensorflow")).startswith("2.10.") or not str(v.get("python")).startswith("3.10."):
        return False
    if not str(v.get("numpy")).startswith("1.23.") or set(v) != {"python", "numpy", "nengo", "nengo_dl", "tensorflow"}:
        return False
    cfgs, labels = obj["configs"], {row[0]: row[1] for row in snn_cases(obj["seed"])}
    if not isinstance(cfgs, list) or len(cfgs) != 2:
        return False
    for c in cfgs:
        rows = c.get("predictions") if isinstance(c, dict) else None
        if not isinstance(rows, list) or [r.get("id") for r in rows if isinstance(r, dict)] != snn_test_ids():
            return False
        if any(type(r.get("pred")) is not int or r["pred"] not in (0, 1) or isinstance(r.get("margin"), bool) or not isinstance(r.get("margin"), (int, float)) or not math.isfinite(r["margin"]) or (r["margin"] > 0) != (r["pred"] == 1) for r in rows):
            return False
        grid = snn_confusion((labels[r["id"]], r["pred"]) for r in rows)
        if c.get("confusion") != grid or c.get("test_correct") != grid[0][0] + grid[1][1]:
            return False
    return True


# ================================================================ NengoDL selection labs (G1 tuning, G2 LMU, G3 SPA, G4 SPA with time) =================================
# Written from the lab scripts' task descriptions only (labs/nengodl/*.py docstrings); shares no code with `ccbench_nengo`. Plain lists, no NumPy.
def lmu_cases(seed: int = 5) -> list[tuple]:
    """(id, f1, f2, phase1_deg, phase2_deg, a2_percent): two sinusoids, frequencies 1..3 cycles per 30 steps, second amplitude 20..60 %."""
    rnd = random.Random(seed)
    out = []
    for i in range(200):
        f1 = 1 + int(rnd.random() * 3)
        f2 = 1 + int(rnd.random() * 3)
        p1 = int(rnd.random() * 360)
        p2 = int(rnd.random() * 360)
        a2 = 20 + int(rnd.random() * 41)
        out.append((i, f1, f2, p1, p2, a2))
    return out


def lmu_signal(row: tuple) -> list[float]:
    _i, f1, f2, p1, p2, a2 = row
    return [math.sin(2 * math.pi * f1 * t / 30 + math.radians(p1)) + a2 / 100 * math.sin(2 * math.pi * f2 * t / 30 + math.radians(p2)) for t in range(30)]


def lmu_answer(row: tuple) -> float:
    """The input 10 steps before the last one: step 19 of 0..29."""
    return lmu_signal(row)[29 - 10]


def lmu_sha(rows: list[tuple]) -> str:
    return hashlib.sha256(";".join(",".join(str(v) for v in r) for r in rows).encode()).hexdigest()


def split_mod5(n: int) -> tuple[list[int], list[int], list[int]]:
    """Train ids mod 5 in 0..2, validation mod 5 = 3, test mod 5 = 4."""
    return [i for i in range(n) if i % 5 < 3], [i for i in range(n) if i % 5 == 3], [i for i in range(n) if i % 5 == 4]


def spa_rows(seed: int = 11) -> list[tuple]:
    """(id, filler_at_role0, filler_at_role1, queried_role, right_answer)."""
    rnd = random.Random(seed)
    out = []
    for i in range(200):
        a = int(rnd.random() * 8)
        b = int(rnd.random() * 7)
        if b >= a:
            b += 1
        q = int(rnd.random() * 2)
        out.append((i, a, b, q, a if q == 0 else b))
    return out


def spa_sha(rows: list[tuple]) -> str:
    return hashlib.sha256(";".join(f"{i},{a},{b},{q}" for i, a, b, q, _t in rows).encode()).hexdigest()


def spatime_rows(seed: int = 13) -> list[tuple]:
    """(id, a, b, c, q, delay_ms, distractor 0/1, right_answer): even ids short delay (20 ms), odd ids long (60 ms); distractor when (id // 2) is odd."""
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
        out.append((i, a, b, c, q, 20 if i % 2 == 0 else 60, (i // 2) % 2, a if q == 0 else b))
    return out


def spatime_sha(rows: list[tuple]) -> str:
    return hashlib.sha256(";".join(f"{i},{a},{b},{c},{q},{d},{x}" for i, a, b, c, q, d, x, _t in rows).encode()).hexdigest()


def spatime_split() -> tuple[list[int], list[int], list[int]]:
    """Blocks of four ids: blocks 0..23 train, 24..31 validation, 32..39 test."""
    return [i for i in range(160) if i // 4 < 24], [i for i in range(160) if 24 <= i // 4 < 32], [i for i in range(160) if i // 4 >= 32]


def spatime_trace_id(rows: list[tuple]) -> int:
    test = set(spatime_split()[2])
    return next(r[0] for r in rows if r[0] in test and r[5] == 60 and r[6] == 1)


def tune_split() -> tuple[list[int], list[int], list[int]]:
    """The 96 temporal-order cases: train ids mod 8 in (0, 5, 6, 7), validation (3, 4), test (1, 2)."""
    return [i for i in range(96) if i % 8 in (0, 5, 6, 7)], [i for i in range(96) if i % 8 in (3, 4)], [i for i in range(96) if i % 8 in (1, 2)]


def count_right(pred: dict, truth: dict) -> int:
    return sum(1 for i in pred if pred[i] == truth[i])


def mean_squared_error(pred: dict, truth: dict) -> float:
    return sum((pred[i] - truth[i]) ** 2 for i in pred) / len(pred)


def choose(kind: str, cands: list[tuple]) -> int:
    """Index of the selected candidate. cands = [(validation score, trainable parameters)]. Counts: highest score, then fewer parameters, then the first listed.
    Errors: lowest error, but errors within 0.0005 of the running best are ties, which go to fewer parameters, then to the earlier one."""
    best = 0
    for k in range(1, len(cands)):
        s, c = cands[k]
        bs, bc = cands[best]
        if kind == "value":
            if s < bs - 5e-4 - 1e-9 or (abs(s - bs) <= 5e-4 + 1e-9 and c < bc):
                best = k
        elif s > bs or (s == bs and c < bc):
            best = k
    return best


def wilson_interval(k: int, n: int) -> tuple[float, float]:
    p, z = k / n, 1.96
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def least_squares_line(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """slope and intercept of the least-squares line y = a x + b."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return a, my - a * mx


def memoryless_errors(seed: int = 5) -> dict:
    """What a predictor that sees only the LAST input (step 29) can do: the least-squares line fitted on the training sequences, scored on validation and test."""
    rows = {r[0]: r for r in lmu_cases(seed)}
    train, val, test = split_mod5(200)
    a, b = least_squares_line([lmu_signal(rows[i])[29] for i in train], [lmu_answer(rows[i]) for i in train])
    out = {"slope": a, "intercept": b}
    for name, ids in (("val", val), ("test", test)):
        out[name] = sum((a * lmu_signal(rows[i])[29] + b - lmu_answer(rows[i])) ** 2 for i in ids) / len(ids)
    return out


LAB_SPEC = {
    "tune": {"schema": "ccbench.snntune.v1", "lab_id": "cc7_snn_tuning", "task_id": "temporal_order_tuning_v1", "kind": "class", "n": 96, "sha": lambda: snn_sha256(snn_cases(3)), "split": tune_split,
             "truth": lambda: {r[0]: r[1] for r in snn_cases(3)}, "choices": 2},
    "lmu": {"schema": "ccbench.lmu.v1", "lab_id": "cc8_lmu_delay_memory", "task_id": "delayed_recall_v1", "kind": "value", "n": 200, "sha": lambda: lmu_sha(lmu_cases(5)), "split": lambda: split_mod5(200),
            "truth": lambda: {r[0]: lmu_answer(r) for r in lmu_cases(5)}, "choices": None},
    "spa": {"schema": "ccbench.spa.v1", "lab_id": "cc5_spa_retrieval", "task_id": "role_filler_retrieval_v1", "kind": "choice", "n": 200, "sha": lambda: spa_sha(spa_rows(11)), "split": lambda: split_mod5(200),
            "truth": lambda: {r[0]: r[4] for r in spa_rows(11)}, "choices": 8},
    "spatime": {"schema": "ccbench.spatime.v1", "lab_id": "cc6_spa_temporal_memory", "task_id": "delayed_role_query_v1", "kind": "choice", "n": 160, "sha": lambda: spatime_sha(spatime_rows(13)),
                "split": spatime_split, "truth": lambda: {r[0]: r[7] for r in spatime_rows(13)}, "choices": 8},
}


LAB_SPEC["spatune"] = {"schema": "ccbench.spatimetune.v1", "lab_id": "cc6_spa_data_effect", "task_id": "delayed_role_query_data_v1", "kind": "choice", "n": 160, "sha": lambda: spatime_sha(spatime_rows(13)),
                      "split": spatime_split, "truth": lambda: {r[0]: r[7] for r in spatime_rows(13)}, "choices": 8}


def extra_training_keys(k: int) -> list[tuple]:
    """The (a, b, c, query, delay, distractor) of the first k extra training sequences of the data-effect lab, from the task description: other generator seeds (101, 102, ...), skipping a
    sequence equal to a validation or test sequence (or to an earlier extra one). Plain Python."""
    rows = spatime_rows(13)
    train, val, test = spatime_split()
    seen = {(rows[i][1], rows[i][2], rows[i][3], rows[i][4], rows[i][5], rows[i][6]) for i in val + test}
    out, seed = [], 100
    while len(out) < k:
        seed += 1
        for r in spatime_rows(seed):
            key = (r[1], r[2], r[3], r[4], r[5], r[6])
            if key in seen or len(out) >= k:
                continue
            seen.add(key)
            out.append(key)
    return out


def nengo_result_ok(lab: str, obj) -> bool:
    """A deliberately short second implementation of the acceptance rules of a selection-lab result: exact schema, ids, split roles, fixture hash, the validation rows of every candidate and the
    final rows of the selected one, recomputed scores, and the selection rule applied to the recomputed validation scores. (The production validator also checks versions, ranges and run fields.)"""
    spec = LAB_SPEC[lab]
    if not isinstance(obj, dict) or obj.get("schema") != spec["schema"] or obj.get("lab_id") != spec["lab_id"] or obj.get("task_id") != spec["task_id"]:
        return False
    if obj.get("execution_mode") not in ("local_nengodl", "reference_run") or obj.get("fixture_sha256") != spec["sha"]():
        return False
    train, val, test = spec["split"]()
    if obj.get("split") != {"train_n": len(train), "val_n": len(val), "test_n": len(test)}:
        return False
    truth = spec["truth"]()
    cands = obj.get("candidates")
    if not isinstance(cands, list) or not 2 <= len(cands) <= 3:
        return False
    scores = []
    for c in cands:
        rows = c.get("val_rows") if isinstance(c, dict) else None
        if not isinstance(rows, list) or [r.get("id") for r in rows] != val:
            return False
        pred = {r["id"]: r["pred"] for r in rows}
        if spec["kind"] == "value":
            score = mean_squared_error(pred, truth)
            if abs(score - c.get("val_score", 1e9)) > 6e-5:
                return False
        else:
            if any(type(v) is not int or not 0 <= v < spec["choices"] for v in pred.values()):
                return False
            score = count_right(pred, truth)
            if score != c.get("val_score"):
                return False
        scores.append((score, c.get("complexity")))
    chosen = choose(spec["kind"], scores)
    if cands[chosen].get("name") != obj.get("selected"):
        return False
    if lab == "spatune":
        p1, p2 = cands[0].get("params", {}), cands[1].get("params", {})
        if p1.get("extra_cases") != 0 or not p2.get("extra_cases") or p2.get("tau_ms") != p1.get("tau_ms") or any(c.get("complexity") != 368 for c in cands):
            return False
    fin = obj.get("final")
    if not isinstance(fin, dict) or [r.get("id") for r in fin.get("rows", [])] != test:
        return False
    fp = {r["id"]: r["pred"] for r in fin["rows"]}
    if spec["kind"] == "value":
        return abs(mean_squared_error(fp, truth) - fin.get("score", 1e9)) <= 6e-5
    return count_right(fp, truth) == fin.get("score")
