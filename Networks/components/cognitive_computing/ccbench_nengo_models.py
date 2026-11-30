"""Lab bench, the NengoDL selection labs: the small NumPy explainers behind the in-app panels (no training, no Nengo, no TensorFlow).

* `lmu_*`: the Legendre Memory Unit's memory m(t+1) = A m(t) + B u(t) for an order and a memory horizon theta (zero-order hold, one time unit per step, as in `labs/nengodl/lmu_delay_memory.py`), and
  the decoding u(t - lag) = sum_i P_i(lag / theta) m_i of the window it holds.
* `pointer_*`: binding and unbinding of semantic pointers by circular convolution with an exact FFT (the mechanism that Nengo's CircularConvolution network approximates with neurons), on a teaching
  vocabulary of the same construction as the lab's (32 dimensions, two look-alike pairs). The lab's own vectors come from `nengo.spa.Vocabulary` inside the lab script and are not reproduced here.
* `leaky_*`: an illustration of why delay and a distractor hurt a leaky store.

Everything here is deterministic. Nothing is a result of a lab run; the panels say so."""

from __future__ import annotations

import math

import numpy as np

# ------------------------------------------------------------------------------------------------------------------------------------------------ LMU
RECALL_LAG = 10                                             # steps back from the last input; the lab's target is the input 10 steps before the last one
T_STEPS = 30


def expm(M: np.ndarray) -> np.ndarray:
    """Matrix exponential by scaling and squaring with a Taylor series (small matrices only)."""
    norm = float(np.max(np.sum(np.abs(M), axis=1)))
    s = max(0, int(math.ceil(math.log2(norm))) + 1) if norm > 0.5 else 0
    X = M / (2 ** s)
    E = np.eye(M.shape[0])
    term = np.eye(M.shape[0])
    for n in range(1, 24):
        term = term @ X / n
        E = E + term
    for _ in range(s):
        E = E @ E
    return E


def lmu_continuous(order: int, theta: float) -> tuple[np.ndarray, np.ndarray]:
    q = np.arange(order, dtype=float)
    r = (2 * q + 1)[:, None] / theta
    j, i = np.meshgrid(q, q)
    a = np.where(i < j, -1.0, (-1.0) ** (i - j + 1)) * r
    b = ((-1.0) ** q)[:, None] * r
    return a, b


