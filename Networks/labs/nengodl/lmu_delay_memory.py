"""CC8-M7 laboratory (G2): a Legendre Memory Unit in NengoDL that has to remember what the input was 10 steps ago.

Run in the optional Python 3.10 NengoDL environment (never in the course app's environment):

    python labs/nengodl/lmu_delay_memory.py --out lmu_result.json

THE TASK (synthetic, deterministic): a smooth signal u(t) of 30 steps (a sum of two sinusoids with random frequency 1-3 cycles per sequence, phase and relative amplitude). After the last step the network
must output u at step 19, that is the input 10 steps ago (delay = 10). A model that only sees the CURRENT input cannot do this; the LMU's memory state m (the order-d Legendre coefficients of the last
theta steps of input) can, if its memory horizon theta reaches back far enough.

THE MODEL: nengo-dl's official LMU example cell, adapted: a memory m with fixed (not trained) matrices A, B from the LMU derivation discretised with zero-order hold at dt = 1 step; a tanh hidden layer h
of 16 units that reads the input x and the memory m (the example's hidden-to-hidden recurrence is REMOVED so that the Legendre memory is the only memory); a linear readout of h. Trained by NengoDL: the
weights x->h, m->h and h->readout (Adam, mean squared error on the final step). Hand-set: A and B, the order and theta (the candidates you compare), the 16 hidden units, the delay.

CANDIDATES: `--candidates order@theta,...` (2 or 3, default 6@4,6@12,6@24). Training uses the 120 training sequences only; the 40 validation sequences choose the candidate (lowest mean squared error, ties
within 0.0005 to the model with fewer trainable weights); the chosen candidate is trained again and scored once on the 40 test sequences. See lab_common.py. Nothing is downloaded.

The JSON file is self-reported evidence: the course cannot verify that this script ran (self-study, not a proctored or authenticated run)."""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_common as LC  # noqa: E402

SCHEMA, LAB_ID, TASK_ID = "ccbench.lmu.v1", "cc8_lmu_delay_memory", "delayed_recall_v1"
N_CASES, T, DELAY, UNITS = 200, 30, 10, 16
KIND = "value"


def make_cases(seed: int = 5) -> list[dict]:
    rnd = random.Random(seed)
    cases = []
    for i in range(N_CASES):
        f1 = 1 + int(rnd.random() * 3)
        f2 = 1 + int(rnd.random() * 3)
        p1 = int(rnd.random() * 360)
        p2 = int(rnd.random() * 360)
        a2 = 20 + int(rnd.random() * 41)
        cases.append({"id": i, "f1": f1, "f2": f2, "p1": p1, "p2": p2, "a2": a2})
    return cases


def split_ids() -> tuple[list[int], list[int], list[int]]:
    ids = range(N_CASES)
    return [i for i in ids if i % 5 in (0, 1, 2)], [i for i in ids if i % 5 == 3], [i for i in ids if i % 5 == 4]


def fixture_sha256(cases: list[dict]) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['f1']},{c['f2']},{c['p1']},{c['p2']},{c['a2']}" for c in cases).encode("ascii")).hexdigest()


def wave(c: dict) -> list[float]:
    return [math.sin(2 * math.pi * c["f1"] * t / T + math.radians(c["p1"])) + c["a2"] / 100 * math.sin(2 * math.pi * c["f2"] * t / T + math.radians(c["p2"])) for t in range(T)]


def target(c: dict) -> float:
    return wave(c)[T - 1 - DELAY]


def parse(argv=None):
    p = LC.base_parser(__doc__.split("\n")[0], "lmu_result.json")
    p.add_argument("--candidates", default="6@4,6@12,6@24", help="order@theta for each candidate (2 or 3), e.g. 6@4,6@12,6@24")
    p.add_argument("--lr", type=float, default=0.01)
    a = p.parse_args(argv)
    LC.check_epochs(p, a)
    a.cands = LC.parse_candidates(a.candidates, ("order", "theta"), (int, int))
    for c in a.cands:
        if not 1 <= c["order"] <= 12 or not 1 <= c["theta"] <= 64:
            p.error("order must be 1..12 and theta 1..64")
    return a


