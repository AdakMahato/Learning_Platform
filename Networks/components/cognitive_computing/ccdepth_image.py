"""Depth stage CC15-M6-D1: choosing an image-information extraction pipeline for different applications.

Two applications share one rule-based toolbox (no learned vision model anywhere): (A) the lamp panel of CC15-M6, bright lamps on a dark, evenly lit panel, and (B) corrosion spots on a pipe
photographed under uneven light, dark discs on a surface whose brightness changes from left to right, with an occasional glare patch. A *pipeline* is a handful of choices: whether to subtract a local
background first, whether the objects are brighter or darker than their surroundings, a threshold, and a minimum and maximum region area; regions are 4-connected groups of pixels that pass. Each
application has *tuning* fixtures (shown while designing) and separate *held-out* fixtures (shown only after the stage's gate is passed). Detections are matched to the true spots by centroid distance.
All arithmetic on pixels is exact integer arithmetic, so the independent oracle agrees exactly."""

from __future__ import annotations

import numpy as np

from components.cognitive_computing import cc15_model as M

APPS = {"A": {"name": "Lamp panel (12 x 12, bright lamps on a dark panel)", "radius": 1.5, "budget": 2, "device": "edge camera, 2 operations per pixel"},
        "B": {"name": "Pipe corrosion (32 x 32, dark spots under uneven light)", "radius": 2.0, "budget": 10, "device": "workstation, 10 operations per pixel"}}
PRE = ("raw", "background")
POLARITY = ("bright", "dark")
WINDOW = 6                                    # half-width of the local-mean window
COST = {"raw": 1, "background": 7}            # operations per pixel: one comparison; four integral-image reads, a subtraction, a scaling and a comparison
SIZE_B = 32


def validate(p: dict) -> dict:
    out = {"pre": p["pre"], "polarity": p["polarity"], "thr": int(p["thr"]), "min_area": int(p["min_area"]), "max_area": int(p["max_area"])}
    if out["pre"] not in PRE or out["polarity"] not in POLARITY:
        raise ValueError("unknown preprocessing or polarity")
    hi = 255 if out["pre"] == "raw" else 120
    if not 0 <= out["thr"] <= hi:
        raise ValueError(f"threshold must be between 0 and {hi}")
    if not 1 <= out["min_area"] <= 60 or not out["min_area"] <= out["max_area"] <= 1024:
        raise ValueError("area limits out of range")
    return out


# ---------------------------------------------------------------------------------------- fixtures
def _lcg(seed: int):
    x = seed
    while True:
        x = (1103515245 * x + 12345) % 2147483648
        yield x


