"""Standalone test suite for Arc 9's model layer (stack, PDA transitions,
configurations, deterministic execution, nondeterministic branching with
branch isolation, both acceptance modes, and the reference machines).
Run via:

    python -m components.theory_of_computation.toc_arc9_model_tests

Cross-validation discipline mirrored from every earlier arc's suite:
every reference PDA is checked against a plain-Python predicate that
never calls this module's own execution engine - see
toc_pda_model.INDEPENDENT_PREDICATES / is_even_length_palindrome /
is_a_n_b_m_c_n. Branch isolation (spec S51, the single most dangerous
class of bug named in the Arc 9 spec) gets its own dedicated section,
not a passing mention.
"""

import io
import sys
import itertools

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_stack_model as sm
from components.theory_of_computation import toc_pda_model as pm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool) -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}")


def all_strings(alphabet, max_len: int) -> list[str]:
    out = [""]
    for n in range(1, max_len + 1):
        out += ["".join(t) for t in itertools.product(alphabet, repeat=n)]
    return out


# ============================================================================
# STACK
# ============================================================================

s0 = sm.new_stack("Z0")
check("new_stack: bottom marker only", s0.symbols == ("Z0",))
check("new_stack: top is the bottom marker", s0.top() == "Z0")
check("new_stack: empty of working symbols", s0.is_empty_of_working_symbols("Z0"))

s1 = s0.push("A")
check("push: new top", s1.top() == "A")
check("push: original stack untouched (immutability)", s0.symbols == ("Z0",))
check("push: not empty of working symbols anymore", not s1.is_empty_of_working_symbols("Z0"))

s2 = s1.pop()
check("pop: back to bottom marker", s2.symbols == ("Z0",))
check("pop: s1 untouched by popping s2 from it", s1.symbols == ("Z0", "A"))

try:
    sm.Stack(()).pop()
    check("pop: raises on a genuinely empty stack", False)
except ValueError:
    check("pop: raises on a genuinely empty stack", True)

s3 = s1.replace_top(("A", "B"))
check("replace_top: multi-symbol replacement, last symbol is new top", s3.top() == "B")
check("replace_top: full resulting stack (bottom to top)", s3.symbols == ("Z0", "A", "B"))
check("replace_top: original untouched", s1.symbols == ("Z0", "A"))

s4 = s1.replace_top(())
check("replace_top with empty tuple is a pure pop", s4.symbols == ("Z0",))

check("display_top_to_bottom: reversed order", s3.display_top_to_bottom() == ["B", "A", "Z0"])
check("__len__ matches depth", len(s3) == 3 == s3.depth())

r_ok = sm.apply_operation(s1, required_top="A", replacement=("A", "A"))
check("apply_operation: valid when top matches", r_ok.valid and r_ok.after.symbols == ("Z0", "A", "A"))
r_bad = sm.apply_operation(s1, required_top="B", replacement=())
check("apply_operation: invalid when top does not match", not r_bad.valid and r_bad.after is None)
r_empty = sm.apply_operation(sm.Stack(()), required_top="Z0", replacement=())
check("apply_operation: invalid (not a crash) on a genuinely empty stack", not r_empty.valid)


# ============================================================================
# CONFIGURATION / TRANSITION APPLICATION
# ============================================================================

pda01 = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
start = pm.start_configuration(pda01, "0011")
check("start_configuration: correct start state", start.state == pda01.start)
check("start_configuration: full remaining input", start.remaining_input == "0011")
check("start_configuration: bottom-marker-only stack", start.stack.symbols == ("Z0",))

apps = pm.applicable_transitions(pda01, start)
check("applicable_transitions: exactly one legal transition from the start config", len(apps) == 1)
t0 = apps[0]
next_config = pm.apply_transition(start, t0)
check("apply_transition: input consumed by one symbol", next_config.remaining_input == "011")
check("apply_transition: stack grew by the pushed symbol", next_config.stack.symbols == ("Z0", "A"))

epsilon_t = pm.PDATransition("q_push", None, "Z0", "q_accept_test", ("Z0",))
config_eps = pm.Configuration("q_push", "abc", sm.new_stack("Z0"))
after_eps = pm.apply_transition(config_eps, epsilon_t)
check("apply_transition: epsilon transition does NOT consume input", after_eps.remaining_input == "abc")
check("apply_transition: epsilon transition still changes state", after_eps.state == "q_accept_test")

check("cycle_key includes the full stack (not just state+position)",
      pm.Configuration("q", "01", sm.Stack(("Z0",))).cycle_key() != pm.Configuration("q", "01", sm.Stack(("Z0", "A"))).cycle_key())


