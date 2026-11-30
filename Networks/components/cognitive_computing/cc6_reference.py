"""Independent oracle for Arc 6. It imports only `math` and `fractions` and never the production engine, scenarios, gates or UI: every expected value is either a hand-derived literal or an
explicit plain-loop formula (nested lists, one time step and one parameter at a time, the recurrence and BPTT spelled out). The finite-difference routine is a secondary diagnostic; the
loop BPTT is the reference. Time convention (identical to the engine's, written out here independently): x_0 is the cue, the state after x_t is h_t, h_{-1} = 0, the readout is at the last step."""

from __future__ import annotations

import math
from fractions import Fraction as Fr

# --- hand-derived literals ---------------------------------------------------------------------------------------------------------------------------------------
WORKED_FACTOR = Fr(4, 5) * Fr(1, 2)                                  # 0.8 * 0.5 = 0.4
WORKED_AFTER = {1: Fr(2, 5), 2: Fr(4, 25), 4: Fr(16, 625)}           # 0.4, 0.16, 0.0256
H0_FIXTURE = math.tanh(1.0)                                          # 0.9*1.0 + 0.6*0 + 0.1 = 1.0 -> tanh(1.0)
CLIP_EXAMPLE = {"vector": (6.0, 8.0), "threshold": 5.0, "norm": 10.0, "clipped": (3.0, 4.0)}
LSTM_EXAMPLE = {"keep": 0.45, "write": 0.24, "c": 0.69}              # f=0.9, c_prev=0.5, i=0.3, g=0.8
GRU_EXAMPLE = {"reset_h": 0.32, "pre": 0.76, "keep": 0.56}           # r=0.4, h_prev=0.8, 0.6 + 0.5*0.32, z=0.7


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


# --- Elman cell with plain loops (H units, scalar input) ---------------------------------------------------------------------------------------------------------------
def ref_forward(Wx, Wh, bh, Wy, by, xs, h0=None):
    H = len(Wx)
    prev = [0.0] * H if h0 is None else list(h0)
    hs = []
    for x in xs:
        cur = []
        for i in range(H):
            a = Wx[i] * x + bh[i]
            for j in range(H):
                a += Wh[i][j] * prev[j]
            cur.append(math.tanh(a))
        hs.append(cur)
        prev = cur
    y = by
    for i in range(H):
        y += Wy[i] * hs[-1][i]
    return hs, y


def ref_loss(Wx, Wh, bh, Wy, by, xs, target, h0=None):
    return 0.5 * (ref_forward(Wx, Wh, bh, Wy, by, xs, h0)[1] - target) ** 2


def ref_bptt(Wx, Wh, bh, Wy, by, xs, target, window=None):
    """Loop BPTT for the final-step loss: delta_T = Wy*dy*(1 - h_T^2), delta_t = (Wh^T delta_{t+1})*(1 - h_t^2); window keeps the last `window` time steps."""
    H = len(Wx)
    hs, y = ref_forward(Wx, Wh, bh, Wy, by, xs)
    T = len(xs) - 1
    w = T + 1 if window is None else window
    dy = y - target
    delta = [[0.0] * H for _ in range(T + 1)]
    for i in range(H):
        delta[T][i] = Wy[i] * dy * (1.0 - hs[T][i] ** 2)
    for t in range(T - 1, T - w, -1):
        for j in range(H):
            s = 0.0
            for i in range(H):
                s += Wh[i][j] * delta[t + 1][i]
            delta[t][j] = s * (1.0 - hs[t][j] ** 2)
    gWx, gbh = [0.0] * H, [0.0] * H
    gWh = [[0.0] * H for _ in range(H)]
    for t in range(T + 1):
        prev = [0.0] * H if t == 0 else hs[t - 1]
        for i in range(H):
            gWx[i] += delta[t][i] * xs[t]
            gbh[i] += delta[t][i]
            for j in range(H):
                gWh[i][j] += delta[t][i] * prev[j]
    gWy = [dy * hs[T][i] for i in range(H)]
    return {"loss": 0.5 * dy * dy, "y": y, "Wx": gWx, "Wh": gWh, "bh": gbh, "Wy": gWy, "by": dy, "delta": delta, "horizon": [math.sqrt(sum(v * v for v in d)) for d in delta]}


