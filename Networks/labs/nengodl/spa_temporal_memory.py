"""CC6-M7 laboratory (G4): a cognitive model with temporal dynamics - a semantic-pointer working memory that must survive a delay and an interfering event.

Run in the optional Python 3.10 NengoDL environment (never in the course app's environment):

    python labs/nengodl/spa_temporal_memory.py --out spa_time_result.json

THE TASK (synthetic, deterministic). The station reports events one after another, 10 ms each: event A binds ROLE0 to a fault code, event B binds ROLE1 to another. After a DELAY of 20 ms (short) or
60 ms (long) a query arrives (10 ms): one of the two roles as a cue. The model must answer with the fault code that was bound to that role. In half the cases a DISTRACTOR event (ROLE2 bound to a third
code) arrives in the last 10 ms of the delay. Four temporal conditions: short or long delay, with or without a distractor. The 90-step timeline is aligned to the END, so every case ends with the query.

THE MODEL. A memory ensemble (rectified-linear neurons) with a recurrent connection and an input connection, both with synaptic time constant tau (the nengo-dl `spa-memory` example's design), holds the
running sum of the bound pairs; its output and the query cue go into `nengo.networks.CircularConvolution(5, 32, invert_b=True)`, which unbinds the cue from the memory. The answer is the fault code whose
pointer is most similar to the output at the end (cosine similarity); the MARGIN is the top similarity minus the runner-up. NengoDL trains the connection weights (RMSprop, mean squared error on the last
5 steps toward the correct fault code's pointer). Hand-set: the vocabulary (seed 7), the event timing, the 32 dimensions, the synaptic constant tau and the number of memory neurons (the candidates you
compare). With an untrained, identity recurrent connection a stored pointer leaks away over a long delay and an interfering event blurs it; training can repair part of that.

CANDIDATES: `--candidates memory_neurons@tau_ms,...` (2 or 3, default 96@10,192@10,96@30). Training uses the 96 training cases; the 32 validation cases choose the candidate (most correct; ties to
fewer neurons); the chosen candidate is trained again and scored once on the 32 test cases, and its time-indexed trace for one fixed test case (the first with a long delay and a distractor) is recorded.
See lab_common.py. Nothing is downloaded.

The JSON file is self-reported evidence: the course cannot verify that this script ran (self-study, not a proctored or authenticated run)."""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_common as LC  # noqa: E402

SCHEMA, LAB_ID, TASK_ID = "ccbench.spatime.v1", "cc6_spa_temporal_memory", "delayed_role_query_v1"
N_CASES, D, N_FILLERS, VOCAB_SEED = 160, 32, 8, 7
STEPS, EVENT, QUERY = 90, 10, 10
TRACE_STEPS = (0, 10, 20, 30, 40, 50, 60, 70, 80, 89)
KIND = "choice"


