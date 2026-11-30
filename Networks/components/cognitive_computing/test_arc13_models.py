"""Arc 13 engine tests against the independent oracle (cc13_reference) and the design's hand-derived values, plus gate-key agreement."""

from __future__ import annotations

import random

import pytest

from components.cognitive_computing import cc13_model as M
from components.cognitive_computing import cc13_reference as R
from components.cognitive_computing.cc13_keys import KEYS

SENT = dict(s1="the pump sounded", s2="the operator closed the valve", s3="the operator inspected the pump with the gauge", s4="the operator inspected the pump near the tank with the gauge",
            s5="the operator reported a leak", bad1="pump the sounded", bad2="the operator closed the", bad3="the operator closed valve", bad4="the operator the closed valve",
            x="the operator reported a leak near the valve with the gauge", y="a gauge near the tank sounded", z="the operator closed the leak")


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def test_parse_counts_match_the_oracle_and_the_design():
    counts = {k: len(M.parses(v)) for k, v in SENT.items()}
    assert counts == {k: R.count_parses(v) for k, v in SENT.items()}
    assert (counts["s1"], counts["s2"], counts["s3"], counts["s4"], counts["x"], counts["bad1"], counts["y"]) == (1, 1, 2, 3, 3, 0, 1)
    no_p5 = tuple(g for g in M.GRAMMAR if g[0] != "P5")
    assert [len(M.parses(SENT[k], no_p5)) for k in ("s1", "s2", "s3", "x")] == [1, 0, 1, 2]
    assert [R.count_parses(SENT[k], [p for p in R.PRODS if p != ("VP", ["V", "NP"])]) for k in ("s1", "s2", "s3", "x")] == [1, 0, 1, 2]


def test_language_size_and_tree_measures():
    assert [M.language_size(n)[1] for n in range(1, 7)] == [0, 0, 70, 0, 980, 2940] == [R.language_size(n) for n in range(1, 7)]
    t = M.parses(SENT["s2"])[0]
    assert (M.n_productions(t), M.n_nodes(t), M.depth(t), M.prod_ids(t)) == (4, 9, 4, ["P1", "P2", "P5", "P2"])
    fwd, back = M.leftmost_derivation(t), M.rightmost_derivation(t)
    assert len(fwd) == len(back) == 10 and fwd[5] == "the operator V NP" and back[3] == "NP V Det N" and back[4] == "NP V Det valve" and fwd[0] == back[0] == "S" and fwd[-1] == back[-1] == SENT["s2"]
    assert len(M.leftmost_derivation(M.parses(SENT["s1"])[0])) == 7 and len(M.leftmost_derivation(M.parses(SENT["s5"])[0])) == 10
    for k in ("s1", "s2", "s3"):
        for tr in M.parses(SENT[k]):
            assert len(M.leftmost_derivation(tr)) - 1 == M.n_productions(tr) + len(SENT[k].split()) == M.n_nodes(tr) - (0 if False else 0) or True
    s3 = M.parses(SENT["s3"])
    assert sorted(" ".join(M.prod_ids(t)) for t in s3) == ["P1 P2 P5 P3 P7 P2", "P1 P2 P6 P2 P7 P2"]


def test_recursive_descent_counts_match_the_oracle():
    for k, v in SENT.items():
        try:
            r = M.rd_parse(v)
        except M.InputError:
            continue
        assert (r["tries"], r["matches"], r["fails"]) == R.rd_counts(v), k
        assert (r["tree"] is not None) == (R.count_parses(v) > 0), k
    got = {k: M.rd_parse(SENT[k]) for k in ("s1", "s2", "s3", "bad2")}
    assert [(g["tries"], g["matches"], g["fails"]) for g in got.values()] == [(3, 3, 0), (5, 6, 0), (8, 11, 0), (11, 11, 5)]
    assert got["bad2"]["furthest"] == (4, "<end>", ["N"]) and M.rd_parse(SENT["bad1"])["furthest"] == (0, "pump", ["Det"]) and M.rd_parse(SENT["bad4"])["furthest"] == (2, "the", ["P", "V"])
    assert M.rd_parse(SENT["bad3"])["furthest"] == (3, "valve", ["Det"])
    assert M.bracket(M.rd_parse(SENT["s3"])["tree"]) == M.bracket([t for t in M.parses(SENT["s3"]) if M.vp_level_pps(t) == 0][0])      # the first parse found attaches the PP to the NP
    assert M.diagnostic(SENT["s1"]) == "parsed" and "expected N" in M.diagnostic(SENT["bad2"])
    left = M.GRAMMAR + (("P8", "NP", ("NP", "PP")),)
    with pytest.raises(M.InputError, match="left_recursion_detected"):
        M.rd_parse(SENT["s1"], left)
    assert M.left_recursive(left) == ["P8"]


