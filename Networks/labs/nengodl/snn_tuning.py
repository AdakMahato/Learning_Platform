"""CC7-M7 laboratory (G1, tuning): choose a spiking network by validation, then test it once.

Run in the optional Python 3.10 NengoDL environment (never in the course app's environment):

    python labs/nengodl/snn_tuning.py --out snn_tuning_result.json

THE TASK is the temporal-order task of `snn_temporal_order.py` (two sensor pulses, V and T; class 0 = V first, class 1 = T first; both classes deliver the same two pulses, so only the order differs). The
same 96 cases are now split three ways by index: TEST = ids with i mod 8 in (1, 2) (24 cases; the same final test cases as before and still untouched until the very end), VALIDATION = ids with i mod 8 in
(3, 4) (24 cases), TRAIN = the other 48. A tuning lab needs the validation role: the test cases must not be used to choose anything.

CANDIDATES: `--candidates neurons@learning_rate,...` (2 or 3, default 2@0.02,8@0.02,8@0.002): neurons per channel (model size) and the learning rate. Hand-set: the LIF model, the resting bias 0.8, the
synapse time constants, the pulses, the gain 3.0. Trained by NengoDL: the input-to-neuron and the neuron-to-readout weights (RMSprop, cross-entropy on the last 10 ms of the readout), starting from random
weights. Every candidate is trained on the 48 training cases only; the 24 validation cases choose the candidate (most correct; ties to the model with fewer weights); the chosen candidate is trained again from
scratch and scored once on the test cases. See lab_common.py. A 24-case validation set often cannot tell two good candidates apart - the result says so when that happens.

The JSON file is self-reported evidence: the course cannot verify that this script ran (self-study, not a proctored or authenticated run)."""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_common as LC  # noqa: E402

SCHEMA, LAB_ID, TASK_ID = "ccbench.snntune.v1", "cc7_snn_tuning", "temporal_order_tuning_v1"
N_CASES, STEPS, PULSE, GAIN, BIAS, AMPLITUDE = 96, 100, 20, 3.0, 0.8, 0.002
KIND = "class"


def make_cases(seed: int = 3) -> list[dict]:
    rnd = random.Random(seed)
    cases = []
    for i in range(N_CASES):
        first = 15 + int(rnd.random() * 9) - 4
        second = 55 + int(rnd.random() * 9) - 4
        a1 = 90 + int(rnd.random() * 21)
        a2 = 90 + int(rnd.random() * 21)
        label = i % 2
        v_on, t_on, v_amp, t_amp = (first, second, a1, a2) if label == 0 else (second, first, a2, a1)
        cases.append({"id": i, "label": label, "v_on": v_on, "t_on": t_on, "v_amp": v_amp, "t_amp": t_amp})
    return cases


def split_ids() -> tuple[list[int], list[int], list[int]]:
    ids = range(N_CASES)
    return [i for i in ids if i % 8 in (0, 5, 6, 7)], [i for i in ids if i % 8 in (3, 4)], [i for i in ids if i % 8 in (1, 2)]


def fixture_sha256(cases: list[dict]) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['label']},{c['v_on']},{c['t_on']},{c['v_amp']},{c['t_amp']}" for c in cases).encode("ascii")).hexdigest()


def waveform(c: dict) -> list[list[float]]:
    return [[GAIN * c["v_amp"] / 100 if c["v_on"] <= t < c["v_on"] + PULSE else 0.0, GAIN * c["t_amp"] / 100 if c["t_on"] <= t < c["t_on"] + PULSE else 0.0] for t in range(STEPS)]


def parse(argv=None):
    p = LC.base_parser(__doc__.split("\n")[0], "snn_tuning_result.json")
    p.add_argument("--candidates", default="2@0.02,8@0.02,8@0.002", help="neurons-per-channel@learning-rate for each candidate (2 or 3)")
    a = p.parse_args(argv)
    LC.check_epochs(p, a)
    a.cands = LC.parse_candidates(a.candidates, ("neurons", "lr"), (int, float))
    for c in a.cands:
        if not 1 <= c["neurons"] <= 16 or not 1e-4 <= c["lr"] <= 0.1:
            p.error("neurons must be 1..16 and the learning rate 1e-4..0.1")
    return a