# ============================================================================
# DETERMINISTIC PDA - legal/illegal transitions, phase changes, acceptance
# ============================================================================

check("is_deterministic: zero_n_one_n_empty_stack is deterministic", pm.is_deterministic(pda01))
check("find_nondeterminism: no issues reported for a genuinely deterministic PDA", pm.find_nondeterminism(pda01) == [])

stuck_config = pm.Configuration("q_pop", "0", sm.Stack(("Z0", "A")))
stuck_step = pm.step_once(pda01, stuck_config)
check("step_once: reading '0' while in q_pop with top A is illegal - correctly stuck", stuck_step.status == "stuck")

fs_pda = pm.ALL_REFERENCE_PDAS["zero_n_one_n_final_state"]
check("is_deterministic: zero_n_one_n_final_state (epsilon-to-accept) is genuinely nondeterministic",
      not pm.is_deterministic(fs_pda))
check("find_nondeterminism: reports at least one real issue for the nondeterministic machine",
      len(pm.find_nondeterminism(fs_pda)) > 0)

run_phase = pm.run_deterministic(pda01, "0011", pm.ACCEPT_EMPTY_STACK, max_steps=50)
check("run_deterministic: 0^2 1^2 accepted", run_phase.status == "accepted")
states_visited = [c.state for c in run_phase.configurations]
check("run_deterministic: phase actually changes from q_push to q_pop", "q_push" in states_visited and "q_pop" in states_visited)

run_ambiguous_check = pm.run_deterministic(fs_pda, "01", pm.ACCEPT_FINAL_STATE, max_steps=50)
check("run_deterministic: correctly reports 'ambiguous' status when a nondeterministic PDA is run deterministically",
      run_ambiguous_check.status == "ambiguous")


# --- exhaustive independent-oracle sweep: 0^n1^n (empty-stack) -------------

strings01 = all_strings(["0", "1"], 9)
mismatches = [w for w in strings01
              if (pm.run_deterministic(pda01, w, pm.ACCEPT_EMPTY_STACK, max_steps=60).status == "accepted")
              != pm.INDEPENDENT_PREDICATES["zero_n_one_n_empty_stack"](w)]
check(f"zero_n_one_n_empty_stack matches independent predicate on all {len(strings01)} strings up to length 9",
      not mismatches)


# ============================================================================
# NONDETERMINISTIC PDA - branching, isolation, all-fail, epsilon, cycles
# ============================================================================

# --- multiple branches / successful branch / all branches fail ------------

pal = pm.ALL_REFERENCE_PDAS["palindrome_wwr"]
res_good = pm.check_acceptance_bounded(pal, "0110", pm.ACCEPT_EMPTY_STACK, max_nodes=200, max_depth=30)
check("check_acceptance_bounded: finds an accepting branch for a real palindrome", res_good.found_accepting_path)
check("check_acceptance_bounded: witness path actually ends accepted", res_good.witness_path is not None
      and pm.is_accepting_configuration(pal, res_good.witness_path[-1], pm.ACCEPT_EMPTY_STACK))

res_bad = pm.check_acceptance_bounded(pal, "0101", pm.ACCEPT_EMPTY_STACK, max_nodes=200, max_depth=30)
check("check_acceptance_bounded: correctly finds NO accepting branch for a non-palindrome (all branches fail)",
      not res_bad.found_accepting_path and not res_bad.truncated)

tree_multi = pm.build_computation_tree(pal, "00", pm.ACCEPT_EMPTY_STACK, max_nodes=100, max_depth=20)
check("build_computation_tree: root has multiple children (real branching)", len(tree_multi.root.children) > 1)

# --- BRANCH ISOLATION (spec's most dangerous named bug class) -------------

tree_iso = pm.build_computation_tree(pal, "0011", pm.ACCEPT_EMPTY_STACK, max_nodes=200, max_depth=30)


def all_configs(node):
    out = [node.configuration]
    for c in node.children:
        out.extend(all_configs(c))
    return out


root_stack_before = tree_iso.root.configuration.stack
_ = all_configs(tree_iso.root)  # fully walk/realize the tree
root_stack_after = tree_iso.root.configuration.stack
check("branch isolation: root configuration's stack object is unchanged after exploring the whole tree",
      root_stack_before.symbols == root_stack_after.symbols == ("Z0",))

if len(tree_iso.root.children) >= 2:
    child_a, child_b = tree_iso.root.children[0], tree_iso.root.children[1]
    stack_b_before = child_b.configuration.stack.symbols


    def push_deep(node, depth=0):
        if depth > 3 or not node.children:
            return
        push_deep(node.children[0], depth + 1)


    push_deep(child_a)
    check("branch isolation: exploring one branch deeply never changes a sibling branch's already-recorded stack",
          child_b.configuration.stack.symbols == stack_b_before)

