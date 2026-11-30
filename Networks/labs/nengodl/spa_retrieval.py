"""CC5-M6 laboratory (G3): optimise a Semantic Pointer Architecture (SPA) retrieval model in NengoDL.

Run in the optional Python 3.10 NengoDL environment (never in the course app's environment):

    python labs/nengodl/spa_retrieval.py --out spa_result.json

WHAT THE MODEL REPRESENTS. A station's memory holds two facts as a single 32-dimensional semantic pointer: TRACE = ROLE0 (*) FILLER_a + ROLE1 (*) FILLER_b, where (*) is circular convolution (binding)
and each FILLER is one of 8 fault codes. A query gives one role as a cue; the model must return the filler bound to that role. Unbinding is a circular convolution with the approximate inverse of the cue,
which Nengo implements with spiking-free (rectified-linear) neurons in `nengo.networks.CircularConvolution(n, 32, invert_b=True)`. The output vector is read out as the fault code whose pointer it is most
similar to (cosine similarity), and the MARGIN is the top similarity minus the runner-up.
HARD CASES. Fillers 0 and 1 are deliberately similar (cosine about 0.70), and so are fillers 2 and 3 (about 0.64): when the right answer is one of these, a sloppy output is easily mistaken for its twin.
The result reports accuracy on these hard cases separately from the easy ones.

WHAT IS TRAINED. NengoDL trains the weights inside the circular-convolution network (mean squared error between the output vector and the correct filler's pointer, RMSprop). Hand-set: the vocabulary
(`nengo.spa.Vocabulary`, seed 7), the binding and the cue, the 32 dimensions, the neuron type. CANDIDATES: `--candidates neurons@lr,...` (2 or 3, default 3@0.001,5@0.001,5@0.003): neurons per product
ensemble (model size) and the learning rate. Training uses the 120 training cases; the 40 validation cases choose the candidate (most correct; ties to fewer neurons); the chosen candidate is trained again
and scored once on the 40 test cases. See lab_common.py. Nothing is downloaded; the official example's pretrained weights are not used.

The JSON file is self-reported evidence: the course cannot verify that this script ran (self-study, not a proctored or authenticated run)."""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_common as LC  # noqa: E402

SCHEMA, LAB_ID, TASK_ID = "ccbench.spa.v1", "cc5_spa_retrieval", "role_filler_retrieval_v1"
N_CASES, D, N_FILLERS, VOCAB_SEED = 200, 32, 8, 7
KIND = "choice"


def make_cases(seed: int = 11) -> list[dict]:
    rnd = random.Random(seed)
    cases = []
    for i in range(N_CASES):
        a = int(rnd.random() * N_FILLERS)
        b = int(rnd.random() * (N_FILLERS - 1))
        if b >= a:
            b += 1
        q = int(rnd.random() * 2)
        cases.append({"id": i, "a": a, "b": b, "q": q, "truth": a if q == 0 else b})
    return cases


def split_ids() -> tuple[list[int], list[int], list[int]]:
    ids = range(N_CASES)
    return [i for i in ids if i % 5 in (0, 1, 2)], [i for i in ids if i % 5 == 3], [i for i in ids if i % 5 == 4]


def fixture_sha256(cases: list[dict]) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['a']},{c['b']},{c['q']}" for c in cases).encode("ascii")).hexdigest()


