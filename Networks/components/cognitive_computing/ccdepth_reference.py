"""Independent oracle for the depth stages (plain Python, `fractions` and `itertools` only; it imports nothing from the engines).

Each function re-derives a depth-stage result by a different method from the engine's: d-separation by the moralised ancestral graph (the engine walks paths), probabilities with exact
fractions (the engine uses floats), and so on for the later stages. Tests compare the two and also compare both with the keys."""

from __future__ import annotations

import itertools
from fractions import Fraction as Fr

# ------------------------------------------------------------------------------------------ Bayesian network (CC9-M6-D1)
BN_VARS = ("O", "F", "M", "A", "T", "R")
BN_PARENTS = {"O": (), "F": ("O",), "M": (), "A": ("F", "M"), "T": ("F",), "R": ("A",)}
BN_P1 = {"O": {(): Fr(3, 10)}, "F": {(1,): Fr(2, 5), (0,): Fr(1, 20)}, "M": {(): Fr(3, 20)},
         "A": {(1, 1): Fr(97, 100), (1, 0): Fr(9, 10), (0, 1): Fr(3, 5), (0, 0): Fr(1, 20)}, "T": {(1,): Fr(4, 5), (0,): Fr(3, 20)}, "R": {(1,): Fr(9, 10), (0,): Fr(1, 20)}}


def bn_joint(w: dict) -> Fr:
    out = Fr(1)
    for v in BN_VARS:
        p = BN_P1[v][tuple(w[q] for q in BN_PARENTS[v])]
        out *= p if w[v] else 1 - p
    return out


def bn_prob(query: dict, given: dict) -> Fr:
    num = den = Fr(0)
    for bits in itertools.product((0, 1), repeat=len(BN_VARS)):
        w = dict(zip(BN_VARS, bits))
        if any(w[k] != v for k, v in given.items()):
            continue
        j = bn_joint(w)
        den += j
        if all(w[k] == v for k, v in query.items()):
            num += j
    return num / den


def bn_independent(x: str, y: str, z: tuple[str, ...]) -> bool:
    """P(y | x, z) equals P(y | z) for every value of x and z (exact)."""
    for bits in itertools.product((0, 1), repeat=len(z)):
        zv = dict(zip(z, bits))
        if bn_prob(zv, {}) == 0:
            continue
        if bn_prob({y: 1}, {**zv, x: 0}) != bn_prob({y: 1}, {**zv, x: 1}):
            return False
    return True


def bn_moral_separated(x: str, y: str, z: tuple[str, ...]) -> bool:
    """x and y are d-separated given z iff they are disconnected, after z is removed, in the moral graph of the ancestral set of {x, y} + z."""
    keep = set((x, y) + tuple(z))
    changed = True
    while changed:
        changed = False
        for v in list(keep):
            for p in BN_PARENTS[v]:
                if p not in keep:
                    keep.add(p)
                    changed = True
    adj = {v: set() for v in keep}
    for v in keep:
        ps = [p for p in BN_PARENTS[v] if p in keep]
        for p in ps:
            adj[v].add(p)
            adj[p].add(v)
        for a, b in itertools.combinations(ps, 2):                       # marry the parents
            adj[a].add(b)
            adj[b].add(a)
    seen, stack = {x}, [x]
    while stack:
        for n in adj[stack.pop()]:
            if n not in z and n not in seen:
                seen.add(n)
                stack.append(n)
    return y not in seen


def bn_verdicts() -> dict[str, str]:
    qs = {"q1": ("T", "A", ()), "q2": ("T", "A", ("F",)), "q3": ("F", "M", ()), "q4": ("F", "M", ("A",)), "q5": ("F", "M", ("R",)), "q6": ("O", "A", ("F",))}
    return {k: ("independent" if bn_moral_separated(x, y, z) else "dependent") for k, (x, y, z) in qs.items()}


def bn_explaining_away() -> dict[str, Fr]:
    return {"p_f_given_a": bn_prob({"F": 1}, {"A": 1}), "p_f_given_a_m": bn_prob({"F": 1}, {"A": 1, "M": 1}), "p_f_given_m": bn_prob({"F": 1}, {"M": 1}), "prior_f": bn_prob({"F": 1}, {})}