# Explicit object-identity-independent check: two sibling Stack values with
# the SAME symbols must still be able to diverge independently afterward.
stack_x = sm.new_stack("Z0").push("0")
stack_y = sm.new_stack("Z0").push("0")
stack_x2 = stack_x.push("1")
check("Stack values with equal content remain independent after diverging",
      stack_x2.symbols == ("Z0", "0", "1") and stack_y.symbols == ("Z0", "0"))

# --- epsilon branching / epsilon cycle safety ------------------------------

epsilon_cycle_pda = pm.PDA(
    states=["p"], input_alphabet=["a"], stack_alphabet=["Z0"], bottom_marker="Z0",
    start="p", accept=set(),
    transitions=[pm.PDATransition("p", None, "Z0", "p", ("Z0",))],  # a genuine epsilon self-loop, no progress ever
    meanings={"p": "an epsilon self-loop that never terminates on its own"},
)
tree_cycle = pm.build_computation_tree(epsilon_cycle_pda, "a", pm.ACCEPT_EMPTY_STACK, max_nodes=50, max_depth=20)
check("epsilon cycle: bounded search terminates (does not hang) on a genuine epsilon self-loop",
      tree_cycle.nodes_explored <= 51)
verdicts_cycle = pm.tree_leaf_verdicts(epsilon_cycle_pda, tree_cycle.root, pm.ACCEPT_EMPTY_STACK)
check("epsilon cycle: every leaf is honestly reported as truncated (cycle guard), never as a false accept/reject",
      all(v.verdict == "truncated" for v in verdicts_cycle))

# A growing (never-repeating) epsilon+push loop must still be bounded by
# max_nodes/max_depth even though the visited-on-path cycle guard alone
# can never catch it (the stack is different every time).
growing_pda = pm.PDA(
    states=["g"], input_alphabet=["a"], stack_alphabet=["X", "Z0"], bottom_marker="Z0",
    start="g", accept=set(),
    transitions=[pm.PDATransition("g", None, top, "g", (top, "X")) for top in ("Z0", "X")],
    meanings={"g": "epsilon move that keeps pushing forever, never revisiting an identical configuration"},
)
tree_growing = pm.build_computation_tree(growing_pda, "", pm.ACCEPT_EMPTY_STACK, max_nodes=80, max_depth=15)
check("unbounded-growth epsilon loop: still terminates via max_nodes/max_depth bound",
      tree_growing.nodes_explored <= 81)
check("unbounded-growth epsilon loop: truncated flag is honestly set", tree_growing.truncated)


# ============================================================================
# ACCEPTANCE - final state / empty stack / exhaustion combinations
# ============================================================================

acc_state, acc_input, acc_stack_ok = "qf", "", sm.Stack(("Z0",))
pda_for_modes = pm.PDA(states=["qf", "qn"], input_alphabet=["a"], stack_alphabet=["Z0", "X"],
                       bottom_marker="Z0", start="qf", accept={"qf"}, transitions=[], meanings={})

# input exhausted, stack nonempty (working symbol still present), accepting state
cfg1 = pm.Configuration("qf", "", sm.Stack(("Z0", "X")))
check("acceptance: FINAL_STATE true even though stack nonempty",
      pm.is_accepting_configuration(pda_for_modes, cfg1, pm.ACCEPT_FINAL_STATE))
check("acceptance: EMPTY_STACK false for the same configuration (stack has a working symbol)",
      not pm.is_accepting_configuration(pda_for_modes, cfg1, pm.ACCEPT_EMPTY_STACK))

# stack empty, state nonaccepting
cfg2 = pm.Configuration("qn", "", sm.Stack(("Z0",)))
check("acceptance: EMPTY_STACK true even though state is not in accept",
      pm.is_accepting_configuration(pda_for_modes, cfg2, pm.ACCEPT_EMPTY_STACK))
check("acceptance: FINAL_STATE false for the same configuration (state not accepting)",
      not pm.is_accepting_configuration(pda_for_modes, cfg2, pm.ACCEPT_FINAL_STATE))

# both true
cfg3 = pm.Configuration("qf", "", sm.Stack(("Z0",)))
check("acceptance: both modes true when state accepting AND stack empty",
      pm.is_accepting_configuration(pda_for_modes, cfg3, pm.ACCEPT_FINAL_STATE)
      and pm.is_accepting_configuration(pda_for_modes, cfg3, pm.ACCEPT_EMPTY_STACK))