def make_cases(seed: int = 13) -> list[dict]:
    rnd = random.Random(seed)
    cases = []
    for i in range(N_CASES):
        a = int(rnd.random() * N_FILLERS)
        b = int(rnd.random() * (N_FILLERS - 1))
        if b >= a:
            b += 1
        c = int(rnd.random() * (N_FILLERS - 2))
        for used in sorted((a, b)):
            if c >= used:
                c += 1
        q = int(rnd.random() * 2)
        cases.append({"id": i, "a": a, "b": b, "c": c, "q": q, "delay": 20 if i % 2 == 0 else 60, "distractor": (i // 2) % 2 == 1, "truth": a if q == 0 else b})
    return cases


def split_ids() -> tuple[list[int], list[int], list[int]]:
    ids = range(N_CASES)
    return [i for i in ids if i // 4 < 24], [i for i in ids if 24 <= i // 4 < 32], [i for i in ids if i // 4 >= 32]


def fixture_sha256(cases: list[dict]) -> str:
    return hashlib.sha256(";".join(f"{c['id']},{c['a']},{c['b']},{c['c']},{c['q']},{c['delay']},{int(c['distractor'])}" for c in cases).encode("ascii")).hexdigest()


def trace_case_id(cases: list[dict]) -> int:
    return next(c["id"] for c in cases if c["id"] in split_ids()[2] and c["delay"] == 60 and c["distractor"])


def parse(argv=None):
    p = LC.base_parser(__doc__.split("\n")[0], "spa_time_result.json")
    p.add_argument("--candidates", default="96@10,192@10,96@30", help="memory_neurons@tau_ms for each candidate (2 or 3)")
    p.add_argument("--lr", type=float, default=0.001)
    a = p.parse_args(argv)
    LC.check_epochs(p, a)
    a.cands = LC.parse_candidates(a.candidates, ("neurons", "tau"), (int, int))
    for c in a.cands:
        if not 32 <= c["neurons"] <= 256 or not 5 <= c["tau"] <= 100:
            p.error("memory neurons must be 32..256 and tau 5..100 ms")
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
    X = np.zeros((N_CASES, STEPS, D), "float32")
    C = np.zeros((N_CASES, STEPS, D), "float32")
    for c in cases:
        qstart = STEPS - QUERY
        b_end = qstart - c["delay"]
        a_start = b_end - 2 * EVENT
        X[c["id"], a_start:a_start + EVENT] = bind(roles[0], F[c["a"]])
        X[c["id"], a_start + EVENT:b_end] = bind(roles[1], F[c["b"]])
        if c["distractor"]:
            X[c["id"], qstart - EVENT:qstart] = bind(roles[2], F[c["c"]])
        C[c["id"], qstart:] = roles[c["q"]]
    truth = np.array([c["truth"] for c in cases])
    tid = trace_case_id(cases)
    MB = 16
    started = LC.clock()

    def train_and_score(cand, score_on, trace=False):
        tau = cand["tau"] / 1000.0
        with nengo.Network(seed=args.seed) as net:
            net.config[nengo.Ensemble].neuron_type = nengo.RectifiedLinear()
            net.config[nengo.Ensemble].gain = nengo.dists.Choice([1])
            net.config[nengo.Ensemble].bias = nengo.dists.Choice([0])
            ev = nengo.Node(np.zeros(D))
            cue = nengo.Node(np.zeros(D))
            mem = nengo.Ensemble(cand["neurons"], D)
            nengo.Connection(ev, mem, transform=tau / 0.01, synapse=tau)
            nengo.Connection(mem, mem, transform=1, synapse=tau)
            cc = nengo.networks.CircularConvolution(5, D, invert_b=True)
            nengo.Connection(mem, cc.input_a, synapse=None)
            nengo.Connection(cue, cc.input_b, synapse=None)
            out = nengo.Probe(cc.output)
            mprobe = nengo.Probe(mem)
            neurons = int(sum(e.n_neurons for e in net.all_ensembles))
        with nengo_dl.Simulator(net, minibatch_size=MB, seed=args.seed, progress_bar=False) as sim:
            def run_ids(ids):
                outs, mems = [], []
                for k in range(0, len(ids), MB):
                    chunk = ids[k:k + MB]
                    res = sim.predict({ev: X[chunk], cue: C[chunk]}, verbose=0)
                    outs.append(res[out])
                    mems.append(res[mprobe])
                return np.concatenate(outs), np.concatenate(mems)

            def decide(ids):
                o, _ = run_ids(ids)
                sims = o[:, -3:, :].mean(1) @ F.T
                order = np.argsort(-sims, axis=1)
                top, second = sims[np.arange(len(ids)), order[:, 0]], sims[np.arange(len(ids)), order[:, 1]]
                return order[:, 0], top - second

            def correct(ids):
                return int((decide(ids)[0] == truth[ids]).sum())
            untrained = correct(val_ids)
            tg = np.tile(F[truth[train_ids]][:, None, :], (1, STEPS, 1)).astype("float32")
            sim.compile(optimizer=tf.optimizers.RMSprop(args.lr), loss={out: lambda yt, yp: tf.reduce_mean(tf.square(yt[:, -5:] - yp[:, -5:]))})
            loss = []
            for _ in range(args.epochs):
                h = sim.fit({ev: X[train_ids], cue: C[train_ids]}, {out: tg}, epochs=1, verbose=0, shuffle=False)
                loss.append(round(float(h.history["loss"][0]), 4))
            res = {"loss": loss, "untrained": untrained, "train": correct(train_ids), "neurons": neurons}
            for name, ids in score_on.items():
                res[name] = decide(ids)
            if trace:
                o, m = run_ids([tid] * MB)
                c = cases[tid]
                tr = np.real(np.fft.ifft(np.fft.fft(roles[0]) * np.fft.fft(F[c["a"]]))) + np.real(np.fft.ifft(np.fft.fft(roles[1]) * np.fft.fft(F[c["b"]])))
                tr = tr / np.linalg.norm(tr)
                tf_ = F[c["truth"]]

                def cos(u, v):
                    return float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12))
                res["trace"] = [{"t": int(t), "memory_sim": round(cos(m[0, t], tr), 3), "output_sim": round(cos(o[0, t], tf_), 3)} for t in TRACE_STEPS]
            return res

    cands = []
    for cand in args.cands:
        t0 = LC.clock()
        r = train_and_score(cand, {"val": val_ids})
        pred, margin = r["val"]
        rows = [{"id": int(i), "pred": int(p), "margin": round(float(m), 4)} for i, p, m in zip(val_ids, pred, margin)]
        cands.append({"name": cand["name"], "params": {"memory_neurons": cand["neurons"], "tau_ms": cand["tau"]}, "epochs": args.epochs, "learning_rate": args.lr, "loss": r["loss"],
                      "untrained_val_score": r["untrained"], "train_score": r["train"], "val_score": int((pred == truth[val_ids]).sum()), "complexity": r["neurons"], "activity": 0.0,
                      "seconds": round(LC.clock() - t0, 2), "val_rows": rows})
    selected = LC.select([{"name": c["name"], "val_score": c["val_score"], "complexity": c["complexity"]} for c in cands], KIND)
    chosen = next(c for c in args.cands if c["name"] == selected)
    t0 = LC.clock()
    r = train_and_score(chosen, {"test": test_ids}, trace=True)
    pred, margin = r["test"]
    final = {"rows": [{"id": int(i), "pred": int(p), "margin": round(float(m), 4)} for i, p, m in zip(test_ids, pred, margin)], "score": int((pred == truth[test_ids]).sum()),
             "seconds": round(LC.clock() - t0, 2), "trace_id": tid, "trace": r["trace"]}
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
        print(json.dumps({"fixture_sha256": fixture_sha256(make_cases()), "split": [len(tr), len(va), len(te)], "test_ids": te, "trace_id": trace_case_id(make_cases())}))
        return 0
    result = run(a)
    return LC.finish(a, result, "; ".join(f"{c['name']} ({c['params']['memory_neurons']} neurons, tau {c['params']['tau_ms']} ms): validation {c['val_score']}/32" for c in result["candidates"]) +
                     f"; selected {result['selected']}; test {result['final']['score']}/32; {result['run']['seconds']} s")


if __name__ == "__main__":
    sys.exit(main())
