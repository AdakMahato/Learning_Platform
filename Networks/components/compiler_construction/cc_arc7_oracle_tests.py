"""Arc 7 INDEPENDENT reference model (test-only oracle) + differential test.

`RefModel` re-derives scopes, symbols, bindings, expression types and
primary/dependent diagnostics from SOURCE TEXT using a completely separate,
deliberately naive implementation: a regex tokenizer, brace counting, a tiny
precedence-climbing expression parser and its own operator-signature
encoding. It imports NOTHING from the Arc 7 semantic modules (only the
fixture source strings are shared, as data). It is written from the Arc 7
specification (Parts 8-11), not from the analyzer.

Two uses:
  1. `python -m components.compiler_construction.cc_arc7_oracle_tests`
     differential-tests the production analyzer against this model on every
     fixture plus generated programs.
  2. `cc_arc7_answer_key_tests` imports `RefModel` to independently check the
     answer key of every graded assessment stage.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(r"\s+|//[^\n]*|(?P<id>[A-Za-z_]\w*)|(?P<int>\d+)|(?P<op>==|!=|<=|>=|&&|\|\||[-+*/=<>!(){};])")
_KEYWORDS = {"int", "bool", "print", "if", "else", "true", "false"}
_ARITH, _REL, _EQ, _LOG = {"+", "-", "*", "/"}, {"<", "<=", ">", ">="}, {"==", "!="}, {"&&", "||"}


class Tok:
    def __init__(self, text: str, kind: str, start: int, end: int, line: int, col: int, idx: int):
        self.text, self.kind, self.start, self.end, self.line, self.col, self.idx = text, kind, start, end, line, col, idx


def lex(src: str) -> list[Tok]:
    toks, pos = [], 0
    while pos < len(src):
        m = _TOKEN.match(src, pos)
        if not m:
            raise ValueError(f"lexical error at {pos}")
        if m.lastgroup:
            text = m.group()
            kind = "kw" if text in _KEYWORDS else m.lastgroup
            line = src.count("\n", 0, pos) + 1
            col = pos - (src.rfind("\n", 0, pos) + 1) + 1
            toks.append(Tok(text, kind, pos, m.end(), line, col, len(toks)))
        pos = m.end()
    return toks


class Node:
    def __init__(self, kind, first, last, op=None, kids=(), tok=None, lit=None):
        self.kind, self.first, self.last, self.op, self.kids, self.tok, self.lit = kind, first, last, op, list(kids), tok, lit
        self.type = None
        self.sym = None       # resolved symbol (id nodes)
        self.failure = None   # 'undeclared' | 'later' (id nodes)


def _apply(op: str, ts: list[str]) -> str:
    """Independent encoding of the V1 type rules. Returns int|bool|invalid|unresolved."""
    if op == "!":
        t = ts[0]
        if t in ("unresolved", "invalid"):
            return "unresolved"
        return "bool" if t == "bool" else "invalid"
    a, b = ts
    a = "unresolved" if a == "invalid" else a
    b = "unresolved" if b == "invalid" else b
    need = "int" if op in _ARITH | _REL else "bool" if op in _LOG else None
    result = "int" if op in _ARITH else "bool"
    if a != "unresolved" and b != "unresolved":
        if need is None:               # equality: same known type
            return "bool" if a == b else "invalid"
        return result if a == need and b == need else "invalid"
    if need is None:                   # equality with an unresolved side can still be valid
        return "unresolved"
    known = [t for t in (a, b) if t != "unresolved"]
    return "invalid" if any(t != need for t in known) else "unresolved"


class RefModel:
    def __init__(self, src: str):
        self.src = src
        self.toks = lex(src)
        self.i = 0
        self.scopes: list[dict] = []
        self.syms: list[dict] = []
        self.uses: list[dict] = []        # every non-declaration name occurrence, source order
        self.stmts: list[dict] = []       # statement-level expression checks, source order
        self.roots: list[Node] = []
        self._canon: dict[tuple[int, str], dict] = {}
        self._new_scope(None, "program", 0)
        self._block_body(0)
        self._resolve()
        self._type_all()
        self._diagnose()

    # ---- parsing (structure only) -------------------------------------------------
    def _peek(self, k=0):
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def _eat(self, text=None):
        if self.i >= len(self.toks):
            raise ValueError("unexpected end of input")
        t = self.toks[self.i]
        if text is not None and t.text != text:
            raise ValueError(f"expected {text}, got {t.text}")
        self.i += 1
        return t

    def _new_scope(self, parent, origin, start_line):
        sid = len(self.scopes)
        depth = 0 if parent is None else self.scopes[parent]["depth"] + 1
        self.scopes.append({"id": sid, "parent": parent, "depth": depth, "origin": origin, "line": start_line})
        return sid

    def _block_body(self, scope: int):
        while self._peek() is not None and self._peek().text != "}":
            self._statement(scope)

    def _block(self, scope: int, origin: str):
        lb = self._eat("{")
        sid = self._new_scope(scope, origin, lb.line)
        self._block_body(sid)
        self._eat("}")
        return sid

    def _statement(self, scope: int):
        t = self._peek()
        if t.text in ("int", "bool"):
            self._eat()
            name = self._eat()
            self._eat("=")
            expr = self._expr(scope)
            semi = self._eat(";")
            self.syms.append({"name": name.text, "type": t.text, "scope": scope, "line": name.line, "col": name.col,
                              "end": semi.idx, "start_tok": t.idx, "status": "canonical", "dup_of": None, "shadows": None, "id": len(self.syms) + 1, "expr": expr})
            self.stmts.append({"kind": "decl", "expr": expr, "sym": self.syms[-1], "tok": t})
        elif t.text == "print":
            self._eat(); self._eat("(")
            expr = self._expr(scope)
            self._eat(")"); self._eat(";")
            self.stmts.append({"kind": "print", "expr": expr})
        elif t.text == "if":
            self._eat(); self._eat("(")
            expr = self._expr(scope)
            self._eat(")")
            self.stmts.append({"kind": "cond", "expr": expr})
            self._block(scope, "if-then")
            if self._peek() is not None and self._peek().text == "else":
                self._eat()
                self._block(scope, "if-else")
        elif t.text == "{":
            self._block(scope, "block")
        elif t.kind == "id":
            target = self._eat()
            self._eat("=")
            expr = self._expr(scope)
            semi = self._eat(";")
            use = {"name": target.text, "tok": target, "scope": scope, "role": "target", "node": None}
            self.uses.append(use)
            self.stmts.append({"kind": "assign", "expr": expr, "use": use, "text": self.src[target.start:semi.end]})
        else:
            raise ValueError(f"bad statement start {t.text}")

    # ---- expressions (precedence climbing) ------------------------------------------------
    _LEVELS = [{"||"}, {"&&"}, {"==", "!="}, {"<", "<=", ">", ">="}, {"+", "-"}, {"*", "/"}]

    def _expr(self, scope, level=0):
        if level == len(self._LEVELS):
            return self._unary(scope)
        left = self._expr(scope, level + 1)
        while self._peek() is not None and self._peek().text in self._LEVELS[level]:
            op = self._eat()
            right = self._expr(scope, level + 1)
            left = Node("bin", left.first, right.last, op.text, [left, right])
        if level == 0:
            self.roots.append(left)
        return left

    def _unary(self, scope):
        t = self._peek()
        if t is None:
            raise ValueError("unexpected end of input")
        if t.text == "!":
            self._eat()
            inner = self._unary(scope)
            return Node("un", t, inner.last, "!", [inner])
        if t.text == "(":
            self._eat()
            inner = self._expr(scope, 0)
            self.roots.pop()   # parenthesised sub-expressions are not statement roots
            rp = self._eat(")")
            inner.first, inner.last = t, rp    # snippet text of a parenthesised operand includes its parentheses
            return inner
        self._eat()
        if t.kind not in ("int", "id") and t.text not in ("true", "false"):
            raise ValueError(f"unexpected {t.text}")
        if t.kind == "int":
            return Node("lit", t, t, lit="int")
        if t.text in ("true", "false"):
            return Node("lit", t, t, lit="bool")
        node = Node("id", t, t, tok=t)
        self.uses.append({"name": t.text, "tok": t, "scope": self._scope_of(t), "role": "use", "node": node})
        return node

    def _scope_of(self, tok):
        # scope in which a token sits: recompute by brace counting, independent of parse state
        stack = [0]
        made = 0
        pending = []
        for t in self.toks[: tok.idx]:
            if t.text == "{":
                made += 1
                stack.append(made)
            elif t.text == "}":
                stack.pop()
        return stack[-1]

    # ---- resolution ---------------------------------------------------------------------------
    def _chain(self, scope):
        out = []
        while scope is not None:
            out.append(scope)
            scope = self.scopes[scope]["parent"]
        return out

    def _resolve(self):
        self.uses.sort(key=lambda u: u["tok"].idx)
        # canonical / duplicate decisions in source order
        for s in self.syms:
            key = (s["scope"], s["name"])
            if key in self._canon:
                s["status"], s["dup_of"] = "duplicate", self._canon[key]["id"]
            else:
                self._canon[key] = s
                for anc in self._chain(self.scopes[s["scope"]]["parent"]):
                    o = self._canon.get((anc, s["name"]))
                    if o is not None and o["end"] < s["start_tok"]:
                        s["shadows"] = o["id"]
                        break
        for u in self.uses:
            tokidx = u["tok"].idx
            u["sym"], u["failure"] = None, None
            future = False
            for sc in self._chain(u["scope"]):
                c = self._canon.get((sc, u["name"]))
                if c is None:
                    continue
                if c["end"] < tokidx:
                    u["sym"] = c
                    break
                future = True
            if u["sym"] is None:
                u["failure"] = "later" if future else "undeclared"
            if u["node"] is not None:
                u["node"].sym, u["node"].failure = u["sym"], u["failure"]

    def _type_of(self, n: Node) -> str:
        if n.kind == "lit":
            n.type = n.lit
        elif n.kind == "id":
            n.type = n.sym["type"] if n.sym else "unresolved"
        else:
            n.type = _apply(n.op, [self._type_of(k) for k in n.kids])
        return n.type

    def _type_all(self):
        self.nodes: list[Node] = []

        def walk(n):
            for k in n.kids:
                walk(k)
            self._type_of(n)
            self.nodes.append(n)

        for s in self.stmts:
            walk(s["expr"])

    def text(self, n: Node) -> str:
        return self.src[n.first.start:n.last.end]

    # ---- diagnostics (independent policy implementation) ---------------------------------------------
    def _diagnose(self):
        prim: list[tuple[str, str, int]] = []        # (category, span text, position)
        for s in self.syms:
            if s["status"] == "duplicate":
                prim.append(("DUPLICATE_DECLARATION", s["name"], s["line"] * 1000 + s["col"]))
        for u in self.uses:
            if u["failure"]:
                cat = "USE_BEFORE_DECLARATION" if u["failure"] == "later" else "UNDECLARED_IDENTIFIER"
                prim.append((cat, u["name"], u["tok"].line * 1000 + u["tok"].col))

        def op_errors(n):
            for k in n.kids:
                op_errors(k)
            if n.kind in ("bin", "un") and n.type == "invalid":
                prim.append(("INVALID_OPERATOR_OPERANDS", self.text(n), n.first.line * 1000 + n.first.col))

        self.dependent: list[str] = []
        self.stmt_status: list[str] = []
        for s in self.stmts:
            op_errors(s["expr"])
            root = s["expr"]
            rt = root.type
            blocked = rt in ("unresolved", "invalid")
            kind = s["kind"]
            status = "OK"
            if kind == "decl":
                if not blocked and rt != s["sym"]["type"]:
                    status = "ERROR"
                    prim.append(("TYPE_MISMATCH", self.text(root), root.first.line * 1000 + root.first.col))
            elif kind == "assign":
                u = s["use"]
                if u["sym"] is None:
                    blocked = True
                elif not blocked and rt != u["sym"]["type"]:
                    status = "ERROR"
                    prim.append(("INVALID_ASSIGNMENT", self.text(root), root.first.line * 1000 + root.first.col))
            elif kind == "cond":
                if not blocked and rt != "bool":
                    status = "ERROR"
                    prim.append(("INVALID_CONDITION_TYPE", self.text(root), root.first.line * 1000 + root.first.col))
            if status == "OK" and blocked:
                status = "UNVERIFIABLE"
            self.stmt_status.append(status)
            if blocked:
                # a dependent diagnostic exists only if some cause is NOT the root expression itself
                causes = self._causes(root)
                if kind == "assign" and s["use"]["sym"] is None:
                    self.dependent.append(s["text"])       # an unresolved TARGET blocks the whole statement
                elif causes and not all(c is root for c in causes):
                    self.dependent.append(self.text(root))
        self.primary = sorted(prim, key=lambda p: p[2])

    def _causes(self, n: Node):
        out = []
        if n.kind == "id" and n.failure:
            out.append(n)
        if n.kind in ("bin", "un") and n.type == "invalid":
            out.append(n)
        for k in n.kids:
            out.extend(self._causes(k))
        return out

    # ---- convenience queries used by the answer-key oracle ------------------------------------------------
    def canonical(self):
        return [s for s in self.syms if s["status"] == "canonical"]

    def use_at(self, name: str, line: int, col: int):
        return next(u for u in self.uses if u["name"] == name and u["tok"].line == line and u["tok"].col == col)

    def sym_label(self, s: dict) -> str:
        return f"the `{s['name']}` declared on line {s['line']}"

    def scope_label(self, sid: int) -> str:
        sc = self.scopes[sid]
        return "SC0 - the global scope" if sid == 0 else f"SC{sid} - {sc['origin']} block starting on line {sc['line']}"

    def owned(self, sid: int) -> list[str]:
        return [s["name"] for s in self.syms if s["scope"] == sid and s["status"] == "canonical"]

    def visible_names(self, sid: int, tokidx: int) -> list[str]:
        seen: dict[str, dict] = {}
        for sc in self._chain(sid):
            for s in self.syms:
                if s["scope"] == sc and s["status"] == "canonical" and s["end"] < tokidx and s["name"] not in seen:
                    seen[s["name"]] = s
        return list(seen)

    def route(self, use: dict) -> list[int]:
        out = []
        for sc in self._chain(use["scope"]):
            out.append(sc)
            c = self._canon.get((sc, use["name"]))
            if c is not None and c["end"] < use["tok"].idx:
                break
        return out


# ---------------------------------------------------------------------------------------------------------------
# differential test: production analyzer vs the reference model
# ---------------------------------------------------------------------------------------------------------------

_TYPE_WORDS = {"int": "int", "bool": "bool", "unresolved": "UNKNOWN", "invalid": "UNKNOWN"}


def _differential(name: str, src: str, chk) -> None:
    from components.compiler_construction import cc_arc7_semantic_model as sm
    sp = sm.analyze_program(src)
    ref = RefModel(src)
    chk.check(f"{name}: scope tree (parent, depth, origin)",
              [(s.parent_scope_id, s.depth, s.origin) for s in sp.scopes] == [(("SC%d" % x["parent"]) if x["parent"] is not None else None, x["depth"], x["origin"]) for x in ref.scopes])
    chk.check(f"{name}: symbols (name, type, scope, status, duplicate_of, shadows)",
              [(s.name, s.declared_type, s.scope_id, s.status == "CANONICAL", s.duplicate_of, s.shadowed_symbol_id) for s in sp.symbols]
              == [(x["name"], x["type"], f"SC{x['scope']}", x["status"] == "canonical", (f"SY{x['dup_of']}" if x["dup_of"] else None), (f"SY{x['shadows']}" if x["shadows"] else None)) for x in ref.syms])
    got = [(b.name, b.symbol_id, b.failure_reason) for b in sp.bindings]
    want = [(u["name"], f"SY{u['sym']['id']}" if u["sym"] else None,
             None if u["sym"] else ("USE_BEFORE_DECLARATION" if u["failure"] == "later" else "UNDECLARED")) for u in ref.uses]
    chk.check(f"{name}: every binding (symbol or failure reason) in source order", got == want, f"{got} vs {want}")
    types_ref = sorted((ref.text(n), _TYPE_WORDS[n.type]) for n in ref.nodes)
    from components.compiler_construction import cc_arc7_ast_v1 as ast1
    types_got = sorted((ast1.span_text(sp.source, sp.node_index[nid].span), t.type) for nid, t in sp.expression_types.items())
    chk.check(f"{name}: every expression node's type", types_got == types_ref, f"{types_got} vs {types_ref}")
    prim_got = sorted((d.category, ast1.span_text(sp.source, d.span)) for d in sp.diagnostics if d.dependency_status == "PRIMARY")
    chk.check(f"{name}: primary diagnostics (category, span text)", prim_got == sorted((c, t) for c, t, _ in ref.primary), f"{prim_got} vs {ref.primary}")
    dep_got = sorted(ast1.span_text(sp.source, d.span) for d in sp.diagnostics if d.dependency_status == "DEPENDENT")
    chk.check(f"{name}: dependent diagnostics", dep_got == sorted(ref.dependent), f"{dep_got} vs {ref.dependent}")
    stat_got = [r.status for r in sp.statement_results if r.kind != "Print" or True]
    order = {"VarDeclaration": "decl", "Print": "print", "Assignment": "assign", "IfStatement": "cond"}
    chk.check(f"{name}: statement check outcomes", stat_got == ref.stmt_status, f"{stat_got} vs {ref.stmt_status}")


if __name__ == "__main__":
    import random
    from components.compiler_construction import cc_arc7_fixtures as F
    from components.compiler_construction import cc_arc7_language_v1 as L
    from components.compiler_construction.cc_arc7_test_kit import Checker

    c = Checker("oracle differential")
    for f in F.ALL_FIXTURES:
        if L.parse_v1(f.source).ok:
            _differential(f.fixture_id, f.source, c)
    # generated programs: random but well-formed, exercising every rule and scope shape
    rnd = random.Random(7)
    names = ["a", "b", "c", "x", "y"]

    def gen_expr(depth=0):
        r = rnd.random()
        if depth > 2 or r < 0.3:
            return rnd.choice(["1", "7", "true", "false", rnd.choice(names), rnd.choice(names), "zz"])
        if r < 0.4:
            return "!" + gen_expr(depth + 1)
        op = rnd.choice(["+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!=", "&&", "||"])
        e = f"{gen_expr(depth + 1)} {op} {gen_expr(depth + 1)}"
        return f"({e})" if rnd.random() < 0.4 else e

    def gen_block(depth=0, n=None):
        out = []
        for _ in range(n or rnd.randint(1, 4)):
            r = rnd.random()
            if r < 0.4:
                out.append(f"{rnd.choice(['int', 'bool'])} {rnd.choice(names)} = {gen_expr()};")
            elif r < 0.55:
                out.append(f"{rnd.choice(names)} = {gen_expr()};")
            elif r < 0.7:
                out.append(f"print({gen_expr()});")
            elif r < 0.85 and depth < 2:
                out.append(f"if ({gen_expr()}) {{ " + " ".join(gen_block(depth + 1)) + " }" + (" else { " + " ".join(gen_block(depth + 1)) + " }" if rnd.random() < 0.4 else ""))
            elif depth < 2:
                out.append("{ " + " ".join(gen_block(depth + 1)) + " }")
        return out

    made = 0
    for k in range(120):
        src = "\n".join(gen_block(0, rnd.randint(2, 6)))
        if L.parse_v1(src).ok:
            made += 1
            _differential(f"gen{k}", src, c)
    c.check("differential test analyzed at least 100 generated programs", made >= 100, str(made))
    c.finish()
