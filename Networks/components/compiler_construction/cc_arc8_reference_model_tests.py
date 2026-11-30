"""Arc 8 INDEPENDENT REFERENCE MODEL (test support; it imports NOTHING from the Arc 8 engine).

A second, separately written implementation of "what the attribution of a ForgeLang V1 program should be":

  * its own tokenizer and precedence-climbing parser (no Arc 7 parser, no Arc 8 flow tree);
  * its own pre-order node numbering (N0 Program, pseudo nodes `<owner>.body` and `<assignment>.lhs`);
  * its own environment-passing evaluator: types, bindings, checks, expected types, environments, scopes;
  * a HAND-AUTHORED attribute catalog (which attributes exist on which node kinds, and their direction);
  * a HAND-AUTHORED dependency-edge generator written from the language's semantics (what each attribute needs),
    NOT derived from the engine's rule table;
  * own graph algorithms: reachability, SCC-free cycle test, topological validity, random valid orders.

Every expectation the answer-key audit compares a learner-facing key against comes from here, from hand tables
in the audit file, or from first principles - never from the stage builder that produced the key.

Self-test:  python -m components.compiler_construction.cc_arc8_reference_model_tests
"""

from __future__ import annotations

import random
import re
from itertools import permutations

# ------------------------------------------------------------------------------------------------ hand tables

INTRINSIC = {"name", "value", "operator", "declared_type", "node_id"}
DERIVED = ("env_in", "env_out", "inner_env", "symbol", "expected_type", "type", "check", "scope")
DIRECTION = {"env_in": "inherited", "expected_type": "inherited", "env_out": "synthesized", "inner_env": "synthesized", "symbol": "synthesized",
             "type": "synthesized", "check": "synthesized", "scope": "synthesized", **{a: "intrinsic" for a in INTRINSIC}}

# attributes (derived + intrinsic, never node_id) each node kind CAN carry
ATTRS_BY_KIND = {
    "Program": {"env_in", "env_out", "scope"},
    "StmtList": {"env_in", "env_out"},
    "Block": {"env_in", "env_out", "inner_env", "scope"},
    "Declaration": {"env_in", "env_out", "symbol", "check", "name", "declared_type"},
    "Assignment": {"env_in", "env_out", "check"},
    "Print": {"env_in", "env_out", "check"},
    "If": {"env_in", "env_out", "check"},
    "LHS": {"env_in", "symbol", "type", "name"},
    "Identifier": {"env_in", "symbol", "type", "expected_type", "name"},
    "IntegerLiteral": {"env_in", "type", "expected_type", "value"},
    "BooleanLiteral": {"env_in", "type", "expected_type", "value"},
    "Binary": {"env_in", "type", "check", "expected_type", "operator"},
    "Unary": {"env_in", "type", "check", "expected_type", "operator"},
}
EXPR_KINDS = {"Identifier", "IntegerLiteral", "BooleanLiteral", "Binary", "Unary"}

ARITH, REL, EQ, BOOL = {"+", "-", "*", "/"}, {"<", "<=", ">", ">="}, {"==", "!="}, {"&&", "||"}
PREC = [{"||"}, {"&&"}, {"==", "!="}, {"<", "<=", ">", ">="}, {"+", "-"}, {"*", "/"}]
TOKEN = re.compile(r"\s*(?:(?P<num>\d+)|(?P<id>[A-Za-z_]\w*)|(?P<op>&&|\|\||==|!=|<=|>=|[-+*/<>!(){};=]))")


class ParseError(Exception):
    pass


def tokenize(src: str):
    pos, out = 0, []
    while pos < len(src):
        if src[pos:].strip() == "":
            break
        m = TOKEN.match(src, pos)
        if not m:
            raise ParseError(f"bad character at {pos}")
        pos = m.end()
        out.append(("num", m["num"]) if m["num"] else ("id", m["id"]) if m["id"] else ("op", m["op"]))
    return out