def ref_central_difference(f, x, h=1e-6):
    return (f(x + h) - f(x - h)) / (2.0 * h)


def ref_train(params, seqs, lr, epochs, window=None):
    """Plain-loop full-batch BPTT gradient descent over (x list, target) sequences; returns the parameters after every epoch (index 0 = initial)."""
    Wx, Wh, bh, Wy, by = ([*params["Wx"]], [list(r) for r in params["Wh"]], [*params["bh"]], [*params["Wy"]], params["by"])
    H = len(Wx)
    out = [(list(Wx), [list(r) for r in Wh], list(bh), list(Wy), by)]
    for _ in range(epochs):
        gx, gb, gy, gh, gby = [0.0] * H, [0.0] * H, [0.0] * H, [[0.0] * H for _ in range(H)], 0.0
        for xs, tgt in seqs:
            g = ref_bptt(Wx, Wh, bh, Wy, by, xs, tgt, window)
            for i in range(H):
                gx[i] += g["Wx"][i] / len(seqs)
                gb[i] += g["bh"][i] / len(seqs)
                gy[i] += g["Wy"][i] / len(seqs)
                for j in range(H):
                    gh[i][j] += g["Wh"][i][j] / len(seqs)
            gby += g["by"] / len(seqs)
        Wx = [Wx[i] - lr * gx[i] for i in range(H)]
        bh = [bh[i] - lr * gb[i] for i in range(H)]
        Wy = [Wy[i] - lr * gy[i] for i in range(H)]
        Wh = [[Wh[i][j] - lr * gh[i][j] for j in range(H)] for i in range(H)]
        by = by - lr * gby
        out.append((list(Wx), [list(r) for r in Wh], list(bh), list(Wy), by))
    return out


def ref_recall(params, seqs):
    right = 0
    for xs, tgt in seqs:
        y = ref_forward(params[0], params[1], params[2], params[3], params[4], xs)[1]
        right += 1 if y * tgt > 0 else 0
    return right / len(seqs)


def ref_stream_recall(params, seqs, reset):
    """Evaluate sequences in order; with reset=False the previous final state is carried into the next sequence."""
    right, carry = 0, None
    for xs, tgt in seqs:
        hs, y = ref_forward(params[0], params[1], params[2], params[3], params[4], xs, None if reset else carry)
        right += 1 if y * tgt > 0 else 0
        carry = hs[-1]
    return right / len(seqs)


# --- scalar LSTM / GRU ---------------------------------------------------------------------------------------------------------------------------------------------------
def ref_lstm_step(x, h_prev, c_prev, bf, bi, bo, wg=1.5, ug=0.0, bg=0.0):
    f, i, o = sigmoid(bf), sigmoid(bi), sigmoid(bo)
    g = math.tanh(wg * x + ug * h_prev + bg)
    c = f * c_prev + i * g
    return {"f": f, "i": i, "g": g, "o": o, "c": c, "h": o * math.tanh(c)}


def ref_lstm_run(xs, bf, bi, bo):
    h = c = 0.0
    out = []
    for t, x in enumerate(xs):
        s = ref_lstm_step(x, h, c, bf[t], bi[t], bo[t])
        h, c = s["h"], s["c"]
        out.append(s)
    return out


def ref_gru_step(x, h_prev, bz, br, wn=1.5, un=0.5, bn=0.0):
    z, r = sigmoid(bz), sigmoid(br)
    n = math.tanh(wn * x + un * (r * h_prev) + bn)
    return {"z": z, "r": r, "n": n, "h": (1 - z) * n + z * h_prev}


def ref_gru_run(xs, bz, br):
    h = 0.0
    out = []
    for t, x in enumerate(xs):
        s = ref_gru_step(x, h, bz[t], br[t])
        h = s["h"]
        out.append(s)
    return out


def ref_inventory(H):
    block = H + H * H + H
    return {"elman": block, "gru": 3 * block, "lstm": 4 * block}


def ref_clip(vec, max_norm):
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= max_norm:
        return list(vec), norm
    return [v * max_norm / norm for v in vec], norm


def ref_path_product(factor, steps):
    return abs(factor) ** steps