# ------------------------------------------------------------------------------------------ structure mapping (CC10-M6-D1)
# the fixture is restated here on purpose: a test compares it with the engine's data, so an accidental edit of either is caught
AN_SRC_OBJ = ["pump", "pipe", "valve", "tank"]
AN_SRC_REL = [("drives", "pump", "pipe"), ("feeds", "pipe", "tank"), ("limits", "valve", "pipe"), ("returns", "tank", "pump")]
AN_SRC_HIGH = [("causes", 0, 1), ("reduces", 2, 1)]
AN_TARGET = {
    "circuit": (["capacitor", "battery", "wire", "resistor"], [("drives", "battery", "wire"), ("feeds", "wire", "capacitor"), ("limits", "resistor", "wire"), ("returns", "capacitor", "battery")], AN_SRC_HIGH),
    "roster": (["pump-crew", "pipe-crew", "valve-crew", "tank-crew"], [("drives", "valve-crew", "tank-crew"), ("feeds", "pipe-crew", "pump-crew"), ("limits", "tank-crew", "valve-crew"), ("returns", "pipe-crew", "tank-crew")], []),
    "reversed": (["capacitor", "battery", "wire", "resistor"], [("drives", "battery", "wire"), ("feeds", "capacitor", "wire"), ("limits", "resistor", "wire"), ("returns", "battery", "capacitor")], AN_SRC_HIGH),
}


def an_total(assign: list[str], key: str) -> tuple[int, int]:
    """assign[i] is the target object for source object i. Returns (first-order matches, higher-order matches)."""
    _, rels, high = AN_TARGET[key]
    pos = {o: i for i, o in enumerate(AN_SRC_OBJ)}
    ok = []
    for (p, a, b) in AN_SRC_REL:
        ok.append((p, assign[pos[a]], assign[pos[b]]) in rels)
    hi = 0
    for h in AN_SRC_HIGH:
        if ok[h[1]] and ok[h[2]] and h in high:
            hi += 1
    return sum(ok), hi


def an_search(key: str) -> dict:
    objs = AN_TARGET[key][0]
    hist: dict[int, int] = {}
    best, arg = -1, []
    n = len(objs)
    for a in range(n):
        for b in range(n):
            for c in range(n):
                for d in range(n):
                    if len({a, b, c, d}) < 4:
                        continue
                    m = [objs[a], objs[b], objs[c], objs[d]]
                    f, h = an_total(m, key)
                    hist[f + h] = hist.get(f + h, 0) + 1
                    if f + h > best:
                        best, arg = f + h, [m]
                    elif f + h == best:
                        arg.append(m)
    return {"best": best, "ties": len(arg), "histogram": dict(sorted(hist.items())), "assignments": arg}


# ------------------------------------------------------------------------------------------ value of computation (CC11-M7-D1)
# exact fractions; the payoff table and tests are restated on purpose (a test compares them with the engine's)
VC_SEND = (Fr(60), Fr(-20))
VC_WAIT = (Fr(-80), Fr(0))
VC_TEST = {"quick": (Fr(4, 5), Fr(1, 5), Fr(2)), "careful": (Fr(19, 20), Fr(1, 20), Fr(6))}      # sensitivity, false-positive rate, cost


def vc_value(p: Fr) -> Fr:
    return max(VC_SEND[0] * p + VC_SEND[1] * (1 - p), VC_WAIT[0] * p + VC_WAIT[1] * (1 - p))


def vc_threshold() -> Fr:
    # 60p - 20(1-p) = -80p  ->  80p - 20 = -80p  ->  p = 20/160
    return Fr(20, 160)


def vc_voc(p: Fr, test: str) -> Fr:
    s, f, _ = VC_TEST[test]
    p_pos = s * p + f * (1 - p)
    pos = s * p / p_pos
    neg = (1 - s) * p / (1 - p_pos)
    return max(Fr(0), p_pos * vc_value(pos) + (1 - p_pos) * vc_value(neg) - vc_value(p))


def vc_upper(test: str) -> Fr:
    """Largest prior at which a negative result still leaves the belief at or above the threshold... solved directly: (1-s)p / ((1-s)p + (1-f)(1-p)) = threshold."""
    s, f, _ = VC_TEST[test]
    t = vc_threshold()
    return (1 - f) * t / ((1 - s) * (1 - t) + (1 - f) * t)


def vc_after_positive(p: Fr, test: str) -> Fr:
    s, f, _ = VC_TEST[test]
    return s * p / (s * p + f * (1 - p))


