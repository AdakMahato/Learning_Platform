"""Depth stage CC11-M7-D1: metareasoning as a value-of-computation decision under a bounded compute budget.

Aster must decide whether to send a crew to a suspected bearing fault. It may first run a diagnostic computation (a yes/no test) that costs compute. Acting now has an expected value; acting after
the test has a different expected value, because the test may change the best action. The *value of computation* (VOC) of one test is the expected value of acting after seeing its result minus
the value of acting now. The test is worth running only when VOC exceeds its cost and the budget still covers it. This is the one-step ('myopic') rule on a two-action, two-outcome teaching
problem with one currency of 'value points': a model of the idea, not an optimal metareasoning algorithm, and a non-myopic plan can differ."""

from __future__ import annotations

# payoffs in value points: (fault, no fault)
PAYOFF = {"send": (60.0, -20.0), "wait": (-80.0, 0.0)}
TESTS = {"quick": {"label": "Quick test", "sens": 0.80, "fpr": 0.20, "cost": 2.0},
         "careful": {"label": "Careful test", "sens": 0.95, "fpr": 0.05, "cost": 6.0}}
BUDGET = 6.0
EPS = 1e-12


def eu(p: float, action: str) -> float:
    a, b = PAYOFF[action]
    return a * p + b * (1.0 - p)


def best_action(p: float) -> str:
    return "send" if eu(p, "send") >= eu(p, "wait") else "wait"


def value(p: float) -> float:
    return max(eu(p, "send"), eu(p, "wait"))


def threshold() -> float:
    """The belief at which the two actions have equal expected value (send above it, wait below it)."""
    (f_send, n_send), (f_wait, n_wait) = PAYOFF["send"], PAYOFF["wait"]
    return (n_wait - n_send) / ((f_send - n_send) - (f_wait - n_wait))


def p_positive(p: float, test: str) -> float:
    t = TESTS[test]
    return t["sens"] * p + t["fpr"] * (1.0 - p)


def posterior(p: float, test: str, positive: bool) -> float:
    t = TESTS[test]
    if positive:
        return t["sens"] * p / p_positive(p, test)
    return (1.0 - t["sens"]) * p / (1.0 - p_positive(p, test))


def voc(p: float, test: str) -> dict:
    """Everything that goes into the value of computation of one test at belief p."""
    pp = p_positive(p, test)
    post_pos, post_neg = posterior(p, test, True), posterior(p, test, False)
    v_now = value(p)
    v_after = pp * value(post_pos) + (1.0 - pp) * value(post_neg)
    gain = v_after - v_now if v_after - v_now > 1e-9 else 0.0                   # a gain below rounding noise is zero
    cost = TESTS[test]["cost"]
    return {"p": p, "action_now": best_action(p), "value_now": v_now, "p_positive": pp, "posterior_positive": post_pos, "posterior_negative": post_neg,
            "action_positive": best_action(post_pos), "action_negative": best_action(post_neg), "value_positive": value(post_pos), "value_negative": value(post_neg),
            "value_after": v_after, "voc": gain, "cost": cost, "net": gain - cost, "can_change_decision": best_action(post_pos) != best_action(post_neg)}


def usable_interval(test: str) -> tuple[float, float]:
    """The priors at which the test's result could change the action: the posterior after a positive result reaches the threshold at the lower end, the posterior after a negative result at the upper end."""
    t, ps = TESTS[test], threshold()
    s, f = t["sens"], t["fpr"]
    lower = f * ps / (s * (1 - ps) + f * ps)                        # s p / (s p + f (1-p)) = ps  =>  p = f ps / (s (1-ps) + f ps)
    upper = (1 - f) * ps / ((1 - s) * (1 - ps) + (1 - f) * ps)       # (1-s) p / ((1-s) p + (1-f)(1-p)) = ps  =>  p = (1-f) ps / ((1-s)(1-ps) + (1-f) ps)
    return lower, upper


def sequence(prior: float, test: str, outcomes: list[bool | None], budget: float = BUDGET) -> list[dict]:
    """Walk through up to len(outcomes) tests of one kind. At each step report the belief, the VOC of the next test, its cost, the remaining budget and the rule's decision; a step is only
    taken (and its outcome applied) when the rule says to compute. Outcomes of None mean 'not run'."""
    rows, p, left = [], prior, budget
    for k, outcome in enumerate(outcomes):
        v = voc(p, test)
        affordable = TESTS[test]["cost"] <= left + EPS
        worth = v["net"] > EPS
        rule = "stop: budget exhausted" if not affordable else ("run the test" if worth else "stop: the test is not worth its cost")
        rows.append({"step": k + 1, "belief": p, "voc": v["voc"], "cost": v["cost"], "net": v["net"], "budget_left": left, "rule": rule, "action_now": v["action_now"]})
        if rule != "run the test" or outcome is None:
            break
        p = v["posterior_positive"] if outcome else v["posterior_negative"]
        left -= TESTS[test]["cost"]
    else:
        rows.append({"step": len(outcomes) + 1, "belief": p, "voc": voc(p, test)["voc"], "cost": TESTS[test]["cost"], "net": voc(p, test)["net"], "budget_left": left, "rule": "end of the shown steps", "action_now": best_action(p)})
    return rows


def voc_curve(test: str, n: int = 101) -> list[tuple[float, float]]:
    return [(i / (n - 1), voc(i / (n - 1), test)["voc"]) for i in range(n)]