class _Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("eof", "")

    def eat(self, val=None):
        tok = self.peek()
        if val is not None and tok[1] != val:
            raise ParseError(f"expected {val!r} got {tok[1]!r}")
        self.i += 1
        return tok

    def program(self):
        stmts = []
        while self.peek()[0] != "eof":
            stmts.append(self.stmt())
        return stmts

    def block(self):
        self.eat("{")
        stmts = []
        while self.peek()[1] != "}":
            if self.peek()[0] == "eof":
                raise ParseError("unclosed block")
            stmts.append(self.stmt())
        self.eat("}")
        return ("Block", stmts)

    def stmt(self):
        k, v = self.peek()
        if v in ("int", "bool") and self.peek(1)[0] == "id":
            self.eat()
            name = self.eat()[1]
            self.eat("=")
            e = self.expr()
            self.eat(";")
            return ("Decl", name, v, e)
        if v == "print":
            self.eat(); self.eat("(")
            e = self.expr()
            self.eat(")"); self.eat(";")
            return ("Print", e)
        if v == "if":
            self.eat(); self.eat("(")
            c = self.expr()
            self.eat(")")
            th = self.block()
            el = None
            if self.peek()[1] == "else":
                self.eat()
                el = self.block()
            return ("If", c, th, el)
        if v == "{":
            return self.block()
        if k == "id" and self.peek(1)[1] == "=":
            name = self.eat()[1]
            self.eat("=")
            e = self.expr()
            self.eat(";")
            return ("Assign", name, e)
        raise ParseError(f"unexpected {v!r}")

    def expr(self, level=0):
        if level == len(PREC):
            return self.unary()
        left = self.expr(level + 1)
        while self.peek()[0] == "op" and self.peek()[1] in PREC[level]:
            op = self.eat()[1]
            right = self.expr(level + 1)
            left = ("Bin", op, left, right)
        return left

    def unary(self):
        k, v = self.peek()
        if k == "op" and v in ("!", "-"):
            self.eat()
            return ("Un", v, self.unary())
        return self.primary()

    def primary(self):
        k, v = self.eat()
        if k == "num":
            return ("Int", int(v))
        if v in ("true", "false"):
            return ("Bool", v == "true")
        if k == "id":
            return ("Id", v)
        if v == "(":
            e = self.expr()
            self.eat(")")
            return e
        raise ParseError(f"unexpected {v!r}")


class RefNode:
    def __init__(self, nid, kind, parent, role, **intr):
        self.id, self.kind, self.parent, self.role = nid, kind, parent, role
        self.children: list[tuple[str, str]] = []
        self.intr = intr


