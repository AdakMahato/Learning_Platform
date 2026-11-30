"""Arc 12 test corpus (test support): hand-authored optimization cases with HAND-STATED expectations, and seeded generators for ForgeLang sources and ForgeIR programs.

Nothing here imports production Arc 12. Every hand case states, in plain text, the instructions and the set of (instruction index, rule, classification) that a correct optimizer
must report - derived by reading the rule contract, not by running either implementation. Generators use a fixed-seed LCG; there is no clock and no randomness anywhere.

Self-test:  python -m components.compiler_construction.cc_arc12_corpus_tests
"""

from __future__ import annotations

S, U = "SAFE", "UNSAFE"


class LCG:
    def __init__(self, seed: int):
        self.s = (seed * 2654435761 + 12345) % (2 ** 31)

    def next(self, n: int) -> int:
        self.s = (self.s * 1103515245 + 12345) % (2 ** 31)
        return (self.s >> 8) % n


FOLD, PROP, COPY, ADD0, MUL1, DIVS, BRANCH, UNREACH, JUMPC, LABELC = ("CONST_FOLD", "CONST_PROP", "COPY_PROP", "ALG_ADD_ZERO", "ALG_MUL_ONE", "ALG_DIV_SELF", "BRANCH_SIMPLIFY", "UNREACHABLE_BLOCK",
                                                                     "JUMP_CLEANUP", "UNUSED_LABEL")