def run(args) -> dict:
    import nengo
    import nengo_dl
    import numpy as np
    import tensorflow as tf

    tf.get_logger().setLevel("ERROR")
    cases = make_cases(args.seed)
    train_ids, val_ids, test_ids = split_ids()
    X = np.array([waveform(c) for c in cases], dtype="float32")
    Y = np.array([c["label"] for c in cases])
    MB = 12
    started = LC.clock()

    def train_and_score(cand, score_on):
        with nengo.Network(seed=args.seed) as net:
            nengo_dl.configure_settings(stateful=False, trainable=None)
            inp = nengo.Node(np.zeros(2))
            out = nengo.Node(size_in=2)
            spikes = []
            for ch in (0, 1):
                ens = nengo.Ensemble(cand["neurons"], 1, neuron_type=nengo.LIF(tau_rc=0.02, tau_ref=0.002, amplitude=AMPLITUDE), gain=nengo.dists.Choice([1.0]), bias=nengo.dists.Choice([BIAS]))
                nengo.Connection(inp[ch], ens.neurons, transform=nengo.dists.Uniform(0.2, 0.8), synapse=0.005)
                nengo.Connection(ens.neurons, out, transform=nengo_dl.dists.Glorot(distribution="normal"), synapse=0.03)
                spikes.append(nengo.Probe(ens.neurons))
            probe = nengo.Probe(out)

        def last_ms_loss(y_true, y_pred):
            return tf.losses.categorical_crossentropy(y_true[:, -10:], y_pred[:, -10:], from_logits=True)
        with nengo_dl.Simulator(net, minibatch_size=MB, seed=args.seed, progress_bar=False) as sim:
            def predict(ids):
                margins, counts = [], []
                for k in range(0, len(ids), MB):
                    chunk = ids[k:k + MB]
                    res = sim.predict({inp: X[chunk]}, verbose=0)
                    o = res[probe][:, -10:, :].mean(axis=1)
                    margins.append(o[:, 1] - o[:, 0])
                    counts.append(sum(res[s].sum(axis=(1, 2)) for s in spikes) * 0.001 / AMPLITUDE)
                return np.concatenate(margins), np.concatenate(counts)

            def correct(ids):
                m, _ = predict(ids)
                return int(((m > 0).astype(int) == Y[ids]).sum())
            untrained = correct(val_ids)
            sim.compile(optimizer=tf.optimizers.RMSprop(cand["lr"]), loss={probe: last_ms_loss})
            loss = []
            for _ in range(args.epochs):
                h = sim.fit(X[train_ids], {probe: np.tile(np.eye(2)[Y[train_ids]][:, None, :], (1, STEPS, 1)).astype("float32")}, epochs=1, verbose=0, shuffle=False)
                loss.append(round(float(h.history["loss"][0]), 4))
            res = {"loss": loss, "untrained": untrained, "train": correct(train_ids)}
            for name, ids in score_on.items():
                res[name] = predict(ids)
            return res

    cands = []
    for cand in args.cands:
        t0 = LC.clock()
        r = train_and_score(cand, {"val": val_ids})
        m, counts = r["val"]
        rows = [{"id": int(i), "pred": int(x > 0), "margin": round(float(x), 4)} for i, x in zip(val_ids, m)]
        cands.append({"name": cand["name"], "params": {"neurons_per_channel": cand["neurons"]}, "epochs": args.epochs, "learning_rate": cand["lr"], "loss": r["loss"], "untrained_val_score": r["untrained"],
                      "train_score": r["train"], "val_score": sum(1 for row, i in zip(rows, val_ids) if row["pred"] == int(Y[i])), "complexity": 6 * cand["neurons"], "activity": round(float(counts.mean()), 3),
                      "seconds": round(LC.clock() - t0, 2), "val_rows": rows})
    selected = LC.select([{"name": c["name"], "val_score": c["val_score"], "complexity": c["complexity"]} for c in cands], KIND)
    chosen = next(c for c in args.cands if c["name"] == selected)
    t0 = LC.clock()
    r = train_and_score(chosen, {"test": test_ids})
    m, counts = r["test"]
    rows = [{"id": int(i), "pred": int(x > 0), "margin": round(float(x), 4)} for i, x in zip(test_ids, m)]
    final = {"rows": rows, "score": sum(1 for row, i in zip(rows, test_ids) if row["pred"] == int(Y[i])), "seconds": round(LC.clock() - t0, 2), "activity": round(float(counts.mean()), 3)}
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
        print(json.dumps({"fixture_sha256": fixture_sha256(make_cases(a.seed)), "split": [len(tr), len(va), len(te)], "test_ids": te}))
        return 0
    result = run(a)
    return LC.finish(a, result, "; ".join(f"{c['name']} ({c['params']['neurons_per_channel']} neurons/channel, lr {c['learning_rate']}): validation {c['val_score']}/24" for c in result["candidates"]) +
                     f"; selected {result['selected']}; test {result['final']['score']}/24; {result['run']['seconds']} s")


if __name__ == "__main__":
    sys.exit(main())
