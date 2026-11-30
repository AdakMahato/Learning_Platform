"""Exploration labs for QC2 (vector spaces, fields, inner-product axioms, Dirac notation, basis change, tensor registers, trace).
Pure presets + qc_math / qc_cplx models; no learner value is repaired. Register convention: |q_(n-1)...q_0>, q0 rightmost; indices zero-based."""

from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from components.quantum_computing.qc_figures import show as qf_show

from components.quantum_computing import qc_cplx as cx
from components.quantum_computing import qc_math as qm

S2 = 1 / math.sqrt(2)
H = [[S2, S2], [S2, -S2]]
MATS = {"C = [[2,0],[1,5]]": [[2, 0], [1, 5]], "D = diag(3,1,-2)": [[3, 0, 0], [0, 1, 0], [0, 0, -2]], "A = [[1,2],[3,4]]": [[1, 2], [3, 4]], "B = diag(1,-2,4)": [[1, 0, 0], [0, -2, 0], [0, 0, 4]], "rectangular 2x3": [[1, 2, 3], [4, 5, 6]],
        "H (Hadamard)": H, "S = diag(1,i)": [[1, 0], [0, 1j]], "D = diag(1,2)": [[1, 0], [0, 2]], "X-like [[0,1],[1,0]]": [[0, 1], [1, 0]]}
KETS = {"|0>": [1, 0], "|1>": [0, 1], "|+>": [S2, S2], "|->": [S2, -S2], "(1, 2)": [1, 2], "(i, 1)": [1j, 1], "(1, i)": [1, 1j], "(1, 0, ...)": [1, 0]}


def _a(stage, key, default):
    """Per-stage lab default from the stage's `lab_args` (an exploration lab may start from an example that differs from the assessed instance)."""
    return stage["interaction"]["lab_args"].get(key, default)


def _cv(pairs):
    return [complex(r, i) for r, i in pairs]


def _m(M):
    return [[complex(x) for x in r] for r in M]


def _tab(M):
    return {f"col {j + 1}": [cx.fmt(M[i][j], 5) for i in range(len(M))] for j in range(len(M[0]))}


def _amp_bars(k, name, vec, n_qubits, title):
    """Amplitude per register basis state, labelled |q_(n-1)...q_0>, q0 rightmost (real and imaginary parts as separate encodings)."""
    labels = [f"|{qm.basis_label(i, n_qubits)}>" for i in range(len(vec))]
    fig = go.Figure()
    fig.add_bar(x=labels, y=[complex(v).real for v in vec], name="Re(amplitude)", marker_color="#4C78A8")
    fig.add_bar(x=labels, y=[complex(v).imag for v in vec], name="Im(amplitude)", marker_color="#E45756")
    fig.update_layout(barmode="group", title=title, xaxis_title="Basis state (q0 rightmost)", yaxis_title="Amplitude", height=300, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.6))
    qf_show(fig, key=k(name))


def _heat(k, name, M, title, diag=False, mod=False):
    """Matrix as a heatmap of real parts with every entry printed; the main diagonal is outlined when diag=True."""
    z = [[(abs(complex(x)) if mod else complex(x).real) for x in r] for r in M]
    text = [[cx.fmt(x, 3) for x in r] for r in M]
    fig = go.Figure(go.Heatmap(z=z, text=text, texttemplate="%{text}", colorscale=([[0, "#f4f8fc"], [1, "#a9c8e6"]] if mod else [[0, "#f2a9a3"], [0.5, "#f7f7f7"], [1, "#a9c8e6"]]), textfont=dict(color="black"), zmid=(None if mod else 0), showscale=False))
    if diag:
        for i in range(min(len(M), len(M[0]))):
            fig.add_shape(type="rect", x0=i - 0.5, x1=i + 0.5, y0=i - 0.5, y1=i + 0.5, line=dict(color="black", width=3))
    fig.update_layout(title=title, xaxis_title="column", yaxis_title="row", yaxis_autorange="reversed", height=60 * len(M) + 120, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=k(name))


def _sel(k, label, names, default, name):
    return st.selectbox(label, names, index=names.index(default), key=k(name))


