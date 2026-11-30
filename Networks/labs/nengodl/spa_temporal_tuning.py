"""CC6-M7 laboratory (G4, follow-up): does the semantic-pointer working memory of `spa_temporal_memory.py` get better when the optimiser is given enough training data?

Run in the optional Python 3.10 NengoDL environment (never in the course app's environment):

    python labs/nengodl/spa_temporal_tuning.py --out spa_tuning_result.json

WHY THIS LAB EXISTS (the diagnosis that precedes it). In `spa_temporal_memory.py` the memory and the unbinding network start from a hand-designed, already good configuration (31 of 32 validation cases for
the selected candidate before any training). Training on the 96 training sequences drove the training loss and the training accuracy up (96 of 96 sequences right) while the VALIDATION accuracy stayed at 31 and, for
the weaker candidates, fell (28 to 23). HYPOTHESIS, written before this script was tuned: the optimiser is data-starved - 96 sequences are too few for the number of trainable weights, so it fits those 96 sequences
and loses accuracy on new ones - and giving it more training sequences from the same generator should remove the fall, while the validation loss (squared error to the correct code's pointer) should improve in either case.
This script tests exactly that, with everything else fixed: same network, same task, same split, same learning rate and epochs; the candidates differ only in the number of EXTRA training sequences
(0 or more) and in the synaptic time constant of the memory. Nothing was tuned on the test sequences; the test sequences are scored once, for the selected candidate only.

THE DATA. The 160 sequences, their train / validation / test split (96 / 32 / 32, by block of four) and the fixture hash are those of `spa_temporal_memory.py`. EXTRA training sequences are new sequences
from the same generator with other seeds (101, 102, ...), skipping any sequence that has the same (code A, code B, distractor code, queried role, delay, distractor) as a validation or test sequence, so no
validation or test sequence is ever duplicated into the training data; they are used for training only.

THE MODEL AND THE OBJECTIVE. As in `spa_temporal_memory.py`: a memory ensemble of 96 rectified-linear neurons (recurrent and input connections, synaptic time constant tau) feeding `CircularConvolution(5, 32,
invert_b=True)`; NengoDL trains the weights (RMSprop, learning rate 0.001, mean squared error between the output and the correct code's pointer over the last 5 steps). The decision is the code whose pointer is most
similar (cosine) to the mean of the last 3 output steps.

CANDIDATES: `--candidates extra@tau_ms,...` (2 or 3, default 0@30,288@30,288@10): C1 must have no extra sequences and C2 must have the same tau with extra sequences (the pair isolates the effect of data);
the optional C3 changes tau. Every candidate is trained on its training sequences; the 32 validation sequences choose the candidate (most correct; ties to fewer neurons, then to the one listed first); the chosen
candidate is trained again and scored once on the 32 test sequences. See lab_common.py. REPORTED but not recomputable by the course: the validation squared error before and after training of every candidate
(the optimisation target), as the script measured it.

The JSON file is self-reported evidence: the course cannot verify that this script ran (self-study, not a proctored or authenticated run)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_common as LC  # noqa: E402
import spa_temporal_memory as ST  # noqa: E402

SCHEMA, LAB_ID, TASK_ID = "ccbench.spatimetune.v1", "cc6_spa_data_effect", "delayed_role_query_data_v1"
KIND = "choice"
NEURONS = 96
MAX_EXTRA = 480
make_cases, split_ids, fixture_sha256 = ST.make_cases, ST.split_ids, ST.fixture_sha256
D, STEPS, EVENT, QUERY, N_FILLERS, VOCAB_SEED = ST.D, ST.STEPS, ST.EVENT, ST.QUERY, ST.N_FILLERS, ST.VOCAB_SEED


def extra_cases(k: int) -> list[dict]:
    """k extra training sequences (other seeds, same generator), never equal to a validation or test sequence in (a, b, c, q, delay, distractor)."""
    cases = make_cases()
    _tr, val_ids, test_ids = split_ids()
    seen = {(cases[i]["a"], cases[i]["b"], cases[i]["c"], cases[i]["q"], cases[i]["delay"], cases[i]["distractor"]) for i in list(val_ids) + list(test_ids)}
    out, seed = [], 100
    while len(out) < k:
        seed += 1
        for c in make_cases(seed):
            key = (c["a"], c["b"], c["c"], c["q"], c["delay"], c["distractor"])
            if key in seen or len(out) >= k:
                continue
            seen.add(key)
            out.append(c)
    return out


def parse(argv=None):
    p = LC.base_parser(__doc__.split("\n")[0], "spa_tuning_result.json")
    p.add_argument("--candidates", default="0@30,288@30,288@10", help="extra-training-sequences@tau_ms for each candidate (2 or 3); C1 has 0 extra, C2 has C1's tau with extra > 0")
    p.add_argument("--lr", type=float, default=0.001)
    a = p.parse_args(argv)
    LC.check_epochs(p, a)
    a.cands = LC.parse_candidates(a.candidates, ("extra", "tau"), (int, int))
    for c in a.cands:
        if not 0 <= c["extra"] <= MAX_EXTRA or not 5 <= c["tau"] <= 100:
            p.error(f"extra training sequences must be 0..{MAX_EXTRA} and tau 5..100 ms")
    if a.cands[0]["extra"] != 0 or a.cands[1]["extra"] == 0 or a.cands[1]["tau"] != a.cands[0]["tau"]:
        p.error("candidates must start with C1 = 0 extra sequences and C2 = the same tau with extra sequences > 0 (the pair that isolates the effect of data)")
    return a


def run(args) -> dict:
    import nengo
    import nengo_dl
    import numpy as np
    import tensorflow as tf
    from nengo import spa

    tf.get_logger().setLevel("ERROR")
    cases = make_cases()
    train_ids, val_ids, test_ids = split_ids()
    rng = np.random.RandomState(VOCAB_SEED)
    vocab = spa.Vocabulary(dimensions=D, rng=rng, max_similarity=1)
    roles = np.array([vocab.create_pointer().v for _ in range(3)])
    F = np.array([vocab.create_pointer().v for _ in range(N_FILLERS)])

    def bind(a, b):
        return np.real(np.fft.ifft(np.fft.fft(a) * np.fft.fft(b)))

    def encode(cl):
        Xa = np.zeros((len(cl), STEPS, D), "float32")
        Ca = np.zeros((len(cl), STEPS, D), "float32")
        for i, c in enumerate(cl):
            qstart = STEPS - QUERY
            b_end = qstart - c["delay"]
            a_start = b_end - 2 * EVENT
            Xa[i, a_start:a_start + EVENT] = bind(roles[0], F[c["a"]])
            Xa[i, a_start + EVENT:b_end] = bind(roles[1], F[c["b"]])
            if c["distractor"]:
                Xa[i, qstart - EVENT:qstart] = bind(roles[2], F[c["c"]])
            Ca[i, qstart:] = roles[c["q"]]
        return Xa, Ca, np.array([c["truth"] for c in cl])
    X, C, truth = encode(cases)
    MB = 16
    started = LC.clock()

    def train_and_score(cand, score_on):
        tau = cand["tau"] / 1000.0
        with nengo.Network(seed=args.seed) as net:
            net.config[nengo.Ensemble].neuron_type = nengo.RectifiedLinear()
            net.config[nengo.Ensemble].gain = nengo.dists.Choice([1])
            net.config[nengo.Ensemble].bias = nengo.dists.Choice([0])
            ev = nengo.Node(np.zeros(D))
            cue = nengo.Node(np.zeros(D))
            mem = nengo.Ensemble(NEURONS, D)
            nengo.Connection(ev, mem, transform=tau / 0.01, synapse=tau)
            nengo.Connection(mem, mem, transform=1, synapse=tau)
            cc = nengo.networks.CircularConvolution(5, D, invert_b=True)
            nengo.Connection(mem, cc.input_a, synapse=None)
            nengo.Connection(cue, cc.input_b, synapse=None)
            out = nengo.Probe(cc.output)
            neurons = int(sum(e.n_neurons for e in net.all_ensembles))
        with nengo_dl.Simulator(net, minibatch_size=MB, seed=args.seed, progress_bar=False) as sim:
            def run_ids(ids):
                return np.concatenate([sim.predict({ev: X[ids[k:k + MB]], cue: C[ids[k:k + MB]]}, verbose=0)[out] for k in range(0, len(ids), MB)])

            def decide(ids):
                o = run_ids(ids)
                sims = o[:, -3:, :].mean(1) @ F.T
                order = np.argsort(-sims, axis=1)
                top, second = sims[np.arange(len(ids)), order[:, 0]], sims[np.arange(len(ids)), order[:, 1]]
                return order[:, 0], top - second

            def correct(ids):
                return int((decide(ids)[0] == truth[ids]).sum())

            def mse(ids):
                return float(np.mean((run_ids(ids)[:, -5:] - F[truth[ids]][:, None, :]) ** 2))
            untrained, untrained_mse = correct(val_ids), mse(val_ids)
            Xe, Ce, te = encode([cases[i] for i in train_ids] + extra_cases(cand["extra"]))
            tg = np.tile(F[te][:, None, :], (1, STEPS, 1)).astype("float32")
            sim.compile(optimizer=tf.optimizers.RMSprop(args.lr), loss={out: lambda yt, yp: tf.reduce_mean(tf.square(yt[:, -5:] - yp[:, -5:]))})
            loss = []
            for _ in range(args.epochs):
                h = sim.fit({ev: Xe, cue: Ce}, {out: tg}, epochs=1, verbose=0, shuffle=False)
                loss.append(round(float(h.history["loss"][0]), 4))
            res = {"loss": loss, "untrained": untrained, "untrained_mse": untrained_mse, "train": correct(train_ids), "neurons": neurons}
            for name, ids in score_on.items():
                res[name] = decide(ids)
            res["val_mse"] = mse(val_ids) if "val" in score_on else None
            return res

    cands = []
    for cand in args.cands:
        t0 = LC.clock()
        r = train_and_score(cand, {"val": val_ids})
        pred, margin = r["val"]
        rows = [{"id": int(i), "pred": int(p), "margin": round(float(m), 4)} for i, p, m in zip(val_ids, pred, margin)]
        cands.append({"name": cand["name"], "params": {"extra_cases": cand["extra"], "tau_ms": cand["tau"]}, "epochs": args.epochs, "learning_rate": args.lr, "loss": r["loss"],
                      "untrained_val_score": r["untrained"], "train_score": r["train"], "val_score": int((pred == truth[val_ids]).sum()), "complexity": r["neurons"], "activity": 0.0,
                      "untrained_val_mse": round(r["untrained_mse"], 5), "val_mse": round(r["val_mse"], 5), "seconds": round(LC.clock() - t0, 2), "val_rows": rows})
    selected = LC.select([{"name": c["name"], "val_score": c["val_score"], "complexity": c["complexity"]} for c in cands], KIND)
    chosen = next(c for c in args.cands if c["name"] == selected)
    t0 = LC.clock()
    r = train_and_score(chosen, {"test": test_ids})
    pred, margin = r["test"]
    final = {"rows": [{"id": int(i), "pred": int(p), "margin": round(float(m), 4)} for i, p, m in zip(test_ids, pred, margin)], "score": int((pred == truth[test_ids]).sum()), "seconds": round(LC.clock() - t0, 2)}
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
    return LC.finish(a, result, "; ".join(f"{c['name']} (extra {c['params']['extra_cases']}, tau {c['params']['tau_ms']} ms): validation {c['val_score']}/32 (untrained {c['untrained_val_score']}), "
                                          f"squared error {c['untrained_val_mse']} -> {c['val_mse']}" for c in result["candidates"]) + f"; selected {result['selected']}; test {result['final']['score']}/32; {result['run']['seconds']} s")


if __name__ == "__main__":
    sys.exit(main())
