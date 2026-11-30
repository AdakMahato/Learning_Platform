"""Shared protocol of the Cognitive Computing NengoDL laboratories that tune a model: train on the TRAINING split, choose on the VALIDATION split, score the untouched TEST split once.

Run by the lab scripts in this folder, inside the optional Python 3.10 NengoDL environment only. Only the standard library is imported at module level; NumPy, Nengo, NengoDL and TensorFlow are
imported by the scripts inside their `run` function. The course app (a different Python environment) never imports this file; it re-implements the selection rule independently and re-checks every
number in the result.

THE PROTOCOL (identical in every lab):
  1. every candidate is built and trained on the training cases only;
  2. each candidate is scored on the validation cases (that is all it is ever scored on at this stage);
  3. the selected candidate is the one with the best validation score (a higher count of correct cases, or a lower mean squared error); a tie - a difference under TIE_COUNT cases, or under
     TIE_MSE for a squared error - goes to the candidate with fewer trainable parameters (its `complexity`), and a remaining tie to the one listed first;
  4. only now the selected configuration is trained again from scratch on the training cases (same seed, same settings) and scored ONCE on the test cases. The test cases of the other candidates are
     never computed, and nothing about the test cases is used to choose, stop or tune.
Because TensorFlow is not bit-for-bit deterministic, the re-trained model can differ slightly from the one that was scored on validation; the result file records both. Every re-run of a script
reveals a fresh test score, so the discipline of not tuning on it is yours."""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time

OBJECTIVE = {"class": "validation correct cases (higher is better)", "choice": "validation correct cases (higher is better)", "value": "validation mean squared error (lower is better)"}
TIE_BREAK = "ties go to the candidate with fewer trainable parameters, then to the one listed first"
TIE_COUNT = 1                                    # validation counts closer than this many cases are a tie  (|difference| < 1 means equal counts)
TIE_MSE = 5e-4                                   # validation errors closer than this are a tie
MAX_EPOCHS = 12
MAX_CANDIDATES = 3


def select(cands: list[dict], kind: str) -> str:
    """The name of the selected candidate. Each candidate dict needs `name`, `val_score` (correct count, or mean squared error for kind 'value') and `complexity`."""
    best = None
    for i, c in enumerate(cands):
        if best is None:
            best = (i, c)
            continue
        _j, b = best
        if kind == "value":
            d = c["val_score"] - b["val_score"]
            better = d < -TIE_MSE - 1e-9 or (abs(d) <= TIE_MSE + 1e-9 and c["complexity"] < b["complexity"])        # scores are 4-decimal numbers: a gap of exactly 0.0005 is a tie
        else:
            d = c["val_score"] - b["val_score"]
            better = d > 0 or (d == 0 and c["complexity"] < b["complexity"])
        if better:
            best = (i, c)
    return best[1]["name"]


def parse_candidates(text: str, fields: tuple[str, ...], types: tuple[type, ...]) -> list[dict]:
    """'6@4,6@12' -> [{'a': 6, 'b': 4}, ...] for fields ('a', 'b')."""
    out = []
    for k, part in enumerate(text.split(","), start=1):
        bits = part.strip().split("@")
        if len(bits) != len(fields):
            raise SystemExit(f"each candidate must look like {'@'.join(fields)}, got {part!r}")
        row = {"name": f"C{k}"}
        for f, t, b in zip(fields, types, bits):
            row[f] = t(b)
        out.append(row)
    if not 2 <= len(out) <= MAX_CANDIDATES:
        raise SystemExit(f"give between 2 and {MAX_CANDIDATES} candidates")
    return out


def base_parser(description: str, default_out: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--out", default=default_out, help="where to write the result JSON")
    p.add_argument("--seed", type=int, default=3)
    p.add_argument("--epochs", type=int, default=8, help=f"training epochs per candidate (1..{MAX_EPOCHS})")
    p.add_argument("--mode", default="local_nengodl", choices=("local_nengodl", "reference_run"), help="reference_run is for the maintainer's reference result only")
    p.add_argument("--dump-fixture", action="store_true", help="print the fixture hash and the split sizes and exit (needs no NengoDL)")
    return p


def check_epochs(p: argparse.ArgumentParser, args) -> None:
    if not 1 <= args.epochs <= MAX_EPOCHS:
        p.error(f"epochs must be 1..{MAX_EPOCHS}")


def versions() -> dict:
    import nengo
    import nengo_dl
    import numpy
    import tensorflow as tf
    return {"python": platform.python_version(), "numpy": numpy.__version__, "nengo": nengo.__version__, "nengo_dl": nengo_dl.__version__, "tensorflow": tf.__version__}


def finish(args, result: dict, summary: str) -> int:
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, separators=(",", ":"))
    print(f"wrote {args.out}: {summary}")
    return 0


def host(args, extra: str) -> str:
    return f"{platform.system()} {platform.machine()}, CPU only, {extra} (measured with time.perf_counter around all training and scoring)"


def clock() -> float:
    return time.perf_counter()


def main_guard(main) -> None:
    sys.exit(main())