def lmu_discrete(order: int, theta: float, dt: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Zero-order-hold discretisation: A_d = exp(A dt), B_d = A^-1 (A_d - I) B, computed with the augmented matrix [[A, B], [0, 0]]."""
    a, b = lmu_continuous(order, theta)
    m = np.zeros((order + 1, order + 1))
    m[:order, :order] = a * dt
    m[:order, order:] = b * dt
    e = expm(m)
    return e[:order, :order], e[:order, order:]


def lmu_memory(u: list[float], order: int, theta: float) -> np.ndarray:
    """The memory state after the whole sequence (length `order`)."""
    ad, bd = lmu_discrete(order, theta)
    m = np.zeros((order, 1))
    for x in u:
        m = ad @ m + bd * x
    return m[:, 0]


def legendre_row(order: int, r: float) -> np.ndarray:
    """Shifted Legendre polynomials P_i(r), i < order, at the relative lag r = lag / theta (r = 0: now, r = 1: theta steps back)."""
    out = []
    for i in range(order):
        out.append((-1.0) ** i * sum(math.comb(i, j) * math.comb(i + j, j) * (-r) ** j for j in range(i + 1)))
    return np.array(out)


def lmu_decode(m: np.ndarray, theta: float, n_back: float) -> float:
    """The input `n_back` steps before the last one, as the memory holds it (centre of that step: n_back + 0.5 time units back). Meaningless beyond the window (n_back + 0.5 > theta)."""
    r = (n_back + 0.5) / theta
    return float(legendre_row(len(m), r) @ m)


def lmu_window(u: list[float], order: int, theta: float, upto: int | None = None) -> dict:
    """Decode every step of the sequence from the final memory: {'steps', 'truth', 'decoded', 'inside'} (inside = within the memory horizon)."""
    m = lmu_memory(u, order, theta)
    n = len(u)
    steps = list(range(n))
    decoded = [lmu_decode(m, theta, n - 1 - k) for k in steps]
    inside = [(n - 1 - k) + 0.5 <= theta for k in steps]
    return {"steps": steps, "truth": list(u), "decoded": decoded, "inside": inside, "m": [float(x) for x in m]}


def recall_error(u: list[float], order: int, theta: float, lag: int = RECALL_LAG) -> dict:
    """Error of recalling the input `lag` steps back, and whether that lag is inside the horizon."""
    w = lmu_window(u, order, theta)
    k = len(u) - 1 - lag
    return {"target": u[k], "decoded": w["decoded"][k], "abs_error": abs(w["decoded"][k] - u[k]), "inside": w["inside"][k]}


# ------------------------------------------------------------------------------------------------------------------------------------------------ pointers
D = 32
N_FILLERS = 8
TWIN = 0.7


def vocabulary(seed: int = 7) -> dict:
    """A teaching vocabulary: 3 unit-length role vectors and 8 filler vectors, with 1 a mix of 0 and 3 a mix of 2 (cosine near 0.7, 0.64): the look-alike pairs."""
    rng = np.random.RandomState(seed)

    def unit():
        v = rng.randn(D)
        return v / np.linalg.norm(v)
    roles = np.array([unit() for _ in range(3)])
    fillers = [unit() for _ in range(N_FILLERS)]
    for a, b in ((0, 1), (2, 3)):
        v = TWIN * fillers[a] + math.sqrt(1 - TWIN ** 2) * fillers[b]
        fillers[b] = v / np.linalg.norm(v)
    return {"roles": roles, "fillers": np.array(fillers)}


def bind(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Circular convolution."""
    return np.real(np.fft.ifft(np.fft.fft(a) * np.fft.fft(b)))


def inverse(v: np.ndarray) -> np.ndarray:
    """Approximate inverse for unbinding: v[0], v[D-1], v[D-2], ..."""
    return v[(-np.arange(len(v))) % len(v)]


def store(voc: dict, a: int, b: int) -> np.ndarray:
    t = bind(voc["roles"][0], voc["fillers"][a]) + bind(voc["roles"][1], voc["fillers"][b])
    return t / np.linalg.norm(t)


def cosines(voc: dict, v: np.ndarray) -> list[float]:
    n = np.linalg.norm(v)
    return [float(f @ v / n) if n > 0 else 0.0 for f in voc["fillers"]]


def retrieve(voc: dict, a: int, b: int, query: int, noise: float = 0.0, seed: int = 1) -> dict:
    """Unbind role `query` from the stored pair (a at role 0, b at role 1), optionally after adding Gaussian noise of relative size `noise` to the stored vector."""
    t = store(voc, a, b)
    if noise > 0:
        n = np.random.RandomState(seed).randn(D)
        t = t + noise * n / np.linalg.norm(n)
    out = bind(t, inverse(voc["roles"][query]))
    cos = cosines(voc, out)
    truth = a if query == 0 else b
    order = sorted(range(N_FILLERS), key=lambda i: -cos[i])
    return {"cos": cos, "truth": truth, "answer": order[0], "margin": cos[order[0]] - cos[order[1]], "output": out}


# ------------------------------------------------------------------------------------------------------------------------------------------------ leaky store illustration
def leaky_trace(voc: dict, delay_ms: int, distractor: bool, tau_ms: float, noise: float = 0.15, seed: int = 3) -> dict:
    """Write (code a at role 0, code b at role 1) into a store that decays as exp(-t / tau); optionally write a distractor pair into the same store half-way through the delay; add a fixed
    noise floor; at the query time unbind role 0 and compare with the eight codes. Returns the amplitudes through time and the result."""
    a, b, ad = 4, 5, 6
    t_ms = list(range(0, delay_ms + 1, max(1, delay_ms // 40)))
    mid = delay_ms // 2
    orig = [math.exp(-t / tau_ms) for t in t_ms]
    dist = [math.exp(-(t - mid) / tau_ms) if (distractor and t >= mid) else 0.0 for t in t_ms]
    s_orig = math.exp(-delay_ms / tau_ms)
    s_dist = math.exp(-(delay_ms - mid) / tau_ms) if distractor else 0.0
    rn = np.random.RandomState(seed)
    nz = rn.randn(D)
    nz = noise * nz / np.linalg.norm(nz)
    stored = s_orig * store(voc, a, b) + (s_dist * store(voc, ad, ad) if distractor else 0.0) + nz
    out = bind(stored, inverse(voc["roles"][0]))
    cos = cosines(voc, out)
    order = sorted(range(N_FILLERS), key=lambda i: -cos[i])
    return {"t_ms": t_ms, "original": orig, "distractor": dist, "cos": cos, "truth": a, "answer": order[0], "margin": cos[order[0]] - cos[order[1]], "s_orig": s_orig, "s_dist": s_dist, "distractor_code": ad}


# ------------------------------------------------------------------------------------------------------------------------------------------------ overfitting demonstration
def overfit_demo(n_train: int, degree: int, seed: int = 4, n_val: int = 200) -> dict:
    """A tiny, deterministic stand-in for 'an optimiser with too little data': fit a polynomial of the given degree to `n_train` noisy samples of sin(2 pi x) and measure the squared error on those samples
    and on `n_val` fresh samples of the same process. Not the G4 model; it shows the mechanism (a flexible fit to few points is excellent on the points and poor elsewhere)."""
    if not (isinstance(n_train, int) and not isinstance(n_train, bool) and 3 <= n_train <= 200) or not (isinstance(degree, int) and not isinstance(degree, bool) and 0 <= degree <= 12):
        raise ValueError("n_train must be a whole number from 3 to 200 and degree a whole number from 0 to 12")
    rs = np.random.RandomState(seed)
    x = (np.arange(n_train) + 0.5) / n_train + rs.uniform(-0.25, 0.25, n_train) / n_train           # one point in each of n equal slices of [0, 1], slightly jittered
    y = np.sin(2 * np.pi * x) + 0.25 * rs.randn(n_train)
    xv = np.linspace(0.0, 1.0, n_val)
    yv = np.sin(2 * np.pi * xv) + 0.25 * np.random.RandomState(seed + 1000).randn(n_val)
    deg = min(degree, n_train - 1)
    with np.errstate(all="ignore"):
        coef = np.polyfit(x, y, deg)
    grid = np.linspace(0.0, 1.0, 200)
    return {"x": x.tolist(), "y": y.tolist(), "grid": grid.tolist(), "fit": np.polyval(coef, grid).tolist(), "degree_used": deg,
            "train_mse": float(np.mean((np.polyval(coef, x) - y) ** 2)), "val_mse": float(np.mean((np.polyval(coef, xv) - yv) ** 2))}
