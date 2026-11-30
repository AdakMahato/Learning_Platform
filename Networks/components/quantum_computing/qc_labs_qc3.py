"""Exploration labs for QC3 (state postulate, unitaries, Born rule, projective measurement, X/rotated bases, mixtures, experiment studio).
Everything is computed by the course-owned engine qc_math (conjugate-first, SplitMix64-v1, Wilson). No Qiskit is imported here."""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st

from components.quantum_computing.qc_figures import show as qf_show

from components.quantum_computing import qc_cplx as cx
from components.quantum_computing import qc_math as qm

S2 = 1 / math.sqrt(2)
STATES = {"(sqrt(3)/2, i/2)": [math.sqrt(3) / 2, 0.5j], "|0>": [1, 0], "|1>": [0, 1], "|+>": [S2, S2], "|->": [S2, -S2],
          "(|0> + e^(i pi/3)|1>)/sqrt2": [S2, S2 * complex(math.cos(math.pi / 3), math.sin(math.pi / 3))], "(1, i)/sqrt2": [S2, 1j * S2],
          "(1/2, sqrt(3)/2)": [0.5, math.sqrt(3) / 2], "(3/5, 4i/5)": [0.6, 0.8j], "(5/13, 12i/13)": [5 / 13, 12j / 13], "(3/5, 4/5)": [0.6, 0.8], "(1, i)  [not normalized]": [1, 1j], "(0, 0)  [zero]": [0, 0]}
OPS = {"X": [[0, 1], [1, 0]], "H": [[S2, S2], [S2, -S2]], "S = diag(1,i)": [[1, 0], [0, 1j]], "D = diag(1,2)": [[1, 0], [0, 2]], "RY(pi/3)": None, "Z": [[1, 0], [0, -1]]}


def _a(stage, key, default):
    """Per-stage lab default from `lab_args`: an exploration lab may start from an example that differs from the assessed instance."""
    return stage["interaction"]["lab_args"].get(key, default)


def ry(theta):
    c, s = math.cos(theta / 2), math.sin(theta / 2)
    return [[c, -s], [s, c]]


def _pick(k, label, names, default, name):
    return st.selectbox(label, names, index=names.index(default), key=k(name))


def _bars(k, name, labels, vals, title):
    fig = go.Figure(go.Bar(x=labels, y=vals, marker_color="#4C78A8"))
    fig.update_layout(title=title, xaxis_title="Outcome", yaxis_title="Probability", yaxis_range=[0, 1], height=250, margin=dict(l=10, r=10, t=40, b=10))
    fig.update_xaxes(tickfont=dict(size=16))
    qf_show(fig, key=k(name))


def _count_report(p0, n, seed, k0=None):
    k0 = qm.sample_binary(p0, n, seed)[0] if k0 is None else k0
    lo, hi = qm.wilson_interval(k0, n)
    return {"k0": k0, "k1": n - k0, "freq": k0 / n, "exp": n * p0, "sd": qm.count_sd(p0, n), "lo": lo, "hi": hi}


