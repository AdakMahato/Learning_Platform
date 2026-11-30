"""Arc 13 test corpus (test support): hand-authored analysis cases with HAND-COMPUTED expectations, and seeded generators of ForgeIR programs (terminating: straight code, diamonds, counting loops) and
ForgeLang sources (nested blocks, shadowing, ifs).

Nothing here imports production Arc 13. Every hand case writes the instructions and, by reading the equations in the contract, the facts a correct analysis must produce at the listed program
points. Generators use a fixed-seed LCG (no clock, no randomness).

Expectation keys:  ("RD" | "LV-E" | "LV-O",  ("B1", "IN") | (3, "before") | (3, "after"))   with LV-E = liveness with the EMPTY boundary and LV-O = with the OBSERVABLE boundary; the value is the exact fact set.
A case's `vars` is "symbols" (default) or "all" (temporaries tracked too).

Self-test:  python -m components.compiler_construction.cc_arc13_corpus_tests
"""

from __future__ import annotations


class LCG:
    def __init__(self, seed: int):
        self.s = (seed * 2654435761 + 12345) % (2 ** 31)

    def next(self, n: int) -> int:
        self.s = (self.s * 1103515245 + 12345) % (2 ** 31)
        return (self.s >> 8) % n


def S(*xs):
    return frozenset(xs)


LOOP = ["CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1", "BIN t6, t4, +, t5",
        "WRITE S_1, t6", "PRINT t6", "JUMP L_top", "LABEL L_out"]
DIAMOND = ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, true", "CJUMP t1, L_t, L_e", "LABEL L_t", "CONST t2, 2", "WRITE S_1, t2", "LABEL L_e", "READ t3, S_1", "PRINT t3"]