class RefModel:
    """Reference attribution of one program. `mode` selects a deliberately DAMAGED semantics used by the
    broken-rule-set audits: "env_skips_left" (statements receive their predecessor's INPUT environment)."""

    def __init__(self, source: str, mode: str | None = None):
        self.source, self.mode = source, mode
        ast = _Parser(tokenize(source)).program()
        self.nodes: dict[str, RefNode] = {}
        self._n = 0
        self.root = self._mk("Program", None, None)
        self._list(self.root, "body", ast)
        self.types, self.checks, self.binds, self.expected = {}, {}, {}, {}
        self.env_in, self.env_out, self.inner_env, self.scope = {}, {}, {}, {}
        self.syms: dict[str, tuple[str, str, str, str]] = {}          # decl node -> (name, type, status, scope)
        self._eval()

    # ------------------------------------------------------------------ numbering
    def _mk(self, kind, parent, role, **intr) -> str:
        nid = f"N{self._n}"
        self._n += 1
        self.nodes[nid] = RefNode(nid, kind, parent, role, **intr)
        if parent is not None:
            self.nodes[parent].children.append((role, nid))
        return nid

    def _pseudo(self, kind, owner, role) -> str:
        nid = f"{owner}.{role}"
        self.nodes[nid] = RefNode(nid, kind, owner, role)
        self.nodes[owner].children.append((role, nid))
        return nid

    def _list(self, owner, role, stmts):
        lst = self._pseudo("StmtList", owner, role)
        for k, s in enumerate(stmts):
            self._stmt(lst, f"s{k}", s)
        return lst

    def _stmt(self, parent, role, s):
        t = s[0]
        if t == "Decl":
            n = self._mk("Declaration", parent, role, name=s[1], declared_type=s[2])
            self._expr(n, "initializer", s[3])
        elif t == "Assign":
            n = self._mk("Assignment", parent, role)
            lhs = self._pseudo("LHS", n, "lhs")
            self.nodes[lhs].intr = {"name": s[1]}
            self._expr(n, "rhs", s[2])
        elif t == "Print":
            n = self._mk("Print", parent, role)
            self._expr(n, "value", s[1])
        elif t == "If":
            n = self._mk("If", parent, role)
            self._expr(n, "condition", s[1])
            self._block(n, "then", s[2])
            if s[3] is not None:
                self._block(n, "else", s[3])
        else:
            self._block(parent, role, s)

    def _block(self, parent, role, b):
        n = self._mk("Block", parent, role)
        self._list(n, "body", b[1])

    def _expr(self, parent, role, e):
        t = e[0]
        if t == "Int":
            self._mk("IntegerLiteral", parent, role, value=e[1])
        elif t == "Bool":
            self._mk("BooleanLiteral", parent, role, value=e[1])
        elif t == "Id":
            self._mk("Identifier", parent, role, name=e[1])
        elif t == "Un":
            n = self._mk("Unary", parent, role, operator=e[1])
            self._expr(n, "operand", e[2])
        else:
            n = self._mk("Binary", parent, role, operator=e[1])
            self._expr(n, "left", e[2])
            self._expr(n, "right", e[3])

    # ------------------------------------------------------------------ semantics (environment passing)
    def kids(self, nid):
        return dict(self.nodes[nid].children)

    def _eval(self):
        root = self.root
        env0 = (("global", ()),)
        self.env_in[root] = env0
        self.scope[root] = "FS:global"
        body = self.kids(root)["body"]
        out = self._stmts(body, env0)
        self.env_out[root] = out

    @staticmethod
    def _lookup(env, name):
        for _, syms in reversed(env):       # frames are stored outermost-first; innermost wins
            for n, t, d in syms:
                if n == name:
                    return (d, t)
        return None

    def _stmts(self, lst, env):
        self.env_in[lst] = env
        cur = env
        order = [c for _, c in sorted(self.nodes[lst].children, key=lambda rc: int(rc[0][1:]))]
        for idx, stmt in enumerate(order):
            given = cur
            if self.mode == "env_skips_left" and idx > 0:
                given = self.env_in[order[idx - 1]]          # the damaged rule hands on the predecessor's INPUT environment
            cur = self._stmt_eval(stmt, given)
        self.env_out[lst] = cur if order else env
        return self.env_out[lst]

    def _spread(self, nid, env):
        self.env_in[nid] = env

    def _stmt_eval(self, nid, env):
        n = self.nodes[nid]
        k = self.kids(nid)
        self.env_in[nid] = env
        if n.kind == "Declaration":
            init = k["initializer"]
            it = self._expr_eval(init, env)
            self.expected[init] = n.intr["declared_type"]
            self.checks[nid] = self._compat(n.intr["declared_type"], it)
            top_name, top = env[-1]
            dup = any(s[0] == n.intr["name"] for s in top)
            self.syms[nid] = (n.intr["name"], n.intr["declared_type"], "DUPLICATE" if dup else "CANONICAL", top_name)
            out = env if dup else env[:-1] + ((top_name, top + ((n.intr["name"], n.intr["declared_type"], nid),)),)
            self.env_out[nid] = out
            return out
        if n.kind == "Assignment":
            lhs, rhs = k["lhs"], k["rhs"]
            self.env_in[lhs] = env
            lt = self._id_eval(lhs, env)
            self.expected[rhs] = lt
            rt = self._expr_eval(rhs, env)
            self.checks[nid] = self._compat(lt, rt)
        elif n.kind == "Print":
            t = self._expr_eval(k["value"], env)
            self.checks[nid] = "UNKNOWN" if t == "UNKNOWN" else "VALID"
        elif n.kind == "If":
            c = k["condition"]
            t = self._expr_eval(c, env)
            self.expected[c] = "bool"
            self.checks[nid] = self._compat("bool", t)
            self._block_eval(k["then"], env)
            if "else" in k:
                self._block_eval(k["else"], env)
        elif n.kind == "Block":
            self._block_eval(nid, env)
        self.env_out[nid] = env
        return env

    def _block_eval(self, nid, env):
        self.env_in[nid] = env
        inner = env + ((nid, ()),)
        self.inner_env[nid] = inner
        self.scope[nid] = f"FS:{nid}"
        body = self.kids(nid)["body"]
        self._stmts(body, inner)
        self.env_out[nid] = env

    def _id_eval(self, nid, env):
        n = self.nodes[nid]
        self.env_in[nid] = env
        hit = self._lookup(env, n.intr["name"])
        self.binds[nid] = hit[0] if hit else "UNRESOLVED"
        t = hit[1] if hit else "UNKNOWN"
        self.types[nid] = t
        return t

    def _expr_eval(self, nid, env):
        n = self.nodes[nid]
        self.env_in[nid] = env
        k = n.kind
        if k == "IntegerLiteral":
            t = "int"
        elif k == "BooleanLiteral":
            t = "bool"
        elif k == "Identifier":
            return self._id_eval(nid, env)
        elif k == "Unary":
            (_, ch), = n.children
            ot = self._expr_eval(ch, env)
            need = "bool" if n.intr["operator"] == "!" else "int"
            if ot == "UNKNOWN":
                t, chk = "UNKNOWN", "UNKNOWN"
            else:
                good = ot == need
                t, chk = (ot if good else "UNKNOWN"), ("VALID" if good else "INVALID")
            self.checks[nid] = chk
        else:
            ks = self.kids(nid)
            lt, rt = self._expr_eval(ks["left"], env), self._expr_eval(ks["right"], env)
            t, self.checks[nid] = self._bin(n.intr["operator"], lt, rt)
        self.types[nid] = t
        return t

    @staticmethod
    def _bin(op, lt, rt):
        if op in EQ:
            if "UNKNOWN" in (lt, rt):
                return "UNKNOWN", "UNKNOWN"
            return ("bool", "VALID") if lt == rt else ("UNKNOWN", "INVALID")
        need = "int" if op in ARITH | REL else "bool"
        res = "int" if op in ARITH else "bool"
        known = [t for t in (lt, rt) if t != "UNKNOWN"]
        if any(t != need for t in known):
            return "UNKNOWN", "INVALID"
        if len(known) < 2:
            return "UNKNOWN", "UNKNOWN"
        return res, "VALID"

    @staticmethod
    def _compat(expected, actual):
        if "UNKNOWN" in (expected, actual):
            return "UNKNOWN"
        return "VALID" if expected == actual else "INVALID"

    # ------------------------------------------------------------------ structure
    def walk(self):
        def rec(nid):
            yield nid
            for _, c in self.nodes[nid].children:
                yield from rec(c)
        return list(rec(self.root))

    def parent_of(self, nid):
        return self.nodes[nid].parent

    def kind(self, nid):
        return self.nodes[nid].kind

    def ast_links(self) -> int:
        return len(self.walk()) - 1

    def ids_of(self, *kinds):
        return [n for n in self.walk() if self.nodes[n].kind in kinds]

    # ------------------------------------------------------------------ hand-authored instance catalog
    def instances(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for nid in self.walk():
            n = self.nodes[nid]
            for a in sorted(ATTRS_BY_KIND[n.kind]):
                if a in INTRINSIC:
                    continue
                if a == "expected_type":
                    continue
                out[f"{nid}.{a}"] = a
            if n.kind in EXPR_KINDS and self._expected_here(nid):
                out[f"{nid}.expected_type"] = "expected_type"
        return out

    def _expected_here(self, nid) -> bool:
        p = self.nodes[nid].parent
        if p is None:
            return False
        pk, role = self.nodes[p].kind, self.nodes[nid].role
        return (pk == "Declaration" and role == "initializer") or (pk == "Assignment" and role == "rhs") or (pk == "If" and role == "condition")

    # ------------------------------------------------------------------ hand-authored dependency edges
    def edges(self, damaged: str | None = None) -> set[tuple[str, str]]:
        """What each attribute needs, written from the language's semantics. `damaged` = "cycle" reproduces the
        cyclic rule set (literal type from context, context from the initializer's type) by hand."""
        E: set[tuple[str, str]] = set()

        def e(a, b):
            E.add((a, b))

        for nid in self.walk():
            n = self.nodes[nid]
            k = self.kids(nid)
            K = n.kind
            if K == "Program":
                e(f"{nid}.env_in", f"{nid}.body.env_in")
                e(f"{k['body']}.env_out", f"{nid}.env_out")
                e(f"{nid}.env_in", f"{nid}.scope")
            elif K == "StmtList":
                ch = [c for _, c in sorted(n.children, key=lambda rc: int(rc[0][1:]))]
                if not ch:
                    e(f"{nid}.env_in", f"{nid}.env_out")
                else:
                    e(f"{nid}.env_in", f"{ch[0]}.env_in")
                    for prev, cur in zip(ch, ch[1:]):
                        e(f"{prev}.env_in" if damaged == "env_skips_left" else f"{prev}.env_out", f"{cur}.env_in")
                    e(f"{ch[-1]}.env_out", f"{nid}.env_out")
            elif K == "Declaration":
                i = k["initializer"]
                e(f"{nid}.env_in", f"{i}.env_in")
                e(f"{nid}.env_in", f"{nid}.symbol")
                e(f"{nid}.env_in", f"{nid}.env_out")
                e(f"{nid}.symbol", f"{nid}.env_out")
                e(f"{i}.expected_type", f"{nid}.check")
                e(f"{i}.type", f"{nid}.check")
                if damaged == "cycle":
                    e(f"{i}.type", f"{i}.expected_type")
            elif K == "Assignment":
                l, r = k["lhs"], k["rhs"]
                e(f"{nid}.env_in", f"{l}.env_in")
                e(f"{nid}.env_in", f"{r}.env_in")
                e(f"{l}.type", f"{r}.expected_type")
                e(f"{l}.type", f"{nid}.check")
                e(f"{r}.type", f"{nid}.check")
                e(f"{nid}.env_in", f"{nid}.env_out")
            elif K in ("LHS", "Identifier"):
                e(f"{nid}.env_in", f"{nid}.symbol")
                e(f"{nid}.symbol", f"{nid}.type")
            elif K == "Binary":
                for r in ("left", "right"):
                    e(f"{nid}.env_in", f"{k[r]}.env_in")
                    e(f"{k[r]}.type", f"{nid}.type")
                    e(f"{k[r]}.type", f"{nid}.check")
            elif K == "Unary":
                o = k["operand"]
                e(f"{nid}.env_in", f"{o}.env_in")
                e(f"{o}.type", f"{nid}.type")
                e(f"{o}.type", f"{nid}.check")
            elif K == "Print":
                v = k["value"]
                e(f"{nid}.env_in", f"{v}.env_in")
                e(f"{v}.type", f"{nid}.check")
                e(f"{nid}.env_in", f"{nid}.env_out")
            elif K == "If":
                c = k["condition"]
                for r in ("condition", "then", "else"):
                    if r in k:
                        e(f"{nid}.env_in", f"{k[r]}.env_in")
                e(f"{c}.expected_type", f"{nid}.check")
                e(f"{c}.type", f"{nid}.check")
                e(f"{nid}.env_in", f"{nid}.env_out")
            elif K == "Block":
                e(f"{nid}.env_in", f"{nid}.inner_env")
                e(f"{nid}.inner_env", f"{nid}.scope")
                e(f"{nid}.env_in", f"{k['body']}.env_in")
                e(f"{nid}.env_in", f"{nid}.env_out")
            if damaged == "cycle" and K == "IntegerLiteral" and self._expected_here(nid):
                e(f"{nid}.expected_type", f"{nid}.type")
        return E

    # ------------------------------------------------------------------ graph algorithms (own code)
    def succ(self, edges=None):
        s: dict[str, list[str]] = {}
        for a, b in (edges if edges is not None else self.edges()):
            s.setdefault(a, []).append(b)
            s.setdefault(b, [])
        return s

    def descendants(self, x, edges=None):
        s, seen, stack = self.succ(edges), set(), [x]
        while stack:
            for y in s.get(stack.pop(), ()):
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        return seen

    def ancestors(self, x, edges=None):
        es = edges if edges is not None else self.edges()
        rev = [(b, a) for a, b in es]
        return self.descendants(x, rev)

    def preds(self, x, edges=None):
        return sorted(a for a, b in (edges if edges is not None else self.edges()) if b == x)

    def has_cycle(self, edges=None) -> bool:
        return bool(self.cycle_members(edges))

    def cycle_members(self, edges=None) -> set[str]:
        es = edges if edges is not None else self.edges()
        nodes = {x for ab in es for x in ab}
        return {x for x in nodes if x in self.descendants(x, es)}

    def valid_order(self, order, universe, edges=None) -> bool:
        es = edges if edges is not None else self.edges()
        if sorted(order) != sorted(universe):
            return False
        pos = {x: i for i, x in enumerate(order)}
        return all(pos[a] < pos[b] for a, b in es if a in pos and b in pos)

    def random_orders(self, universe, n, seed=0, edges=None):
        es = edges if edges is not None else self.edges()
        rnd, out = random.Random(seed), []
        U = set(universe)
        for _ in range(n):
            indeg = {u: 0 for u in U}
            succ: dict[str, list[str]] = {u: [] for u in U}
            for a, b in es:
                if a in U and b in U:
                    indeg[b] += 1
                    succ[a].append(b)
            ready = [u for u in U if indeg[u] == 0]
            order = []
            while ready:
                x = ready.pop(rnd.randrange(len(ready)))
                order.append(x)
                for y in succ[x]:
                    indeg[y] -= 1
                    if indeg[y] == 0:
                        ready.append(y)
            out.append(order)
        return out

    def count_valid_orders(self, universe, edges=None) -> int:
        es = edges if edges is not None else self.edges()
        return sum(1 for p in permutations(sorted(universe)) if self.valid_order(list(p), universe, es))

    # ------------------------------------------------------------------ value texts (own formatting)
    def env_text(self, env) -> str:
        return " | ".join(f"FS:{label} {{{', '.join(f'{n}:{t}' for n, t, _ in syms)}}}" for label, syms in reversed(env))

    def value_text(self, iid: str) -> str:
        nid, attr = iid.rsplit(".", 1)
        if attr == "env_in":
            return self.env_text(self.env_in[nid])
        if attr == "env_out":
            return self.env_text(self.env_out[nid])
        if attr == "inner_env":
            return self.env_text(self.inner_env[nid])
        if attr == "type":
            return self.types[nid]
        if attr == "expected_type":
            return self.expected[nid]
        if attr == "check":
            return self.checks[nid]
        if attr == "scope":
            return self.scope[nid]
        if attr == "symbol":
            if self.nodes[nid].kind == "Declaration":
                name, t, status, scope = self.syms[nid]
                return f"FSY:{nid}: {name} : {t}" + (" [DUPLICATE]" if status == "DUPLICATE" else "")
            b = self.binds[nid]
            if b == "UNRESOLVED":
                return f"UNKNOWN_REFERENCE({self.nodes[nid].intr['name']})"
            name, t, _, _ = self.syms[b]
            return f"FSY:{b}: {name} : {t}"
        raise KeyError(iid)

    def all_values(self) -> dict[str, str]:
        return {i: self.value_text(i) for i in self.instances()}

    def semantic_status(self) -> str:
        unresolved = any(v == "UNRESOLVED" for v in self.binds.values())
        dup = any(s[2] == "DUPLICATE" for s in self.syms.values())
        bad = any(v == "INVALID" for v in self.checks.values())
        return "ANALYSIS_COMPLETED_WITH_ERRORS" if (unresolved or dup or bad) else "ANALYSIS_COMPLETED_CLEAN"


# ------------------------------------------------------------------------------------------------ self-test
if __name__ == "__main__":
    import sys
    m = RefModel("int x = 3;\nprint(x);")
    assert m.value_text("N4.symbol") == "FSY:N1: x : int" and m.types["N4"] == "int", "basic"
    assert m.walk() == ["N0", "N0.body", "N1", "N2", "N3", "N4"], m.walk()
    assert len(m.instances()) == 18 and len(m.edges()) == 17, (len(m.instances()), len(m.edges()))
    assert RefModel("print(3 + 4);").count_valid_orders(["N3.type", "N4.type", "N2.type"]) == 2
    assert RefModel("x = 1;", mode=None).binds["N1.lhs"] == "UNRESOLVED"
    print("reference model self-test OK")
    sys.exit(0)