# ---------------------------------------------------------------- M1
def lab_state(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "describe":
        c = st.radio("Look at one kind of description and read what it tells you", ["state", "outcome", "pair"], index=None, format_func=lambda s: {"state": "The state description psi", "outcome": "One measured outcome", "pair": "A hidden classical pair of answers"}[s], key=k("lab_c"))
        if c is None:
            st.caption("Nothing is selected: choose a description to see what it provides.")
        else:
            st.write({"state": "psi = alpha|0> + beta|1> is the preparation. It predicts a DISTRIBUTION; no outcome exists yet.", "outcome": "Only after a run: one classical label, such as 0.", "pair": "There is no hidden pair of classical answers in the state description."}[c])
    elif op == "check":
        n = _pick(k, "Candidate", list(STATES), _a(stage, "s", "(1, i)  [not normalized]"), "lab_s")
        v = cx.vec(STATES[n])
        q = cx.norm_sq(v)
        st.write(f"|alpha|^2 + |beta|^2 = {q:.6g}: " + ("NORMALIZED, a valid pure-state representative." if abs(q - 1) < 1e-9 else ("the zero vector: cannot be normalized." if q == 0 else f"a vector in the Hilbert space but NOT normalized. Nothing was changed for you; the uniform correction would be 1/sqrt({q:.4g}).")))
    elif op == "phase":
        deg = st.select_slider("Common phase (degrees)", [0, 45, 90, 180, 270], value=90, key=k("lab_d"))
        psi = cx.vec(STATES["|+>"])
        out = cx.phase_all(psi, math.radians(deg))
        st.write(f"|+> -> {cx.fmt_vec(out)}.  Norm {cx.norm(out):.4f}; Z probabilities ({abs(out[0]) ** 2:.4f}, {abs(out[1]) ** 2:.4f}); X probabilities ({abs(qm.inner(qm.KET_PLUS, out)) ** 2:.4f}, {abs(qm.inner(qm.KET_MINUS, out)) ** 2:.4f}).  A COMMON phase changes no probability in any basis.")
    elif op == "record":
        n = _pick(k, "State (an input description)", ["(sqrt(3)/2, i/2)", "|+>"], "(sqrt(3)/2, i/2)", "lab_s")
        p = qm.born_probabilities(STATES[n])
        if st.button("Run one shot", key=k("lab_run")):
            st.session_state[k("cnt")] = st.session_state.get(k("cnt"), 0) + 1
        c = st.session_state.get(k("cnt"), 0)
        outs = [0 if u < p[0] else 1 for u in qm.splitmix64_uniforms(105, c)]
        st.write(f"State (unchanged input): {n}, distribution ({p[0]:.4f}, {p[1]:.4f}).  Separate record of {c} shot(s): {outs}.")


# ---------------------------------------------------------------- M2
def lab_unitary(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "apply":
        M = st.selectbox("Matrix", ["2x2 operator", "3x3 operator", "2x3 operator"], key=k("lab_m"))
        st.write({"2x2 operator": "(2x2)(2x1) is valid: result 2x1.", "3x3 operator": "(3x3)(2x1): inner dimensions 3 and 2 do not match: invalid for a 2-component state.", "2x3 operator": "(2x3)(2x1): inner dimensions 3 and 2 do not match: invalid."}[M])
    elif op == "unitary":
        n = _pick(k, "Candidate", ["H", "S = diag(1,i)", "D = diag(1,2)"], "H", "lab_u")
        U = [[complex(x) for x in r] for r in OPS[n]]
        UdU = qm.matmul(qm.dagger(U), U)
        st.table({f"col {j + 1}": [cx.fmt(UdU[i][j], 5) for i in range(2)] for j in range(2)})
        res = max(abs(UdU[i][j] - (1 if i == j else 0)) for i in range(2) for j in range(2))
        st.write(f"U-dagger U shown; residual from the identity {res:.3g}: " + ("UNITARY." if res < 1e-10 else "NOT unitary."))
    elif op == "norm":
        c = st.columns(2)
        sn, un = ["|+>", "|0>", "(1, i)/sqrt2", "|1>"], ["X", "H", "S = diag(1,i)"]
        s = c[0].selectbox("Normalized state", sn, index=sn.index(_a(stage, "s", "|+>")), key=k("lab_s"))
        u = c[1].selectbox("Unitary", un, index=un.index(_a(stage, "u", "X")), key=k("lab_u"))
        U = [[complex(x) for x in r] for r in OPS[u]]
        w = qm.matvec(U, STATES[s])
        st.write(f"U psi = {cx.fmt_vec(w)};  input norm^2 {cx.norm_sq(STATES[s]):.4f}, output norm^2 {cx.norm_sq(w):.4f}.")
    elif op == "vs":
        m = st.radio("Operation on |0>", ["unitary", "measure"], format_func=lambda o: "Apply H (reversible state evolution)" if o == "unitary" else "Measure |+> in Z (outcome + update)", key=k("lab_o"))
        if m == "unitary":
            st.write(f"H|0> = {cx.fmt_vec(qm.matvec([[S2, S2], [S2, -S2]], [1, 0]))} = |+>: deterministic and reversible (apply H again).")
        else:
            o = 0 if qm.splitmix64_uniforms(105, 1)[0] < 0.5 else 1
            st.write(f"Z measurement of |+> returned {o} (seed 105), and the ideal post-state is |{o}>. This is not reversible: the amplitudes were lost.")
    elif op == "compose":
        o = st.radio("Order", ["HX", "XH"], format_func=lambda s: "H X |0>  (X acts first)" if s == "HX" else "X H |0>  (H acts first)", horizontal=True, key=k("lab_c"))
        X, H = OPS["X"], OPS["H"]
        first, second = (X, H) if o == "HX" else (H, X)
        mid = qm.matvec([[complex(x) for x in r] for r in first], [1, 0])
        out = qm.matvec([[complex(x) for x in r] for r in second], mid)
        st.write(f"Rightmost acts first. Step 1: {cx.fmt_vec(mid)}.  Step 2: {cx.fmt_vec(out)}. " + ("= |->." if o == "HX" else "= |+>."))


# ---------------------------------------------------------------- M3
def lab_born(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "observable":
        if _a(stage, "obs", "diag") == "X":
            st.write("A = X = [[0, 1], [1, 0]] = -1|-><-| + 1|+><+|.  X-dagger = X (Hermitian).  Eigenpairs: (-1, |->) and (+1, |+>).  Projectors P(-1) = (1/2)[[1, -1], [-1, 1]], P(+1) = (1/2)[[1, 1], [1, 1]].  The eigenvalues are the recorded values, not amplitudes.")
            return
        A = [[0, 0], [0, 1]]
        st.write("A = diag(0, 1) = 0|0><0| + 1|1><1|.  A-dagger = A (Hermitian).  Eigenpairs: (0, |0>) and (1, |1>).  Projectors P0 = diag(1, 0), P1 = diag(0, 1).  The diagonal entries are eigenvalues (recorded values), not amplitudes.")
    elif op in ("steps", "complex", "overlap"):
        s = _pick(k, "Normalized state", ["(sqrt(3)/2, i/2)", "|0>", "(1/2, sqrt(3)/2)", "|+>", "(3/5, 4i/5)", "(5/13, 12i/13)", "(1, i)/sqrt2"], _a(stage, "s", "(sqrt(3)/2, i/2)" if op != "overlap" else "|0>"), "lab_s")
        basis = "z"
        if op == "overlap":
            basis = st.radio("Basis", ["z", "x"], format_func=lambda b: "Z {|0>,|1>}" if b == "z" else "X {|+>,|->}", horizontal=True, key=k("lab_b"))
        bs = [[1, 0], [0, 1]] if basis == "z" else [qm.KET_PLUS, qm.KET_MINUS]
        psi = STATES[s]
        lines = []
        for j, b in enumerate(bs):
            ov = qm.inner(b, psi)
            lines.append(f"outcome {j}: <b{j}|psi> = {cx.fmt(ov, 5)};  P = |{cx.fmt(ov, 5)}|^2 = {abs(ov) ** 2:.6g}")
        st.write("  \n".join(lines) + f"  \nSum of probabilities = {sum(abs(qm.inner(b, psi)) ** 2 for b in bs):.6g}.")
        _bars(k, "lab_fig", [f"outcome {j}" for j in range(len(bs))], [abs(qm.inner(b, psi)) ** 2 for b in bs], "Born probabilities |<b_j|psi>|^2")
    elif op == "axioms":
        full = st.radio("Outcome family", ["full", "partial"], format_func=lambda f: "Both outcomes (a complete measurement)" if f == "full" else "Outcome 0 only (incomplete)", horizontal=True, key=k("lab_f"))
        p = _a(stage, "p", [0.75, 0.25])
        st.write("Probabilities: " + (f"{p[0]}, {p[1]}; nonnegative; sum {sum(p)}; complement of outcome 0 is {1 - p[0]}." if full == "full" else f"{p[0]} alone: sum {p[0]} is not 1, so this is NOT a complete measurement."))


# ---------------------------------------------------------------- M4
def lab_measure(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "projectors":
        j = st.radio("Outcome", [0, 1], horizontal=True, key=k("lab_j"))
        psi = STATES[_a(stage, "s", "(sqrt(3)/2, i/2)")]
        bvec = ([qm.KET_PLUS, qm.KET_MINUS] if _a(stage, "b", "z") == "x" else [[1, 0], [0, 1]])[j]
        bname = ("+" if j == 0 else "-") if _a(stage, "b", "z") == "x" else str(j)
        P = qm.projector_onto(bvec)
        pr = qm.inner(psi, qm.matvec(P, psi)).real
        st.write(f"P{j} = |{bname}><{bname}| = [{'; '.join(', '.join(cx.fmt(x) for x in r) for r in P)}] (rows separated by ;);  <psi|P{j}|psi> = {pr:.4f}.")
    elif op == "post":
        s = _pick(k, "State", ["(sqrt(3)/2, i/2)", "|0>", "(1, i)/sqrt2"], _a(stage, "s", "(sqrt(3)/2, i/2)"), "lab_s")
        j = st.radio("Outcome", [0, 1], horizontal=True, key=k("lab_j"))
        try:
            p, post = qm.post_measurement_state(STATES[s], [1, 0] if j == 0 else [0, 1])
            st.write(f"p = {p:.4f}; post-measurement state P psi / sqrt(p) = {cx.fmt_vec(post)} (physically the same as |{j}>).")
        except qm.QCMathError as e:
            st.error(f"Update undefined: {e}")
    elif op == "repeat":
        prep = _a(stage, "prep", "|+>")                                               # exploration preparation and first outcome (may differ from the assessed ones)
        first = int(_a(stage, "first", 1))
        branch = st.radio("What next?", ["same", "fresh"], format_func=lambda b: "Measure the same system again" if b == "same" else f"Reset and re-prepare {prep}", horizontal=True, key=k("lab_b"))
        pr = qm.born_probabilities([1 - first, first]) if branch == "same" else qm.born_probabilities(STATES[prep])
        st.write(f"First Z outcome {first}. " + (f"Same system: post-state |{first}>, so the repeat gives {first} with probability 1." if branch == "same" else f"Fresh {prep}: P(0) = {pr[0]:.4f}, P(1) = {pr[1]:.4f}.") + f" Probabilities ({pr[0]:.2f}, {pr[1]:.2f}).")
    elif op in ("shots", "uncertainty", "report"):
        c = st.columns(3)
        n = c[0].select_slider("Shots N", [10, 100, 1000], value=_a(stage, "n", 1000), key=k("lab_n"))
        p0 = c[1].slider("Theory P(0)", 0.0, 1.0, float(_a(stage, "p", 0.75)), 0.01, key=k("lab_p"))
        seed = int(c[2].number_input("Seed (expert)", min_value=0, value=int(_a(stage, "seed", 105)), step=1, key=k("lab_seed")))
        r = _count_report(p0, n, seed)
        m = st.columns(4)
        m[0].metric("Theory P(0)", f"{p0:.2f}"); m[1].metric("Expected zeros", f"{r['exp']:g}"); m[2].metric("Observed zeros", r["k0"]); m[3].metric("Empirical frequency", f"{r['freq']:.4f}")
        st.write(f"Count SD sqrt(N p (1-p)) = {r['sd']:.4f}.  95% Wilson interval for the underlying probability (from k = {r['k0']}, N = {n}): [{r['lo']:.6f}, {r['hi']:.6f}].  Seed {seed}, SplitMix64-v1 (non-cryptographic).")
        fig = go.Figure()
        fig.add_bar(x=["0", "1"], y=[r["k0"], r["k1"]], name="Observed count (this seeded run)", marker_color="#4C78A8")
        fig.add_scatter(x=["0", "1"], y=[n * p0, n * (1 - p0)], mode="markers", name="Expected count N p (theory)", marker=dict(symbol="diamond", size=14, color="#E45756", line=dict(width=1, color="black")))
        fig.update_layout(title="Observed counts versus expected counts", xaxis_title="Outcome", yaxis_title="Count", height=300, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.3))
        qf_show(fig, key=k("lab_hist"))
        st.caption("The interval estimates the unknown Bernoulli probability; it is not a statement about the exact theory value and not '95% of shots'.")


# ---------------------------------------------------------------- M5
def lab_xbasis(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "cards":
        b = st.radio("Basis", ["Z", "X"], horizontal=True, key=k("lab_b"))
        st.write("Z basis: |0> = (1, 0), |1> = (0, 1)." if b == "Z" else "X basis: |+> = (1, 1)/sqrt2, |-> = (1, -1)/sqrt2.")
    elif op == "circuit":
        s = _pick(k, "Initial state", ["|0>", "|+>", "|->", "(|0> + e^(i pi/3)|1>)/sqrt2", "|1>"], _a(stage, "s", "|0>"), "lab_s")
        w = qm.matvec([[S2, S2], [S2, -S2]], STATES[s])
        p = qm.born_probabilities(w)
        st.write(f"Circuit: H -> Measure Z.  After H: {cx.fmt_vec(w, )}.  Z-detector bit probabilities ({p[0]:.4f}, {p[1]:.4f}); label map: bit 0 -> '+', bit 1 -> '-'.")
        _bars(k, "lab_fig", ["+", "-"], p, "X-basis outcome probabilities")
    elif op == "shots":
        s = _pick(k, "State", ["|0>", "|+>", "|->"], "|0>", "lab_s")
        n = st.select_slider("Shots", [10, 100, 1000], value=100, key=k("lab_n"))
        p = qm.born_probabilities(qm.matvec([[S2, S2], [S2, -S2]], STATES[s]))
        r = _count_report(p[0], n, 105)
        st.write(f"Exact X probabilities ({p[0]:.4f}, {p[1]:.4f}) are theory; observed (+: {r['k0']}, -: {r['k1']}) is a seeded sample (seed 105); expected + count {r['exp']:g}.")
    elif op == "phase":
        deg = st.select_slider("Relative phase phi (degrees)", [0, 30, 60, 90, 120, 180], value=_a(stage, "deg", 60), key=k("lab_d"))
        psi = [S2, S2 * complex(math.cos(math.radians(deg)), math.sin(math.radians(deg)))]
        p = qm.born_probabilities(qm.matvec([[S2, S2], [S2, -S2]], psi))
        st.write(f"psi = (|0> + e^(i {deg} deg)|1>)/sqrt2: Z probabilities (0.5, 0.5) for every phi, but X probabilities ({p[0]:.4f}, {p[1]:.4f}) = (cos^2(phi/2), sin^2(phi/2)).")
        _bars(k, "lab_fig", ["+", "-"], p, "X-basis probabilities vs relative phase")


# ---------------------------------------------------------------- M6
def lab_rotated(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    names = {"pi/6": math.pi / 6, "pi/4": math.pi / 4, "pi/3": math.pi / 3, "pi/2": math.pi / 2, "2pi/3": 2 * math.pi / 3, "pi": math.pi}
    th_name = st.select_slider("Angle theta (exact preset)", list(names), value=_a(stage, "th", "pi/3"), key=k("lab_th"))
    th = names[th_name]
    b0, b1 = qm.rotated_basis(th)
    if op in ("define", "matrix"):
        st.write(f"theta = {th_name}: b0 = (cos(theta/2), sin(theta/2)) = ({b0[0].real:.4f}, {b0[1].real:.4f});  b1 = (-sin, cos) = ({b1[0].real:.4f}, {b1[1].real:.4f}).  Half-angle! Overlap <b0|b1> = {cx.fmt(qm.inner(b0, b1))}.")
        if op == "matrix":
            sign = st.radio("Measurement transform", ["adj", "wrong"], format_func=lambda s: "U-dagger = RY(-theta) then Z (correct)" if s == "adj" else "RY(+theta) then Z (wrong sign)", key=k("lab_sg"))
            ang = -th if sign == "adj" else th
            w = qm.matvec([[complex(x) for x in r] for r in ry(ang)], [S2, S2])
            p = qm.born_probabilities(w)
            st.write(f"For |+>: detector probabilities ({p[0]:.4f}, {p[1]:.4f}). Direct overlaps with b0, b1: ({abs(qm.inner(b0, qm.KET_PLUS)) ** 2:.4f}, {abs(qm.inner(b1, qm.KET_PLUS)) ** 2:.4f}). " + ("They agree." if sign == "adj" else "They disagree: the wrong sign swaps the outcomes."))
    elif op == "zero":
        p = qm.born_probabilities(qm.KET0, [b0, b1])
        st.write(f"|0> in the rotated basis at theta = {th_name}: P(b0) = cos^2(theta/2) = {p[0]:.6f}, P(b1) = sin^2(theta/2) = {p[1]:.6f}.")
        xs = [i * math.pi / 100 for i in range(101)]
        fig = go.Figure()
        fig.add_scatter(x=xs, y=[math.cos(t / 2) ** 2 for t in xs], mode="lines", name="P(b0) = cos^2(theta/2)")
        fig.add_scatter(x=xs, y=[math.sin(t / 2) ** 2 for t in xs], mode="lines", name="P(b1) = sin^2(theta/2)")
        fig.add_scatter(x=[th, th], y=[p[0], p[1]], mode="markers", name="selected theta", marker=dict(size=12, color="black"))
        fig.update_layout(title="Probabilities for |0> as the basis angle changes", xaxis_title="theta (radians)", yaxis_title="Probability", yaxis_range=[0, 1.02], height=300, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.5))
        qf_show(fig, key=k("lab_curve"))
    elif op == "complex":
        bdeg = _a(stage, "bdeg", 60)                                                   # exploration phase of beta (the assessed instance uses 60 degrees)
        al, be = S2, S2 * complex(math.cos(math.radians(bdeg)), math.sin(math.radians(bdeg)))
        c_, s_ = math.cos(th / 2), math.sin(th / 2)
        t0, t1 = c_ * al, s_ * be
        amp0 = t0 + t1
        amp1 = -s_ * al + c_ * be
        cross = 2 * (t0.conjugate() * t1).real
        st.write(f"alpha = 1/sqrt2, beta = e^(i {bdeg} deg)/sqrt2.  P0 = |c alpha + s beta|^2 = |c alpha|^2 + |s beta|^2 + cross = {abs(t0) ** 2:.6f} + {abs(t1) ** 2:.6f} {'+' if cross >= 0 else '-'} {abs(cross):.6f} = {abs(amp0) ** 2:.6f};  P1 = {abs(amp1) ** 2:.6f}.  Sum {abs(amp0) ** 2 + abs(amp1) ** 2:.6f}.")
    elif op == "sampling":
        n = st.select_slider("Shots", [100, 1000], value=1000, key=k("lab_n"))
        p = qm.born_probabilities(qm.KET0, [b0, b1])
        r = _count_report(p[0], n, 105)
        st.write(f"Input |0>, theta = {th_name}: theory P(b0) = {p[0]:.4f}; seeded counts (b0: {r['k0']}, b1: {r['k1']}), expected {r['exp']:.1f}.")
    elif op == "circuit":
        plus = qm.KET_PLUS
        right = qm.born_probabilities(qm.matvec([[complex(x) for x in r] for r in ry(-th)], plus))
        wrong = qm.born_probabilities(qm.matvec([[complex(x) for x in r] for r in ry(th)], plus))
        st.write(f"|+> at theta = {th_name}: correct RY(-theta) gives ({right[0]:.6f}, {right[1]:.6f}); wrong RY(+theta) gives ({wrong[0]:.6f}, {wrong[1]:.6f}).")


# ---------------------------------------------------------------- M7
def lab_mixture(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    pv = _a(stage, "pure", None)                                                       # exploration pure state (amplitudes a, b) and ensemble weights (may differ from the assessed |+>, |-> and 50/50)
    w = _a(stage, "w", [0.5, 0.5])
    plus_v = [S2, S2] if pv is None else list(pv)
    minus_v = [S2, -S2] if pv is None else [pv[0], -pv[1]]
    names_ = {"pure_plus": "Pure |+>" if pv is None else f"Pure {pv[0]:g}|0> + {pv[1]:g}|1>", "pure_minus": "Pure |->" if pv is None else f"Pure {pv[0]:g}|0> - {pv[1]:g}|1>",
              "mix": ("50/50 classical Z ensemble of |0> and |1>" if w == [0.5, 0.5] else f"Classical Z ensemble: |0> with probability {w[0]:g}, |1> with probability {w[1]:g}") if _a(stage, "ens", "z") == "z"
              else f"Classical X ensemble: |+> with probability {w[0]:g}, |-> with probability {w[1]:g}"}
    pure = lab_pure = st.radio("Preparation", ["pure_plus", "pure_minus", "mix"], format_func=lambda s: names_[s], horizontal=True, key=k("lab_p"))
    basis = st.radio("Measurement basis", ["Z", "X"], horizontal=True, index=0 if op in ("z", "terms") else 1, key=k("lab_b"))
    bs = [qm.KET0, qm.KET1] if basis == "Z" else [qm.KET_PLUS, qm.KET_MINUS]
    if pure == "mix":
        p = [sum(wj * qm.born_probabilities(m, bs)[i] for wj, m in zip(w, (qm.KET0, qm.KET1) if _a(stage, "ens", "z") == "z" else (qm.KET_PLUS, qm.KET_MINUS))) for i in range(2)]
        how = f"average over the preparations: {w[0]:g} x P(first member) + {w[1]:g} x P(second member)"
    else:
        p = qm.born_probabilities(plus_v if pure == "pure_plus" else minus_v, bs)
        how = "Born rule on one coherent state"
    st.write(f"{basis} basis probabilities ({p[0]:.4f}, {p[1]:.4f}) via {how}.  The ensemble has no single state vector and no phase.")
    _bars(k, "lab_fig", ["+", "-"] if basis.startswith("X") else ["0", "1"], p, f"{basis}-basis outcome probabilities (theory)")


# ---------------------------------------------------------------- M8
FIXTURES = {"A": {"label": "A: Z basis, psi = (sqrt(3)/2, i/2)", "state": [math.sqrt(3) / 2, 0.5j], "basis": "z", "p": (0.75, 0.25), "names": ("0", "1")},
            "B": {"label": "B: X basis, psi = (|0> + e^(i pi/3)|1>)/sqrt2", "state": STATES["(|0> + e^(i pi/3)|1>)/sqrt2"], "basis": "x", "p": (0.75, 0.25), "names": ("+", "-")},
            "C": {"label": "C: rotated basis theta = pi/2, psi = |0>", "state": [1, 0], "basis": "rot", "p": (0.5, 0.5), "names": ("b0", "b1")}}


def lab_studio(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    fx = st.radio("Experiment fixture", list(FIXTURES), format_func=lambda f: FIXTURES[f]["label"], key=k("lab_fx")) if op != "debug" else "A"       # the debug target does not depend on a fixture
    f = FIXTURES[fx]
    bs = {"z": [qm.KET0, qm.KET1], "x": [qm.KET_PLUS, qm.KET_MINUS], "rot": qm.rotated_basis(math.pi / 2)}[f["basis"]]
    if op in ("brief", "validate", "theory"):
        ov = [qm.inner(b, f["state"]) for b in bs]
        if op == "validate":                                                           # the assessed check is the learner's: show the preset, not the verdict
            st.write(f"Preset state {cx.fmt_vec(f['state'])} for fixture {fx}.  Check its normalization yourself: the sum of the squared magnitudes of its components.")
            st.write("Operation check: a matrix U is acceptable when U-dagger U = I; an unnormalized preset such as (1, 1) is rejected until corrected (never auto-normalized).")
            return
        if op == "theory":                                                             # the assessed derivation is the learner's: show the state check and the basis only
            st.write(f"State {cx.fmt_vec(f['state'])}: norm^2 {cx.norm_sq(f['state']):.6f} (valid).  Derive the outcome probabilities yourself: overlap with each basis vector, then the modulus squared.")
            return
        st.write(f"State {cx.fmt_vec(f['state'])}: norm^2 {cx.norm_sq(f['state']):.6f} (valid).  Overlaps ({', '.join(cx.fmt(o, 5) for o in ov)}) -> probabilities ({abs(ov[0]) ** 2:.6f}, {abs(ov[1]) ** 2:.6f}) for outcomes ({', '.join(str(x) for x in f['names'])}).")
        if op == "validate":
            st.write("Operation check: a matrix U is acceptable when U-dagger U = I; an unnormalized preset such as (1, 1) is rejected until corrected (never auto-normalized).")
    elif op == "run":
        n = st.select_slider("Shots N", [100, 1000, 10000], value=_a(stage, "n", 1000), key=k("lab_n"))
        seed = int(st.number_input("Seed (expert)", min_value=0, value=int(_a(stage, "seed", 105)), step=1, key=k("lab_seed")))
        r = _count_report(f["p"][0], n, seed)
        st.write(f"Exact model: {f['p']}.  Seeded SplitMix64-v1 sample: outcome {f['names'][0]}: {r['k0']}, outcome {f['names'][1]}: {r['k1']}.  Expected {r['exp']:g}; these are different quantities.")
    elif op == "analyse":
        n_, seed_ = int(_a(stage, "n", 1000)), int(_a(stage, "seed", 105))
        r = _count_report(f["p"][0], n_, seed_)
        inside = r["lo"] <= f["p"][0] <= r["hi"]
        st.write(f"N = {n_}, seed {seed_}: k0 = {r['k0']}, frequency {r['freq']:.3f}, expected {r['exp']:g}, difference {r['k0'] - r['exp']:+g}, count SD {r['sd']:.3f}, Wilson [{r['lo']:.6f}, {r['hi']:.6f}]; theory p = {f['p'][0]} {'is inside' if inside else 'is outside'} the interval.")
    elif op == "debug":
        tn = _a(stage, "th", "pi/3")
        tv = {"pi/6": math.pi / 6, "pi/4": math.pi / 4, "pi/3": math.pi / 3}[tn]
        right = qm.born_probabilities(qm.matvec([[complex(x) for x in r] for r in ry(-tv)], qm.KET_PLUS))
        wrong = qm.born_probabilities(qm.matvec([[complex(x) for x in r] for r in ry(tv)], qm.KET_PLUS))
        st.write(f"Target: |+> in the rotated basis theta = {tn}.  Correct RY(-theta): ({right[0]:.6f}, {right[1]:.6f}).  Faulty RY(+theta): ({wrong[0]:.6f}, {wrong[1]:.6f}).  Also rejected: the non-normalized state (1, 1).")


def lab_qiskit(stage, k):
    """Optional route. Never imports Qiskit: availability is checked with find_spec; a pasted JSON run record is validated and compared with the analytic probabilities."""
    from components.quantum_computing import qc_qiskit_bridge as br
    if br.qiskit_available():
        st.info("Qiskit and Aer are installed in this Python environment, but the course app never imports them. Run labs/quantum_qiskit/run_fixture.py in your isolated lab environment and paste the JSON record below.")
    else:
        st.info("Qiskit lab environment not configured. This optional stage is skipped without penalty: complete the equivalent report with the built-in simulator (stages S4, S6 and S8). No account, token or QPU is ever needed.")
    st.code("python labs/quantum_qiskit/run_fixture.py --fixture B --shots 2000 --seed 7 > record.json", language=None, wrap_lines=True)      # plain text: the default bash syntax colours fail the 4.5:1 contrast check
    text = st.text_area("Paste a run record (JSON)", key=k("lab_rec"), height=160)
    if text.strip():
        try:
            rec = br.parse_record(text)
            problems = br.validate_record(rec)
            if problems:
                st.error("Record problems: " + "; ".join(problems))
            else:
                c = br.compare_to_theory(rec)
                st.write(f"Fixture {c['fixture']}: analytic P(first label) = {c['p0_theory']:.6f}; observed {c['k0']} of {c['shots']} (frequency {c['frequency']:.4f}); expected {c['expected']:g}; 95% Wilson [{c['wilson'][0]:.6f}, {c['wilson'][1]:.6f}] - theory {'inside' if c['theory_inside_interval'] else 'outside'} the interval.")
                st.caption(c["note"])
                labs = br.FIXTURES[rec["fixture_id"]]["labels"]
                mapped = br.qiskit_counts_to_course(rec["counts"], rec["fixture_id"])
                names = [labs["0"], labs["1"]]
                n = rec["shots"]
                fig = go.Figure()
                fig.add_bar(x=[f"|{x}>" for x in names], y=[mapped[x] for x in names], name="Observed count (pasted Aer record)", marker_color="#4C78A8")
                fig.add_scatter(x=[f"|{x}>" for x in names], y=[n * c["p0_theory"], n * (1 - c["p0_theory"])], mode="markers", name="Expected count N p (analytic)", marker=dict(symbol="diamond", size=14, color="#E45756", line=dict(width=1, color="black")))
                fig.update_layout(title=f"Fixture {c['fixture']}: counts from your Qiskit/Aer record", xaxis_title="Outcome (course label)", yaxis_title="Count", height=300, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.3))
                qf_show(fig, key=k("lab_rec_hist"))
                st.table([{"Outcome": f"|{x}>", "Qiskit key": ", ".join(f"'{kk}'" for kk in rec["counts"] if br.FIXTURES[rec["fixture_id"]]["labels"][str(kk).replace(" ", "")[-1]] == x), "Count": mapped[x],
                           "Frequency": f"{mapped[x] / n:.4f}", "Analytic p": f"{(c['p0_theory'] if x == names[0] else 1 - c['p0_theory']):.6f}"} for x in names])
        except ValueError as e:
            st.error(str(e))


LABS = {"state": lab_state, "unitary": lab_unitary, "born": lab_born, "measure": lab_measure, "xbasis": lab_xbasis, "rotated": lab_rotated, "mixture": lab_mixture, "studio": lab_studio, "qiskit": lab_qiskit}