# (name, instruction lines, vars policy, {expectation key: exact fact set})
HAND: list[tuple[str, list[str], str, dict]] = [
    ("one_definition", ["CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"], "symbols",
     {("RD", ("B0", "IN")): S(), ("RD", ("B0", "OUT")): S("D1"), ("RD", (2, "before")): S("D1"), ("LV-E", (2, "before")): S("S_1"), ("LV-E", (2, "after")): S(), ("LV-E", (1, "after")): S("S_1"),
      ("LV-E", ("B0", "IN")): S(), ("LV-O", (3, "after")): S("S_1"), ("LV-O", ("B0", "IN")): S()}),
    ("redefinition_kills", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"], "symbols",
     {("RD", ("B0", "OUT")): S("D2"), ("RD", (3, "before")): S("D1"), ("RD", (4, "before")): S("D2"), ("LV-E", (1, "after")): S(), ("LV-E", (3, "after")): S("S_1"), ("LV-O", (1, "after")): S(), ("LV-O", (3, "after")): S("S_1")}),
    ("two_variables", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_2, t1", "READ t2, S_1", "PRINT t2"], "symbols",
     {("RD", ("B0", "OUT")): S("D1", "D2"), ("LV-E", (3, "after")): S("S_1"), ("LV-O", (3, "after")): S("S_1", "S_2"), ("LV-E", (1, "after")): S("S_1"), ("LV-O", (1, "after")): S("S_1"), ("LV-E", (3, "before")): S("S_1")}),
    ("diamond_merge", DIAMOND, "symbols",
     {("RD", ("B0", "OUT")): S("D1"), ("RD", ("B1", "IN")): S("D1"), ("RD", ("B1", "OUT")): S("D2"), ("RD", ("B2", "IN")): S("D1", "D2"), ("RD", (8, "before")): S("D1", "D2"),
      ("LV-E", ("B2", "IN")): S("S_1"), ("LV-E", ("B1", "IN")): S(), ("LV-E", ("B1", "OUT")): S("S_1"), ("LV-E", ("B0", "OUT")): S("S_1"), ("LV-E", ("B0", "IN")): S()}),
    ("use_in_one_arm", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, true", "CJUMP t1, L_a, L_b", "LABEL L_a", "READ t2, S_1", "PRINT t2", "LABEL L_b", "CONST t3, 9", "PRINT t3"], "symbols",
     {("LV-E", ("B1", "IN")): S("S_1"), ("LV-E", ("B2", "IN")): S(), ("LV-E", ("B0", "OUT")): S("S_1"), ("LV-E", ("B1", "OUT")): S(), ("RD", ("B2", "IN")): S("D1"), ("LV-O", ("B2", "IN")): S("S_1"),
      ("LV-O", ("B1", "OUT")): S("S_1")}),
    ("counting_loop", LOOP, "symbols",
     {("RD", ("B0", "OUT")): S("D1"), ("RD", ("B1", "IN")): S("D1", "D2"), ("RD", ("B2", "IN")): S("D1", "D2"), ("RD", ("B2", "OUT")): S("D2"), ("RD", ("B3", "IN")): S("D1", "D2"),
      ("LV-E", ("B1", "IN")): S("S_1"), ("LV-E", ("B0", "OUT")): S("S_1"), ("LV-E", ("B2", "IN")): S("S_1"), ("LV-E", ("B2", "OUT")): S("S_1"), ("LV-E", ("B3", "IN")): S(), ("LV-E", ("B1", "OUT")): S("S_1"),
      ("LV-E", ("B0", "IN")): S()}),
    ("unreachable_definition", ["CONST t9, 0", "WRITE S_1, t9", "JUMP L", "CONST t0, 1", "WRITE S_1, t0", "LABEL L", "READ t1, S_1", "PRINT t1"], "symbols",
     {("RD", ("B1", "IN")): S(), ("RD", ("B1", "OUT")): S("D2"), ("RD", ("B2", "IN")): S("D1", "D2"), ("LV-E", ("B1", "IN")): S(), ("LV-E", ("B0", "OUT")): S("S_1"), ("LV-E", ("B2", "IN")): S("S_1")}),
    ("single_block_boundary", ["CONST t0, 5", "WRITE S_1, t0"], "symbols",
     {("RD", ("B0", "OUT")): S("D1"), ("LV-E", ("B0", "OUT")): S(), ("LV-E", ("B0", "IN")): S(), ("LV-O", ("B0", "OUT")): S("S_1"), ("LV-O", ("B0", "IN")): S()}),
    ("self_loop_block", ["LABEL L", "READ t0, S_1", "WRITE S_1, t0", "JUMP L"], "symbols",
     {("RD", ("B0", "IN")): S("D1"), ("RD", ("B0", "OUT")): S("D1"), ("LV-E", ("B0", "IN")): S("S_1"), ("LV-E", ("B0", "OUT")): S("S_1")}),
    ("unreachable_use_is_not_live", ["CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"], "all",
     {("LV-E", ("B1", "IN")): S("t0"), ("LV-E", ("B0", "OUT")): S(), ("LV-E", ("B2", "IN")): S(), ("RD", ("B0", "OUT")): S("D1"), ("RD", ("B1", "IN")): S(), ("RD", ("B2", "IN")): S("D1")}),
    ("temporaries_tracked", ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"], "all",
     {("RD", ("B0", "OUT")): S("D1", "D2", "D3"), ("LV-E", (2, "before")): S("t0", "t1"), ("LV-E", (1, "after")): S("t0", "t1"), ("LV-E", (0, "after")): S("t0"), ("LV-E", ("B0", "IN")): S(), ("LV-E", (3, "before")): S("t2")}),
    ("symbols_only_ignores_temporaries", ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"], "symbols",
     {("RD", ("B0", "OUT")): S(), ("LV-E", (2, "before")): S()}),
    ("use_before_def_in_block", ["READ t0, S_1", "CONST t1, 4", "WRITE S_1, t1"], "symbols",
     {("RD", (0, "before")): S(), ("RD", ("B0", "OUT")): S("D1"), ("LV-E", ("B0", "IN")): S("S_1"), ("LV-E", (1, "after")): S()}),
    ("write_then_branch_reads_other", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_2, t1", "CONST t2, true", "CJUMP t2, L_a, L_b", "LABEL L_a", "READ t3, S_2", "PRINT t3", "LABEL L_b", "READ t4, S_1", "PRINT t4"], "symbols",
     {("LV-E", ("B1", "IN")): S("S_2", "S_1"), ("LV-E", ("B2", "IN")): S("S_1"), ("LV-E", ("B0", "OUT")): S("S_1", "S_2"), ("RD", ("B2", "IN")): S("D1", "D2")}),
    ("nested_loop_like_double_backedge", ["CONST t0, 0", "WRITE S_1, t0", "LABEL L1", "CONST t1, 1", "WRITE S_2, t1", "LABEL L2", "READ t2, S_2", "CONST t3, 2", "BIN t4, t2, +, t3", "WRITE S_2, t4", "READ t5, S_1", "CONST t6, true",
                                          "CJUMP t6, L2, L3", "LABEL L3", "CONST t7, true", "CJUMP t7, L1, L4", "LABEL L4", "READ t8, S_2", "PRINT t8"], "symbols",
     {("RD", ("B2", "IN")): S("D1", "D2", "D3"), ("RD", ("B4", "IN")): S("D1", "D3"), ("RD", ("B1", "IN")): S("D1", "D3"), ("LV-E", ("B0", "OUT")): S("S_1"), ("LV-E", ("B3", "IN")): S("S_1", "S_2"), ("LV-E", ("B2", "IN")): S("S_1", "S_2")}),
    ("empty_program", [], "symbols", {}),
]