def make_pipe(spots: list[tuple[int, int, int]], slope: int, glare: tuple[int, int, int] | None, seed: int) -> np.ndarray:
    """A 32 x 32 grey image: brightness 150 + slope * (column - 16), small noise, dark discs (row, column, radius) 60 darker, an optional bright glare disc."""
    g = _lcg(seed)
    img = np.zeros((SIZE_B, SIZE_B), dtype=int)
    for r in range(SIZE_B):
        for c in range(SIZE_B):
            img[r, c] = 150 + slope * (c - 16) + (next(g) // 256) % 11 - 5
    for (r0, c0, rad) in spots:
        for r in range(SIZE_B):
            for c in range(SIZE_B):
                if (r - r0) ** 2 + (c - c0) ** 2 <= rad * rad:
                    img[r, c] -= 60
    if glare:
        r0, c0, rad = glare
        for r in range(SIZE_B):
            for c in range(SIZE_B):
                if (r - r0) ** 2 + (c - c0) ** 2 <= rad * rad:
                    img[r, c] += 70
    return np.clip(img, 0, 255)


# (spots as (row, col, radius), slope, glare, seed)
FIX_B = {
    "tune": {"P1": ([(8, 8, 2), (22, 24, 2)], 5, None, 11), "P2": ([(15, 20, 2)], 5, None, 12), "P3": ([(6, 25, 2), (24, 7, 2)], 5, (14, 14, 3), 13)},
    "heldout": {"P4": ([(5, 6, 2), (16, 16, 2), (26, 26, 2)], -5, None, 21), "P5": ([], 5, None, 22), "P6": ([(10, 24, 2), (24, 10, 1)], 5, (6, 6, 3), 23), "P7": ([(8, 10, 2), (8, 17, 2), (24, 20, 2)], 1, None, 24)},
}
DISTRACTORS_B = {"P3": [("glare", (14, 14))], "P6": [("glare", (6, 6))]}
DISTRACTORS_A = {"I5": [("glint", (6, 1))]}


def fixtures(app: str, which: str) -> list[dict]:
    """[{id, image, truth: [(row, col)], distractors}] for an application and a fixture set ('tune' or 'heldout')."""
    out = []
    if app == "A":
        cases = M.TUNE if which == "tune" else M.UNSEEN
        for k, (lit, art) in cases.items():
            out.append({"id": k, "image": M.make_image(lit, art), "truth": [M.LAMPS[n] for n in sorted(lit)], "distractors": DISTRACTORS_A.get(k, [])})
    else:
        for k, (spots, slope, glare, seed) in FIX_B[which].items():
            out.append({"id": k, "image": make_pipe(spots, slope, glare, seed), "truth": [(r, c) for r, c, _ in spots], "distractors": DISTRACTORS_B.get(k, [])})
    return out


# ---------------------------------------------------------------------------------------- the pipeline
def local_sums(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sum and pixel count of the (2 WINDOW + 1)-square window around every pixel (clamped at the border), by an integral image."""
    h, w = img.shape
    ii = np.zeros((h + 1, w + 1), dtype=np.int64)
    ii[1:, 1:] = img.astype(np.int64).cumsum(0).cumsum(1)
    r0 = np.clip(np.arange(h) - WINDOW, 0, h)
    r1 = np.clip(np.arange(h) + WINDOW + 1, 0, h)
    c0 = np.clip(np.arange(w) - WINDOW, 0, w)
    c1 = np.clip(np.arange(w) + WINDOW + 1, 0, w)
    s = ii[r1][:, c1] - ii[r0][:, c1] - ii[r1][:, c0] + ii[r0][:, c0]
    n = (r1 - r0)[:, None] * (c1 - c0)[None, :]
    return s, n


def mask_of(img: np.ndarray, p: dict) -> np.ndarray:
    p = validate(p)
    sign = 1 if p["polarity"] == "bright" else -1
    if p["pre"] == "raw":
        return img >= p["thr"] if sign == 1 else img <= p["thr"]
    s, n = local_sums(img)
    contrast_scaled = sign * (img.astype(np.int64) * n - s)           # contrast times the window size, exact
    return contrast_scaled >= p["thr"] * n


def detect(img: np.ndarray, p: dict) -> list[dict]:
    p = validate(p)
    out = []
    for pix in M.components(mask_of(img, p)):
        area = len(pix)
        sr, sc = sum(q[0] for q in pix), sum(q[1] for q in pix)
        out.append({"area": area, "sum_r": sr, "sum_c": sc, "centroid": (sr / area, sc / area), "kept": p["min_area"] <= area <= p["max_area"], "pixels": pix})
    return out


def _within(det: dict, spot: tuple[int, int], radius: float) -> bool:
    a = det["area"]
    return (det["sum_r"] - a * spot[0]) ** 2 + (det["sum_c"] - a * spot[1]) ** 2 <= (radius * a) ** 2 + 1e-9


def evaluate_image(fx: dict, p: dict, radius: float) -> dict:
    dets = detect(fx["image"], p)
    kept = sorted([d for d in dets if d["kept"]], key=lambda d: (-d["area"], d["pixels"][0]))
    free = list(range(len(fx["truth"])))
    tp, fp_list = 0, []
    for d in kept:
        hit = next((i for i in free if _within(d, fx["truth"][i], radius)), None)
        if hit is None:
            fp_list.append(d)
        else:
            free.remove(hit)
            tp += 1
    fn_list = [fx["truth"][i] for i in free]
    return {"id": fx["id"], "tp": tp, "fp": len(fp_list), "fn": len(fn_list), "fp_regions": fp_list, "fn_spots": fn_list, "dets": dets}


def reason_fn(spot, res: dict, p: dict, radius: float) -> str:
    near = [d for d in res["dets"] if _within(d, spot, radius)]
    if not near:
        return "no pixel near it passed the threshold"
    d = near[0]
    if d["area"] < p["min_area"]:
        return f"its region (area {d['area']}) was removed by the minimum-area filter (minimum {p['min_area']})"
    if d["area"] > p["max_area"]:
        return f"its region (area {d['area']}) was removed by the maximum-area filter (maximum {p['max_area']})"
    return "its region was already matched to a neighbouring spot (two spots merged into one region)"


def reason_fp(d: dict, fx: dict) -> str:
    for kind, pos in fx["distractors"]:
        if (d["centroid"][0] - pos[0]) ** 2 + (d["centroid"][1] - pos[1]) ** 2 <= 16:
            return f"caused by {kind} at {pos}"
    if d["area"] >= 60:
        return f"a very large region (area {d['area']}): usually the background passing the threshold"
    return "background texture or noise passing the threshold"


def evaluate(app: str, which: str, p: dict) -> dict:
    p = validate(p)
    radius = APPS[app]["radius"]
    per = []
    for fx in fixtures(app, which):
        res = evaluate_image(fx, p, radius)
        res["fn_reasons"] = [(s, reason_fn(s, res, p, radius)) for s in res["fn_spots"]]
        res["fp_reasons"] = [(d["centroid"], d["area"], reason_fp(d, fx)) for d in res["fp_regions"]]
        per.append(res)
    tp, fp, fn = (sum(r[k] for r in per) for k in ("tp", "fp", "fn"))
    return {"per_image": per, "tp": tp, "fp": fp, "fn": fn, "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None, "errors": fp + fn,
            "cost": COST[p["pre"]], "within_budget": COST[p["pre"]] <= APPS[app]["budget"]}


# the four named pipelines of the gate
NAMED = {"p1": {"pre": "raw", "polarity": "bright", "thr": 128, "min_area": 4, "max_area": 400},
         "p2": {"pre": "raw", "polarity": "dark", "thr": 100, "min_area": 4, "max_area": 400},
         "p3": {"pre": "background", "polarity": "dark", "thr": 25, "min_area": 4, "max_area": 400},
         "p4": {"pre": "background", "polarity": "bright", "thr": 25, "min_area": 4, "max_area": 400}}
NAME_TEXT = {"p1": "P1: raw pixels, bright objects, threshold 128", "p2": "P2: raw pixels, dark objects, threshold 100",
             "p3": "P3: background subtracted, dark objects, contrast 25", "p4": "P4: background subtracted, bright objects, contrast 25"}


def serves(pipeline: dict) -> str:
    """Which application a pipeline serves, judged on the TUNING fixtures only: it must make no error on any tuning image of that application."""
    a = evaluate("A", "tune", pipeline)["errors"] == 0
    b = evaluate("B", "tune", pipeline)["errors"] == 0
    return "both" if a and b else "the lamp panel only" if a else "the corrosion images only" if b else "neither"
