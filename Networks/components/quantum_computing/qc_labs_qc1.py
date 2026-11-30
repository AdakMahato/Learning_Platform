"""Exploration labs for QC1 (complex plane, Euler/phase, vectors, span/basis, inner product, outer product, normalization).
Each lab is `lab(stage, k)`; `stage['interaction']['lab_args']` selects the variant. All numbers come from qc_cplx / qc_amplitudes so the
figure, the trace and the gates share one model. Labs never write evidence and never repair input."""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st

from components.quantum_computing.qc_figures import show as qf_show

from components.quantum_computing import qc_amplitudes as qa
from components.quantum_computing import qc_cplx as cx
from components.quantum_computing import qc_figures as qf
from components.quantum_computing import qc_inputs

S2 = 1 / math.sqrt(2)
VECS = {"(1, 2)": [1, 2], "(3, -1)": [3, -1], "(1, i)": [1, 1j], "(i, 1)": [1j, 1], "(1, -i)": [1, -1j], "(i, -1)": [1j, -1], "(3, 4)": [3, 4], "(2, 1)": [2, 1],
        "(1+i, 2i)": [1 + 1j, 2j], "(1+i, 1-i)": [1 + 1j, 1 - 1j], "(1, 0)": [1, 0], "(0, 1)": [0, 1], "(1, 1)/sqrt(2)": [S2, S2], "(1, i)/sqrt(2)": [S2, 1j * S2],
        "(1, 2, 3)": [1, 2, 3], "(0, 0)": [0, 0], "(1e-12, 0)": [1e-12, 0], "(1+i, 1-i) / 2": [(1 + 1j) / 2, (1 - 1j) / 2], "(1, 2i)": [1, 2j], "(1, 2)/sqrt(5)": [1 / math.sqrt(5), 2 / math.sqrt(5)], "(3, 4)/5": [0.6, 0.8], "(3, 4i)/5": [0.6, 0.8j]}
SCALARS = {"2": 2, "-1": -1, "i": 1j, "2-i": 2 - 1j, "1+i": 1 + 1j, "-2i": -2j}
CPLX = {"1+i": 1 + 1j, "2-i": 2 - 1j, "i": 1j, "3": 3, "-1+2i": -1 + 2j, "2i": 2j, "3+4i": 3 + 4j}


def _a(stage, key, default):
    """Per-stage lab default from the stage's `lab_args` (so an exploration lab can start from an example that differs from the assessed instance)."""
    return stage["interaction"]["lab_args"].get(key, default)


def _pick(k, label, names, default=None, name="v"):
    return st.selectbox(label, names, index=names.index(default) if default in names else 0, key=k(name))


def _vp(k, label, names, default, name):
    return cx.vec(VECS[_pick(k, label, names, default, name)])


def _bars(k, name, labels, values, title, yaxis="Value"):
    fig = go.Figure(go.Bar(x=labels, y=values, marker_color="#4C78A8"))
    fig.update_layout(title=title, yaxis_title=yaxis, height=260, margin=dict(l=10, r=10, t=40, b=10))
    qf_show(fig, key=k(name))


def _z_sliders(k, tag, default=(1.0, 1.0)):
    c = st.columns(2)
    a = c[0].slider(f"{tag}: real part a", -3.0, 3.0, float(default[0]), 0.5, key=k(tag + "_a"))
    b = c[1].slider(f"{tag}: imaginary part b", -3.0, 3.0, float(default[1]), 0.5, key=k(tag + "_b"))
    return complex(a, b)


def _mat_table(m, rl="row", cl="col"):
    return {f"{cl} {j + 1}": [cx.fmt(m[i][j]) for i in range(len(m))] for j in range(len(m[0]))}