def parse(argv=None):
    p = LC.base_parser(__doc__.split("\n")[0], "spa_result.json")
    p.add_argument("--candidates", default="3@0.001,5@0.001,5@0.003", help="neurons-per-product-ensemble@learning-rate for each candidate (2 or 3)")
    a = p.parse_args(argv)
    LC.check_epochs(p, a)
    a.cands = LC.parse_candidates(a.candidates, ("neurons", "lr"), (int, float))
    for c in a.cands:
        if not 1 <= c["neurons"] <= 12 or not 1e-5 <= c["lr"] <= 0.1:
            p.error("neurons must be 1..12 and the learning rate 1e-5..0.1")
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
    fillers = [vocab.create_pointer() for _ in range(N_FILLERS)]

    def mix(a, b, w):
        v = w * a.v + np.sqrt(1 - w * w) * b.v
        return spa.SemanticPointer(v / np.linalg.norm(v))
    fillers[1] = mix(fillers[0], fillers[1], 0.7)
    fillers[3] = mix(fillers[2], fillers[3], 0.7)
    F = np.array([f.v for f in fillers])

    def bind(a, b):
        return np.real(np.fft.ifft(np.fft.fft(a) * np.fft.fft(b)))
    traces = np.zeros((N_CASES, 1, D), "float32")
    cues = np.zeros((N_CASES, 1, D), "float32")
    for c in cases:
        t = bind(roles[0], F[c["a"]]) + bind(roles[1], F[c["b"]])
        traces[c["id"], 0] = t / np.linalg.norm(t)
        cues[c["id"], 0] = roles[c["q"]]
    truth = np.array([c["truth"] for c in cases])
    MB = 20
    started = LC.clock()

    def train_and_score(cand, score_on):
        with nengo.Network(seed=args.seed) as net:
            net.config[nengo.Ensemble].neuron_type = nengo.RectifiedLinear()
            net.config[nengo.Connection].synapse = None
            a = nengo.Node(np.zeros(D))
            b = nengo.Node(np.zeros(D))
            cc = nengo.networks.CircularConvolution(cand["neurons"], D, invert_b=True)
            nengo.Connection(a, cc.input_a)
            nengo.Connection(b, cc.input_b)
            out = nengo.Probe(cc.output)
            neurons = int(sum(e.n_neurons for e in net.all_ensembles))
        with nengo_dl.Simulator(net, minibatch_size=MB, seed=args.seed, progress_bar=False) as sim:
            def outputs(ids):
                return np.concatenate([sim.predict({a: traces[ids[k:k + MB]], b: cues[ids[k:k + MB]]}, verbose=0)[out][:, -1, :] for k in range(0, len(ids), MB)])

            def decide(ids):
                sims = outputs(ids) @ F.T
                order = np.argsort(-sims, axis=1)
                top = sims[np.arange(len(ids)), order[:, 0]]
                second = sims[np.arange(len(ids)), order[:, 1]]
                return order[:, 0], top - second

            def correct(ids):
                return int((decide(ids)[0] == truth[ids]).sum())
            untrained = correct(val_ids)
            sim.compile(optimizer=tf.optimizers.RMSprop(cand["lr"]), loss={out: tf.losses.mse})
            loss = []
            for _ in range(args.epochs):
                h = sim.fit({a: traces[train_ids], b: cues[train_ids]}, {out: F[truth[train_ids]][:, None, :].astype("float32")}, epochs=1, verbose=0, shuffle=False)
                loss.append(round(float(h.history["loss"][0]), 4))
            res = {"loss": loss, "untrained": untrained, "train": correct(train_ids), "neurons": neurons}
            for name, ids in score_on.items():
                res[name] = decide(ids)
            return res

    cands = []
    for cand in args.cands:
        t0 = LC.clock()
        r = train_and_score(cand, {"val": val_ids})
        pred, margin = r["val"]
        rows = [{"id": int(i), "pred": int(p), "margin": round(float(m), 4)} for i, p, m in zip(val_ids, pred, margin)]
        cands.append({"name": cand["name"], "params": {"neurons_per_product": cand["neurons"]}, "epochs": args.epochs, "learning_rate": cand["lr"], "loss": r["loss"], "untrained_val_score": r["untrained"],
                      "train_score": r["train"], "val_score": int((pred == truth[val_ids]).sum()), "complexity": r["neurons"], "activity": 0.0, "seconds": round(LC.clock() - t0, 2), "val_rows": rows})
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
    return LC.finish(a, result, "; ".join(f"{c['name']} ({c['params']['neurons_per_product']} neurons/product, lr {c['learning_rate']}): validation {c['val_score']}/40" for c in result["candidates"]) +
                     f"; selected {result['selected']}; test {result['final']['score']}/40; {result['run']['seconds']} s")


if __name__ == "__main__":
    sys.exit(main())