# ------------------------------------------------------------------------------------------ controlled generation (CC14-M6-D1)
# the facts the extractor must find in report R15 are restated by hand; a test compares them with the engine's extraction
NG_FACTS = {"incident": "fault", "device": "compressor", "time": "21:05", "person": "Iyer", "status": "safe"}
NG_ALARM_TIMES = ("21:07", "22:15")
NG_DEVICES = ("pump", "valve", "gauge", "tank", "bearing", "compressor", "vent", "probe", "station")
NG_STATUS = ("safe", "unresolved", "resolved", "stable")
NG_SEVERITY = ("critical", "catastrophic", "severe", "minor", "serious", "dangerous")
NG_CAUSE = ("because", "caused by", "due to", "root cause")


def _norm_tokens(text: str) -> list[str]:
    out = []
    for raw in text.split():
        t = raw.strip(".,;!?")
        out.append(t.lower() if ":" not in t else t)              # keep times like 21:05 intact
    return out


def ng_check(text: str, required=("incident", "device", "time"), max_words: int = 20) -> dict:
    toks = _norm_tokens(text)
    joined = " ".join(toks)
    bad: set[tuple[str, str]] = set()
    for t in toks:
        if t in NG_DEVICES and t != NG_FACTS["device"]:
            bad.add(("device", t))
        if t in NG_STATUS and t != NG_FACTS["status"]:
            bad.add(("status", t))
        if t in NG_SEVERITY:
            bad.add(("severity", t))
        if len(t) == 5 and t[2] == ":" and t[:2].isdigit() and t[3:].isdigit() and t not in (NG_FACTS["time"],) + NG_ALARM_TIMES:
            bad.add(("time", t))
    for c in NG_CAUSE:
        if c in joined:
            bad.add(("cause", c))
    for i, t in enumerate(toks[:-1]):                          # 'reported by Name' and 'operator|technician Name'
        nxt_raw = text.split()[i + 1].strip(".,;!?") if i + 1 < len(text.split()) else ""
        if (t == "by" and i > 0 and toks[i - 1] == "reported") or t in ("operator", "technician"):
            if nxt_raw[:1].isupper() and nxt_raw != NG_FACTS["person"]:
                bad.add(("person", nxt_raw))
    missing = [s for s in required if NG_FACTS[s].lower() not in toks]
    return {"required_ok": not missing, "missing": missing, "unsupported": sorted(bad), "length_ok": len(text.split()) <= max_words,
            "format_ok": text.startswith("ALERT:") and text.rstrip().endswith(".") and "\n" not in text}


# ------------------------------------------------------------------------------------------ interactive fiction (CC14-M7-D1)
# rules restated as tuple arithmetic; state = (turn, pressure, vent, vent_turns, crew, away, inspected)
IF_START = (0, 5, 0, 0, 1, 0, 0)


def if_actions(st):
    turn, p, vent, vt, crew, away, insp = st
    acts = ["close" if vent else "open", "wait"]
    if crew >= 1 and away == 0 and insp == 0:
        acts.append("dispatch")
    return acts


def if_next(st, a, variant="design"):
    turn, p, vent, vt, crew, away, insp = st
    delta = 0
    if a == "open":
        vent, delta = 1, -1
    elif a == "close":
        vent, vt = 0, 0
    elif a == "dispatch":
        crew, away = crew - 1, 2
    turn += 1
    p = p + (-1 if vent else 1) + delta
    p = 0 if p < 0 else 10 if p > 10 else p
    if vent:
        vt += 1
    if away:
        away -= 1
        if away == 0:
            insp = 1
            if variant != "crew_lost":
                crew += 1
    return (turn, p, vent, vt, crew, away, insp)


def if_end(st, variant="design"):
    turn, p, vent, vt, crew, away, insp = st
    if p >= 9:
        return "Rupture"
    if vt >= 3 and variant != "no_icing":
        return "Shutdown"
    if insp and p <= 6:
        return "Handover"
    if turn >= 8:
        return "Shift ends unresolved"
    return None


def if_run(seq, variant="design"):
    st = IF_START
    for a in seq:
        st = if_next(st, a, variant)
    return if_end(st, variant)