# ---------------------------------------------------------------- M1
def lab_complex_plane(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "point":
        z = _z_sliders(k, "z", (2.0, 1.0))
        s = qa.summarise(z)
        quad = "on an axis" if (z.real == 0 or z.imag == 0) else ("I" if z.real > 0 and z.imag > 0 else "II" if z.real < 0 < z.imag else "III" if z.real < 0 and z.imag < 0 else "IV")
        qf_show(qf.phasor_fig({"z": z}, "z = a + ib as the point (a, b)"), key=k("lab_fig"))
        st.write(f"z = {cx.fmt(z)} = ({z.real:g}) + ({z.imag:g})i corresponds to the coordinates ({z.real:g}, {z.imag:g}); quadrant: {quad}.  Remember i^2 = -1: i is not a real number.")
    elif op == "add":
        a, b = _z_sliders(k, "z1", (2.0, 1.0)), _z_sliders(k, "z2", (-1.0, 2.0))
        qf_show(qf.sum_fig(a, b, title="Complex addition: z1 then z2, head to tail", names=("z1", "z2", "z1+z2")), key=k("lab_fig"))
        st.write(f"({cx.fmt(a)}) + ({cx.fmt(b)}): real {a.real:g} + {b.real:g} = {(a + b).real:g}; imaginary {a.imag:g} + {b.imag:g} = {(a + b).imag:g}; result {cx.fmt(a + b)}.")
    elif op == "mul":
        names = list(CPLX)
        c = st.columns(2)
        a = CPLX[c[0].selectbox("First factor", names, index=names.index(_a(stage, "m1", "1+i")), key=k("lab_m1"))]
        b = CPLX[c[1].selectbox("Second factor", names, index=names.index(_a(stage, "m2", "2-i")), key=k("lab_m2"))]
        f = cx.foil(a, b)
        t = f["terms"]
        st.write(f"({cx.fmt(a)})({cx.fmt(b)}): ac = {t['ac'] + 0.0:g};  ad i = {t['ad_i'] + 0.0:g}i;  bc i = {t['bc_i'] + 0.0:g}i;  bd i^2 = {t['bd_i2'] + 0.0:g} x (-1) = {-t['bd_i2'] + 0.0:g}.")
        st.write(f"Real part ac - bd = {f['real']:g}; imaginary part ad + bc = {f['imag']:g}; product {cx.fmt(f['value'])}.")
        qf_show(qf.phasor_fig({"first": a, "second": b, "product": f["value"]}, "Factors and product"), key=k("lab_fig"))
    elif op == "conj":
        z = _z_sliders(k, "z", (3.0, 2.0))
        show = st.toggle("Show the conjugate z* = a - ib", value=True, key=k("lab_conj"))
        s = qa.summarise(z)
        amps = {"z": z, **({"z*": z.conjugate()} if show else {})}
        qf_show(qf.phasor_fig(amps, "Conjugation reflects z across the real axis"), key=k("lab_fig"))
        st.write(f"z = {cx.fmt(z)};  z* = {cx.fmt(z.conjugate())};  z z* = {cx.fmt(z * z.conjugate())} = |z|^2 = {s.modulus_sq:g};  |z| = sqrt(a^2 + b^2) = {s.modulus:.6g}.  |z| and |z|^2 are different numbers.")
    elif op == "arg":
        c = st.columns(2)
        r = c[0].slider("Modulus r", 0.5, 3.0, 2.0, 0.5, key=k("lab_r"))
        deg = c[1].select_slider("Angle (degrees, principal interval (-180, 180])", list(range(-165, 181, 15)), value=60, key=k("lab_deg"))
        z = complex(r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)))
        s = qa.summarise(z)
        qf_show(qf.phasor_fig({"z": z}, "Argument: angle from the positive real axis"), key=k("lab_fig"))
        st.write(f"z = {cx.fmt(z, 4)};  arg z = {s.phase:.6g} rad = {s.phase_deg:.6g} degrees.  Adding 2*pi gives the same point, so the principal argument is the one in (-pi, pi].")


