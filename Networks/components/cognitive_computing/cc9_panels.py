"""Arc 9 stage panels (Streamlit): the interactive instrument shown above each evidence gate. Every number on screen comes from `cc9_model`; widgets are namespaced by the stage
instance (`ctx.k`). A panel shows the stage's GIVENS and an instrument whose default setting is a NEARBY case, not the gate's own case, so the instrument teaches the method without
handing over the answer; the worked solution for the gate case is revealed only after the gate passes."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import cc9_model as M
from components.cognitive_computing import cc9_scenarios as S
from components.cognitive_computing.cc916_figs import bars, graph, heat, lines, stacked
from components.cognitive_computing.cc916_runtime import fmt_num as f4, table

_POS = {"O": (0.0, 1.0), "F": (1.0, 1.0), "A": (2.0, 1.6), "T": (2.0, 0.4), "M": (0.0, 0.2)}
_SESSION_GUESS = "cc9_guess_pct"


def _fmt(v: float, n: int = 6) -> str:
    return f"{v:.{n}f}"


def _net_graph(ctx, net: M.Net, name: str, **kw) -> None:
    pos = {n: _POS.get(n, (i, 0.0)) for i, n in enumerate(net.order)}
    if net.name == "NET-COL":
        pos = {"F": (0.0, 1.0), "M": (2.0, 1.0), "A": (1.0, 0.0)}
    ctx.chart(graph(net.order, net.edges(), f"{net.name}: arrows give each table's parents", positions=pos, labels={n: f"{n}" for n in net.order}, **kw), name)


def _cpt_table(net: M.Net) -> list[dict]:
    out = []
    for n in net.order:
        for key in sorted(net.cpt[n], reverse=True):
            cond = ", ".join(f"{p}={k}" for p, k in zip(net.parents[n], key)) or "(no parents)"
            out.append({"table": f"P({n}=1 | {cond})" if net.parents[n] else f"P({n}=1)", "value": net.cpt[n][key], "meaning": net.meaning.get(n, "")})
    return out


# =============================================================================== Mission 1 / 4: the two-hypothesis Bayes calculator =============================================
def bayes_givens(prior=S.PRIOR, sens=S.SENS, fpr=S.FPR) -> str:
    return f"**Givens (BAYES-A).** Faults occur in {prior:.0%} of hours; a faulty hour raises the alarm {sens:.0%} of the time; a healthy hour raises it {fpr:.0%} of the time."


def experiment_bayes(ctx, prior=0.05, sens=0.90, fpr=0.20, *, odds=False, silence=False, title="Experiment: try a nearby case") -> dict | None:
    st.markdown(f"##### {title}")
    c = st.columns(3)
    p = c[0].slider("Prior P(F)", 0.001, 0.5, prior, 0.001, key=ctx.k("e_prior"), format="%.3f")
    se = c[1].slider("Sensitivity P(A|F)", 0.5, 0.999, sens, 0.001, key=ctx.k("e_sens"), format="%.3f")
    fp = c[2].slider("False-alarm rate P(A|not F)", 0.001, 0.5, fpr, 0.001, key=ctx.k("e_fpr"), format="%.3f")
    for nm, v in (("e_prior", p), ("e_sens", se), ("e_fpr", fp)):
        ctx._seen(nm, v)
    alarm = True
    if silence:
        alarm = ctx.radio("e_alarm", "Reading", ["alarm", "silence"]) == "alarm"
    try:
        r = M.bayes(p, se, fp, alarm)
    except M.EvidenceImpossible as e:
        st.warning(str(e))
        return None
    table([{"step": "joint with fault  J1 = prior x P(reading | F)", "value": r["j1"]}, {"step": "joint without fault  J0 = (1 - prior) x P(reading | not F)", "value": r["j0"]},
           {"step": "evidence probability  J1 + J0", "value": r["evidence"]}, {"step": "posterior  J1 / (J1 + J0)", "value": r["posterior"]}])
    if odds:
        st.caption(f"Odds form: prior odds {r['prior_odds']:.4f} x likelihood ratio {r['lr']:.4f} = posterior odds {r['prior_odds'] * r['lr']:.4f}.")
    ctx.chart(stacked(["joint"], {"fault story J1": [r["j1"]], "healthy story J0": [r["j0"]]}, f"Posterior = J1 share = {r['posterior']:.4f}", "probability mass", height=200), "bayes_bars")
    return r


def v_prior_guess(ctx) -> None:
    st.markdown(bayes_givens())
    st.caption("A grid of 10 000 station-hours is shown unlit. Guess first; the counts light up after you lock your guess. The guess is not graded - it is compared with your own computed answer later.")
    locked = st.session_state.get(_SESSION_GUESS)
    g = ctx.slider("guess", "Out of alarms like this one, what percent are real faults?", 0, 100, 50, 1, disabled=locked is not None, format="%d %%")
    if locked is None:
        if ctx.button("lock", "Lock my guess"):
            st.session_state[_SESSION_GUESS] = g
            st.rerun()
        return
    st.success(f"Guess locked: {locked} %.")
    r = M.natural_frequencies(10_000, S.PRIOR, S.SENS, S.FPR)
    table([{"population": "faulty hours", "count": r["faulty"]}, {"population": "healthy hours", "count": r["healthy"]}, {"population": "alarms in faulty hours", "count": r["alarm_faulty"]},
           {"population": "alarms in healthy hours", "count": r["alarm_healthy"]}])
    z = [[1 if (i * 100 + j) < r["faulty"] else 0 for j in range(100)] for i in range(100)]
    ctx.chart(heat(z, list(range(100)), list(range(100)), "10 000 station-hours (lit = fault; the first 200 cells)", fmt=".0f", height=260), "grid")


def v_roles(ctx) -> None:
    st.markdown("**Define by example.** The four quantities of every Bayesian update, with the station's own phrases:")
    table([{"role": "prior", "meaning": "belief before looking at this alarm", "symbol": "P(F)"}, {"role": "likelihood", "meaning": "how likely this alarm is under each story", "symbol": "P(A|F) and P(A|not F)"},
           {"role": "evidence probability", "meaning": "the chance of any alarm: it mixes both stories", "symbol": "P(A)"}, {"role": "posterior", "meaning": "belief after the alarm", "symbol": "P(F|A)"}])
    st.caption("The vertical bar reads 'given'. P(A|F) and P(F|A) are different questions with different answers.")


def v_counts(ctx) -> None:
    st.markdown(bayes_givens())
    n = ctx.radio("n", "Number of station-hours", [1_000, 10_000], index=1)
    st.markdown(f"Natural-frequency tree for **N = {n:,}** (fill in the blanks on paper or in the calculator):")
    st.code(f"N = {n:,}\n ├─ faulty hours  = N x P(F)            = ?\n │   └─ alarms among faulty = faulty x P(A|F)    = ?\n └─ healthy hours = N - faulty          = ?\n     └─ alarms among healthy = healthy x P(A|not F) = ?\ntotal alarms = sum of the two alarm counts", language="text")


def v_posterior_from_counts(ctx) -> None:
    r = M.natural_frequencies(10_000, S.PRIOR, S.SENS, S.FPR)
    st.markdown(bayes_givens())
    table([{"population": "alarms among faulty hours", "count": r["alarm_faulty"]}, {"population": "alarms among healthy hours", "count": r["alarm_healthy"]}])
    guess = st.session_state.get(_SESSION_GUESS)
    st.caption(f"Your locked guess from the opener: {guess} %." if guess is not None else "You did not lock a guess in the opener - compute first, compare later.")
    ctx.radio("format", "Show answers as", ["fraction", "percent"])


def v_bayes_rule(ctx) -> None:
    st.markdown(bayes_givens())
    st.latex(r"P(F\mid A)=\frac{P(A\mid F)P(F)}{P(A\mid F)P(F)+P(A\mid \neg F)P(\neg F)}=\frac{J_1}{J_1+J_0}")
    experiment_bayes(ctx)


def v_prior_sweep(ctx) -> None:
    st.markdown(bayes_givens())
    pr = ctx.slider("prior", "Prior P(F)", 0.01, 0.20, 0.02, 0.01)
    xs = [x / 100 for x in range(1, 21)]
    ys = [M.bayes(x, S.SENS, S.FPR)["posterior"] for x in xs]
    ctx.chart(lines({"posterior": (xs, ys)}, "Posterior against prior (sensitivity 0.95, false-alarm 0.10 fixed)", "prior P(F)", "posterior P(F|A)", markers=[(pr, M.bayes(pr, S.SENS, S.FPR)["posterior"], f"prior {pr:.2f}")]), "sweep")
    st.caption(f"At prior {pr:.2f} the posterior is {M.bayes(pr, S.SENS, S.FPR)['posterior']:.4f}. Record your prediction for prior 0.10 before reading it off.")


def v_sensor_compare(ctx) -> None:
    st.markdown("Two proposals: **raise sensitivity** or **cut the false-alarm rate**. Compare them at prior 0.02.")
    se = ctx.slider("sens", "Sensitivity", 0.80, 0.999, 0.95, 0.001, format="%.3f")
    fp = ctx.slider("fpr", "False-alarm rate", 0.01, 0.20, 0.10, 0.005, format="%.3f")
    r = M.bayes(S.PRIOR, se, fp)
    ctx.chart(bars(["posterior", "likelihood ratio / 100"], [r["posterior"], r["lr"] / 100], f"Posterior {r['posterior']:.4f}; likelihood ratio {r['lr']:.2f}", "value"), "compare")


def v_triage_note(ctx) -> None:
    st.markdown(bayes_givens())
    st.markdown("**Template.** *With P(F)=?, P(A|F)=? and P(A|not F)=?, an alarm gives P(F|A)=?; limitation: ?*")
    r = M.bayes(S.PRIOR, S.SENS, S.FPR)
    ctx.chart(bars(["prior", "alarm rate if faulty", "alarm rate if healthy"], [S.PRIOR, S.SENS, S.FPR], "The three numbers a note must carry", "probability"), "triple")


def v_rule_new_prior(ctx) -> None:
    st.markdown("A new base rate, the same sensor: **prior 0.05, sensitivity 0.95, false-alarm 0.10**. Use the five-line pattern: givens -> products -> sum -> quotient -> interpretation.")
    experiment_bayes(ctx, prior=0.10, sens=0.95, fpr=0.10)


def v_total_probability(ctx) -> None:
    pr = ctx.slider("prior", "Prior P(F)", 0.0, 1.0, 0.25, 0.05)
    xs = [i / 20 for i in range(21)]
    ys = [x * S.SENS + (1 - x) * S.FPR for x in xs]
    ctx.chart(lines({"P(A)": (xs, ys)}, "Evidence probability P(A) against the prior", "prior P(F)", "P(A)", markers=[(pr, pr * S.SENS + (1 - pr) * S.FPR, f"P(A)={pr * S.SENS + (1 - pr) * S.FPR:.4f}")]), "pa")
    st.caption("P(A) = P(A|F)P(F) + P(A|not F)P(not F): the alarm may come from either story. It is the denominator of Bayes' rule.")


def v_odds_form(ctx) -> None:
    p = ctx.slider("prior", "Prior", 0.001, 0.5, 0.10, 0.001, format="%.3f")
    lr = ctx.slider("lr", "Likelihood ratio P(A|F) / P(A|not F)", 1.0, 50.0, 4.0, 0.5)
    r = M.odds_update(p, lr)
    table([{"step": "prior odds p/(1-p)", "value": p / (1 - p)}, {"step": "x likelihood ratio", "value": lr}, {"step": "posterior odds", "value": r["posterior_odds"]}, {"step": "probability odds/(1+odds)", "value": r["posterior"]}])


def v_no_alarm(ctx) -> None:
    st.markdown("The sensor *reported* silence. Use the complementary likelihoods P(not A | F) = 1 - sensitivity and P(not A | not F) = 1 - false-alarm rate.")
    experiment_bayes(ctx, prior=0.05, sens=0.90, fpr=0.20, silence=True)


def v_sequential(ctx) -> None:
    k = ctx.slider("k", "Number of consecutive alarms (assumed independent given the fault state)", 0, 4, 1, 1)
    seq = M.sequential_posterior(0.05, 0.90, 0.20, k)
    ctx.chart(lines({"posterior": (list(range(k + 1)), seq)}, "Nearby case: prior 0.05, sensitivity 0.90, false-alarm 0.20", "alarms seen", "posterior"), "seq")
    st.caption("Each alarm multiplies the odds by the same likelihood ratio - an assumption that Mission 6 tests.")


def v_boundaries(ctx) -> None:
    scen = {"sens = fpr (uninformative alarm)": (0.05, 0.5, 0.5), "fpr = 0 (alarm only when faulty)": (0.05, 0.9, 0.0), "prior = 0": (0.0, 0.9, 0.1), "prior = 1": (1.0, 0.9, 0.1),
            "both likelihoods 0": (0.05, 0.0, 0.0)}
    pick = ctx.radio("scen", "Boundary scenario", list(scen), index=0, horizontal=False)
    pr, se, fp = scen[pick]
    try:
        r = M.bayes(pr, se, fp)
        st.success(f"posterior = {r['posterior']:.4f} (prior {pr}, sens {se}, fpr {fp})")
    except M.EvidenceImpossible as e:
        st.warning(f"No posterior exists: {e}. The page shows no number rather than 0/0.")


def v_prior_range(ctx) -> None:
    lo, hi = st.slider("Prior interval", 0.005, 0.10, (0.01, 0.03), 0.005, key=ctx.k("range"), format="%.3f")
    ctx._seen("range", (lo, hi))
    xs = [x / 200 for x in range(1, 21)]
    ys = [M.bayes(x, S.SENS, S.FPR)["posterior"] for x in xs]
    pl, ph = M.bayes(lo, S.SENS, S.FPR)["posterior"], M.bayes(hi, S.SENS, S.FPR)["posterior"]
    ctx.chart(lines({"posterior": (xs, ys)}, f"Prior in [{lo:.3f}, {hi:.3f}] gives posterior in [{pl:.4f}, {ph:.4f}]", "prior", "posterior", markers=[(lo, pl, "low"), (hi, ph, "high")]), "range")


def v_station9(ctx) -> None:
    st.markdown("**Station 9 givens:** P(F) = 0.125 (derived later from its network), P(A|F) = 0.90, P(A|not F) = 0.15.")
    if ctx.checkbox("compare", "Show Station 7 alongside"):
        table([{"station": "Station 7", "prior": S.PRIOR, "sens": S.SENS, "fpr": S.FPR, "posterior": M.bayes(S.PRIOR, S.SENS, S.FPR)["posterior"]}])
    experiment_bayes(ctx, prior=0.10, sens=0.80, fpr=0.20, title="Experiment: another station")


# =============================================================================== Mission 2 / 3 / 6 / 7 / 8: the graph lab =========================================================
def v_report_to_graph(ctx) -> None:
    st.markdown("**Shift report.**")
    for line in S.REPORT:
        st.markdown(f"- {line}")
    opts = [f"{u} → {v}" for u in "OFAT" for v in "OFAT" if u != v]
    sel = ctx.multiselect("prop", "Propose arrows (ungraded)", opts)
    edges = [tuple(x.split(" → ")) for x in sel]
    if ctx.button("ref", "Show the reference graph") or st.session_state.get(ctx.k("shown")):
        st.session_state[ctx.k("shown")] = True
        ref = S.NET1.edges()
        ctx.chart(graph("OFAT", edges, "Yours (solid) over the reference (dashed)", positions=_POS, dashed=ref), "ref")
        extra, missing = sorted(set(edges) - set(ref)), sorted(set(ref) - set(edges))
        st.caption(f"Arrows only in your proposal: {extra or 'none'}; arrows only in the reference: {missing or 'none'}.")
    else:
        ctx.chart(graph("OFAT", edges, "Your proposal", positions=_POS), "prop")


def v_variables(ctx) -> None:
    n = ctx.slider("n", "Number of binary variables", 1, 6, 4, 1)
    st.caption("A variable is a named question with two answers (1 = yes, 0 = no).")
    table([{"variable": k, "question": v} for k, v in S.NET1.meaning.items()])
    st.caption(f"{n} binary variables have 2^{n} assignments.")


def v_parents(ctx) -> None:
    _net_graph(ctx, S.NET1, "g")
    node = ctx.select("focus", "Highlight a node and its incoming arrows", list(S.NET1.order))
    st.caption(f"Incoming arrows of {node}: {[u for u, v in S.NET1.edges() if v == node] or 'none'} (this is a reading aid; write the parent sets in the gate).")


def v_acyclic(ctx) -> None:
    pick = ctx.radio("g", "Candidate graph", list(S.GRAPHS))
    ctx.chart(graph("OFAT", S.GRAPHS[pick], f"{pick}: {S.GRAPHS[pick]}", positions=_POS), "g")
    sel = ctx.multiselect("own", "Try your own edge set", [f"{u} → {v}" for u in "OFAT" for v in "OFAT" if u != v])
    if sel:
        cyc = M.find_cycle("OFAT", [tuple(x.split(" → ")) for x in sel])
        st.info("acyclic" if cyc is None else f"cycle among {cyc}")


def v_topo_order(ctx) -> None:
    edges = [("O", "F"), ("F", "A"), ("F", "T"), ("A", "R"), ("T", "R")]
    nodes = "OFATR"
    res = M.topological_order(nodes, edges)
    k = ctx.slider("step", "Kahn step", 0, len(res["trace"]), 0, 1)
    st.markdown("Practice graph (a five-variable extension): O→F, F→A, F→T, A→R, T→R. Kahn's rule: emit a node with no remaining parents; ties go to the smallest name.")
    for i, s in enumerate(res["trace"][:k]):
        st.markdown(f"step {i + 1}: available {s['available']} → emit **{s['emit']}**")
    ctx.chart(graph(list(nodes), edges, "Practice graph", positions={"O": (0, 1), "F": (1, 1), "A": (2, 1.6), "T": (2, 0.4), "R": (3, 1)}), "kahn")


def v_arrow_meaning(ctx) -> None:
    st.markdown("An arrow F→A means **A's table is conditioned on F**. Evidence still flows both ways: posteriors run against the arrows.")
    r = M.bayes(S.PRIOR, S.SENS, S.FPR)
    table([{"given in the model": "P(A|F)", "value": S.SENS}, {"computed by Bayes' rule": "P(F|A)", "value": r["posterior"]}])


def v_graph_builder(ctx) -> None:
    st.markdown("Add directed edges from the shift report. Each addition is validated; an edge that closes a cycle is refused.")
    key = ctx.k("edges")
    edges = st.session_state.setdefault(key, [])
    c = st.columns(3)
    u = c[0].selectbox("from", list("OFAT"), key=ctx.k("u"))
    v = c[1].selectbox("to", list("OFAT"), index=1, key=ctx.k("v"))
    if c[2].button("Add edge", key=ctx.k("add")):
        if u == v:
            st.warning("An edge needs two different variables.")
        elif (u, v) in edges:
            st.warning("That edge is already present.")
        else:
            cyc = M.find_cycle("OFAT", edges + [(u, v)])
            if cyc:
                st.warning(f"Refused: {u}→{v} would create a cycle among {cyc}.")
            else:
                edges.append((u, v))
                ctx._seen("edges", tuple(edges))
    for e in list(edges):
        if st.button(f"Remove {e[0]}→{e[1]}", key=ctx.k(f"rm_{e[0]}{e[1]}")):
            edges.remove(e)
            st.rerun()
    order = M.topological_order("OFAT", edges)["order"]
    factors = "".join(f"P({n}|{','.join(p for p, c2 in edges if c2 == n)})" if any(c2 == n for _, c2 in edges) else f"P({n})" for n in order)
    ctx.chart(graph("OFAT", edges, "Your graph", positions=_POS), "g")
    st.caption(f"Factorisation shape: {factors}")


def v_structure_signoff(ctx) -> None:
    sel = ctx.multiselect("e", "Edges of the graph you are signing off (try several graphs)", [f"{u} → {v}" for u in "OFAT" for v in "OFAT" if u != v], default=["O → F", "F → A", "F → T"])
    edges = [tuple(x.split(" → ")) for x in sel]
    k = {n: sum(1 for _, c in edges if c == n) for n in "OFAT"}
    st.caption("Free parameters = sum over nodes of 2^(number of parents): " + " + ".join(f"2^{k[n]}" for n in "OFAT") + f" = {sum(2 ** k[n] for n in 'OFAT')}; the full joint needs 2^4 - 1 = 15.")


def v_joint_table(ctx) -> None:
    st.markdown(bayes_givens())
    st.markdown("Each cell is a **product of a prior and a likelihood row**: P(F, A) = P(F) x P(A | F).")
    show = ctx.checkbox("totals", "Show row/column totals")
    st.code("            A=1        A=0\nF=1   P(F=1)x?   P(F=1)x?\nF=0   P(F=0)x?   P(F=0)x?" + ("\n(totals appear when the four cells are known)" if show else ""), language="text")


def _joint_cells() -> dict:
    return {(1, 1): S.PRIOR * S.SENS, (1, 0): S.PRIOR * (1 - S.SENS), (0, 1): (1 - S.PRIOR) * S.FPR, (0, 0): (1 - S.PRIOR) * (1 - S.FPR)}


def v_marginals(ctx) -> None:
    c = _joint_cells()
    table([{"": "F=1", "A=1": c[(1, 1)], "A=0": c[(1, 0)]}, {"": "F=0", "A=1": c[(0, 1)], "A=0": c[(0, 0)]}])
    ctx.radio("hl", "Highlight", ["none", "A=1 column", "F=1 row", "A=0 column"])
    st.caption("A marginal adds the cells of the variable that is not of interest.")


def v_conditionals(ctx) -> None:
    c = _joint_cells()
    table([{"": "F=1", "A=1": c[(1, 1)], "A=0": c[(1, 0)]}, {"": "F=0", "A=1": c[(0, 1)], "A=0": c[(0, 0)]}])
    d = ctx.radio("div", "Divide by", ["A=1 column total", "F=1 row total"])
    tot = c[(1, 1)] + c[(0, 1)] if d.startswith("A") else c[(1, 1)] + c[(1, 0)]
    st.caption(f"Dividing P(F=1, A=1) = {c[(1, 1)]:.3f} by the chosen total {tot:.3f} gives {c[(1, 1)] / tot:.6f}.")


def v_cpt_anatomy(ctx) -> None:
    table(_cpt_table(S.NET1)[:3])
    st.caption("A binary node stores only P(X=1 | parent values); the complement is implied.")


def v_cpt_validate(ctx) -> None:
    table([{"table": k, "P(X=1)": a, "P(X=0)": b} for k, (a, b) in S.TABLES.items()])
    c = st.columns(2)
    a = c[0].number_input("Try a row: P(X=1)", value=0.5, step=0.05, key=ctx.k("a"))
    b = c[1].number_input("P(X=0)", value=0.5, step=0.05, key=ctx.k("b"))
    ctx._seen("a", a)
    r = M.cpt_row_valid(a, b)
    st.info(f"valid: {r['valid']} (reason: {r['reason']}; excess = sum - 1 = {r['excess']:.4g})")


def v_build_a(ctx) -> None:
    st.markdown("*When the pump is faulty the alarm sounds 19 times in 20; when it is healthy it sounds about once in ten hours.*")
    a = ctx.number("f1", "P(A=1 | F=1)", 0.0, 1.0, 0.5, 0.01)
    b = ctx.number("f0", "P(A=1 | F=0)", 0.0, 1.0, 0.5, 0.01)
    table([{"row": "F=1", "P(A=1)": a, "P(A=0)": 1 - a}, {"row": "F=0", "P(A=1)": b, "P(A=0)": 1 - b}])


def v_build_net1(ctx) -> None:
    st.markdown("\n".join(f"- {t}" for t in S.REPORT))
    names = ["P(O=1)", "P(F=1|O=1)", "P(F=1|O=0)", "P(A=1|F=1)", "P(A=1|F=0)", "P(T=1|F=1)", "P(T=1|F=0)"]
    cols = st.columns(4)
    vals = [cols[i % 4].number_input(n, 0.0, 1.0, 0.5, 0.01, key=ctx.k(f"c{i}")) for i, n in enumerate(names)]
    ctx._seen("c0", vals[0])
    if ctx.button("validate", "Validate"):
        bad = [n for n, v in zip(names, vals) if not 0 <= v <= 1]
        st.success("All seven rows are valid probabilities; free parameters: 7.") if not bad else st.warning(f"Out of range: {bad}")


def v_factorise(ctx) -> None:
    cols = st.columns(4)
    a = {n: cols[i].radio(n, [0, 1], horizontal=True, key=ctx.k(f"a{n}")) for i, n in enumerate("OFAT")}
    ctx._seen("asg", tuple(a.values()))
    net = S.NET1
    st.markdown("Product ladder (each factor read from a labelled CPT row):")
    steps = []
    p = 1.0
    for n in net.order:
        key = tuple(a[q] for q in net.parents[n])
        p1 = net.cpt[n][key]
        f = p1 if a[n] else 1 - p1
        p *= f
        steps.append({"factor": f"P({n}={a[n]}" + (f" | {','.join(f'{q}={a[q]}' for q in net.parents[n])}" if net.parents[n] else "") + ")", "value": f})
    table(steps)
    st.caption(f"Joint = {p:.6f}. The 16 joints sum to {sum(M.joint(net, x) for x in M.assignments(net)):.6f}.")


def v_three_patterns(ctx) -> None:
    pat = ctx.radio("pat", "Pattern", ["fork", "chain", "collider"])
    obs = ctx.radio("obs", "Middle / child node", ["unobserved", "observed"])
    if pat == "collider":
        net, a, b, given = S.NET_COL, "F", "M", (["A"] if obs == "observed" else [])
        if obs == "observed":
            st.caption("Observed = A=1: explaining away, F and M become dependent.")
        dev = _dev_given(net, a, b, given)
    else:
        net, a, b = (S.NET1, "A", "T") if pat == "fork" else (S.NET1, "O", "A")
        given = ["F"] if obs == "observed" else []
        dev = M.dependence_deviation(net, a, b, given)
    st.markdown(f"**{pat.capitalize()}** - largest |P({a},{b}|·) - P({a}|·)P({b}|·)| with {'given ' + ','.join(given) if given else 'nothing given'}: **{dev:.6f}** ({'independent' if dev < 1e-9 else 'dependent'}).")
    _net_graph(ctx, net, "p")


def _dev_given(net, a, b, given) -> float:
    if not given:
        return M.dependence_deviation(net, a, b, [])
    worst = 0.0
    g = {given[0]: 1}
    _, pg = M.prob_of(net, {}, g)
    for av in (0, 1):
        for bv in (0, 1):
            pab = M.prob_of(net, {a: av, b: bv}, g)[0] / pg
            pa = M.prob_of(net, {a: av}, g)[0] / pg
            pb = M.prob_of(net, {b: bv}, g)[0] / pg
            worst = max(worst, abs(pab - pa * pb))
    return worst


def v_defect_cards(ctx) -> None:
    st.markdown("Four cards. Mark each **broken** or **sound** from the card alone, before any tool shows diagnostics.")
    for k, v in S.CARDS.items():
        st.markdown(f"- **{k}**: {'a network card showing ' + v if k != 'C4' else 'a valid network drawn with an unusual edge direction'}")


def v_fix_cycle(ctx) -> None:
    edges = [("O", "F"), ("F", "A"), ("A", "F"), ("F", "T")]
    gone = ctx.multiselect("rm", "Remove edges", [f"{u} → {v}" for u, v in edges])
    keep = [e for e in edges if f"{e[0]} → {e[1]}" not in gone]
    cyc = M.find_cycle("OFAT", keep)
    st.info("acyclic - topological order " + ", ".join(M.topological_order("OFAT", keep)["order"]) if cyc is None else f"cycle among {cyc}")
    ctx.chart(graph("OFAT", keep, "Card C1 after your edits", positions=_POS), "g")


def v_fix_row(ctx) -> None:
    st.markdown("Card C2: P(F=1|O=1) = 0.90 **and** P(F=0|O=1) = 0.20.")
    mode = ctx.radio("mode", "Repair", ["renormalise", "re-source from the report"])
    a, b = 0.90, 0.20
    s = a + b
    if mode == "renormalise":
        st.info(f"Divide by the sum {s:.2f}: ({a / s:.6f}, {b / s:.6f}) - a stop-gap, not truth.")
    else:
        st.info("Return to the source report for the intended pair, e.g. (0.90, 0.10).")


def v_reverse_edge(ctx) -> None:
    d = ctx.radio("dir", "Model direction", ["F → A", "A → F"])
    c = _joint_cells()
    if d == "F → A":
        table([{"table": "P(F=1)", "value": S.PRIOR}, {"table": "P(A=1|F=1)", "value": S.SENS}, {"table": "P(A=1|F=0)", "value": S.FPR}])
    else:
        pa = c[(1, 1)] + c[(0, 1)]
        table([{"table": "P(A=1)", "value": pa}, {"table": "P(F=1|A=1)", "value": c[(1, 1)] / pa}, {"table": "P(F=1|A=0)", "value": c[(1, 0)] / (1 - pa)}])
    table([{"cell": f"F={f},A={a}", "joint": v} for (f, a), v in sorted(c.items(), reverse=True)])
    st.caption("Same four joint cells under either direction: the arrow is a modelling convenience.")


def v_critique_matrix(ctx) -> None:
    table([{"defect": d, "audit that finds it": "?"} for d in ["cycle in the graph", "row sums to 1.2", "a negative entry", "an overconfident zero", "evidence with probability zero", "an edge drawn in the reverse direction"]])
    ctx.checkbox("cmp", "Compare with my Mission 7 opener verdicts")
    st.caption("C4 (a reversed edge) is a valid network: it needs the equivalence check, not a repair.")


def v_model_check(ctx) -> None:
    name = ctx.select("net", "Network to audit", ["NET-1", "NET-DEP", "NET-S9"])
    if ctx.button("run", "Run audit"):
        a = M.audit(S.NETS[name])
        table([{"check": k, "result": str(v)} for k, v in a.items()])


def v_assumptions(ctx) -> None:
    st.markdown("Which assumptions does the report *actually rely on*? Each can be tested or is a stated choice:")
    table([{"assumption": "binary variables", "how it can fail": "a variable has three states"}, {"assumption": "A and T conditionally independent given F", "how it can fail": "a shared cause or an A→T edge"},
           {"assumption": "evidence recorded exactly", "how it can fail": "mis-logged or missing readings"}, {"assumption": "costs illustrative", "how it can fail": "real costs differ"}])


# =============================================================================== Mission 5 / 6 / 7 / 8: the inference lab ========================================================
def _state_select(ctx, name: str, var: str, default: str = "unobserved") -> int | None:
    v = ctx.radio(f"ev_{name}", f"{var} ({S.NET1.meaning.get(var, var)})", ["unobserved", "0", "1"], index=["unobserved", "0", "1"].index(default))
    return None if v == "unobserved" else int(v)


def explorer(ctx, default_net: str = "NET-S9", evidence_vars: str = "OAT", default_ev: dict | None = None, *, nets=("NET-S9", "NET-1", "NET-DEP"), show_rows: bool = True,
             query: str = "F", title: str = "Experiment: query a network") -> tuple[M.Net, dict]:
    st.markdown(f"##### {title}")
    name = ctx.select("net", "Network", list(nets), index=list(nets).index(default_net))
    net = S.NETS[name]
    ev: dict = {}
    cols = st.columns(max(len(evidence_vars), 1))
    for i, v in enumerate(evidence_vars):
        d = str((default_ev or {}).get(v, "unobserved"))
        val = cols[i].radio(f"{v} = ", ["unobserved", "0", "1"], index=["unobserved", "0", "1"].index(d), key=ctx.k(f"ev_{v}"), horizontal=True)
        ctx._seen(f"ev_{v}", val)
        if val != "unobserved":
            ev[v] = int(val)
    try:
        p = M.posterior(net, query, ev)
        pe = M.evidence_probability(net, ev)
        st.markdown(f"**P({query}=1 | {ev if ev else 'no evidence'}) = {p:.6f}**   (evidence probability {pe:.6f}; prior {M.marginal(net, query):.6f})")
    except M.EvidenceImpossible:
        st.warning("Impossible evidence: it has probability 0 under this network, so there is no posterior.")
        return net, ev
    if show_rows:
        rs = [r for r in M.rows(net, ev) if r["consistent"]]
        table([{"world (" + "".join(net.order) + ")": r["label"], "joint": r["joint"], "share of evidence": r["joint"] / pe} for r in rs])
    return net, ev


def v_joint_16(ctx) -> None:
    net = S.NET1
    mode = ctx.radio("sort", "Sort", ["lexicographic", "descending probability"])
    rs = M.rows(net)
    if mode != "lexicographic":
        rs = sorted(rs, key=lambda r: (-r["joint"], r["label"]))
    table([{"O F A T": r["label"], "joint probability": r["joint"]} for r in rs])
    st.caption(f"The sixteen joints sum to {sum(r['joint'] for r in rs):.6f}.")


def v_marginalise(ctx) -> None:
    explorer(ctx, default_net="NET-S9", evidence_vars="", title="Experiment: marginals of a nearby network (Station 9)", show_rows=False)
    net = S.NETS[st.session_state.get(ctx.k("net"), "NET-S9")]
    v = ctx.select("var", "Variable", list(net.order))
    st.caption(f"P({v}=1) = {M.marginal(net, v):.6f} (the sum of the joints of every world with {v}=1).")


def v_consistent_rows(ctx) -> None:
    explorer(ctx, evidence_vars="AT", default_ev={"A": 1}, title="Experiment: which worlds survive the evidence? (Station 9)")


def v_contributions(ctx) -> None:
    explorer(ctx, evidence_vars="AT", default_ev={"T": 1}, title="Experiment: contribution table for another evidence set (Station 9)")


def v_normalise(ctx) -> None:
    qv = ctx.select("q", "Query variable", ["F", "O"])
    explorer(ctx, evidence_vars="AT", default_ev={"A": 1, "T": 0}, query=qv, title="Experiment: normalise another evidence set (Station 9)")


def v_more_evidence(ctx) -> None:
    explorer(ctx, evidence_vars="OAT", default_ev={"A": 1, "T": 1}, title="Experiment: add and remove evidence (Station 9)")


def v_order(ctx) -> None:
    net = S.NET_S9
    first = ctx.radio("order", "Order of arrival", ["A then T", "T then A"])
    seq = ["A", "T"] if first.startswith("A") else ["T", "A"]
    ev, steps = {}, []
    for v in seq:
        ev[v] = 1
        steps.append({"after": f"{v}=1", "P(F=1 | evidence so far)": M.posterior(net, "F", dict(ev))})
    table(steps)
    st.caption("Nearby network (Station 9): the final value is the same in both orders; the intermediate values differ.")


def v_cost(ctx) -> None:
    n = ctx.slider("n", "Number of binary variables n", 1, 12, 4, 1)
    e = ctx.slider("e", "Evidence variables e", 0, n, 0, 1)
    xs = list(range(1, 21))
    ctx.chart(lines({"no evidence": (xs, [M.modelling_cost(x) for x in xs]), "e = 2": (xs[1:], [M.modelling_cost(x, 2) for x in xs[1:]])}, "Rows touched by full enumeration", "variables n", "assignments", log_y=True,
                    markers=[(n, M.modelling_cost(n, e), f"{M.modelling_cost(n, e):,}")]), "cost")


def v_evidence_sets(ctx) -> None:
    net = S.NET_S9
    out = []
    for combo in ["A", "T", "AT", "O", "AO", "ATO"]:
        ev = {v: 1 for v in combo}
        out.append({"evidence": ", ".join(f"{v}=1" for v in combo), "P(F=1|E)": M.posterior(net, "F", ev)})
    table(out)
    st.caption(f"Station 9 (prior {M.marginal(net, 'F'):.4f}). Rank sets by their distance from the prior; compare with a single-reading likelihood ratio.")


def v_independence(ctx) -> None:
    net_name = ctx.select("net", "Network", ["NET-S9", "NET-1", "NET-DEP"])
    given = ctx.multiselect("given", "Given set", ["O", "F"])
    d = M.dependence_deviation(S.NETS[net_name], "A", "T", given)
    st.markdown(f"max deviation |P(A,T|g) - P(A|g)P(T|g)| given {given or 'nothing'} on {net_name}: **{d:.6g}** → {'independent' if d < 1e-9 else 'dependent'}")


def v_missing_vs_negative(ctx) -> None:
    net = S.NET_S9
    a = ctx.radio("a", "Alarm A", ["not recorded", "0", "1"])
    ev = {"T": 1}
    if a != "not recorded":
        ev["A"] = int(a)
    st.markdown(f"Station 9, T=1 with the alarm **{a}**: P(F=1|{ev}) = **{M.posterior(net, 'F', ev):.6f}**")
    st.caption("'Not recorded' is summed out; A=0 asserts a silent alarm that nobody observed.")


def v_double_count(ctx) -> None:
    mode = ctx.radio("copy", "Second alarm", ["independent second alarm", "copy of first"])
    p = ctx.slider("pf", "P(F) before either alarm", 0.01, 0.5, 0.10, 0.01)
    r = M.double_counted(p, 0.90, 0.15)
    shown = r["naive"] if mode.startswith("independent") else r["correct"]
    table([{"treatment": "multiply the likelihood ratio twice", "posterior": r["naive"]}, {"treatment": "a copy adds no information", "posterior": r["correct"]}])
    st.caption(f"Selected treatment ({mode}) gives {shown:.4f}; the naive update overstates belief by x{r['overstatement']:.2f}.")


def v_dependent(ctx) -> None:
    edge = ctx.radio("edge", "Edge A → T", ["absent", "present"])
    net = S.NET1 if edge == "absent" else S.NET_DEP
    dev = M.dependence_deviation(net, "A", "T", ["F"])
    st.markdown(f"{net.name}: P(F=1|A=1,T=1) = **{M.posterior(net, 'F', {'A': 1, 'T': 1}):.6f}**; deviation from conditional independence given F: {dev:.6f}")
    _net_graph(ctx, net, "g")


def v_next_obs(ctx) -> None:
    obs = ctx.select("obs", "Observation to read next", ["T", "O"])
    r = M.expected_posterior(S.NET_S9, "F", {"A": 1}, obs)
    table([{"quantity": f"P({obs}=1 | A=1)", "value": r["p_read_1"]}, {"quantity": f"belief if {obs}=1", "value": r["belief_if_1"]}, {"quantity": f"belief if {obs}=0", "value": r["belief_if_0"]},
           {"quantity": "weighted average", "value": r["expected"]}, {"quantity": "current belief", "value": r["current"]}])
    st.caption("Station 9: the weighted average of the possible new beliefs must equal today's belief.")


def v_checklist(ctx) -> None:
    table([{"situation": v} for v in S.SITUATIONS.values()])
    st.caption("Treatments to match: " + "; ".join(S.TREATMENTS) + ".")


def v_zeros(ctx) -> None:
    pick = ctx.radio("var", "Variant", ["ZERO-1", "ZERO-2", "smoothed (eps 0.01)"])
    try:
        if pick == "ZERO-1":
            st.markdown(f"T=1 posterior: **{M.posterior(S.NET_ZERO1, 'F', {'T': 1}):.6f}**")
        elif pick == "ZERO-2":
            st.markdown(f"T=1 posterior: **{M.posterior(S.NET_ZERO2, 'F', {'T': 1}):.6f}**")
        else:
            net = S.NET1.with_cpt("T", (0,), M.smooth(0.0, 0.01))
            st.markdown(f"T=1 posterior: **{M.posterior(net, 'F', {'T': 1}):.6f}**")
    except M.EvidenceImpossible:
        st.warning("Undefined: the evidence has probability 0 under this model. The page shows no number.")


def v_interpret(ctx) -> None:
    name = ctx.select("net", "Network", ["NET-S9", "NET-1"])
    net = S.NETS[name]
    table([{"quantity": "P(T=1)", "value": M.marginal(net, "T")}, {"quantity": "P(T=1 | A=1)", "value": M.posterior(net, "T", {"A": 1})}, {"quantity": "P(A=1)", "value": M.marginal(net, "A")},
           {"quantity": "P(A=1 | T=1)", "value": M.posterior(net, "A", {"T": 1})}])


def v_sensitivity(ctx) -> None:
    name = ctx.select("net", "Network", ["NET-S9", "NET-1"])
    net = S.NETS[name]
    rs = M.tornado(net, "F", {"A": 1, "T": 1})
    ctx.chart(bars([r["parameter"] for r in rs], [r["swing"] for r in rs], f"Swing in P(F=1|A=1,T=1) when each table entry is scaled x0.8 and x1.2 ({name})", "swing", fmt=".4f"), "tornado")
    st.caption("Scaled values are capped at 1 so every perturbed table stays a valid probability table.")


def v_case_file(ctx) -> None:
    st.markdown("Station 7 log: **A=1**; the heat reading is disputed (**T=1** or **T=0**); the overload record may be incomplete. Evidence sets for the report: E1 = {A=1,T=1}, E2 = {A=1,T=0}, E3 = {A=1,T=0,O=1}.")
    st.caption("Models available: NET-1 (the tables of Mission 3) and NET-DEP (the Mission 6 decoy with an A→T edge).")


def v_report_posteriors(ctx) -> None:
    explorer(ctx, evidence_vars="AT" + "O", default_ev={"A": 1, "T": 1}, title="Experiment: evidence sets on another network (Station 9)")


def v_ledger(ctx) -> None:
    explorer(ctx, evidence_vars="AT", default_ev={"A": 1, "T": 0}, title="Experiment: the contribution ledger on another network (Station 9)")


def v_threshold(ctx) -> None:
    cm = ctx.slider("cm", "Miss cost c_m", 200, 1000, 500, 50)
    thr = M.decision_threshold(S.C_INSPECT, cm)
    names = {k: M.posterior(S.NET_S9, "F", e) for k, e in S.EVIDENCE.items()}
    ctx.chart(bars(list(names), list(names.values()), f"Station 9 posteriors against the threshold c_i/c_m = {thr:.3f}", "P(F=1|E)", hline=thr, hline_label="threshold"), "thr")
    table([{"evidence": k, "posterior": p, "decision": M.decide(p, S.C_INSPECT, cm)} for k, p in names.items()])
    st.caption("Inspect iff c_m x p > c_i (c_i = 40). A posterior exactly at the threshold monitors.")


def v_station9_report(ctx) -> None:
    explorer(ctx, default_net="NET-S9", evidence_vars="AT", default_ev={"A": 1}, nets=("NET-S9", "NET-1"), title="Experiment: Station 9 (change the evidence)")


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    st.markdown("##### Report preview (recomputed from the engine)")
    post = {k: M.posterior(S.NET1, "F", e) for k, e in S.EVIDENCE.items()}
    table([{"evidence": k, "posterior": p, "decision": M.decide(p, S.C_INSPECT, S.C_MISS)} for k, p in post.items()])
    st.caption("Review the four sections below in the gate, choose the recompute-on-load policy, then press Check my answers. Every earlier gate must revalidate.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc9_belief_labbook.json")