def run(args) -> dict:
    import nengo
    import nengo_dl
    import numpy as np
    import tensorflow as tf
    from nengo.utils.filter_design import cont2discrete

    tf.get_logger().setLevel("ERROR")
    cases = make_cases()
    train_ids, val_ids, test_ids = split_ids()
    X = np.array([wave(c) for c in cases], dtype="float32")[:, :, None]
    Y = np.array([target(c) for c in cases], dtype="float32")
    MB = 20
    started = LC.clock()

    class LMUCell(nengo.Network):
        def __init__(self, units, order, theta, **kw):
            super().__init__(**kw)
            Q = np.arange(order, dtype=np.float64)
            R = (2 * Q + 1)[:, None] / theta
            j, i = np.meshgrid(Q, Q)
            A = np.where(i < j, -1, (-1.0) ** (i - j + 1)) * R
            B = (-1.0) ** Q[:, None] * R
            A, B, _, _, _ = cont2discrete((A, B, np.ones((1, order)), np.zeros((1,))), dt=1.0, method="zoh")
            with self:
                nengo_dl.configure_settings(trainable=None)
                self.x = nengo.Node(size_in=1)
                self.m = nengo.Node(size_in=order)
                self.h = nengo_dl.TensorNode(tf.nn.tanh, shape_in=(units,), pass_time=False)
                ca = nengo.Connection(self.m, self.m, transform=A, synapse=0)
                self.config[ca].trainable = False
                cb = nengo.Connection(self.x, self.m, transform=B, synapse=None)
                self.config[cb].trainable = False
                nengo.Connection(self.x, self.h, transform=nengo_dl.dists.Glorot(), synapse=None)
                nengo.Connection(self.m, self.h, transform=nengo_dl.dists.Glorot(), synapse=None)

    def train_and_score(cand, score_on):
        with nengo.Network(seed=args.seed) as net:
            nengo_dl.configure_settings(trainable=None, stateful=False, keep_history=False)
            inp = nengo.Node(np.zeros(1))
            lmu = LMUCell(UNITS, cand["order"], cand["theta"])
            c = nengo.Connection(inp, lmu.x, synapse=None)
            net.config[c].trainable = False
            out = nengo.Node(size_in=1)
            nengo.Connection(lmu.h, out, transform=nengo_dl.dists.Glorot(), synapse=None)
            probe = nengo.Probe(out)
        with nengo_dl.Simulator(net, minibatch_size=MB, seed=args.seed, progress_bar=False, unroll_simulation=10) as sim:
            def predict(ids):
                return np.concatenate([sim.predict({inp: X[ids[k:k + MB]]}, verbose=0)[probe][:, -1, 0] for k in range(0, len(ids), MB)])

            def mse(ids):
                return float(np.mean((predict(ids) - Y[ids]) ** 2))
            untrained = mse(val_ids)
            sim.compile(optimizer=tf.optimizers.Adam(args.lr), loss=tf.losses.mse)
            loss = []
            for _ in range(args.epochs):
                h = sim.fit(X[train_ids], Y[train_ids, None, None], epochs=1, verbose=0, shuffle=False)
                loss.append(round(float(h.history["loss"][0]), 4))
            res = {"loss": loss, "untrained": untrained, "train": mse(train_ids)}
            for name, ids in score_on.items():
                res[name] = predict(ids)
            return res

    cands = []
    for cand in args.cands:
        t0 = LC.clock()
        r = train_and_score(cand, {"val": val_ids})
        rows = [{"id": int(i), "pred": round(float(p), 4)} for i, p in zip(val_ids, r["val"])]
        val_mse = float(np.mean((r["val"] - Y[val_ids]) ** 2))
        cands.append({"name": cand["name"], "params": {"order": cand["order"], "theta": cand["theta"]}, "epochs": args.epochs, "learning_rate": args.lr, "loss": r["loss"],
                      "untrained_val_score": round(r["untrained"], 4), "train_score": round(r["train"], 4), "val_score": round(val_mse, 4), "complexity": 2 * UNITS + UNITS * cand["order"], "activity": 0.0,
                      "seconds": round(LC.clock() - t0, 2), "val_rows": rows})
    selected = LC.select([{"name": c["name"], "val_score": c["val_score"], "complexity": c["complexity"]} for c in cands], KIND)
    chosen = next(c for c in args.cands if c["name"] == selected)
    t0 = LC.clock()
    r = train_and_score(chosen, {"test": test_ids})
    final_rows = [{"id": int(i), "pred": round(float(p), 4)} for i, p in zip(test_ids, r["test"])]
    final = {"rows": final_rows, "score": round(float(np.mean((r["test"] - Y[test_ids]) ** 2)), 4), "seconds": round(LC.clock() - t0, 2)}
    return build(cases, cands, selected, final, args, LC.clock() - started, LC.versions())


def build(cases, cands, selected, final, args, elapsed, versions) -> dict:
    tr, va, te = split_ids()
    return {"schema": SCHEMA, "lab_id": LAB_ID, "task_id": TASK_ID, "execution_mode": args.mode, "seed": args.seed, "fixture_sha256": fixture_sha256(cases),
            "split": {"train_n": len(tr), "val_n": len(va), "test_n": len(te)}, "versions": versions,
            "run": {"seconds": round(elapsed, 2), "host": LC.host(args, f"{args.epochs} epochs x {len(cands)} candidates + 1 final training")},
            "selection": {"objective": LC.OBJECTIVE[KIND], "tie_break": LC.TIE_BREAK}, "candidates": cands, "selected": selected, "final": final}


def main(argv=None) -> int:
    a = parse(argv)
    if a.dump_fixture:
        tr, va, te = split_ids()
        print(json.dumps({"fixture_sha256": fixture_sha256(make_cases()), "split": [len(tr), len(va), len(te)], "test_ids": te}))
        return 0
    result = run(a)
    return LC.finish(a, result, "; ".join(f"{c['name']} order {c['params']['order']} theta {c['params']['theta']}: validation MSE {c['val_score']}" for c in result["candidates"]) +
                     f"; selected {result['selected']}; test MSE {result['final']['score']}; {result['run']['seconds']} s")


if __name__ == "__main__":
    sys.exit(main())