def if_enumerate(variant="design"):
    """Walk every sequence of allowed choices (depth first). Returns the distinct states seen, endings reached with the shortest sequence length, and invariant breaches."""
    seen, best, breaches = {IF_START}, {}, set()

    def go(st, depth):
        for a in if_actions(st):
            n = if_next(st, a, variant)
            seen.add(n)
            turn, p, vent, vt, crew, away, insp = n
            if not 0 <= p <= 10:
                breaches.add("pressure_range")
            if vt > 0 and not vent:
                breaches.add("vent_count")
            if crew + (1 if away else 0) != 1:
                breaches.add("crew_conserved")
            if turn > 8:
                breaches.add("turn_limit")
            if st[6] and not insp:
                breaches.add("inspected_sticky")
            e = if_end(n, variant)
            if e:
                best[e] = min(best.get(e, 99), depth + 1)
            else:
                go(n, depth + 1)

    go(IF_START, 0)
    return {"states": len(seen), "shortest": best, "breaches": sorted(breaches)}


# ------------------------------------------------------------------------------------------ batch and chunked analytics (CC15-M1-D1)
def st_rows(n, offset):
    """The generator restated: a linear congruential sequence a=1103515245, c=12345, m=2^31 from seed 20240601; one row per step."""
    x = 20240601
    out = []
    for i in range(n):
        x = (1103515245 * x + 12345) % 2147483648
        noise = (x // 256) % 24001 - 12000
        spike = 60000 if (x // 16) % 400 == 0 else 0
        out.append((i % 8, offset * 1000 + noise + (i % 8 - 3) * 500 + spike))
    return out


def st_exact(n, offset):
    """Exact statistics from integer sums: mean and sample variance as fractions (units, not thousandths), anomaly count and per-sensor counts."""
    data = st_rows(n, offset)
    s1 = sum(v for _, v in data)
    s2 = sum(v * v for _, v in data)
    mean = Fr(s1, 1000 * n)
    var = (Fr(s2) - Fr(s1 * s1, n)) / (n - 1) / 1_000_000
    per = [0] * 8
    per_sum = [0] * 8
    anomalies = 0
    for sensor, v in data:
        per[sensor] += 1
        per_sum[sensor] += v
        if v - offset * 1000 > 40000:
            anomalies += 1
    return {"n": n, "mean": mean, "variance": var, "anomalies": anomalies, "sensor_count": per, "sensor_mean": [Fr(a, 1000 * b) for a, b in zip(per_sum, per)]}


def st_counters(n, chunk):
    chunks = -(-n // chunk)
    return {"peak_rows_held": min(chunk, n), "chunks": chunks, "merges": chunks - 1}


# ------------------------------------------------------------------------------------------ image pipelines (CC15-M6-D1)
# pure Python lists of lists; every fixture is rebuilt here from its recipe and compared with the engine's image by the tests
def im_lamp_image(lit, artifacts=()):
    img = [[20 + (r * 7 + c * 13) % 21 for c in range(12)] for r in range(12)]
    lamps = {"A": (2, 2), "B": (2, 9), "C": (8, 5)}
    for name, (r0, c0) in lamps.items():
        add = 170 if name in lit else 30
        for r in range(r0 - 1, r0 + 2):
            for c in range(c0 - 1, c0 + 2):
                img[r][c] += add
    for kind, pos in artifacts:
        if kind == "glint":
            img[pos[0]][pos[1]] += 200
        else:
            for (r, c) in pos:
                img[r][c] = 20 + (r * 7 + c * 13) % 21
    return img


def im_pipe_image(spots, slope, glare, seed):
    x = seed
    img = []
    for r in range(32):
        row = []
        for c in range(32):
            x = (1103515245 * x + 12345) % 2147483648
            row.append(150 + slope * (c - 16) + (x // 256) % 11 - 5)
        img.append(row)
    for (r0, c0, rad) in spots:
        for r in range(32):
            for c in range(32):
                if (r - r0) ** 2 + (c - c0) ** 2 <= rad * rad:
                    img[r][c] -= 60
    if glare:
        r0, c0, rad = glare
        for r in range(32):
            for c in range(32):
                if (r - r0) ** 2 + (c - c0) ** 2 <= rad * rad:
                    img[r][c] += 70
    return [[min(255, max(0, v)) for v in row] for row in img]


def im_mask(img, pre, polarity, thr):
    h, w = len(img), len(img[0])
    mask = [[False] * w for _ in range(h)]
    for r in range(h):
        for c in range(w):
            if pre == "raw":
                mask[r][c] = img[r][c] >= thr if polarity == "bright" else img[r][c] <= thr
            else:
                cells = [img[y][x] for y in range(max(0, r - 6), min(h, r + 7)) for x in range(max(0, c - 6), min(w, c + 7))]
                diff = img[r][c] * len(cells) - sum(cells)
                mask[r][c] = (diff if polarity == "bright" else -diff) >= thr * len(cells)
    return mask


def im_regions(mask):
    h, w = len(mask), len(mask[0])
    seen = [[False] * w for _ in range(h)]
    out = []
    for r in range(h):
        for c in range(w):
            if mask[r][c] and not seen[r][c]:
                pix, stack = [], [(r, c)]
                seen[r][c] = True
                while stack:
                    y, x = stack.pop()
                    pix.append((y, x))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((ny, nx))
                out.append(sorted(pix))
    return out


def im_score(img, truth, pre, polarity, thr, min_area, max_area, radius):
    regs = [g for g in im_regions(im_mask(img, pre, polarity, thr)) if min_area <= len(g) <= max_area]
    regs.sort(key=lambda g: (-len(g), g[0]))
    free = list(range(len(truth)))
    tp = fp = 0
    for g in regs:
        n = len(g)
        sr = sum(p[0] for p in g)
        sc = sum(p[1] for p in g)
        hit = None
        for i in free:
            if (sr - n * truth[i][0]) ** 2 + (sc - n * truth[i][1]) ** 2 <= (radius * n) ** 2:
                hit = i
                break
        if hit is None:
            fp += 1
        else:
            free.remove(hit)
            tp += 1
    return tp, fp, len(free)


# ------------------------------------------------------------------------------------------ confidence estimation (CC16-M6-D1)
import math as _m

QA_FEATS = ("retrieval", "type_match", "support", "overlap", "length")
QA_SPLIT = {"fit": (400, 1111), "validation": (200, 2222), "test": (200, 3333)}


def qa_rows(split):
    """The synthetic candidates, drawn again from the recipe: six uniform numbers per candidate from a linear congruential sequence."""
    n, seed = QA_SPLIT[split]
    x = seed
    out = []
    for _ in range(n):
        u = []
        for _k in range(6):
            x = (1103515245 * x + 12345) % 2147483648
            u.append(x / 2147483648)
        r = {"retrieval": round(u[0], 4), "type_match": 1.0 if u[1] < 0.55 else 0.0, "support": round(int(u[2] * 5) / 4, 4), "overlap": round(u[3], 4), "length": round(u[4], 4)}
        z = -3.0 + 2.5 * r["retrieval"] + 1.8 * r["type_match"] + 2.4 * r["support"] + 1.5 * r["overlap"] + 0.0 * r["length"]
        r["correct"] = 1 if u[5] < 1 / (1 + _m.exp(-z)) else 0
        out.append(r)
    return out


def qa_conf(b, w, feats, r):
    return 1 / (1 + _m.exp(-(b + sum(w[f] * r[f] for f in feats))))


def qa_gradient(b, w, feats, l2, rows):
    """Gradient of the penalised log-likelihood at (b, w): it is zero (to rounding) exactly at the estimate, which certifies a fit without trusting the optimiser that produced it."""
    g = {"b": 0.0, **{f: -l2 * w[f] for f in feats}}
    for r in rows:
        e = r["correct"] - qa_conf(b, w, feats, r)
        g["b"] += e
        for f in feats:
            g[f] += e * r[f]
    return g


def qa_brier(b, w, feats, rows):
    return sum((qa_conf(b, w, feats, r) - r["correct"]) ** 2 for r in rows) / len(rows)


def qa_abstain(b, w, feats, rows, tau):
    ans = [r for r in rows if qa_conf(b, w, feats, r) >= tau]
    return len(ans), (sum(r["correct"] for r in ans) / len(ans) if ans else None)


# ------------------------------------------------------------------------------------------ language-agent workflow (CC14-M8-D1)
import re as _re

AG_PLANS = {"r1": ["extract"], "r2": ["extract", "sentiment"], "r3": ["extract", "generate", "check"], "r4": ["extract", "sentiment", "summarise", "generate", "check"], "r5": ["summarise"]}
AG_REQUESTS = {"r1": "Give me the incident table.", "r2": "Was it a bad night, and who reported the fault?", "r3": "Write the alert for the day shift.", "r4": "Prepare the handover note.", "r5": "Summarise the night in two sentences."}
_AG_PATTERNS = (("extract", r"table|who|when|which device|list|reported"), ("sentiment", r"bad night|mood|tone|worried|feel"), ("summarise", r"summar|digest|overview"), ("generate", r"alert|message|write|draft"))


def ag_plan(request):
    """The routing rule restated with regular expressions: a tool is wanted if its pattern occurs; 'handover' wants all five; generating needs the extractor and is followed by the checker."""
    low = request.lower()
    want = {t for t, pat in _AG_PATTERNS if _re.search(pat, low)}
    if "handover" in low:
        want = {"extract", "sentiment", "summarise", "generate", "check"}
    if "generate" in want:
        want.add("extract")
        want.add("check")
    order = ["extract", "sentiment", "summarise", "generate", "check"]
    return [t for t in order if t in want]


def ag_tone_sum(sentences, lex, negators=("not",), intens=1.5):
    total = 0.0
    for s in sentences:
        toks = _re.findall(r"[a-z]+", s.lower())
        for i, w in enumerate(toks):
            if w in lex:
                m = 1.0
                if i >= 1 and toks[i - 1] == "very":
                    m *= intens
                if any(t in negators for t in toks[max(0, i - 2):i]):
                    m *= -0.5
                total += lex[w] * m
    return total


# ------------------------------------------------------------------------------------------ choosing analytics tools (CC16-M8-D1)
import itertools as _it
import math as _mm

IN_BASE = [2.0, 2.1, 1.9, 2.0, 2.2, 2.1, 1.9, 2.0, 2.1, 2.0, 2.2, 2.0, 2.1, 6.1, 6.4, 5.8, 2.1, 2.0, 1.9, 2.1]
IN_SERIES = [round(20 + 0.1 * t + 0.3 * _mm.sin(t * 0.9), 4) for t in range(40)]


def _med(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def in_robust(w=6, thr=3.5):
    out = set()
    for i in range(w, len(IN_BASE)):
        win = IN_BASE[i - w:i]
        m = _med(win)
        mad = max(_med([abs(x - m) for x in win]), 0.05)
        if abs(0.6745 * (IN_BASE[i] - m) / mad) > thr:
            out.add(i)
    return out


def in_sigma(w=6, k=3.0):
    out = set()
    for i in range(w, len(IN_BASE)):
        win = IN_BASE[i - w:i]
        m = sum(win) / w
        sd = max(_mm.sqrt(sum((x - m) ** 2 for x in win) / w), 1e-9)
        if abs(IN_BASE[i] - m) > k * sd:
            out.add(i)
    return out


def in_fit(train=28):
    xs = list(range(train))
    ys = IN_SERIES[:train]
    mx, my = sum(xs) / train, sum(ys) / train
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def in_mae(horizon):
    a, b = in_fit()
    if horizon == 1:
        t_range = range(29, 39)
        naive = sum(abs(IN_SERIES[t - 1] - IN_SERIES[t]) for t in t_range) / 10
        lin = sum(abs(a + b * t - IN_SERIES[t]) for t in t_range) / 10
    else:
        t_range = range(29, 35)
        naive = sum(abs(IN_SERIES[28] - IN_SERIES[t]) for t in t_range) / 6
        lin = sum(abs(a + b * t - IN_SERIES[t]) for t in t_range) / 6
    return naive, lin


IN_MODULES = {"stream": (5, 4.0), "text": (2, 2.5), "image": (30, 3.0), "audio": (25, 2.0)}


def in_best_modules(budget):
    """Brute force over all 16 subsets; the evidence of 'text' is already counted when 'stream' is present; ties go to the cheaper subset, then to the earlier modules."""
    names = list(IN_MODULES)
    best = None
    for r in range(5):
        for sub in _it.combinations(names, r):
            cost = sum(IN_MODULES[m][0] for m in sub)
            if cost > budget:
                continue
            gain = sum(_mm.log(IN_MODULES[m][1]) for m in sub if not (m == "text" and "stream" in sub))
            key = (round(gain, 9), -cost, tuple(-names.index(m) for m in sub))
            if best is None or key > best[0]:
                best = (key, sub)
    return best[1]
