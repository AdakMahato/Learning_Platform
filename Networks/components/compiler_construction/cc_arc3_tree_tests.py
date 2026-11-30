"""Independent-oracle tests for cc_arc3_tree_model.py (Part 50).

Run via:
    python -m components.compiler_construction.cc_arc3_tree_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_arc3_tree_model as tm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _run() -> None:
    g = gm.FORGELANG_GRAMMAR

    # print(x); -> a fully-known small tree we can check by hand
    target = ("PRINT", "LPAREN", "IDENTIFIER", "RPAREN", "SEMICOLON")
    trace = dm.bounded_derive(g, target, start_symbol="printStatement")
    tree = tm.build_tree_from_derivation(g, trace)

    check("correct root symbol", tree.symbol == "printStatement")
    check("correct child count/order at root", [c.symbol for c in tree.children] ==
          ["PRINT", "LPAREN", "expression", "RPAREN", "SEMICOLON"])
    check("terminal yield matches the token sequence exactly", tm.yield_symbols(tree) == target)

    v = tm.validate_tree(g, tree)  # root isn't the grammar's global start symbol here, so skip that check
    all_nodes = tm.all_nodes(tree)
    check("every internal node's children match a real production",
          all(tm.diff_children(n.symbol, tuple(c.symbol for c in n.children), g).endswith("is valid.")
              for n in all_nodes if not n.is_terminal))

    # --- broken expansion detection ---------------------------------------------
    bad_children = ("PRINT", "IDENTIFIER", "SEMICOLON")
    explanation = tm.diff_children("printStatement", bad_children, g)
    check("broken expansion is flagged as invalid", "requires one of" in explanation)
    check("broken expansion names the first mismatch", "child 1" in explanation, explanation)

    # --- token attachment + source spans -----------------------------------------
    def _tok(category, lexeme, start_idx):
        start = lx.Position(start_idx, 1, start_idx + 1)
        end = lx.Position(start_idx + len(lexeme), 1, start_idx + len(lexeme) + 1)
        return lx.Token(category=category, lexeme=lexeme, start=start, end=end)

    real_tokens = (
        _tok("KEYWORD", "print", 0), _tok("DELIMITER", "(", 5), _tok("IDENTIFIER", "x", 6),
        _tok("DELIMITER", ")", 7), _tok("DELIMITER", ";", 8),
    )
    tm.attach_tokens(tree, real_tokens)
    leaves = tm.yield_of(tree)
    check("every leaf received its real token", all(leaf.token is not None for leaf in leaves))
    check("first leaf's lexeme is 'print'", leaves[0].token.lexeme == "print")
    span = tm.node_span(tree)
    check("root span covers the whole statement (0,9)", span == (0, 9), str(span))
    ident_node = next(n for n in all_nodes if n.symbol == "IDENTIFIER")
    check("identifier leaf span is (6,7)", tm.node_span(ident_node) == (6, 7))

    # --- node IDs are stable and unique ------------------------------------------
    ids = [n.node_id for n in all_nodes]
    check("every node has a unique ID", len(ids) == len(set(ids)))

    # --- ancestor relationships ---------------------------------------------------
    path = tm.ancestor_path(ident_node)
    check("ancestor path starts at the root", path[0] is tree)
    check("ancestor path ends at the identifier leaf itself", path[-1] is ident_node)
    check("ancestor path passes through 'expression'", any(n.symbol == "expression" for n in path))
    check("ancestor path passes through 'factor'", any(n.symbol == "factor" for n in path))

    # --- full validate_tree on a genuine program ----------------------------------
    prog_target = ("INT", "IDENTIFIER", "ASSIGN", "INTEGER", "SEMICOLON")
    prog_trace = dm.bounded_derive(g, prog_target, start_symbol="program")
    prog_tree = tm.build_tree_from_derivation(g, prog_trace)
    v2 = tm.validate_tree(g, prog_tree, prog_target)
    check("a real program-rooted tree validates cleanly", v2.valid, v2.first_error)

    # --- an intentionally broken tree is caught with evidence ---------------------
    broken = tm.make_internal(
        "printStatement",
        gm.Production("printStatement", ("PRINT", "IDENTIFIER", "SEMICOLON")),  # not a real production
        [tm.make_leaf("PRINT"), tm.make_leaf("IDENTIFIER"), tm.make_leaf("SEMICOLON")],
    )
    v3 = tm.validate_tree(g, broken)
    check("a tree with an invalid expansion is rejected", not v3.valid)
    check("the rejection identifies which node is wrong", "printStatement" in v3.first_error, v3.first_error)

    # --- wrong root is rejected ----------------------------------------------------
    v4 = tm.validate_tree(g, tm.make_leaf("expression"))
    check("a tree whose root isn't the start symbol is rejected", not v4.valid)

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
