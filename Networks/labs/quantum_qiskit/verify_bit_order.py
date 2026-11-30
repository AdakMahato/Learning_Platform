"""OPTIONAL verification (run in the isolated Qiskit environment): Qiskit's classical-bit string order versus the course register convention
|q_(n-1) ... q_1 q_0>, q0 rightmost. Prints PASS/FAIL lines; exit code 1 on any failure. Needs only qiskit, qiskit-aer and numpy."""
import itertools
import sys

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

sim = AerSimulator(seed_simulator=3)
bad = 0
for n in (2, 3):
    for value in range(2 ** n):                                   # every computational basis state |value>, value = sum q_i 2^i
        qc = QuantumCircuit(n, n)
        for i in range(n):
            if (value >> i) & 1:
                qc.x(i)                                           # set qubit i (course q_i)
        qc.measure(range(n), range(n))                            # qubit i -> classical bit i
        counts = sim.run(transpile(qc, sim, seed_transpiler=1), shots=50).result().get_counts()
        (key,) = counts
        want = format(value, f"0{n}b")                            # course label |q_(n-1)...q_0>
        ok = key == want
        bad += not ok
        print("PASS" if ok else "FAIL", f"n={n} value={value} course label |{want}> qiskit key '{key}'")
# a nontrivial superposition: (|01> + |10>)/sqrt2 via H, CNOT, X; keys must be exactly {'01','10'} in the course convention
qc = QuantumCircuit(2, 2); qc.h(0); qc.cx(0, 1); qc.x(1); qc.measure([0, 1], [0, 1])
counts = sim.run(transpile(qc, sim, seed_transpiler=1), shots=2000).result().get_counts()
ok = set(counts) == {"01", "10"} and abs(counts["01"] / 2000 - 0.5) < 0.06
bad += not ok
print("PASS" if ok else "FAIL", "(|01>+|10>)/sqrt2 keys", dict(counts))
sys.exit(1 if bad else 0)