# (name, ForgeIR lines, the rules the expectation is about, the HAND-STATED set of (index, rule, classification) a correct optimizer reports for those rules)
HAND: list[tuple[str, list[str], tuple, set]] = [
    ("fold_add", ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_sub_negative", ["CONST t0, 3", "CONST t1, 10", "BIN t2, t0, -, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_mul", ["CONST t0, 6", "CONST t1, 7", "BIN t2, t0, *, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_div_truncates_toward_zero", ["CONST t0, -7", "CONST t1, 2", "BIN t2, t0, /, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_compare", ["CONST t0, 3", "CONST t1, 5", "BIN t2, t0, <, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_equal_booleans", ["CONST t0, true", "CONST t1, false", "BIN t2, t0, ==, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_logic", ["CONST t0, true", "CONST t1, false", "BIN t2, t0, &&, t1", "PRINT t2"], (FOLD,), {(2, FOLD, S)}),
    ("fold_unary_not", ["CONST t0, true", "UN t1, !, t0", "PRINT t1"], (FOLD,), {(1, FOLD, S)}),
    ("fold_boundary_zero_plus_zero", ["CONST t0, 0", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, S), (2, ADD0, S)}),
    ("fold_division_by_zero_is_unsafe", ["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"], (FOLD,), {(2, FOLD, U)}),
    ("fold_type_error_is_unsafe", ["CONST t0, 1", "CONST t1, true", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD,), {(2, FOLD, U)}),
    ("fold_unary_type_error_is_unsafe", ["CONST t0, 3", "UN t1, !, t0", "PRINT t1"], (FOLD,), {(1, FOLD, U)}),
    ("fold_nonconstant_operand", ["LABEL L", "READ t0, S_1", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD,), set()),
    ("fold_label_ends_the_look", ["CONST t0, 1", "LABEL L", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD,), set()),
    ("fold_jump_ends_the_look", ["CONST t0, 1", "JUMP L", "LABEL L", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD,), set()),
    ("prop_safe", ["CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"], (PROP,), {(2, PROP, S)}),
    ("prop_intervening_write", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"], (PROP,), {(4, PROP, S), (4, PROP, U)}),
    ("prop_unknown_stored_value", ["LABEL L", "READ t0, S_2", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"], (PROP,), set()),
    ("prop_label_ends_the_look", ["CONST t0, 1", "WRITE S_1, t0", "LABEL L", "READ t1, S_1", "PRINT t1"], (PROP,), set()),
    ("prop_two_symbols_independent", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_2, t1", "READ t2, S_1", "PRINT t2"], (PROP,), {(4, PROP, S)}),
    ("prop_multiple_uses", ["CONST t0, 4", "WRITE S_1, t0", "READ t1, S_1", "READ t2, S_1", "PRINT t1", "PRINT t2"], (PROP,), {(2, PROP, S), (3, PROP, S)}),
    ("prop_stored_value_is_computed", ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "WRITE S_1, t2", "READ t3, S_1", "PRINT t3"], (PROP, FOLD), {(2, FOLD, S)}),
    ("copy_safe", ["LABEL L", "READ t0, S_1", "WRITE S_2, t0", "READ t1, S_2", "PRINT t1"], (COPY, PROP), {(3, COPY, S)}),
    ("copy_invalidated_by_later_write", ["LABEL L", "READ t0, S_1", "WRITE S_2, t0", "CONST t5, 9", "WRITE S_1, t5", "READ t1, S_2", "PRINT t1"], (COPY, PROP), {(5, COPY, U)}),
    ("copy_location_rewritten", ["LABEL L", "READ t0, S_1", "WRITE S_2, t0", "CONST t5, 9", "WRITE S_2, t5", "READ t1, S_2", "PRINT t1"], (COPY, PROP), {(5, PROP, S), (5, COPY, U)}),
    ("alg_add_zero_known_int", ["CONST t0, 4", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, S), (2, ADD0, S)}),
    ("alg_zero_on_the_left", ["CONST t0, 5", "CONST t1, 0", "BIN t2, t1, +, t0", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, S), (2, ADD0, S)}),
    ("alg_subtract_zero", ["CONST t0, 5", "CONST t1, 0", "BIN t2, t0, -, t1", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, S), (2, ADD0, S)}),
    ("alg_zero_minus_x_is_not_an_identity", ["CONST t0, 5", "CONST t1, 0", "BIN t2, t1, -, t0", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, S)}),
    ("alg_unknown_type_is_unsafe", ["LABEL L", "READ t0, S_1", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"], (ADD0,), {(3, ADD0, U)}),
    ("alg_result_used_in_another_block", ["CONST t0, 5", "CONST t1, 0", "BIN t2, t0, +, t1", "LABEL L", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, S), (2, ADD0, U)}),
    ("alg_boolean_false_is_not_zero", ["CONST t0, 5", "CONST t1, false", "BIN t2, t0, +, t1", "PRINT t2"], (FOLD, ADD0), {(2, FOLD, U)}),
    ("alg_multiply_by_one", ["CONST t0, 5", "CONST t1, 1", "BIN t2, t0, *, t1", "PRINT t2"], (FOLD, MUL1), {(2, FOLD, S), (2, MUL1, S)}),
    ("alg_one_times_x", ["CONST t0, 5", "CONST t1, 1", "BIN t2, t1, *, t0", "PRINT t2"], (FOLD, MUL1), {(2, FOLD, S), (2, MUL1, S)}),
    ("alg_divide_by_one", ["CONST t0, 9", "CONST t1, 1", "BIN t2, t0, /, t1", "PRINT t2"], (FOLD, MUL1), {(2, FOLD, S), (2, MUL1, S)}),
    ("alg_one_divided_by_x_is_not_an_identity", ["CONST t0, 9", "CONST t1, 1", "BIN t2, t1, /, t0", "PRINT t2"], (FOLD, MUL1), {(2, FOLD, S)}),
    ("alg_multiply_unknown_type_is_unsafe", ["LABEL L", "READ t0, S_1", "CONST t1, 1", "BIN t2, t0, *, t1", "PRINT t2"], (MUL1,), {(3, MUL1, U)}),
    ("alg_multiply_result_used_in_another_block", ["CONST t0, 5", "CONST t1, 1", "BIN t2, t0, *, t1", "LABEL L", "PRINT t2"], (FOLD, MUL1), {(2, FOLD, S), (2, MUL1, U)}),
    ("div_self_nonzero_constant", ["CONST t0, 5", "BIN t1, t0, /, t0", "PRINT t1"], (FOLD, DIVS), {(1, FOLD, S), (1, DIVS, S)}),
    ("div_self_zero_constant", ["CONST t0, 0", "BIN t1, t0, /, t0", "PRINT t1"], (FOLD, DIVS), {(1, FOLD, U), (1, DIVS, U)}),
    ("div_self_two_reads", ["LABEL L", "READ t0, S_1", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2"], (DIVS,), {(3, DIVS, U)}),
    ("div_self_reads_around_a_write", ["LABEL L", "READ t0, S_1", "CONST t3, 8", "WRITE S_1, t3", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2"], (DIVS, PROP), {(4, PROP, S)}),
    ("branch_true", ["CONST t0, true", "CJUMP t0, L1, L2", "LABEL L1", "CONST t1, 1", "PRINT t1", "JUMP L3", "LABEL L2", "CONST t2, 2", "PRINT t2", "LABEL L3"], (BRANCH,), {(1, BRANCH, S)}),
    ("branch_false", ["CONST t0, false", "CJUMP t0, L1, L2", "LABEL L1", "CONST t1, 1", "PRINT t1", "JUMP L3", "LABEL L2", "CONST t2, 2", "PRINT t2", "LABEL L3"], (BRANCH,), {(1, BRANCH, S)}),
    ("branch_integer_condition_is_unsafe", ["CONST t0, 1", "CJUMP t0, L1, L2", "LABEL L1", "PRINT t0", "LABEL L2"], (BRANCH,), {(1, BRANCH, U)}),
    ("branch_unknown_condition", ["LABEL L0", "READ t0, S_1", "CJUMP t0, L1, L2", "LABEL L1", "LABEL L2"], (BRANCH,), set()),
    ("branch_missing_target_is_unsafe", ["CONST t0, true", "CJUMP t0, L1, L9", "LABEL L1"], (BRANCH,), {(1, BRANCH, U)}),
    ("unreachable_after_a_jump", ["CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"], (UNREACH,), {(2, UNREACH, S), (3, UNREACH, U)}),
    ("reachable_block_not_executed_is_unsafe", ["LABEL L0", "READ t0, S_1", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "PRINT t1", "JUMP L_e", "LABEL L_b", "CONST t2, 2", "PRINT t2", "LABEL L_e"],
     (UNREACH,), {(3, UNREACH, U), (7, UNREACH, U), (10, UNREACH, U)}),
    ("unreachable_blocks_that_refer_to_each_other", ["JUMP L_end", "LABEL L_a", "JUMP L_b", "LABEL L_b", "JUMP L_a", "LABEL L_end", "CONST t0, 1", "PRINT t0"], (UNREACH,), {(1, UNREACH, U), (3, UNREACH, U), (5, UNREACH, U)}),
    ("jump_to_the_next_label", ["JUMP L", "LABEL L", "CONST t0, 1", "PRINT t0"], (JUMPC,), {(0, JUMPC, S)}),
    ("jump_over_code_is_not_redundant", ["CONST t0, 1", "JUMP L", "PRINT t0", "LABEL L"], (JUMPC,), {(1, JUMPC, U)}),
    ("jump_to_a_label_after_labels", ["JUMP L", "LABEL M", "LABEL L", "CONST t0, 1", "PRINT t0"], (JUMPC,), {(0, JUMPC, S)}),
    ("jump_backward_is_not_redundant", ["LABEL L", "CONST t0, 1", "PRINT t0", "LABEL M", "JUMP L"], (JUMPC,), {(4, JUMPC, U)}),
    ("unused_and_referenced_labels", ["LABEL L", "CONST t0, 1", "PRINT t0", "LABEL M", "JUMP L"], (LABELC,), {(0, LABELC, U), (3, LABELC, S)}),
]


# ------------------------------------------------------------------------------------------------ generators
NAMES = ("a", "b", "c", "x", "y")


def gen_source(seed: int) -> str:
    """A random ForgeLang V1 source rich in the patterns the optimizer looks for: literal arithmetic, reassigned variables, identity operands, `x / x`, constant and variable conditions."""
    r = LCG(seed)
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
            ch = r.next(7 if d < 1 else 3)
            ids = vis("int")
            if ch == 0 or (ch in (1, 4) and not ids):
                return str(r.next(9))
            if ch == 1:
                return ids[r.next(len(ids))]
            if ch == 4 and ids:
                x = ids[r.next(len(ids))]
                return ("(" + x + " + 0)", "(1 * " + x + ")", "(" + x + " / 1)", "(" + x + " / " + x + ")", "(0 + " + x + ")")[r.next(5)]
            if ch == 5:
                return f"({expr('int', d + 1)} / {1 + r.next(3)})"
            return f"({expr('int', d + 1)} {('+', '-', '*', '/')[r.next(4)]} {expr('int', d + 1)})"
        ch = r.next(4 if d < 1 else 2)
        ids = vis("bool")
        if ch == 0 or (ch == 1 and not ids):
            return ("true", "false")[r.next(2)]
        if ch == 1:
            return ids[r.next(len(ids))]
        if ch == 3:
            return f"(!{expr('bool', d + 1)})"
        return f"({expr('int', d + 1)} {('<', '>', '==', '!=', '<=')[r.next(5)]} {expr('int', d + 1)})"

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


def gen_ir(seed: int) -> list[str]:
    """A random ForgeIR program (fresh temporaries, labels defined once) over symbols S_1, S_2, S_3 with constants, identity operands, same-temp divisions, diamonds and jump-over code."""
    r = LCG(seed + 4000)
    lines: list[str] = []
    t = 0
    ints: list[str] = []
    bools: list[str] = []
    lab = 0

    def newt() -> str:
        nonlocal t
        t += 1
        return f"t{t - 1}"

    for _ in range(4 + r.next(11)):
        k = r.next(13)
        if k <= 2 or not ints:
            d = newt()
            lines.append(f"CONST {d}, {(0, 1, 2, 3, 5, 7)[r.next(6)]}")
            ints.append(d)
        elif k == 3:
            d = newt()
            lines.append(f"CONST {d}, {('true', 'false')[r.next(2)]}")
            bools.append(d)
        elif k == 4:
            d = newt()
            lines.append(f"BIN {d}, {ints[r.next(len(ints))]}, {('+', '-', '*', '/')[r.next(4)]}, {ints[r.next(len(ints))]}")
            ints.append(d)
        elif k == 5:
            d = newt()
            x = ints[r.next(len(ints))]
            lines.append(f"BIN {d}, {x}, /, {x}")
            ints.append(d)
        elif k == 6:
            d = newt()
            lines.append(f"BIN {d}, {ints[r.next(len(ints))]}, {('<', '>', '==')[r.next(3)]}, {ints[r.next(len(ints))]}")
            bools.append(d)
        elif k == 7:
            lines.append(f"WRITE {('S_1', 'S_2', 'S_3')[r.next(3)]}, {ints[r.next(len(ints))]}")
        elif k == 8:
            d = newt()
            lines.append(f"READ {d}, {('S_1', 'S_2', 'S_3')[r.next(3)]}")
            ints.append(d)
        elif k == 9:
            lines.append(f"PRINT {(ints + bools)[r.next(len(ints) + len(bools))]}")
        elif k == 10 and bools:
            a, b, e = f"L_a{lab}", f"L_b{lab}", f"L_e{lab}"
            lab += 1
            lines += [f"CJUMP {bools[r.next(len(bools))]}, {a}, {b}", f"LABEL {a}", f"PRINT {ints[r.next(len(ints))]}", f"JUMP {e}", f"LABEL {b}", f"LABEL {e}"]
        elif k == 11:
            lines += [f"JUMP L_x{lab}", f"PRINT {ints[r.next(len(ints))]}", f"LABEL L_x{lab}"]
            lab += 1
        elif bools:
            d = newt()
            lines.append(f"UN {d}, !, {bools[r.next(len(bools))]}")
            bools.append(d)
        else:
            lines.append(f"JUMP L_n{lab}")
            lines.append(f"LABEL L_n{lab}")
            lab += 1
    return lines


if __name__ == "__main__":
    names = [h[0] for h in HAND]
    assert len(names) == len(set(names)) >= 45, len(names)
    assert all(len(h) == 4 for h in HAND)
    assert gen_source(1) == gen_source(1) and gen_ir(1) == gen_ir(1) and gen_source(1) != gen_source(2)
    print(f"{len(HAND)} hand cases; generators are deterministic")