# ---------------------------------------------------------------- M1 / M2
def lab_vspace(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "candidates":
        cands = {
            "R^2 over R": ("R", [(1, 2), (-1, 3)], [-1, 2.5]),
            "Positive reals over R": ("R", [2, 3], [-1, 2.5]),
            "Real-coordinate pairs over C": ("C", [(1, 0), (0, 2)], [1j, 1 + 1j, -1]),
            "C^2 over C": ("C", [(1, 1j), (2, -1)], [1j, 1 + 1j, -1]),
        }
        name = _sel(k, "Candidate collection V over field F", list(cands), "R^2 over R", "lab_c")
        field, elems, scalars = cands[name]
        rows, ok = [], True
        for c in scalars:
            for e in (elems[:1] if not isinstance(elems[0], tuple) else elems[:1]):
                if name.startswith("Positive"):
                    r = c * e
                    inside, shown = r > 0, f"{c:g} x {e} = {r:g}"
                elif name.startswith("Real-coordinate"):
                    r = (c * e[0], c * e[1])
                    inside, shown = all(complex(x).imag == 0 for x in r), f"{cx.fmt(c)} x {e} = ({cx.fmt(r[0])}, {cx.fmt(r[1])})"
                else:
                    r = (c * e[0], c * e[1])
                    inside, shown = True, f"{cx.fmt(c)} x {e} = ({cx.fmt(r[0])}, {cx.fmt(r[1])})"
                ok &= inside
                rows.append([shown, "stays in V" if inside else "LEAVES V"])
        st.table({"Scalar multiplication test (scalars from F = " + field + ")": [r[0] for r in rows], "Result": [r[1] for r in rows]})
        st.write(("Every test stays inside V: closed under the scalar tests shown." if ok else "A scalar from the declared field takes an element outside V: NOT a vector space over " + field + ".") + " (Addition closure is also needed; here the failure, if any, is in scalar closure.)")
    elif op == "closure":
        c = st.columns(2)
        x = c[0].selectbox("Vector x in S = {x in R : x > 0}", [0.5, 1, 2, 3], index=[0.5, 1, 2, 3].index(_a(stage, "x", 2)), key=k("lab_x"))
        s = c[1].selectbox("Scalar c in R", [-1, 0, 0.5, 2], index=[-1, 0, 0.5, 2].index(_a(stage, "s", -1)), key=k("lab_s"))
        r = s * x
        st.write(f"c x = {s:g} x {x:g} = {r:g}: " + ("inside S." if r > 0 else "OUTSIDE S, so S is not closed under scalar multiplication (and 0 is not in S either)."))
    elif op == "axioms":
        u, v, w, a, b = (1, 2), (3, -1), (0, 5), 2, -3
        add = lambda p, q: (p[0] + q[0], p[1] + q[1])
        sc = lambda c, p: (c * p[0], c * p[1])
        laws = {
            "Addition is associative": ((add(add(u, v), w)), (add(u, add(v, w)))),
            "Addition is commutative": (add(u, v), add(v, u)),
            "Zero vector: v + 0 = v": (add(v, (0, 0)), v),
            "Additive inverse: v + (-v) = 0": (add(v, sc(-1, v)), (0, 0)),
            "Scalar associativity: a(bv) = (ab)v": (sc(a, sc(b, v)), sc(a * b, v)),
            "Scalar identity: 1v = v": (sc(1, v), v),
            "Distributes over vector sums: a(u+v) = au + av": (sc(a, add(u, v)), add(sc(a, u), sc(a, v))),
            "Distributes over scalar sums: (a+b)v = av + bv": (sc(a + b, v), add(sc(a, v), sc(b, v))),
        }
        law = _sel(k, "Open an axiom card", list(laws), "Addition is commutative", "lab_law")
        l, r = laws[law]
        st.write(f"With u = {u}, v = {v}, w = {w}, a = {a}, b = {b}:  left side {l}, right side {r}: " + ("equal." if l == r else "NOT equal."))
    elif op == "layers":
        layer = st.radio("Label", ["object", "state"], format_func=lambda o: "Vector-space element" if o == "object" else "Valid pure-state candidate", horizontal=True, key=k("lab_layer"))
        v = _sel(k, "Vector in C^2", ["(1, i)", "(1, i)/sqrt(2)", "(0, 0)"], "(1, i)", "lab_v")
        vec = {"(1, i)": [1, 1j], "(1, i)/sqrt(2)": [S2, 1j * S2], "(0, 0)": [0, 0]}[v]
        n = cx.norm(vec)
        if layer == "object":
            st.write("Every vector in C^2 is an element of the vector space, including (0, 0). Check: closed under addition and complex scalars.")
        else:
            st.write(f"Norm = {n:.4f}: " + ("a valid normalized pure-state candidate." if abs(n - 1) < 1e-9 else "NOT a normalized state (extra structure beyond the vector-space axioms)."))
    elif op == "scalar":
        c = _sel(k, "Scalar c", ["-1", "0", "1", "i", "-i", "1+i"], _a(stage, "c", "i"), "lab_c")
        cv = {"-1": -1, "0": 0, "1": 1, "i": 1j, "-i": -1j, "1+i": 1 + 1j}[c]
        r = [cv * 1, cv * 0]
        st.write(f"c (1, 0) = ({cx.fmt(r[0])}, {cx.fmt(r[1])}). In the real-coordinates-only subset this " + ("stays real." if all(x.imag == 0 for x in r) else "is NOT allowed: it has a non-real coordinate."))
    elif op == "combo":
        field = st.radio("Field of coefficients", ["R", "C"], horizontal=True, key=k("lab_f"))
        ta, tb = _a(stage, "ta", 2), _a(stage, "tb", 1)                                   # exploration target (ta, i tb); the assessed target is (2, i)
        tbs = "i" if tb == 1 else f"{tb}i"
        st.write(f"Target ({ta}, {tbs}) with v1 = (1, 0), v2 = (0, 1) over {field}: " + (f"a = {ta}, b = {tbs} works: {ta}(1,0) + {tbs}(0,1) = ({ta}, {tbs})." if field == "C" else f"a = {ta} works for the first coordinate, but the second coordinate would have to equal a real b = {tbs}: impossible. Not reachable over R."))
    elif op == "subspace":
        W = {"W1 = {(z, 0)}": lambda z: (z, 0), "W2 = {(z, 1)}": lambda z: (z, 1), "W3 = {(z, z)}": lambda z: (z, z)}
        n = _sel(k, "Candidate subset of C^2", list(W), "W2 = {(z, 1)}", "lab_w")
        f = W[n]
        zero_in = (0, 0) == f(0)
        sc_res = tuple(0 * x for x in f(1 + 1j))
        st.write(f"Contains the zero vector (0, 0)? {zero_in}.  Closure under scalar 0: 0 x ({', '.join(cx.fmt(x) for x in f(1 + 1j))}) = (0, 0), which " + ("is in the set." if zero_in else "is NOT in the set: fails.") + ("  A subspace." if zero_in else "  Not a subspace."))
    elif op == "realcoords":
        a = _sel(k, "Amplitude pair", ["(1+i, 2-i)", "(1, 0)", "(i, 1)"], _a(stage, "a", "(1+i, 2-i)"), "lab_a")
        z = {"(1+i, 2-i)": [1 + 1j, 2 - 1j], "(1, 0)": [1, 0], "(i, 1)": [1j, 1]}[a]
        rc = [z[0].real, z[0].imag, z[1].real, z[1].imag]
        st.write(f"Complex dimension 2; real dimension 4. Real coordinates (Re z1, Im z1, Re z2, Im z2) = ({', '.join(f'{x:g}' for x in rc)}).")
        st.info("The measurement panel is disabled until Arc 3: amplitudes are coordinates, not probabilities.")


# ---------------------------------------------------------------- M3
def lab_hilbert(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    u, v = _cv(_a(stage, "u", [[1, 0], [0, 1]])), _cv(_a(stage, "v", [[0, 1], [-1, 0]]))
    if op == "axioms":
        al = _cv([_a(stage, "al", [1, 1])])[0]
        uv, vu = cx.inner_terms(u, v)["value"], cx.inner_terms(v, u)["value"]
        a = cx.inner_terms(u, [al * x for x in v])["value"]
        b = cx.inner_terms([al * x for x in u], v)["value"]
        st.write(f"u = {cx.fmt_vec(u)}, v = {cx.fmt_vec(v)}, alpha = {cx.fmt(al)}.  <u|v> = {cx.fmt(uv)};  <v|u> = {cx.fmt(vu)} = conj(<u|v>).")
        st.write(f"Linear in the SECOND slot: <u|alpha v> = {cx.fmt(a)} = alpha <u|v>.   Conjugate-linear in the FIRST: <alpha u|v> = {cx.fmt(b)} = conj(alpha) <u|v>.  Positive-definite: <u|u> = {cx.inner_terms(u, u)['value'].real:g} > 0.")
    elif op == "norm":
        vec = cx.vec(KETS[_sel(k, "Vector", ["(1, i)", "(1, 2)", "(i, 1)"], _a(stage, "vec", "(1, i)"), "lab_v")])
        r = cx.inner_terms(vec, vec)["value"]
        st.write(f"<v|v> = {cx.fmt(r)} (squared norm, real); ||v|| = sqrt(<v|v>) = {cx.norm(vec):.6g}. It is 0 only for the zero vector.")
    elif op == "gram":
        opts = {"A: e0 = (1,0), e1 = (0,1)": [[1, 0], [0, 1]], "B: (1,i), (i,1)": [[1, 1j], [1j, 1]], "A + normalized B": None}
        sets = _a(stage, "sets", None)                                                 # exploration candidate sets (may differ from the assessed sets A and B)
        if sets:
            names_g = list(sets)
            cand = st.radio("Candidate set", names_g, format_func=lambda c: f"{c}: " + ", ".join("(" + ", ".join(cx.fmt(complex(x, y), 4) for x, y in vec) + ")" for vec in sets[c]), horizontal=True, key=k("lab_g"))
            vs = [[complex(x, y) for x, y in v] for v in sets[cand]]
        else:
            cand = st.radio("Candidate set", ["A", "B"], format_func=lambda c: "A: e0 = (1,0), e1 = (0,1)" if c == "A" else "B: (1,i), (i,1) (orthogonal, not normalized)", horizontal=True, key=k("lab_g"))
            vs = [[1, 0], [0, 1]] if cand == "A" else [[1, 1j], [1j, 1]]
        G = [[cx.inner_terms(a, b)["value"] for b in vs] for a in vs]
        _heat(k, "lab_heat", G, "Gram matrix G_ij = <v_i|v_j> (colour = |entry|, text = exact entry; diagonal outlined)", diag=True, mod=True)
        st.table(_tab(G))
        st.write("Gram matrix G_ij = <v_i|v_j>. " + ("Identity: ORTHONORMAL." if all(abs(G[i][j] - (1 if i == j else 0)) < 1e-9 for i in range(2) for j in range(2)) else "Not the identity: not orthonormal (diagonal = squared norms, off-diagonal = overlaps). A diagonal matrix other than I means orthogonal but not normalized."))
    elif op == "finite":
        c = st.radio("Space", ["R2", "C2", "inf"], format_func=lambda s: {"R2": "R^2 with the dot product", "C2": "C^2 with the standard inner product", "inf": "An infinite-dimensional teaser (no completeness claim made here)"}[s], key=k("lab_sp"))
        st.write({"R2": "Finite-dimensional inner-product space: complete, so a Hilbert space.", "C2": "Finite-dimensional inner-product space: complete, so a Hilbert space.", "inf": "Completeness is NOT automatic in infinite dimensions; this course stays finite-dimensional."}[c])
    elif op == "basis":
        b = st.radio("Basis", ["std", "had"], format_func=lambda s: "Standard {e0, e1}" if s == "std" else "Hadamard {|+>, |->}", horizontal=True, key=k("lab_b"))
        vs = [[1, 0], [0, 1]] if b == "std" else [[S2, S2], [S2, -S2]]
        psi = cx.vec([S2, 1j * S2])
        coords = [cx.inner_terms(bv, psi)["value"] for bv in vs]
        st.write(f"psi = (1, i)/sqrt(2). Coordinates c_k = <b_k|psi> = ({', '.join(cx.fmt(c, 5) for c in coords)}); sum of |c_k|^2 = {sum(abs(c) ** 2 for c in coords):.4f}. (Measurement meaning arrives in Arc 3.)")


# ---------------------------------------------------------------- M4
def lab_dirac(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op in ("ket", "bra"):
        v = cx.vec(KETS[_sel(k, "Ket |psi>", ["(1, i)", "(1, 2)", "(i, 1)"], _a(stage, "v", "(1, i)"), "lab_v")])
        st.write(f"|psi> as a column: {cx.fmt_vec(v)}^T.   " + (f"<psi| = conjugate transpose = row {cx.fmt_vec(cx.bra(v))} (simple transpose would leave the i's unchanged: wrong)." if op == "bra" else "A ket is a named vector, conventionally a column."))
    elif op == "bracket":
        pn, sn = _a(stage, "phi", "(1, i)"), _a(stage, "psi", "(i, 1)")
        phi, psi = cx.vec(KETS[pn]), cx.vec(KETS[sn])
        r = cx.inner_terms(phi, psi)
        st.write(f"<phi|psi> with phi = {pn}, psi = {sn}: bra of phi = {cx.fmt_vec(r['conj_u'])}; terms {', '.join(cx.fmt(t) for t in r['terms'])}; scalar {cx.fmt(r['value'])}.")
    elif op == "outer":
        o = st.radio("Order", ["inner", "outer"], format_func=lambda s: "<phi|psi> (bra then ket)" if s == "inner" else "|psi><phi| (ket then bra)", horizontal=True, key=k("lab_o"))
        pn, sn = _a(stage, "phi", "(1, i)"), _a(stage, "psi", "(i, 1)")
        phi, psi = cx.vec(KETS[pn]), cx.vec(KETS[sn])
        if o == "inner":
            st.write(f"phi = {pn}, psi = {sn}.  Scalar <phi|psi>: {cx.fmt(cx.inner_terms(phi, psi)['value'])}")
        else:
            M = cx.outer(psi, phi)
            st.table(_tab(M))
            st.write(f"phi = {pn}, psi = {sn}.  A 2x2 matrix: (2x1)(1x2).")
    elif op == "reading":
        e = st.radio("Expression", ["<psi|psi>", "|psi><psi|", "<phi|A|psi>"], key=k("lab_e"))
        st.write({"<psi|psi>": "(1x2)(2x1) = 1x1: a SCALAR.", "|psi><psi|": "(2x1)(1x2) = 2x2: a MATRIX.", "<phi|A|psi>": "(1x2)(2x2)(2x1) = 1x1: a SCALAR (a sandwich; operator mechanics come later)."}[e])


# ---------------------------------------------------------------- M5
def lab_basis(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "recap":
        c = st.radio("Candidate", ["A", "B", "C"], format_func=lambda x: {"A": "A: e0, e1", "B": "B: (1,1), (1,-1)", "C": "C: (1,0), (1,1)"}[x], horizontal=True, key=k("lab_c"))
        vs = {"A": [[1, 0], [0, 1]], "B": [[1, 1], [1, -1]], "C": [[1, 0], [1, 1]]}[c]
        G = [[cx.inner_terms(a, b)["value"] for b in vs] for a in vs]
        _heat(k, "lab_heat", G, "Gram matrix (colour = |entry|, text = exact entry; diagonal outlined)", diag=True, mod=True)
        st.table(_tab(G))
        st.write(f"det = {cx.det2(vs[0], vs[1]).real:g} ({'independent: a basis' if abs(cx.det2(vs[0], vs[1])) > 1e-9 else 'dependent'}); Gram matrix above: " + ("identity, orthonormal basis." if all(abs(G[i][j] - (i == j)) < 1e-9 for i in range(2) for j in range(2)) else "not the identity, so not orthonormal."))
    elif op in ("coords", "convert"):
        v = cx.vec(_cv(_a(stage, "v", [[1, 0], [0, 0]])))
        vlabel = cx.fmt_vec(v)
        mode = st.radio("Operation", ["coords", "evolve"], format_func=lambda m: "Basis change: c_new = U-dagger v_old (same vector, new description)" if m == "coords" else "Physical evolution: v' = U v (the state changes)", key=k("lab_m"))
        U = _m(H)
        if mode == "coords":
            c = qm.to_basis(U, v)
            rec = qm.matvec(U, c)
            st.write(f"U = H. c_new = U-dagger v_old = {cx.fmt_vec(c)}.  Reconstruction U c_new = {cx.fmt_vec(rec)} = v_old: the vector did NOT change; its coordinates did.  (v_old = {vlabel}.)")
        else:
            w = qm.matvec(U, v)
            st.write(f"v' = U v = {cx.fmt_vec(w)} (from v = {vlabel}): in a FIXED basis the state itself changed. Same matrix, different question.")
    elif op == "unitary":
        n = _sel(k, "Matrix", ["H (Hadamard)", "S = diag(1,i)", "D = diag(1,2)"], "H (Hadamard)", "lab_u")
        M = _m(MATS[n])
        UdU = qm.matmul(qm.dagger(M), M)
        _heat(k, "lab_heat", UdU, "U-dagger U (colour = |entry|; the identity has 1 on the outlined diagonal and 0 elsewhere)", diag=True, mod=True)
        st.table(_tab(UdU))
        st.write("U-dagger U shown above: " + ("identity, so U is UNITARY." if qm.is_unitary(M) else "not the identity, so U is NOT unitary."))
    elif op == "invariance":
        U = _m(H)
        a, b = [1, 1j], [1, -1]
        ua, ub = qm.matvec(U, a), qm.matvec(U, b)
        st.write(f"u = (1, i), w = (1, -1), U = H.  <u|w> = {cx.fmt(cx.inner_terms(a, b)['value'])};  <Uu|Uw> = {cx.fmt(cx.inner_terms(ua, ub)['value'])}: equal for a unitary U.")


# ---------------------------------------------------------------- M6 / M8
def lab_tensor(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "dims":
        n = st.select_slider("Number of qubits n", [1, 2, 3, 4], value=2, key=k("lab_n"))
        st.write(f"Dimension = 2^{n} = {2 ** n} (dimensions MULTIPLY, they do not add). Basis labels: " + ", ".join(f"|{qm.basis_label(i, n)}>" for i in range(min(2 ** n, 8))) + (" ..." if 2 ** n > 8 else ""))
    elif op == "labels":
        c = st.columns(2)
        a = c[0].radio("Left factor (q1)", ["0", "1"], horizontal=True, key=k("lab_a"))
        b = c[1].radio("Right factor (q0)", ["0", "1"], horizontal=True, key=k("lab_b"))
        idx = int(a) * 2 + int(b)
        st.write(f"|{a}> (x) |{b}> = |{a}{b}>, zero-based index {idx} in the order |00>, |01>, |10>, |11>. The leftmost printed bit is the high-order qubit q1.")
    elif op == "kron":
        names = ["(1, 2)", "(i, 1)", "(1, i)"]
        c = st.columns(2)
        u = cx.vec(KETS[c[0].selectbox("u", names, index=names.index(_a(stage, "u", "(1, 2)")), key=k("lab_u"))])
        v = cx.vec(KETS[c[1].selectbox("v", names, index=names.index(_a(stage, "v", "(i, 1)")), key=k("lab_v"))])
        w = qm.kron_vec(u, v)
        _amp_bars(k, "lab_fig", w, 2, "u (x) v by register basis state")
        st.write(f"u (x) v = (u0 v0, u0 v1, u1 v0, u1 v1) = {cx.fmt_vec(w)}.  ||u||^2 = {cx.norm_sq(u):g}, ||v||^2 = {cx.norm_sq(v):g}, ||u (x) v||^2 = {cx.norm_sq(w):g} = product {cx.norm_sq(u) * cx.norm_sq(v):g}.  Unnormalized factors give an unnormalized composite.")
    elif op == "super":
        pos = st.radio("Register position of the superposition", ["right", "left"], index=["right", "left"].index(_a(stage, "pos", "right")), format_func=lambda p: "q0 (right factor): |0> (x) (|0> + i|1>)/sqrt2" if p == "right" else "q1 (left factor): (|0> + i|1>)/sqrt2 (x) |0>", horizontal=True, key=k("lab_p"))
        sup, z = [S2, 1j * S2], [1, 0]
        w = qm.kron_vec(z, sup) if pos == "right" else qm.kron_vec(sup, z)
        _amp_bars(k, "lab_fig", w, 2, "Register vector")
        st.write(f"Vector in the order |00>,|01>,|10>,|11>: {cx.fmt_vec(w)}.  Nonzero indices: {[i for i, x in enumerate(w) if abs(x) > 1e-12]}.")
    elif op == "order":
        orders = _a(stage, "orders", ["01", "10"])                                     # exploration factor orders (may use more qubits than the assessed pair)
        o = st.radio("Factor order", orders, format_func=lambda s: " (x) ".join(f"|{ch}>" for ch in s), horizontal=True, key=k("lab_o"))
        w = [1]
        for ch in o:
            w = qm.kron_vec(w, [1 - int(ch), int(ch)]) if len(w) > 1 else [1 - int(ch), int(ch)]
        st.write(f"Label |{o}>, vector {cx.fmt_vec(w)}, index {[i for i, x in enumerate(w) if abs(x) > 1e-12][0]}. Reversing the factors puts the amplitude in a different slot; the spaces are not silently swapped.")
    elif op == "preview":
        st.write("Preview only: (|00> + |11>)/sqrt(2) = (1, 0, 0, 1)/sqrt(2) is a vector in the composite space of two qubits that is NOT assumed to be a single product of two one-qubit vectors. Separability and entanglement come later.")


def lab_register(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    FAC = {"0": ([1, 0], "|0>"), "1": ([0, 1], "|1>"), "+": ([S2, S2], "|+>"), "-": ([S2, -S2], "|->")}
    reg = _a(stage, "reg", "0+1")                                                      # exploration register, factors for q(n-1) ... q0 (may differ from the assessed |0>, |+>, |1>)
    facs = [FAC[c] for c in reg]
    n = len(facs)
    if op in ("factors", "assemble", "validate"):
        w, steps = facs[0][0], []
        for (v_, nm) in facs[1:]:
            w = qm.kron_vec(w, v_)
            steps.append(f"after multiplying by {nm}: {cx.fmt_vec(w)}")
        names = ", ".join(f"q{n - 1 - i} = {nm} = {cx.fmt_vec(v_)}" for i, (v_, nm) in enumerate(facs))
        st.write(f"Order |{' '.join('q' + str(n - 1 - i) for i in range(n))}>: {names}.")
        _amp_bars(k, "lab_fig", w, n, f"Assembled {n}-qubit register |{' '.join('q' + str(n - 1 - i) for i in range(n))}>")
        st.write("Kronecker steps, left to right: " + "; ".join(steps) + ".")
        st.write("Nonzero entries: " + ", ".join(f"index {i} = |{qm.basis_label(i, n)}> amplitude {x.real:.4f}" for i, x in enumerate(w) if abs(x) > 1e-12) + f".  Norm^2 = {cx.norm_sq(w):.4f}; dimension {len(w)} = 2^{n}.")
    elif op == "debug":
        (f0, n0), (fp, n1), (f1, n2) = facs
        rev = qm.kron_vec(qm.kron_vec(f1, fp), f0)
        tgt = qm.kron_vec(qm.kron_vec(f0, fp), f1)
        idx = lambda vec: [i for i, x in enumerate(vec) if abs(x) > 1e-12]
        lab_ = lambda ix: ", ".join(f"|{qm.basis_label(i, 3)}>" for i in ix)
        st.write(f"Reversed factors {n2} (x) {n1} (x) {n0} give nonzero indices {idx(rev)} ({lab_(idx(rev))}), not the target {lab_(idx(tgt))} (indices {idx(tgt)}).")
        miss = [round(abs(z) * math.sqrt(len(idx(tgt)))) for z in tgt]
        st.write(f"The unnormalized vector {tuple(miss)} has norm^2 {cx.norm_sq(miss):g}: scale ALL entries by 1/sqrt({cx.norm_sq(miss):g}).")


# ---------------------------------------------------------------- M7
def lab_trace(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op in ("diag", "shape"):
        mats = _a(stage, "mats", ["A = [[1,2],[3,4]]", "B = diag(1,-2,4)", "rectangular 2x3"])
        n = _sel(k, "Matrix", mats, mats[0], "lab_m")
        M = _m(MATS[n])
        _heat(k, "lab_heat", M, "Matrix entries (main diagonal outlined)", diag=True)
        st.table(_tab(M))
        if len(M) != len(M[0]):
            st.error(f"Trace undefined: the matrix is {len(M)}x{len(M[0])}, not square. The trace is only defined for square matrices.")
        else:
            st.write("Diagonal entries: " + ", ".join(cx.fmt(M[i][i]) for i in range(len(M))) + f"; trace = {cx.fmt(cx.trace(M))}.")
    elif op == "projector":
        psi = cx.vec(_cv(_a(stage, "psi", [[S2, 0], [0, S2]])))
        P = cx.outer(psi, psi)
        st.write("Projector P = |psi><psi| built from the lab vector:")
        st.table(_tab(P))
        st.write(f"P = |psi><psi| for psi = {cx.fmt_vec(psi)}: trace = {cx.fmt(cx.trace(P))}; Hermitian: {cx.is_hermitian(P)}; idempotent: {cx.is_idempotent(P)}.")
    elif op == "props":
        A, B, C = _a(stage, "ABC", [[[0, 0], [0, 1]], [[0, 0], [1, 0]], [[0, 1], [0, 0]]])
        A2, B2 = _a(stage, "rect", [[[1, 0, 0], [0, 1, 0]], [[1, 0], [0, 2], [0, 0]]])
        AB, BA = cx.matmul(_m(A), _m(B)), cx.matmul(_m(B), _m(A))
        st.write(f"Lab matrices (the lab's own example, not the matrices of the task): A' = {A}, B' = {B}, C' = {C}; rectangular pair A2' = {A2} (2x3), B2' = {B2} (3x2).")
        st.write(f"Square case: Tr(A'B') = {cx.fmt(cx.trace(AB))}, Tr(B'A') = {cx.fmt(cx.trace(BA))}.")
        P, Q = cx.matmul(_m(A2), _m(B2)), cx.matmul(_m(B2), _m(A2))
        st.write(f"Rectangular pair: A2' is 2x3, B2' is 3x2. A2' B2' is {len(P)}x{len(P[0])}, trace {cx.fmt(cx.trace(P))}; B2' A2' is {len(Q)}x{len(Q[0])}, trace {cx.fmt(cx.trace(Q))}: equal although the matrices differ in size.")
        t1 = cx.trace(cx.matmul(cx.matmul(_m(A), _m(B)), _m(C)))
        t2 = cx.trace(cx.matmul(cx.matmul(_m(A), _m(C)), _m(B)))
        st.write(f"Cyclic permutations are allowed, arbitrary reordering is not: Tr(A'B'C') = {cx.fmt(t1)} but Tr(A'C'B') = {cx.fmt(t2)}.  Also Tr(A'B') differs from Tr(A')Tr(B') in general.  (Ordinary trace only; partial trace is deferred.)")
    elif op == "invariance":
        n = _sel(k, "Unitary preset", ["H (Hadamard)", "S = diag(1,i)"], "H (Hadamard)", "lab_u")
        U = _m(MATS[n])
        A = _m([[1, 2], [3, 4]])
        Ap = qm.matmul(qm.matmul(qm.dagger(U), A), U)
        st.write(f"A = [[1,2],[3,4]], trace {cx.fmt(cx.trace(A))}.  A' = U-dagger A U has trace {cx.fmt(cx.trace(Ap))}: unchanged.")
        st.table(_tab(Ap))
    elif op == "validity":
        n = st.radio("Matrix", ["P", "A", "B"], format_func=lambda s: {"P": "P = (1/2)[[1,1],[1,1]]", "A": "A = [[1,2],[0,0]]", "B": "B = diag(2,-1)"}[s], horizontal=True, key=k("lab_x"))
        M = {"P": [[.5, .5], [.5, .5]], "A": [[1, 2], [0, 0]], "B": [[2, 0], [0, -1]]}[n]
        M = _m(M)
        ev = [round(float(x), 6) for x in np.linalg.eigvalsh(np.array(M))] if cx.is_hermitian(M) else None
        st.write(f"trace = {cx.fmt(cx.trace(M))}; Hermitian: {cx.is_hermitian(M)}; eigenvalues: {ev if ev is not None else 'not defined as real for a non-Hermitian matrix'}.  Trace 1 alone is not enough: Hermiticity and positive semidefiniteness are separate conditions.")


LABS = {"vspace": lab_vspace, "hilbert": lab_hilbert, "dirac": lab_dirac, "basis": lab_basis, "tensor": lab_tensor, "register": lab_register, "trace": lab_trace}
