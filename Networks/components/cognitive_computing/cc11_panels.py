"""Arc 11 stage panels: generic constraint-problem instruments (placement board, domain filter, AC-3 stepper, search runner, conflict finder, budget calculator). Each instrument works
on any problem in the picker; the default is the PRACTICE problem (not the gate's own problem), so the method is learned on one example and the gate asks for another. All numbers come
from `cc11_model`; runs happen on an explicit button press and are cached by their settings."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import cc11_model as M
from components.cognitive_computing import cc11_scenarios as S
from components.cognitive_computing.cc11_model import Csp
from components.cognitive_computing.cc916_figs import bars, graph, lines
from components.cognitive_computing.cc916_runtime import table

PRACTICE = Csp("PRACTICE", ("A", "B", "C", "D"), {v: (1, 2, 3) for v in "ABCD"}, (("C", "!=", 3),), (("A", "<", "B"), ("B", "!=", "C"), ("C", "<", "D"), ("A", "!=", "D")))
PICK = {"PRACTICE": PRACTICE, **S.PROBLEMS}


def problem(ctx, default: str = "PRACTICE", names=None) -> Csp:
    """The problem picker; a panel that needs the problem in several helpers gets the same choice back (the widget is drawn once per render)."""
    if getattr(ctx, "_problem", None) is not None:
        return ctx._problem
    opts = list(names or PICK)
    ctx._problem = PICK[ctx.select("prob", "Problem", opts, index=opts.index(default) if default in opts else 0)]
    return ctx._problem


def _pos(vs):
    import math
    n = len(vs)
    return {v: (math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i, v in enumerate(vs)}


def constraint_graph(ctx, csp: Csp, name="cg", dashed=()):
    ctx.chart(graph(csp.vars, [(a, b) for a, _, b in csp.binary], f"Constraint graph of {csp.name} (an edge = a binary constraint)", positions=_pos(csp.vars), dashed=dashed), name)


def run_search(csp: Csp, vo, vl, inf, cap, pre=False, all_=False) -> dict:
    key = f"_cc11_run_{csp.name}_{vo}_{vl}_{inf}_{cap}_{pre}_{all_}"
    if key not in st.session_state:
        st.session_state[key] = M.solve(csp, vo, vl, inf, node_limit=cap, preprocess_ac3=pre, find_all=all_)
    return st.session_state[key]


def strat(ctx, name="st", default=2):
    lab = ctx.select(name, "Strategy", list(S.STRATEGIES), index=default)
    return S.STRATEGIES[lab]


# ================================================================ Mission 1 =====================================================================
def v_slot_board(ctx) -> None:
    st.markdown("Place four jobs in slots 1-3: pump overhaul **P**, valve test **V**, sensor swap **S**, calibration **C**. The panel names a broken rule, never a fix.")
    asg = {}
    c = st.columns(4)
    for i, v in enumerate("PVSC"):
        val = c[i].selectbox(f"{v} · {S.JOB_NAMES[v]}", ["unassigned", 1, 2, 3], key=ctx.k(f"s_{v}"))
        ctx._seen(f"s_{v}", str(val))
        if val != "unassigned":
            asg[v] = val
    bad = M.violated(S.CSP1, asg)
    if bad:
        st.warning("Broken: " + "; ".join(S.RULE_WORDS.get(b, b) for b in bad))
    elif len(asg) == 4:
        st.success("No rule is broken - this is a valid plan.")


def v_vars_domains(ctx) -> None:
    st.markdown("A *variable* is a decision (when does P happen?); its *domain* the allowed values. The raw space is the product of the domain sizes.")
    sizes = [ctx.slider(f"d{v}", f"|D({v})|", 1, 3, 3, 1) for v in "ABCD"]
    n = 1
    for s in sizes:
        n *= s
    st.markdown(f"Practice problem: {' x '.join(map(str, sizes))} = **{n}** assignments. Removing one value from a domain of size d divides the space by d/(d-1).")


def v_translate(ctx) -> None:
    st.markdown("A *unary* constraint mentions one variable (V≠1); a *binary* one mentions two (P<V). Catalogue: " + ", ".join(S.CATALOGUE) + ".")
    table([{"sentence": s} for s, _ in S.SENTENCES])


def v_hard_pref(ctx) -> None:
    st.markdown("A **hard** constraint rejects a plan; a **preference** scores plans. Here the preference is cost = P+V+S+C (lower is better).")
    asg = {v: ctx.select(f"c{v}", v, [1, 2, 3], index=0) for v in "PVSC"}
    bad = M.violated(S.CSP1, asg)
    st.markdown("not a plan (no cost): " + ", ".join(bad) if bad else f"valid plan; cost = **{M.cost(asg)}**")


def v_check_plan(ctx) -> None:
    pick = ctx.radio("cand", "Candidate (practice schedule)", ["draft", "repaired"])
    asg = {"A": 1, "B": 2, "C": 2, "D": 3} if pick == "draft" else {"A": 1, "B": 2, "C": 1, "D": 3}
    names = PRACTICE.constraint_names()
    bad = M.violated(PRACTICE, asg)
    table([{"constraint": n, "holds": "✓" if n not in bad else "✗"} for n in names])
    st.caption(f"{pick}: {asg}. A plan is a solution iff the violated set is empty.")


def v_brute(ctx) -> None:
    p = problem(ctx)
    if ctx.button("run", "Enumerate"):
        sols = M.solutions(p)
        st.markdown(f"{p.name}: raw {M.search_space(p)} → after unary {M.search_space(p, True)} → **{len(sols)}** solution(s).")
        table([dict(s, cost=M.cost(s)) for s in sols[:12]])


def v_best(ctx) -> None:
    p = problem(ctx)
    sols = M.solutions(p)
    srt = ctx.radio("sort", "Sort", ["lexicographic", "by cost"])
    if srt == "by cost":
        sols = sorted(sols, key=lambda s: (M.cost(s), tuple(s[v] for v in p.vars)))
    table([dict(s, cost=M.cost(s)) for s in sols[:10]])
    st.caption("Ties on cost are broken by the lexicographically smaller tuple.")


def v_model_builder(ctx) -> None:
    st.markdown("Build the model object: variables, domains and constraint ids from the catalogue. The validator rejects an empty domain, an unknown variable and a duplicate constraint.")
    vs = ctx.multiselect("vars", "Variables", list("PVSCXYZ"), list("PVSC"))
    dom = ctx.multiselect("dom", "Slots in each domain", [1, 2, 3, 4], [1, 2, 3])
    cons = ctx.multiselect("cons", "Constraints", S.CATALOGUE, ["P<V"])
    try:
        M.validate(Csp("draft", tuple(vs), {v: tuple(dom) for v in vs}, (), tuple((c[0], c[1:-1], c[-1]) for c in cons if c[-1].isalpha())))
        st.success("model is valid")
    except M.ModelError as e:
        st.warning(f"rejected: {e}")


# ================================================================ Mission 2: the constraint network ==================================================
def v_sketch(ctx) -> None:
    st.markdown("Each binary constraint becomes an edge; a unary constraint becomes a badge on one node. Propose edges among P, V, S, C, then compare with a reference.")
    p = problem(ctx, "PRACTICE")
    constraint_graph(ctx, p)


def v_degrees(ctx) -> None:
    p = problem(ctx)
    deg = {v: sum(1 for a, _, b in p.binary if v in (a, b)) for v in p.vars}
    table([{"variable": v, "degree": d} for v, d in deg.items()])
    st.caption(f"Edges: {len(p.binary)}; the degrees sum to {sum(deg.values())} = 2 x edges. Unary constraints add no degree.")
    constraint_graph(ctx, p)


def v_arity(ctx) -> None:
    st.markdown("Arity = the number of variables a constraint mentions. In this arc only unary (1) and binary (2) constraints occur.")
    table([{"constraint": c, "variables": sorted(set(x for x in c.replace('!=', ' ').replace('<', ' ').replace('>', ' ').replace('=', ' ').split() if not x.isdigit()))} for c in S.CATALOGUE[:5]])


def v_pairs(ctx) -> None:
    op = ctx.radio("op", "Relation between X and Y over {1,2,3}", ["<", "!=", ">", "="])
    ok = [(x, y) for x in (1, 2, 3) for y in (1, 2, 3) if M.OPS[op](x, y)]
    table([{"X": x, "Y": y, "allowed": "✓" if (x, y) in ok else ""} for x in (1, 2, 3) for y in (1, 2, 3)])
    st.caption(f"{len(ok)} of 9 pairs allowed (tightness {len(ok) / 9:.3f}).")


def v_tree(ctx) -> None:
    p = problem(ctx)
    n, e = len(p.vars), len(p.binary)
    st.markdown(f"{p.name}: {n} nodes, {e} edges. A tree needs connected ∧ edges = nodes − 1 → **{'possibly a tree' if e == n - 1 else 'contains a cycle' if e >= n else 'disconnected'}**.")
    constraint_graph(ctx, p)


def v_typo(ctx) -> None:
    sw = ctx.radio("sw", "Constraint on V and S", ["V≠S (correct)", "V<S (typo)"])
    p = S.CSP1 if sw.startswith("V≠") else S.CSP1.replace_binary("V!=S", ("V", "<", "S"))
    st.markdown(f"Solutions: **{len(M.solutions(p))}**.")


def v_tight(ctx) -> None:
    rows = []
    for a, op, b in S.CSP1.binary:
        rows.append({"constraint": f"{a}{op}{b}", "tightness": M.tightness(S.CSP1, a, op, b)})
    table(rows[:0] or [{"constraint": "practice A<B", "tightness": M.tightness(PRACTICE, "A", "<", "B")}, {"constraint": "practice B≠C", "tightness": M.tightness(PRACTICE, "B", "!=", "C")}])
    st.caption("Tightness = allowed pairs / total pairs. Equalities over d values have 1/d; ≠ has (d−1)/d.")


def v_signoff(ctx) -> None:
    p = problem(ctx)
    st.markdown(f"{p.name}: nodes {len(p.vars)}, edges {len(p.binary)}, unary constraints {len(p.unary)}.")
    constraint_graph(ctx, p)


# ================================================================ Mission 3: filtering ==========================================================
def _domains_table(d: dict) -> None:
    table([{"variable": v, "domain": str(vals), "size": len(vals)} for v, vals in d.items()])


def v_unary(ctx) -> None:
    p = problem(ctx)
    d, log = M.apply_unary(p)
    _domains_table(d)
    st.caption("Removals: " + ("; ".join(f"{v} loses {r} ({why})" for v, r, why in log) or "none"))


def v_totals(ctx) -> None:
    p = problem(ctx)
    d, _ = M.apply_unary(p)
    st.markdown(f"{p.name}: total domain size before = {sum(len(p.dom[v]) for v in p.vars)}; after the unary filter = **{sum(len(x) for x in d.values())}**.")


def fc_tool(ctx, assign_default: dict | None = None) -> None:
    p = problem(ctx)
    d, _ = M.apply_unary(p)
    asg = {}
    cols = st.columns(len(p.vars))
    for i, v in enumerate(p.vars):
        val = cols[i].selectbox(f"{v} :=", ["-"] + list(d[v]), key=ctx.k(f"as_{v}"))
        ctx._seen(f"as_{v}", str(val))
        if val != "-":
            asg[v] = val
    fn = M._arcs(p)
    dom = {v: list(x) for v, x in d.items()}
    ok = True
    removed = []
    for v, x in asg.items():
        dom[v] = [x]
        for (a, b), f in fn.items():
            if a == v and b not in asg:
                new = [y for y in dom[b] if f(x, y)]
                removed += [(b, y, f"{v}={x}") for y in dom[b] if y not in new]
                dom[b] = new
                if not new:
                    ok = False
    _domains_table(dom)
    st.caption("Pruned: " + ("; ".join(f"{b}≠{y} (from {r})" for b, y, r in removed) or "nothing") + ("" if ok else "  → a domain is empty: forward checking fails immediately."))


def v_fc1(ctx) -> None:
    st.markdown("After assigning a variable, every *neighbour* loses the values inconsistent with it; non-neighbours are untouched.")
    fc_tool(ctx)


def v_fc2(ctx) -> None:
    st.markdown("Assign a second variable and watch the pruning accumulate; forward checking looks only at direct neighbours of the assigned variable.")
    fc_tool(ctx)


def v_deadend(ctx) -> None:
    st.markdown("Try the values of one variable: forward checking may empty a neighbour's domain before search reaches it.")
    fc_tool(ctx)


def v_removed(ctx) -> None:
    p = problem(ctx)
    d, log = M.apply_unary(p)
    st.markdown(f"Removal log for {p.name} so far (unary): {sum(len(r) for _, r, _ in log)} value(s) removed; remaining total {sum(len(x) for x in d.values())}.")
    fc_tool(ctx)


def v_compare(ctx) -> None:
    p = problem(ctx)
    if ctx.button("run", "Run both searches"):
        a = M.solve(p, "static", "lex", "none")
        b = M.solve(p, "static", "lex", "fc")
        table([{"search": "plain backtracking", "nodes": a["nodes"], "backtracks": a["backtracks"], "solution": str(a["solution"])},
               {"search": "forward checking", "nodes": b["nodes"], "backtracks": b["backtracks"], "solution": str(b["solution"])}])


def v_filter_log(ctx) -> None:
    st.markdown("A filtering log is an ordered list of removals with reasons. Lines available for the practice problem:")
    st.markdown("- **a** remove C=3 (unary C≠3)\n- **b** remove B=1 (forward checking from A=1... when A:=1 is assigned B must exceed it)\n- **c** remove D=2 after D is assigned\n- **d** remove A=4 (never in the domain)")
    st.caption("Only removals that really happen belong in the log, in chronological order. For the gate problem the lines are lettered a-d in the same way.")


# ================================================================ Mission 4: AC-3 ================================================================
def ac_stepper(ctx, csp: Csp, name="ac") -> dict:
    r = M.ac3(csp)
    k = ctx.slider(name + "_k", "Revise steps shown", 0, len(r["log"]), 0, 1)
    rows = [{"step": s, "arc": f"({a},{b})", "removed": str(rem), "domain after": str(d), "appended": str(app)} for s, (a, b), rem, d, app in r["log"][:k]]
    table(rows or [{"step": "-", "arc": "-", "removed": "", "domain after": "", "appended": ""}])
    if r["wipeout"] and k == len(r["log"]):
        st.warning(f"Wipe-out: D({r['wipeout'][0]}) is empty at step {r['wipeout'][1]} → unsatisfiable.")
    return r


def v_revise(ctx) -> None:
    p = problem(ctx)
    d, _ = M.apply_unary(p)
    arcs = sorted(M._arcs(p))
    a, b = ctx.select("arc", "Arc (xi, xj)", arcs, index=0)
    st.markdown(f"revise({a},{b}) on D({a})={d[a]}, D({b})={d[b]} removes **{M.revise(p, d, a, b)}** (values of {a} with no support in {b}).")


def v_queue(ctx) -> None:
    p = problem(ctx)
    q = sorted(M._arcs(p))
    st.markdown(f"Initial AC-3 queue for {p.name} ({len(q)} directed arcs, sorted by (first, second)): " + ", ".join(f"({a},{b})" for a, b in q))


def v_s13(ctx) -> None:
    ac_stepper(ctx, problem(ctx))


def v_s46(ctx) -> None:
    ac_stepper(ctx, problem(ctx))


def v_reenq(ctx) -> None:
    r = ac_stepper(ctx, problem(ctx))
    st.caption("When D(xi) shrinks during revise(xi,xj), every arc (xk,xi) with xk≠xj that is not already queued is appended. Steps in total: " + str(r["steps"]))


def v_term(ctx) -> None:
    p = problem(ctx)
    d0, _ = M.apply_unary(p)
    r = M.ac3(p)
    st.markdown(f"{p.name}: total domain size {sum(len(x) for x in d0.values())} → {sum(len(x) for x in r['dom'].values())}; steps {r['steps']} (initial arcs {len(r['queue0'])}). Each step that removes a value strictly shrinks the total, so AC-3 must stop.")


def v_limits(ctx) -> None:
    p = problem(ctx, "CSP-3", ["CSP-3", "CSP-4"])
    r = M.ac3(p)
    st.markdown(f"AC-3 on {p.name}: {r['steps']} steps, **{sum(len(p.dom[v]) for v in p.vars) - sum(len(x) for x in r['dom'].values())}** value(s) removed; brute-force solutions: {len(M.solutions(p))}.")
    st.caption("Arc consistency is a necessary filter, not a test of satisfiability.")


def v_report(ctx) -> None:
    p = problem(ctx)
    if ctx.button("run", "Run AC-3 then search"):
        r = M.ac3(p)
        s = M.solve(p, "static", "lex", "none", preprocess_ac3=True)
        s0 = M.solve(p, "static", "lex", "none")
        table([{"item": "AC-3 steps", "value": r["steps"]}, {"item": "values removed", "value": sum(len(p.dom[v]) for v in p.vars) - sum(len(x) for x in r["dom"].values())},
               {"item": "nodes without AC-3", "value": s0["nodes"]}, {"item": "nodes with AC-3 first", "value": s["nodes"]}])


# ================================================================ Mission 5: search ==============================================================
def v_predict_strategy(ctx) -> None:
    st.markdown("Four strategies on CSP-3 (relay channels): rank them from fewest to most nodes before any count is shown.")
    constraint_graph(ctx, S.CSP3)
    table([{"strategy": s} for s in S.STRATEGIES])


def v_plain_trace(ctx) -> None:
    p = problem(ctx)
    r = M.solve(p, "static", "lex", "none")
    k = ctx.slider("k", "Nodes shown", 0, len(r["trace"]), 0, 1)
    table([{"depth": d, "assign": f"{v}:={x}", "ok": "✓" if ok else "✗ (backtrack)"} for d, v, x, ok in r["trace"][:k]] or [{"depth": "-", "assign": "-", "ok": ""}])
    st.caption("A node is one tentative assignment; a backtrack undoes a failed node.")


def _strategy_tool(ctx, default_prob="PRACTICE", default=2):
    p = problem(ctx, default_prob)
    vo, vl, inf = strat(ctx, default=default)
    r = run_search(p, vo, vl, inf, 1000, False, False)
    st.markdown(f"{p.name} with {vo}/{vl}/{inf}: **{r['nodes']} nodes, {r['backtracks']} backtracks**, status {r['status']}, first solution {r['solution']}.")
    return r


def v_mrv(ctx) -> None:
    st.markdown("MRV picks the unassigned variable with the fewest remaining values; ties go to the larger degree and then the smaller name.")
    _strategy_tool(ctx)


def v_degree(ctx) -> None:
    p = problem(ctx, "CSP-3")
    deg = {v: sum(1 for a, _, b in p.binary if v in (a, b)) for v in p.vars}
    table([{"variable": v, "degree": d} for v, d in deg.items()])
    _strategy_tool(ctx, "CSP-3", 2)


def v_lcv(ctx) -> None:
    st.markdown("LCV orders a variable's values by how many values they rule out in unassigned neighbours' domains (fewest first).")
    _strategy_tool(ctx, "PRACTICE", 3)


def v_tree_view(ctx) -> None:
    p = problem(ctx, "CSP-4")
    vo, vl, inf = strat(ctx)
    r = run_search(p, vo, vl, inf, 3000, False, True)
    st.markdown(f"{p.name}: **{r['nodes']} nodes**, status {r['status']}, solutions {r['solutions']}.")
    table([{"depth": d, "assign": f"{v}:={x}", "ok": "✓" if ok else "✗"} for d, v, x, ok in r["trace"][:25]])


def v_compare_all(ctx) -> None:
    p = problem(ctx, "CSP-3", ["CSP-3", "CSP-4", "CSP-5", "PRACTICE"])
    if ctx.button("run", "Run all four strategies"):
        rows = []
        for lab, (vo, vl, inf) in S.STRATEGIES.items():
            r = run_search(p, vo, vl, inf, 3000, False, True)
            rows.append({"strategy": lab, "nodes": r["nodes"], "backtracks": r["backtracks"], "status": r["status"]})
        table(rows)


def v_determinism(ctx) -> None:
    p = problem(ctx, "CSP-3", ["CSP-1", "CSP-3", "PRACTICE"])
    rev = ctx.radio("rev", "Variable listing order", ["as given", "reversed"])
    q = Csp(p.name, tuple(reversed(p.vars)) if rev == "reversed" else p.vars, p.dom, p.unary, p.binary)
    a = M.solve(q, "static", "lex", "none")
    b = M.solve(q, "mrv_deg", "lex", "fc")
    table([{"strategy": "static / none", "nodes": a["nodes"], "backtracks": a["backtracks"]}, {"strategy": "MRV+degree / FC", "nodes": b["nodes"], "backtracks": b["backtracks"]}])


# ================================================================ Mission 6: conflicts ==============================================================
def v_wipeout(ctx) -> None:
    p = problem(ctx, "PRACTICE")
    st.markdown("Step through AC-3; an empty domain stops the run and reports the variable and the step.")
    ac_stepper(ctx, S.CSP2 if p.name == "CSP-2" else p)


def v_refute(ctx) -> None:
    p = problem(ctx, "PRACTICE")
    vo, vl, inf = strat(ctx, default=0)
    r = M.solve(p, vo, vl, inf, node_limit=1000, find_all=True)
    a = M.ac3(p)
    st.markdown(f"{p.name}: search {r['status']} after {r['nodes']} nodes; AC-3 alone: {'consistent' if a['ok'] else 'proved impossible'} in {a['steps']} steps.")


def v_mus(ctx) -> None:
    p = problem(ctx, "PRACTICE", ["PRACTICE", "CSP-2", "CSP-4"])
    names = p.constraint_names()
    drop = ctx.multiselect("drop", "Remove constraints", names)
    q = Csp(p.name, p.vars, p.dom, tuple(u for u in p.unary if f"{u[0]}{u[1]}{u[2]}" not in drop), tuple(b for b in p.binary if f"{b[0]}{b[1]}{b[2]}" not in drop))
    st.markdown(f"After removal: **{len(M.solutions(q))}** solution(s).")
    mus = M.minimal_conflict_set(p)
    if ctx.button("mus", "Find a minimal conflict set (deletion method)"):
        st.markdown("Minimal conflict set: " + (", ".join(mus) if mus else "none - the model is satisfiable"))


def v_chain(ctx) -> None:
    k = ctx.slider("k", "Strict precedences in a chain", 1, 6, 3, 1)
    n = ctx.slider("n", "Slots available", 1, 6, 3, 1)
    st.markdown(f"A chain of {k} strict precedences needs {k + 1} distinct slots; the domain offers {n} → shortfall **{k + 1 - n}** ({'unsatisfiable' if k + 1 > n else 'the chain alone is satisfiable'}).")


def v_repairs(ctx) -> None:
    p = S.CSP2
    pick = ctx.radio("rep", "Repair", ["add a slot", "drop P<V", "drop V<S", "drop S<C"])
    q = {"add a slot": p.with_domain((1, 2, 3, 4)), "drop P<V": p.without("P<V"), "drop V<S": p.without("V<S"), "drop S<C": p.without("S<C")}[pick]
    st.markdown(f"After '{pick}' on the unsatisfiable model: **{len(M.solutions(q))}** solution(s). The engine never applies a repair by itself.")


def v_authority(ctx) -> None:
    st.markdown("Policy RP1: relaxing a *preference* is automatic; changing a *resource* needs an approval request; dropping or weakening a *hard* constraint requires an approval flag with a named approver; editing data to match a fact needs evidence.")
    table([{"repair": r} for r in ["add a slot", "drop a preference", "drop P<V", "correct the supplier's arrival time"]])


def v_typo_conflict(ctx) -> None:
    p = S.CSP1.replace_binary("V!=S", ("V", "<", "S"))
    st.markdown(f"CSP-1 with V<S has **{len(M.solutions(p))}** solutions. Conflict set: {M.minimal_conflict_set(p)}.")
    st.caption("A conflict set points at the model; only the story says which entry is wrong.")


def v_failure_report(ctx) -> None:
    st.markdown("A failure record states: status; evidence (AC-3 wipe-out variable and step); the conflict set; and each repair with its approval flag. It validates only if each claim matches the recomputed facts.")
    r = M.ac3(S.CSP2)
    st.caption(f"Practice reading: the engine's own AC-3 trace for CSP-2 ends at step {r['steps']}.")


# ================================================================ Mission 7: metareasoning =========================================================
def v_net_value(ctx) -> None:
    V = ctx.slider("V", "Value of a definite answer V", 10, 200, 60, 5)
    cn = ctx.slider("cn", "Cost per node", 0.01, 0.5, 0.05, 0.01)
    cr = ctx.slider("cr", "Cost per AC-3 step", 0.01, 0.5, 0.02, 0.01)
    p = problem(ctx, "PRACTICE")
    vo, vl, inf = strat(ctx, default=1)
    r = run_search(p, vo, vl, inf, 1000)
    st.markdown(f"{p.name}: {r['nodes']} nodes → net = {V} − {cn} x {r['nodes']} = **{M.net_value(r, r['nodes'], 0, V, cn, cr):.2f}**.")


def v_measured_estimated(ctx) -> None:
    col = ctx.radio("col", "Column", ["measured", "estimated"])
    p = problem(ctx, "PRACTICE")
    bound = sum(3 ** k for k in range(1, len(p.vars) + 1))
    r = run_search(p, *S.STRATEGIES["MRV + degree / forward checking"], 1000)
    st.markdown(f"Measured by running: {r['nodes']} nodes." if col == "measured" else f"Bound without running: sum of d^k for k=1..{len(p.vars)} (d=3) = {bound} nodes.")


def v_cap(ctx) -> None:
    cap = ctx.slider("cap", "Node cap", 5, 500, 100, 5)
    p = problem(ctx, "CSP-5", ["CSP-5", "CSP-3", "PRACTICE"])
    vo, vl, inf = strat(ctx, default=0)
    r = run_search(p, vo, vl, inf, cap, False, True)
    st.markdown(f"{p.name}: {r['nodes']} nodes, status **{r['status']}**, net {M.net_value(r, r['nodes']):.2f}.")


def v_strategy_table(ctx) -> None:
    cap = ctx.slider("cap", "Node cap", 5, 500, 100, 5)
    p = problem(ctx, "CSP-5", ["CSP-5", "CSP-3", "PRACTICE"])
    if ctx.button("run", "Run table"):
        rows = []
        for lab, (vo, vl, inf) in S.STRATEGIES.items():
            r = run_search(p, vo, vl, inf, cap, False, True)
            rows.append({"strategy": lab, "nodes (measured)": r["nodes"], "status": r["status"], "net": M.net_value(r, r["nodes"]), "estimated bound": sum(3 ** k for k in range(1, len(p.vars) + 1))})
        table(rows)


def v_propagate(ctx) -> None:
    p = problem(ctx, "PRACTICE")
    a = M.ac3(p)
    rows = [{"strategy": "AC-3 only", "cost": round(a["steps"] * S.C_REVISE, 4), "answer": "consistent" if a["ok"] else "proved impossible"}]
    for lab, (vo, vl, inf) in S.STRATEGIES.items():
        r = run_search(p, vo, vl, inf, 1000, False, True)
        rows.append({"strategy": lab, "cost": round(r["nodes"] * S.C_NODE, 4), "answer": r["status"]})
    table(rows)


def v_worth(ctx) -> None:
    p = problem(ctx, "CSP-1")
    a = M.ac3(p)
    plain = run_search(p, "static", "lex", "none", 1000)
    fc = run_search(p, "static", "lex", "fc", 1000)
    post = run_search(p, "static", "lex", "none", 1000, True)
    table([{"option": "static / none", "cost": round(plain["nodes"] * S.C_NODE, 4)}, {"option": "static / FC", "cost": round(fc["nodes"] * S.C_NODE, 4)},
           {"option": "AC-3 first, then search", "cost": round(a["steps"] * S.C_REVISE + post["nodes"] * S.C_NODE, 4)}])
    st.caption("Extra reasoning pays only when its cost is smaller than the search cost it saves.")


def v_sweep(ctx) -> None:
    p = problem(ctx, "CSP-5", ["CSP-5", "CSP-3"])
    vo, vl, inf = strat(ctx, default=2)
    caps = list(range(5, 51, 5))
    nets = []
    for c in caps:
        r = run_search(p, vo, vl, inf, c, False, True)
        nets.append(M.net_value(r, r["nodes"]))
    ctx.chart(lines({"net value": (caps, nets)}, f"Net value against the node cap ({p.name})", "node cap", "net value"), "sweep")


def v_note(ctx) -> None:
    st.markdown("Commit a strategy and a node cap for CSP-5. The note's measured nodes and net value are recomputed from your choice; a cap below the measured nodes is refused with the measured reason.")
    v_sweep(ctx)


# ================================================================ Mission 8: the six-job problem ====================================================
def v_model_h(ctx) -> None:
    st.markdown("Jobs J1 header flush, J2 pump swap, J3 valve test, J4 probe check, J5 horn test, J6 crew drill; slots 1-4. Unary and binary constraints are in the catalogue of the gate.")
    st.caption("Practice: count the raw space and the space after the unary filter for the practice problem.")
    st.markdown(f"PRACTICE: raw {M.search_space(PRACTICE)} → after the unary filter {M.search_space(PRACTICE, True)}.")


def v_h_solutions(ctx) -> None:
    p = problem(ctx, "PRACTICE")
    if ctx.button("run", "Enumerate"):
        sols = M.solutions(p)
        best = M.best_plan(sols, p.vars)
        st.markdown(f"{p.name}: {len(sols)} solution(s); best plan {best} (cost {M.cost(best) if best else '-'}).")


def v_h_strategies(ctx) -> None:
    v_compare_all(ctx)


def v_h_ac3(ctx) -> None:
    ac_stepper(ctx, problem(ctx, "PRACTICE"))


def v_h_choice(ctx) -> None:
    cap = ctx.slider("cap", "Node cap", 4, 20, 8, 1)
    p = problem(ctx, "CSP-3", ["CSP-3", "PRACTICE", "H"])
    rows = []
    for lab, (vo, vl, inf) in S.STRATEGIES.items():
        r = run_search(p, vo, vl, inf, cap)
        rows.append({"strategy": lab, "nodes": r["nodes"], "status": r["status"], "net": M.net_value(r, r["nodes"])})
    table(rows)
    st.caption("Choose the maximum net; ties go to the simpler strategy (fewer components).")


def v_hu_diagnosis(ctx) -> None:
    on = st.toggle("Add the new request J3<J1", False, key=ctx.k("hu"))
    ctx._seen("hu", on)
    p = S.HU if on else S.H
    a = M.ac3(p)
    st.markdown(f"{p.name}: AC-3 {'proves it impossible: ' + str(a['wipeout']) if not a['ok'] else 'leaves it consistent'}; solutions {len(M.solutions(p))}.")
    if on:
        st.markdown("Minimal conflict set: " + ", ".join(M.minimal_conflict_set(p)))


def v_hu_repairs(ctx) -> None:
    st.markdown("Options: withdraw the new request; relax J1<J2; add a fifth slot; relax a preference. The report must say which restore satisfiability and what authority each needs - the engine never applies a repair itself.")
    extra = ctx.checkbox("slot5", "Test: add a fifth slot to the contradictory model")
    if extra:
        q = S.HU.with_domain((1, 2, 3, 4, 5))
        st.markdown(f"With five slots: **{len(M.solutions(q))}** solution(s).")


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    best = M.best_plan(M.solutions(S.H), S.H.vars)
    st.markdown(f"Preview: best plan {tuple(best.values())} (cost {M.cost(best)}); AC-3 steps {M.ac3(S.H)['steps']}; conflict set of HU {M.minimal_conflict_set(S.HU)}.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc11_constraint_choice_labbook.json")