# neither true
cfg4 = pm.Configuration("qn", "", sm.Stack(("Z0", "X")))
check("acceptance: neither mode true when state nonaccepting and stack nonempty",
      not pm.is_accepting_configuration(pda_for_modes, cfg4, pm.ACCEPT_FINAL_STATE)
      and not pm.is_accepting_configuration(pda_for_modes, cfg4, pm.ACCEPT_EMPTY_STACK))

# input NOT exhausted - never accepting under either mode regardless of state/stack
cfg5 = pm.Configuration("qf", "a", sm.Stack(("Z0",)))
check("acceptance: input not exhausted means never accepting, under either mode",
      not pm.is_accepting_configuration(pda_for_modes, cfg5, pm.ACCEPT_FINAL_STATE)
      and not pm.is_accepting_configuration(pda_for_modes, cfg5, pm.ACCEPT_EMPTY_STACK))


# ============================================================================
# STACK INVARIANT (expected interpretation / deliberate violation)
# ============================================================================

# For 0^n1^n (empty-stack PDA): the invariant "at the start of the 1-phase,
# the stack contains exactly n A's, one per unmatched 0" - verified directly
# against the real execution trace, never merely asserted.
run_inv = pm.run_deterministic(pda01, "00001111", pm.ACCEPT_EMPTY_STACK, max_steps=50)
push_phase_end = None
for c in run_inv.configurations:
    if c.state == "q_push" and c.remaining_input.startswith("1"):
        push_phase_end = c
        break
check("stack invariant: exactly 4 A's on the stack at the start of the 1-phase for 0^4 1^4",
      push_phase_end is not None and push_phase_end.stack.symbols == ("Z0", "A", "A", "A", "A"))

# Deliberate invariant violation via the faulty wrong-stack-symbol machine:
# the invariant "each A represents one unmatched 0" is broken because the
# pushed symbol is 'B', not 'A', so no 1-transition (which requires top 'A')
# can ever discharge an obligation.
broken = pm.faulty_wrong_stack_symbol()
run_broken = pm.run_deterministic(broken, "01", pm.ACCEPT_EMPTY_STACK, max_steps=20)
check("stack invariant violation (wrong pushed symbol): the machine gets stuck rather than matching",
      run_broken.status in ("stuck", "rejected"))


# ============================================================================
# CAPSTONE - end-to-end execution, attack strings, debug cases
# ============================================================================

abc = pm.ALL_REFERENCE_PDAS["abc_capstone"]
check("capstone is deterministic", pm.is_deterministic(abc))
strings_abc = all_strings(["a", "b", "c"], 7)
mismatches_abc = [w for w in strings_abc
                  if (pm.run_deterministic(abc, w, pm.ACCEPT_EMPTY_STACK, max_steps=60).status == "accepted")
                  != pm.is_a_n_b_m_c_n(w)]
check(f"abc_capstone matches independent predicate on all {len(strings_abc)} strings up to length 7",
      not mismatches_abc)

# Attack strings (spec 9.7.9): too many pushes, too many pops, wrong order,
# premature phase switch.
attack_cases = {
    "aaabbc": False,     # too many a's relative to c's (n=3, k=1)
    "aabbccc": False,    # too many c's (n=2, k=3)
    "abcabc": False,     # wrong order / premature phase switch back to a
    "aabb": False,       # no c's at all but a's were pushed (n=2, k=0)
    "b": True,           # n=0, m=1, k=0 - valid (m>=0 allowed, n==k==0)
    "": True,            # n=m=k=0 - valid
    "ac": True,          # n=1, m=0, k=1 - valid, exercises the m=0 direct-jump transition
}
attack_mismatches = []
for w, expected in attack_cases.items():
    actual = pm.run_deterministic(abc, w, pm.ACCEPT_EMPTY_STACK, max_steps=30).status == "accepted"
    if actual != expected:
        attack_mismatches.append((w, actual, expected))
check("capstone attack strings all classified correctly", not attack_mismatches)

# Debug cases: every faulty variant must genuinely diverge from the correct
# machine on at least one real test string (never a no-op "broken" machine).
for name, factory in [("pop_instead_of_push", pm.faulty_pop_instead_of_push),
                       ("wrong_stack_symbol", pm.faulty_wrong_stack_symbol),
                       ("no_phase_switch", pm.faulty_no_phase_switch)]:
    broken_pda = factory()
    diverges = any(
        (pm.run_deterministic(broken_pda, w, pm.ACCEPT_EMPTY_STACK, max_steps=30).status == "accepted")
        != pm.INDEPENDENT_PREDICATES["zero_n_one_n_empty_stack"](w)
        for w in strings01
    )
    check(f"debug case '{name}' genuinely diverges from correct behavior on some real string", diverges)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