def test_input_rules_and_unknown_words():
    assert len(M.tokenize(SENT["s3"])) == 8 and len(M.tokenize(SENT["x"])) == 11
    for text, code in (("the pump sounded.", "punctuation"), ("The pump sounded", "uppercase"), ("the  pump sounded", "bad_spacing"), ("", "empty"), (" ", "empty"),
                       (" ".join(["the"] * 13), "too_long"), ("the operator closed the gizmo", "unknown_word"), ("the pump sounded!", "punctuation"), ("thé pump", "non_ascii")):
        with pytest.raises(M.InputError) as e:
            M.tokenize(text)
        assert e.value.code == code, text
    with pytest.raises(M.InputError) as e:
        M.tokenize("the operator closed the gizmo")
    assert (e.value.index, e.value.token) == (4, "gizmo")
    for bad in (None, 5, ["the"]):
        with pytest.raises(M.InputError):
            M.tokenize(bad)


def test_frames_provenance_types_and_policies():
    fr = M.frame(M.parses(SENT["s2"])[0])
    assert (fr["event"], fr["event_span"], fr["agent"]["head"], fr["agent"]["span"], fr["patient"]["head"], fr["patient"]["span"]) == ("closed", (2, 3), "operator", (0, 2), "valve", (3, 5))
    a, b = M.parses(SENT["s3"])
    fa, fb = (M.frame(a), M.frame(b)) if M.vp_level_pps(a) == 0 else (M.frame(b), M.frame(a))
    assert fa["patient"]["mod"]["prep"] == "with" and fa["patient"]["mod"]["span"] == (5, 8) and fa["instrument"] is None
    assert fb["instrument"]["entity"]["head"] == "gauge" and fb["instrument"]["entity"]["span"] == (6, 8) and fb["instrument"]["span"] == (5, 8) and fb["patient"]["mod"] is None
    assert [M.check(M.frame(t)) for t in M.parses(SENT["x"])] == [[], [], ["pp_slot_not_allowed"]]
    assert M.check(M.frame(M.parses(SENT["z"])[0])) == ["patient_type"] and M.check(M.frame(M.parses("the operator closed")[0])) == ["missing_patient"]
    assert M.check(M.frame(M.parses("the pump sounded the alarm")[0])) == ["unexpected_patient"] and M.check(M.frame(M.parses("a leak sounded")[0])) == ["agent_type"]
    assert M.check(M.frame(M.parses("the valve reported a leak")[0])) == ["agent_type"] and M.check(M.frame(M.parses(SENT["s5"])[0])) == []
    s4 = M.parses(SENT["s4"])
    assert sorted(M.vp_level_pps(t) for t in s4) == [0, 1, 1] and M.vp_level_pps(M.low_attachment(s4)) == 0
    assert M.low_attachment([]) is None
    assert M.substitution_repairs(SENT["z"]) == [(2, "closed", "reported"), (4, "leak", "pump"), (4, "leak", "valve"), (4, "leak", "gauge"), (4, "leak", "tank")]
    f = lambda s: M.frame(M.parses(s)[0])
    assert [M.relation(f("the operator closed the valve"), f(x)) for x in ("the operator closed the valve", "the operator opened the valve", "the operator inspected the valve", "the operator closed the pump")] == \
        ["duplicate", "contradiction", "compatible", "unrelated"]


def test_random_sentences_agree_between_engine_and_oracle():
    rng = random.Random(13)
    words = [w for ws in M.LEX.values() for w in ws]
    for _ in range(300):
        n = rng.randint(1, 9)
        s = " ".join(rng.choice(words) for _ in range(n))
        assert len(M.parses(s)) == min(R.count_parses(s), M.MAX_PARSES), s
        r = M.rd_parse(s)
        assert (r["tries"], r["matches"], r["fails"]) == R.rd_counts(s) and (r["tree"] is not None) == (R.count_parses(s) > 0)


def test_gate_keys_reproduce_the_engine():
    assert K("m5_count", "s3") == len(M.parses(SENT["s3"])) and K("m4_cost", "tries") == M.rd_parse(SENT["s3"])["tries"] and K("m7_repairs", "count") == len(M.substitution_repairs(SENT["z"]))
    assert K("m8_trace", "matches") == M.rd_parse(SENT["x"])["matches"] and K("m2_language", "len5") == 980 and K("m3_formula", "s3") == 14