# a tiny hand-stated MAY / MUST contrast: facts at the join of two predecessors
MAY_MUST = {"preds": ({"D1", "D2"}, {"D2", "D3"}), "may": {"D1", "D2", "D3"}, "must": {"D2"}}


# ---------------------------------------------------------------------------------------------------- generators
def gen_ir(seed: int) -> list[str]:
    """A random TERMINATING ForgeIR program over symbols S_1, S_2 (data) and S_3 (loop counters): straight code, diamonds and counting loops, with fresh temporaries and labels. Every symbol is written first, so
    the program runs to a normal halt on the machine."""
    r = LCG(seed + 7000)
    L: list[str] = ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_2, t1"]
    t = [2]
    lab = [0]

    def T():
        t[0] += 1
        return f"t{t[0] - 1}"

    def sym():
        return ("S_1", "S_2")[r.next(2)]

    def straight(k):
        for _ in range(k):
            c = r.next(5)
            if c == 0:
                x = T()
                L.extend([f"CONST {x}, {r.next(7)}", f"WRITE {sym()}, {x}"])
            elif c == 1:
                x = T()
                L.extend([f"READ {x}, {sym()}", f"PRINT {x}"])
            elif c == 2:
                a, b, d = T(), T(), T()
                L.extend([f"READ {a}, {sym()}", f"CONST {b}, {1 + r.next(4)}", f"BIN {d}, {a}, +, {b}", f"WRITE {sym()}, {d}"])
            elif c == 3:
                x, y = T(), T()
                L.extend([f"READ {x}, {sym()}", f"WRITE {sym()}, {x}"])
                del y
            else:
                x = T()
                L.extend([f"READ {x}, {sym()}"])

    def diamond(depth):
        k = lab[0]
        lab[0] += 1
        a, b, c = T(), T(), T()
        L.extend([f"READ {a}, {sym()}", f"CONST {b}, {1 + r.next(5)}", f"BIN {c}, {a}, >, {b}", f"CJUMP {c}, L_t{k}, L_e{k}", f"LABEL L_t{k}"])
        body(depth + 1)
        if r.next(2):
            L.extend([f"JUMP L_j{k}", f"LABEL L_e{k}"])
            body(depth + 1)
            L.append(f"LABEL L_j{k}")
        else:
            L.append(f"LABEL L_e{k}")

    def loop(depth):
        k = lab[0]
        lab[0] += 1
        z, a, b, c = T(), T(), T(), T()
        L.extend([f"CONST {z}, 0", f"WRITE S_3, {z}", f"LABEL L_top{k}", f"READ {a}, S_3", f"CONST {b}, {2 + r.next(2)}", f"BIN {c}, {a}, <, {b}", f"CJUMP {c}, L_body{k}, L_out{k}", f"LABEL L_body{k}"])
        body(depth + 1)
        d, e, f = T(), T(), T()
        L.extend([f"READ {d}, S_3", f"CONST {e}, 1", f"BIN {f}, {d}, +, {e}", f"WRITE S_3, {f}", f"JUMP L_top{k}", f"LABEL L_out{k}"])

    def body(depth):
        for _ in range(1 + r.next(2)):
            c = r.next(6)
            if depth < 2 and c == 0:
                diamond(depth)
            elif depth < 1 and c == 1:
                loop(depth)
            else:
                straight(1 + r.next(3))

    for _ in range(1 + r.next(3)):
        body(0)
    straight(1)
    L.append(f"READ {T()}, S_1")
    return L


