"""CC7-M7 laboratory: train and evaluate a small spiking network in NengoDL on a temporal-order task.

Run this script in the optional Python 3.10 NengoDL environment (never in the course app's environment):

    python labs/nengodl/snn_temporal_order.py --out snn_result.json

It writes one small JSON file that you paste or upload in the course stage. The file is self-reported evidence of a run on your machine; the course cannot verify that this script ran
(this is self-study, not a proctored or authenticated run). The app recomputes every metric from the predictions in the file and rejects any file whose numbers do not agree.

THE TASK (synthetic, deterministic): a pump station has two sensors, V (vibration) and T (temperature). Each delivers one rectangular current pulse of 20 ms. Class 0 ("bearing fault"): the vibration
pulse comes first (about 15 ms), the temperature pulse later (about 55 ms). Class 1 ("seal leak"): the temperature pulse comes first, the vibration pulse later. Both classes deliver the SAME two
pulses (same lengths, same amplitude range); only their ORDER differs, so a spike count cannot tell them apart - the network must use timing.

WHAT IS HAND-SET (not trained): the input pulses; the LIF neuron model (tau_rc 20 ms, tau_ref 2 ms, threshold 1 in nengo's units); every neuron's resting bias; the synaptic filter time
constants; the presentation length (100 ms, 1 ms steps). WHAT IS TRAINED by NengoDL: the input-to-neuron weights and the neuron-to-readout weights (input weights start uniform in 0.2-0.8, readout weights start Glorot-normal; RMSprop; cross-entropy on the
last 10 ms of the readout). Spikes have no useful derivative; NengoDL trains through its documented approximation of the spiking neuron's gradient.

SPLIT: 96 cases (id i has class i % 2); the 24 test cases are the ids with i % 8 in (1, 2); the other 72 are training cases. The split is fixed by index before anything is trained; the test cases
are used once, to report the result. Nothing is tuned on them.

Only the standard library and (inside main) NumPy, TensorFlow, Nengo and NengoDL are used. The JSON contains no code, paths or binary traces.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import sys
import time

SCHEMA = "ccbench.snn.v1"
LAB_ID = "cc7_snn_temporal_order"
TASK_ID = "temporal_order_v1"
N_CASES, STEPS, PULSE = 96, 100, 20
TEST_MOD, TEST_RESIDUES = 8, (1, 2)
MAX_EPOCHS = 12
MB = 12                                                  # minibatch size: 6 weight updates per epoch over the 72 training cases


def make_cases(seed: int = 3) -> list[dict]:
    """The deterministic case table: id, class, the two onsets (ms) and the two amplitudes (percent of the nominal current). Pure Python, no NumPy."""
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


def split_ids() -> tuple[list[int], list[int]]:
    test = [i for i in range(N_CASES) if i % TEST_MOD in TEST_RESIDUES]
    train = [i for i in range(N_CASES) if i not in set(test)]
    return train, test


def fixture_sha256(cases: list[dict]) -> str:
    text = ";".join(f"{c['id']},{c['label']},{c['v_on']},{c['t_on']},{c['v_amp']},{c['t_amp']}" for c in cases)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def waveform(case: dict, gain: float) -> list[list[float]]:
    """STEPS x 2 input currents: pulse of PULSE ms at the onset, amplitude = gain x percent / 100, else 0 (columns: V, T)."""
    rows = []
    for t in range(STEPS):
        v = gain * case["v_amp"] / 100 if case["v_on"] <= t < case["v_on"] + PULSE else 0.0
        s = gain * case["t_amp"] / 100 if case["t_on"] <= t < case["t_on"] + PULSE else 0.0
        rows.append([v, s])
    return rows


def run(args) -> dict:
    import numpy as np                                    # imported here so that importing this file (for tests) needs nothing but the standard library
    import nengo
    import nengo_dl
    import tensorflow as tf

    tf.get_logger().setLevel("ERROR")
    cases = make_cases(args.seed)
    train_ids, test_ids = split_ids()
    x_all = np.array([waveform(c, args.gain) for c in cases], dtype="float32")
    y_all = np.array([c["label"] for c in cases])
    started = time.perf_counter()
    configs = []
    for name, neurons in (("A", args.neurons_a), ("B", args.neurons_b)):
        with nengo.Network(seed=args.seed) as net:
            nengo_dl.configure_settings(stateful=False, trainable=None)
            inp = nengo.Node(np.zeros(2))
            out = nengo.Node(size_in=2)
            spikes = []
            for ch in (0, 1):
                ens = nengo.Ensemble(neurons, 1, neuron_type=nengo.LIF(tau_rc=0.02, tau_ref=0.002, amplitude=args.amplitude), gain=nengo.dists.Choice([1.0]), bias=nengo.dists.Choice([args.bias]))
                nengo.Connection(inp[ch], ens.neurons, transform=nengo.dists.Uniform(0.2, 0.8), synapse=args.tau_in)          # positive random start so that the neurons fire during a pulse
                nengo.Connection(ens.neurons, out, transform=nengo_dl.dists.Glorot(distribution="normal"), synapse=args.tau_out)
                spikes.append(nengo.Probe(ens.neurons))
            p_out = nengo.Probe(out)

        def last_ms_loss(y_true, y_pred):                    # cross-entropy on the last 10 ms only: the answer exists only once both pulses have arrived
            return tf.losses.categorical_crossentropy(y_true[:, -10:], y_pred[:, -10:], from_logits=True)

        def window(sim_out):
            return sim_out[:, -10:, :].mean(axis=1)

        def tile(y):
            return np.tile(np.eye(2)[y][:, None, :], (1, STEPS, 1)).astype("float32")

        with nengo_dl.Simulator(net, minibatch_size=MB, seed=args.seed, progress_bar=False) as sim:
            def predict(ids):
                outs, spk = [], []
                for k in range(0, len(ids), MB):
                    chunk = ids[k:k + MB]
                    res = sim.predict({inp: x_all[chunk]}, verbose=0)
                    outs.append(window(res[p_out]))
                    spk.append(sum(res[s].sum(axis=(1, 2)) for s in spikes) * 0.001 / args.amplitude)   # spike count: a spike is recorded as amplitude / dt (dt = 1 ms)
                return np.concatenate(outs), np.concatenate(spk)
            _o, _s = predict(train_ids)
            untrained = float((_o.argmax(1) == y_all[train_ids]).mean())
            sim.compile(optimizer=tf.optimizers.RMSprop(args.lr), loss={p_out: last_ms_loss})
            loss = []
            for _ in range(args.epochs):
                h = sim.fit(x_all[train_ids], {p_out: tile(y_all[train_ids])}, epochs=1, verbose=0, shuffle=False)
                loss.append(float(h.history["loss"][0]))
            o_tr, _ = predict(train_ids)
            o_te, spk_te = predict(test_ids)
        margin = o_te[:, 1] - o_te[:, 0]                                       # signed margin toward class 1; the predicted class is 1 exactly when it is positive
        pred = (margin > 0).astype(int)
        truth = y_all[test_ids]
        confusion = [[int(((truth == t) & (pred == q)).sum()) for q in (0, 1)] for t in (0, 1)]       # rows: true class, columns: predicted class
        configs.append({"name": name, "neurons_per_channel": neurons, "epochs": args.epochs, "learning_rate": args.lr, "gain": args.gain, "bias": args.bias,
                        "untrained_train_accuracy": round(untrained, 4), "train_accuracy": round(float((o_tr.argmax(1) == y_all[train_ids]).mean()), 4),
                        "loss": [round(v, 4) for v in loss], "mean_test_spikes": round(float(spk_te.mean()), 3),
                        "test_correct": int((pred == truth).sum()), "confusion": confusion,
                        "predictions": [{"id": int(i), "pred": int(p), "margin": round(float(m), 4)} for i, p, m in zip(test_ids, pred, margin)]})
    elapsed = time.perf_counter() - started
    return build_result(cases, configs, args, elapsed, {"python": platform.python_version(), "numpy": np.__version__, "nengo": nengo.__version__, "nengo_dl": nengo_dl.__version__, "tensorflow": tf.__version__})


def build_result(cases, configs, args, elapsed, versions) -> dict:
    train_ids, test_ids = split_ids()
    return {"schema": SCHEMA, "lab_id": LAB_ID, "task_id": TASK_ID, "execution_mode": args.mode, "seed": args.seed, "fixture_sha256": fixture_sha256(cases),
            "split": {"train_n": len(train_ids), "test_n": len(test_ids)}, "versions": versions,
            "run": {"seconds": round(elapsed, 2), "host": f"{platform.system()} {platform.machine()}, CPU only, {args.epochs} epochs x 2 configurations (measured with time.perf_counter around training and inference)"},
            "configs": configs}


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", default="snn_result.json", help="where to write the result JSON")
    p.add_argument("--seed", type=int, default=3)
    p.add_argument("--neurons-a", type=int, default=4, help="neurons per channel in configuration A")
    p.add_argument("--neurons-b", type=int, default=16, help="neurons per channel in configuration B")
    p.add_argument("--epochs", type=int, default=8)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--gain", type=float, default=3.0, help="amplitude-to-current scale of the input pulses")
    p.add_argument("--amplitude", type=float, default=0.002, help="spike amplitude (spike height = amplitude / dt)")
    p.add_argument("--bias", type=float, default=0.8, help="resting bias current of every neuron (threshold is 1)")
    p.add_argument("--tau-in", type=float, default=0.005, help="input synapse time constant (s)")
    p.add_argument("--tau-out", type=float, default=0.03, help="readout synapse time constant (s)")
    p.add_argument("--mode", default="local_nengodl", choices=("local_nengodl", "reference_run"))
    p.add_argument("--dump-fixture", action="store_true", help="print the fixture hash and the test ids and exit (needs no NengoDL)")
    a = p.parse_args(argv)
    if not 1 <= a.epochs <= MAX_EPOCHS or not 1 <= a.neurons_a <= 64 or not 1 <= a.neurons_b <= 64:
        p.error(f"epochs must be 1..{MAX_EPOCHS} and neurons 1..64")
    return a


def main(argv=None) -> int:
    a = parse(argv)
    if a.dump_fixture:
        train, test = split_ids()
        print(json.dumps({"fixture_sha256": fixture_sha256(make_cases(a.seed)), "test_ids": test, "train_n": len(train)}))
        return 0
    result = run(a)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, separators=(",", ":"))
    print(f"wrote {a.out}: " + "; ".join(f"config {c['name']}: {c['neurons_per_channel']} neurons/channel, train accuracy {c['train_accuracy']}" for c in result["configs"]) + f"; {result['run']['seconds']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