# ---------------------------------------------------------------- M2
def lab_euler(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "rotate":
        th = st.slider("Angle theta (radians)", -2 * math.pi, 2 * math.pi, float(_a(stage, "th", math.pi / 3)), 0.05, key=k("lab_th"))
        z = complex(math.cos(th), math.sin(th))
        qf_show(qf.phasor_fig({"e^(i theta)": z}, "e^(i theta) = cos(theta) + i sin(theta)"), key=k("lab_fig"))
        st.write(f"theta = {th:.4f} rad = {math.degrees(th):.2f} degrees:  x = cos theta = {z.real:.6f},  y = sin theta = {z.imag:.6f},  radius = {abs(z):.6f}.")
    elif op == "standard":
        table = {"0": (0.0, "1", "0"), "pi/2": (math.pi / 2, "0", "1"), "pi": (math.pi, "-1", "0"), "3pi/2": (3 * math.pi / 2, "0", "-1"), "2pi": (2 * math.pi, "1", "0"),
                 "pi/3": (math.pi / 3, "1/2", "sqrt(3)/2")}
        n = st.selectbox("Angle", list(table), index=list(table).index(_a(stage, "std", "pi/3")), key=k("lab_std"))
        th, ex, ey = table[n]
        z = complex(math.cos(th), math.sin(th))
        st.write(f"theta = {n}: exact e^(i theta) = {ex} + {ey} i;  decimals ({z.real:.6f}, {z.imag:.6f}).  Exact values are not rounded decimals.")
        qf_show(qf.phasor_fig({"e^(i theta)": z}, f"theta = {n}"), key=k("lab_fig"))
    elif op == "diff":
        c = st.columns(2)
        d1 = c[0].select_slider("Phase 1 (degrees)", list(range(0, 361, 30)), value=0, key=k("lab_d1"))
        d2 = c[1].select_slider("Phase 2 (degrees)", list(range(0, 361, 30)), value=120, key=k("lab_d2"))
        z1, z2 = qa.from_polar(1, math.radians(d1)), qa.from_polar(1, math.radians(d2))
        qf_show(qf.sum_fig(z1, z2, title="Two unit phasors added head to tail (the length depends only on their phase difference)", names=("p1", "p2", "sum")), key=k("lab_fig"))
        st.write(f"Angular difference = {d2 - d1} degrees;  resultant length |z1 + z2| = {abs(z1 + z2):.4f}  (2 when aligned, 0 when opposite).")
    elif op == "ops":
        states_ = {"(|0> + |1>)/sqrt(2)": [S2, S2], "0.6|0> + 0.8|1>": [0.6, 0.8]}
        dflt = _a(stage, "psi", [S2, S2])
        dname = next((n_ for n_, v_ in states_.items() if abs(v_[0] - dflt[0]) < 1e-12 and abs(v_[1] - dflt[1]) < 1e-12), "(|0> + |1>)/sqrt(2)")
        sname = st.selectbox("State |psi>", list(states_), index=list(states_).index(dname), key=k("lab_state"))
        a0, a1 = states_[sname]
        op2 = st.radio(f"Phase operation on |psi> = {sname}", ["global", "relative"], format_func=lambda o: "Common phase e^(i pi/3) on BOTH components" if o == "global" else "Phase e^(i pi/3) on the SECOND component only", key=k("lab_ops"))
        psi = [a0 + 0j, a1 + 0j]
        out = cx.phase_all(psi, math.pi / 3) if op2 == "global" else cx.phase_one(psi, 1, math.pi / 3)
        st.write(f"Before: {cx.fmt_vec(psi)};  after: {cx.fmt_vec(out)}.  Z probabilities after: ({abs(out[0]) ** 2:.4f}, {abs(out[1]) ** 2:.4f}).  Relative phase (second relative to first): {math.degrees(qa.summarise(out[1] / out[0]).phase):.1f} degrees.")
        qf_show(qf.phasor_fig({"component 0": out[0], "component 1": out[1]}, "Component phasors after the operation"), key=k("lab_fig"))
        st.caption("Common phase: the two arrows rotate together (same relative angle). One-component phase: the angle between the arrows changes. Z probabilities are the same in both cases.")


# ---------------------------------------------------------------- M3
def lab_vec(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    names2 = [n for n, v in VECS.items() if len(v) == 2 and n not in ("(0, 0)", "(1e-12, 0)")]
    if op == "coords":
        n = st.selectbox("Dimension n", [2, 3, 4], key=k("lab_n"))
        vals = [st.slider(f"Coordinate {i + 1}", -3, 3, [1, 2, -1, 0][i], 1, key=k(f"lab_x{i}")) for i in range(n)]
        st.write(f"v = ({', '.join(str(x) for x in vals)}) is an ORDERED list of {n} numbers: a vector in a {n}-dimensional space. (1, 2) and (2, 1) are different vectors. Complex vectors have complex coordinates; a complex vector in C^{n} has real dimension {2 * n}.")
    elif op == "add":
        names = names2 + ["(1, 2, 3)"]
        u, v = _vp(k, "Vector u", names, _a(stage, "u", "(1, 2)"), "lab_u"), _vp(k, "Vector v", names, _a(stage, "v", "(3, -1)"), "lab_v")
        try:
            w = cx.add(u, v)
            st.markdown(f"**u + v = {cx.fmt_vec(w)}** (dimension {len(w)}). Added component by component.")
        except ValueError as e:
            st.error(f"Refused: {e}. Only vectors of the same dimension can be added.")
    elif op == "scale":
        v, c = _vp(k, "Vector v", names2, _a(stage, "v", "(1, i)"), "lab_v"), SCALARS[_pick(k, "Scalar c", list(SCALARS), _a(stage, "c", "2-i"), "lab_c")]
        w = cx.scale(c, v)
        st.write("Component by component: " + "; ".join(f"({cx.fmt(c)})({cx.fmt(x)}) = {cx.fmt(y)}" for x, y in zip(v, w)) + f".  Result {cx.fmt_vec(w)}, dimension {len(w)} unchanged.")
    elif op == "norm":
        v = _vp(k, "Vector v", names2, _a(stage, "v", "(1, i)"), "lab_v")
        st.write("Squared magnitudes: " + ", ".join(f"|{cx.fmt(x)}|^2 = {abs(x) ** 2:g}" for x in v) + f"; their sum is {cx.norm_sq(v):g}, so the norm is sqrt({cx.norm_sq(v):g}) = {cx.norm(v):.6g}.")
    elif op == "build":
        c = st.columns(2)
        a = c[0].slider("Coefficient of e1", -3.0, 3.0, float(_a(stage, "a", 2.0)), 1.0, key=k("lab_ca"))
        b = c[1].slider("Coefficient of e2", -3.0, 3.0, float(_a(stage, "b", -1.0)), 1.0, key=k("lab_cb"))
        sg = "+" if b >= 0 else "-"
        st.write(f"{a:g} e1 {sg} {abs(b):g} e2 = {a:g}(1, 0) {sg} {abs(b):g}(0, 1) = ({a:g}, {b:g}).")
        qf_show(qf.sum_fig(complex(a, 0), complex(0, b), title="A real 2D vector built from a e1 and b e2", names=("a e1", "b e2", "v"), real_plane=True), key=k("lab_fig"))
        st.caption("Drawn in the plane only to show the construction of a REAL 2D vector: the first arrow is a e1 and the second b e2. A complex vector is not drawn on a real plane.")


# ---------------------------------------------------------------- M4
def lab_span(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "combo":
        c = st.columns(2)
        a = c[0].slider("Coefficient a of b1 = (1, 1)", -3.0, 3.0, 1.0, 0.5, key=k("lab_a"))
        b = c[1].slider("Coefficient b of b2 = (1, -1)", -3.0, 3.0, 1.0, 0.5, key=k("lab_b"))
        v = (a + b, a - b)
        st.write(f"a b1 + b b2 = {a:g}(1, 1) + {b:g}(1, -1) = ({v[0]:g}, {v[1]:g}).")
        qf_show(qf.sum_fig(complex(a, a), complex(b, -b), title="Linear combination a b1 + b b2 in the real plane", names=("a b1", "b b2", "v"), real_plane=True), key=k("lab_fig"))
    elif op == "span":
        ip = _a(stage, "ind_pair", [[1, 0], [0, 1]])                                   # exploration pairs (may differ from the assessed pairs)
        cp = _a(stage, "col_pair", [[1, 0], [2, 0]])
        mode = st.radio("Pair of arrows", ["independent", "collinear", "custom"], format_func=lambda m: {"independent": f"b1 = ({ip[0][0]}, {ip[0][1]}), b2 = ({ip[1][0]}, {ip[1][1]}): independent", "collinear": f"b1 = ({cp[0][0]}, {cp[0][1]}), b2 = ({cp[1][0]}, {cp[1][1]}): collinear", "custom": "Choose both arrows yourself"}[m], horizontal=True, key=k("lab_mode"))
        if mode == "custom":
            c = st.columns(4)
            b1 = (c[0].slider("b1 x", -2.0, 2.0, 1.0, 0.5, key=k("lab_b1x")), c[1].slider("b1 y", -2.0, 2.0, 1.0, 0.5, key=k("lab_b1y")))
            b2 = (c[2].slider("b2 x", -2.0, 2.0, -1.0, 0.5, key=k("lab_b2x")), c[3].slider("b2 y", -2.0, 2.0, 1.0, 0.5, key=k("lab_b2y")))
        else:
            b1, b2 = (tuple(ip[0]), tuple(ip[1])) if mode == "independent" else (tuple(cp[0]), tuple(cp[1]))
        d = cx.det2(b1, b2)
        zero = all(abs(t) < 1e-12 for t in (*b1, *b2))
        kind = "origin" if zero else ("plane" if abs(d) > 1e-12 else "line")
        st.write(f"det[{b1}, {b2}] = {d.real:g}.  " + {"plane": "Nonzero: the arrows are independent and their combinations reach the whole plane R^2.", "line": "Zero: the arrows are collinear, so every combination lies on one line through the origin.", "origin": "Both arrows are the zero vector: only the origin is reachable."}[kind])
        grid = [i * 0.5 for i in range(-6, 7)]
        pts = [(a_ * b1[0] + c_ * b2[0], a_ * b1[1] + c_ * b2[1]) for a_ in grid for c_ in grid]
        fig = go.Figure()
        fig.add_scatter(x=[p_[0] for p_ in pts], y=[p_[1] for p_ in pts], mode="markers", marker=dict(size=5, color="rgba(76,120,168,0.45)"), name="a b1 + b b2 for a, b in [-3, 3] (step 0.5)")
        for n, vv, col in (("b1", b1, "#4C78A8"), ("b2", b2, "#E45756")):
            fig.add_scatter(x=[0, vv[0]], y=[0, vv[1]], mode="lines+markers", line=dict(width=4, color=col), name=n)
        fig.update_layout(title=f"Reachable combinations: {kind}", xaxis=dict(range=[-6, 6], title="x", domain=[0.25, 0.75]), yaxis=dict(range=[-6, 6], title="y", scaleanchor="x"), height=340, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.25))
        qf_show(fig, key=k("lab_fig"))
        st.caption("Each dot is one choice of coefficients (a, b). Independent arrows fill the plane; collinear arrows put every dot on one line.")
    elif op == "solve":
        t = st.selectbox("Target (x, y)", ["(3, 1)", "(4, 2)", "(2, 0)", "(5, 1)"], index=["(3, 1)", "(4, 2)", "(2, 0)", "(5, 1)"].index(_a(stage, "t", "(3, 1)")), key=k("lab_t"))
        target = {"(3, 1)": (3, 1), "(4, 2)": (4, 2), "(2, 0)": (2, 0), "(5, 1)": (5, 1)}[t]
        a, b = cx.solve_basis_2d((1, 1), (1, -1), target)
        st.write(f"Basis b1 = (1, 1), b2 = (1, -1).  Solve a + b = {target[0]}, a - b = {target[1]}:  add: 2a = {target[0] + target[1]} so a = {a.real:g};  then b = {b.real:g}.  Check: {a.real:g}(1,1) + {b.real:g}(1,-1) = ({a.real + b.real:g}, {a.real - b.real:g}).")
    elif op == "indep":
        pairs = _a(stage, "pairs", {"A": [[1, 1], [1, -1]], "B": [[1, 2], [2, 4]]})        # exploration pairs (may differ from the assessed pairs)
        pair = st.radio("Pair", list(pairs), format_func=lambda p: f"{p}: ({pairs[p][0][0]}, {pairs[p][0][1]}), ({pairs[p][1][0]}, {pairs[p][1][1]})", horizontal=True, key=k("lab_p"))
        v1, v2 = tuple(pairs[pair][0]), tuple(pairs[pair][1])
        d = cx.det2(v1, v2)
        st.write(f"det = {d.real:g}.  " + ("Nonzero: linearly independent; the pair is a basis of R^2." if abs(d) > 1e-12 else "Zero: dependent; the second vector is 2 x the first, so the pair spans only a line."))
    elif op == "basis":
        basis = st.radio("Basis", ["std", "diag"], format_func=lambda b: "Standard {(1,0), (0,1)}" if b == "std" else "Diagonal {(1,1), (1,-1)}", horizontal=True, key=k("lab_bs"))
        vec_ = (3, 1)
        if basis == "std":
            st.write("The SAME geometric vector (3, 1) has coordinates (3, 1) in the standard basis.")
        else:
            a, b = cx.solve_basis_2d((1, 1), (1, -1), vec_)
            st.write(f"The SAME geometric vector has coordinates ({a.real:g}, {b.real:g}) in the diagonal basis: {a.real:g}(1,1) + {b.real:g}(1,-1) = (3, 1). Coordinates depend on the basis; the vector does not.")


# ---------------------------------------------------------------- M5
def lab_inner(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    names = [n for n, v in VECS.items() if len(v) == 2 and n not in ("(0, 0)", "(1e-12, 0)")]
    if op in ("terms", "orth"):
        u, v = _vp(k, "Vector u (conjugated)", names, _a(stage, "u", "(1, i)"), "lab_u"), _vp(k, "Vector v", names, _a(stage, "v", "(1, 2)" if op == "terms" else "(1, -i)"), "lab_v")
        r = cx.inner_terms(u, v)
        st.write("conj(u) = " + cx.fmt_vec(r["conj_u"]) + ";  terms conj(u_i) v_i: " + "; ".join(cx.fmt(t) for t in r["terms"]) + f";  <u|v> = {cx.fmt(r['value'])}.")
        st.write("Status: " + ("ORTHOGONAL (inner product 0)." if abs(r["value"]) < 1e-9 else f"not orthogonal (|<u|v>| = {abs(r['value']):.4g})."))
        rv = cx.inner_terms(v, u)["value"]
        st.caption(f"Reverse order: <v|u> = {cx.fmt(rv)}, the complex conjugate of <u|v>.")
    elif op == "norm":
        u = _vp(k, "Vector u", names, _a(stage, "u", "(1, i)"), "lab_u")
        r = cx.inner_terms(u, u)
        st.write(f"<u|u> = {' + '.join(cx.fmt(t) for t in r['terms'])} = {cx.fmt(r['value'])} (real, nonnegative);  ||u|| = sqrt({cx.fmt(r['value'])}) = {cx.norm(u):.6g}.")
    elif op == "proj":
        ref = _vp(k, "Normalized reference direction", ["(1, 1)/sqrt(2)", "(1, i)/sqrt(2)", "(1, 0)"], "(1, 1)/sqrt(2)", "lab_ref")
        u = _vp(k, "Vector u", names, "(1, 2)", "lab_u")
        c = cx.inner_terms(ref, u)["value"]
        proj = cx.scale(c, ref)
        st.write(f"Overlap <ref|u> = {cx.fmt(c)}; |overlap| = {abs(c):.4g} (alignment); projection coefficient times ref = {cx.fmt_vec(proj)}.  Valid because ||ref|| = {cx.norm(ref):.4g} (nonzero, normalized).")


# ---------------------------------------------------------------- M6
def lab_outer(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    names = [n for n, v in VECS.items() if len(v) in (2, 3) and n not in ("(1e-12, 0)", "(0, 0)")]
    if op == "shape":
        c = st.columns(2)
        n = c[0].selectbox("Ket dimension n", [2, 3, 4], index=[2, 3, 4].index(_a(stage, "n", 2)), key=k("lab_n"))
        m = c[1].selectbox("Bra dimension m", [2, 3, 4], index=[2, 3, 4].index(_a(stage, "m", 3)), key=k("lab_m"))
        st.write(f"|u> is {n}x1 and <v| is 1x{m}: |u><v| is ({n}x1)(1x{m}) = {n}x{m}. A ket times a ket would be ({n}x1)({m}x1): undefined for these shapes (inner dimensions 1 and {m} must match: {'they do' if m == 1 else 'they do not'}).")
    elif op in ("entries", "compare"):
        u, v = _vp(k, "Ket u", names[:12], _a(stage, "u", "(1, i)"), "lab_u"), _vp(k, "Bra v (conjugated)", names[:12], _a(stage, "v", "(2, 1)"), "lab_v")
        if len(u) != len(v):
            st.error("Pick vectors of the same dimension for a square matrix, or see the shape lab for rectangles.")
            return
        M = cx.outer(u, v)
        st.table(_mat_table(M))
        st.write("Entry (i, j) = u_i conj(v_j):  " + ";  ".join(f"({i + 1},{j + 1}): {cx.fmt(u[i])} x {cx.fmt(v[j].conjugate())} = {cx.fmt(M[i][j])}" for i in range(len(u)) for j in range(len(v))))
        if op == "compare":
            st.write(f"Inner product <u|v> = {cx.fmt(cx.inner_terms(u, v)['value'])} (a scalar) versus outer product |u><v| (a {len(u)}x{len(v)} matrix).")
    elif op == "worked":
        un = _a(stage, "u", "(1, 1)/sqrt(2)")
        u = cx.vec(VECS[un])
        M = cx.outer(u, u)
        st.table(_mat_table(M))
        if un == "(1, 1)/sqrt(2)":
            st.write("|+><+| = (1/sqrt 2)(1/sqrt 2) [[1,1],[1,1]] = (1/2)[[1,1],[1,1]]; each entry is the product of two components.")
        else:
            st.write(f"u = {un}: entry (i, j) of |u><u| is u_i conj(u_j), the product of a component and a conjugated component.")
    elif op == "proj":
        norm_ = st.toggle("Normalize u first", key=k("lab_nm"))
        uname = _a(stage, "norm", "(1, i)/sqrt(2)") if norm_ else _a(stage, "raw", "(1, i)")
        u = cx.vec(VECS[uname])
        P = cx.outer(u, u)
        st.write(f"u = {uname}.  P = |u><u| =")
        st.table(_mat_table(P))
        st.write(f"P^dagger = P? {cx.is_hermitian(P)};  P^2 = P? {cx.is_idempotent(P)};  trace = {cx.fmt(cx.trace(P))}.  " + ("P^2 = P: a projector." if cx.is_idempotent(P) else f"P^2 = {cx.fmt(cx.matmul(P, P)[0][0] / P[0][0])} times P: Hermitian but NOT a projector."))


# ---------------------------------------------------------------- M7
def lab_norm(stage, k):
    op = stage["interaction"]["lab_args"]["op"]
    if op == "bra":
        names = ["(1+i, 2i)", "(1, i)", "(i, -1)"]
        v = _vp(k, "Ket", names, _a(stage, "v", "(1+i, 2i)"), "lab_v")
        tr = st.toggle("Show only the transpose (no conjugation)", key=k("lab_tr"))
        st.write(f"Ket (column): {cx.fmt_vec(v)}^T.  " + (f"Transpose only: row {cx.fmt_vec(v)} - this is NOT the bra." if tr else f"Bra = conjugate transpose: row {cx.fmt_vec(cx.bra(v))}."))
    elif op == "normalize":
        v = _vp(k, "Vector", ["(1, i)", "(1+i, 1-i)", "(3, 4)"], _a(stage, "v", "(1, i)"), "lab_v")
        n = cx.norm(v)
        st.write(f"||v|| = sqrt({cx.norm_sq(v):g}) = {n:.6g};  normalization factor 1/||v|| = {1 / n:.6g}.")
        if st.button("Apply normalization", key=k("lab_apply")):
            st.session_state[k("lab_done")] = cx.normalize(v)
        done = st.session_state.get(k("lab_done"))
        if done:
            st.write(f"Normalized: {cx.fmt_vec(done['vector'])}; new norm {cx.norm(done['vector']):.6g}.")
    elif op == "invalid":
        v = _vp(k, "Test vector", ["(0, 0)", "(1e-12, 0)", "(1, i)", "(1, 0)"], "(0, 0)", "lab_v")
        status = cx.classify_for_normalization(v)
        msg = {"zero": "ZERO vector: cannot be normalized (norm 0).", "near_zero": f"NEAR-ZERO: norm below the declared safety threshold {cx.SAFE_NORM:g}; refused for numerical stability, not because it is mathematically impossible.",
               "normalized": "Already normalized (norm 1).", "repairable": f"Nonzero, norm {cx.norm(v):.4g}: repairable by dividing by the norm."}[status]
        st.write(msg)
    elif op == "phase":
        which = stage["interaction"]["lab_args"].get("which", "global")
        psi = cx.vec(VECS[_a(stage, "psi", "(1, i)/sqrt(2)" if which == "global" else "(1, 1)/sqrt(2)")])
        deg = st.select_slider("Phase (degrees)", [0, 45, 90, 135, 180, 270], value=_a(stage, "deg", 90 if which == "global" else 180), key=k("lab_ph"))
        out = cx.phase_all(psi, math.radians(deg)) if which == "global" else cx.phase_one(psi, 1, math.radians(deg))
        st.write(f"Before {cx.fmt_vec(psi)}  ->  after {cx.fmt_vec(out)}.  Norm {cx.norm(out):.4f}; component probabilities ({abs(out[0]) ** 2:.4f}, {abs(out[1]) ** 2:.4f}).")
        rel = qa.summarise(out[1] / out[0]).phase_deg
        st.write(f"Relative phase (component 1 relative to 0): {rel:.1f} degrees.")
        qf_show(qf.phasor_fig({"component 0": out[0], "component 1": out[1]}, "Component phasors"), key=k("lab_fig"))


LABS = {"complex_plane": lab_complex_plane, "euler": lab_euler, "vec": lab_vec, "span": lab_span, "inner": lab_inner, "outer": lab_outer, "norm": lab_norm}