NAMES = ("a", "b", "c", "x", "y")


def gen_source(seed: int) -> str:
    r = LCG(seed + 31)
    out: list[str] = []
    scopes: list[dict[str, str]] = [{}]

    def vis(t: str) -> list[str]:
        seen, res = set(), []
        for sc in reversed(scopes):
            for n, ty in sc.items():
                if n not in seen:
                    seen.add(n)
                    if ty == t:
                        res.append(n)
        return res

    def expr(t: str, d: int = 0) -> str:
        if t == "int":
            ch = r.next(5 if d < 1 else 2)
            ids = vis("int")
            if ch == 0 or (ch in (1, 3) and not ids):
                return str(r.next(9))
            if ch == 1 or ch == 3:
                return ids[r.next(len(ids))]
            return f"({expr('int', d + 1)} {('+', '-', '*')[r.next(3)]} {expr('int', d + 1)})"
        ch = r.next(3 if d < 1 else 2)
        ids = vis("bool")
        if ch == 0 or (ch == 1 and not ids):
            return ("true", "false")[r.next(2)]
        if ch == 1:
            return ids[r.next(len(ids))]
        return f"({expr('int', d + 1)} {('<', '>', '==', '!=')[r.next(4)]} {expr('int', d + 1)})"

    def block(depth: int, count: int, indent: str) -> None:
        for _ in range(count):
            k = r.next(9)
            if k <= 2:
                name = NAMES[r.next(len(NAMES))]
                if name in scopes[-1]:
                    continue
                ty = ("int", "int", "bool")[r.next(3)]
                out.append(f"{indent}{ty} {name} = {expr(ty)};")
                scopes[-1][name] = ty
            elif k == 3 and vis("int"):
                ids = vis("int")
                out.append(f"{indent}{ids[r.next(len(ids))]} = {expr('int')};")
            elif k == 4:
                out.append(f"{indent}print({expr(('int', 'bool')[r.next(2)])});")
            elif k == 5 and depth < 2:
                out.append(f"{indent}{{")
                scopes.append({})
                block(depth + 1, 1 + r.next(3), indent + "    ")
                scopes.pop()
                out.append(f"{indent}}}")
            elif k in (6, 7) and depth < 2:
                out.append(f"{indent}if ({expr('bool')}) {{")
                scopes.append({})
                block(depth + 1, 1 + r.next(2), indent + "    ")
                scopes.pop()
                if r.next(2):
                    out.append(f"{indent}}} else {{")
                    scopes.append({})
                    block(depth + 1, 1 + r.next(2), indent + "    ")
                    scopes.pop()
                out.append(f"{indent}}}")
            else:
                out.append(f"{indent}print({expr('int')});")

    block(0, 3 + r.next(5), "")
    return "\n".join(out)


if __name__ == "__main__":
    names = [h[0] for h in HAND]
    assert len(names) == len(set(names)) >= 16, len(names)
    assert gen_ir(1) == gen_ir(1) and gen_ir(1) != gen_ir(2) and gen_source(1) == gen_source(1)
    assert all(len(h) == 4 for h in HAND)
    assert MAY_MUST["may"] == MAY_MUST["preds"][0] | MAY_MUST["preds"][1] and MAY_MUST["must"] == MAY_MUST["preds"][0] & MAY_MUST["preds"][1]
    print(f"{len(HAND)} hand cases; generators are deterministic")
