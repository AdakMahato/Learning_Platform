"""Independent-oracle tests for qc_math (QC3-O01..O21 subset, audit conventions)."""
import math
import cmath
import pytest
from components.quantum_computing import qc_math as q

S = 1 / math.sqrt(2)


def close(a, b, t=1e-9):
    return all(abs(x - y) < t for x, y in zip(a, b))


def test_o01_normalised_and_probs():
    psi = [math.sqrt(3) / 2, 0.5j]
    assert q.is_normalised(psi) and close(q.born_probabilities(psi), [.75, .25])


def test_o02_o03_hadamard():
    assert q.is_unitary(q.H) and close(q.matvec(q.H, q.KET0), q.KET_PLUS)


def test_o04_o05_o06_x_basis():
    xb = [q.KET_PLUS, q.KET_MINUS]
    assert close(q.born_probabilities(q.KET0, xb), [.5, .5])
    assert close(q.born_probabilities(q.KET_PLUS, xb), [1, 0])
    # |-> after H then Z-detector gives bit 1 with probability 1
    assert close(q.born_probabilities(q.matvec(q.H, q.KET_MINUS)), [0, 1])


def test_o07_o08_rotated_basis():
    assert close(q.born_probabilities(q.KET0, q.rotated_basis(math.pi / 3)), [.75, .25])
    assert close(q.born_probabilities(q.KET0, q.rotated_basis(math.pi / 2)), [.5, .5])


def test_o11_expectation_sd():
    assert q.expected_count(.75, 1000) == 750 and abs(q.count_sd(.75, 1000) - math.sqrt(187.5)) < 1e-12


def test_o12_observable_projectors():
    A = [[0, 0], [0, 1]]
    assert q.is_hermitian(A)
    P0, P1 = q.outer(q.KET0, q.KET0), q.outer(q.KET1, q.KET1)
    assert q.is_projector(P0) and q.is_projector(P1) and q.allclose(q.matmul(P0, P1), [[0, 0], [0, 0]])
    assert q.allclose(q.matmul(A, P1), P1)


def test_o14_o15_phase_dependent():
    psi = [S, cmath.exp(1j * math.pi / 3) * S]
    assert close(q.born_probabilities(psi, [q.KET_PLUS, q.KET_MINUS]), [.75, .25])
    got = q.born_probabilities(psi, q.rotated_basis(math.pi / 3))
    assert close(got, [(4 + math.sqrt(3)) / 8, (4 - math.sqrt(3)) / 8])


def test_o20_wrong_sign_reverses():
    p = q.born_probabilities(q.KET_PLUS, q.rotated_basis(math.pi / 3))
    assert close(p, [(2 + math.sqrt(3)) / 4, (2 - math.sqrt(3)) / 4])
    assert close(q.born_probabilities(q.KET_PLUS, q.rotated_basis(-math.pi / 3)), p[::-1])


def ref_splitmix(seed, n):  # independent: pure-int generator, separate structure
    def gen(s):
        M = 2 ** 64
        while True:
            s = (s + 0x9E3779B97F4A7C15) % M
            z = (s ^ (s >> 30)) * 0xBF58476D1CE4E5B9 % M
            z = (z ^ (z >> 27)) * 0x94D049BB133111EB % M
            yield (z ^ (z >> 31)) >> 11
    g = gen(seed)
    return [next(g) / float(1 << 53) for _ in range(n)]


def test_o16_o21_splitmix_fixtures():
    assert q.sample_binary(.75, 1000, 105) == (742, 258)
    assert q.sample_binary(.50, 1000, 105) == (473, 527)
    assert q.splitmix64_uniforms(105, 50) == ref_splitmix(105, 50)


def test_o17_wilson():
    lo, hi = q.wilson_interval(742, 1000)
    assert abs(lo - 0.713991) < 5e-7 and abs(hi - 0.768156) < 5e-7
    for k in (0, 1000):
        a, b = q.wilson_interval(k, 1000)
        assert 0 <= a <= b <= 1


def test_o09_o10_o18_o19_pure_vs_mixture():
    xb = [q.KET_PLUS, q.KET_MINUS]
    for pure, mix_members in ((q.KET_PLUS, (q.KET0, q.KET1)), (q.KET_MINUS, (q.KET0, q.KET1))):
        mix = [sum(.5 * q.born_probabilities(m, xb)[i] for m in mix_members) for i in range(2)]
        assert close(mix, [.5, .5])
    assert close(q.born_probabilities(q.KET_MINUS, xb), [0, 1])


def test_conventions():
    assert q.inner([1j, 0], [1, 0]) == -1j            # conjugate-first
    assert q.real_dimension(2) == 4
    P = q.outer([1, 0], [0, 1])
    assert not q.is_projector(P)                        # outer product not automatically a projector
    assert q.kron_vec(q.KET1, q.KET0) == [0, 0, 1, 0] and q.basis_label(2, 2) == "10"
    assert q.kron_index(1, 0, 2) == 2
    assert q.trace([[.5, 0], [0, .5]]) == 1
    with pytest.raises(q.QCMathError):
        q.trace([[1, 2, 3], [4, 5, 6]])
    c = q.to_basis([[S, S], [S, -S]], q.KET0)
    assert close(c, [S, S])


def test_post_measurement_and_errors():
    p, post = q.post_measurement_state(q.KET_PLUS, q.KET0)
    assert abs(p - .5) < 1e-12 and close(post, q.KET0)
    with pytest.raises(q.QCMathError):
        q.post_measurement_state(q.KET0, q.KET1)
    with pytest.raises(q.QCMathError):
        q.born_probabilities([1, 1])                    # never silently normalise
    with pytest.raises(q.QCMathError):
        q.normalise([0, 0])
    with pytest.raises(q.QCMathError):
        q.require_unitary([[1, 1], [0, 1]])
    with pytest.raises(q.QCMathError):
        q.parse_complex(float("nan"))
    with pytest.raises(q.QCMathError):
        q.safe_literal_number("__import__('os')")
    with pytest.raises(q.QCMathError):
        q.splitmix64_uniforms(-1, 3)


def test_complex_text():
    assert q.parse_complex_text("1+2i") == 1 + 2j and q.parse_complex_text("-i") == -1j
    assert q.parse_complex_text("3-0.5i") == 3 - 0.5j and q.parse_complex_text("0.5") == 0.5
    with pytest.raises(q.QCMathError):
        q.parse_complex_text("1+2k")


# ---- oracle closure (QC3-O09, O10, O13, O18, O19) and projector sign fixtures --------------------------------
def _ensemble(members, basis):
    ps = [q.born_probabilities(m, basis) for m in members]
    return [sum(p[i] for p in ps) / len(ps) for i in range(len(basis))]


def test_o09_o10_plus_vs_classical_z_mixture():
    z, x = [q.KET0, q.KET1], [q.KET_PLUS, q.KET_MINUS]
    assert close(q.born_probabilities(q.KET_PLUS, z), [.5, .5]) and close(_ensemble([q.KET0, q.KET1], z), [.5, .5])
    assert close(q.born_probabilities(q.KET_PLUS, x), [1, 0]) and close(_ensemble([q.KET0, q.KET1], x), [.5, .5])


def test_o18_o19_pure_vs_ensemble_in_x():
    x = [q.KET_PLUS, q.KET_MINUS]
    assert close(q.born_probabilities(q.KET_PLUS, x), [1, 0]) and close(q.born_probabilities(q.KET_MINUS, x), [0, 1])
    assert close(_ensemble([q.KET0, q.KET1], x), [.5, .5])


def test_o13_probability_axioms():
    p = q.born_probabilities([math.sqrt(3) / 2, .5j])
    assert all(v >= 0 for v in p) and abs(sum(p) - 1) < 1e-12
    assert abs((1 - p[0]) - p[1]) < 1e-12 and abs(p[0] + p[1] - 1) < 1e-12      # complement and union of exclusive outcomes
    assert abs(p[0] - .75) < 1e-12 and abs(p[1] - .25) < 1e-12


def test_projector_signs_follow_the_exact_ket_and_bra():
    s = 1 / math.sqrt(2)
    P_plus_i = q.outer([s, 1j * s], [s, 1j * s])         # |psi><psi| with psi=(1,i)/sqrt2
    assert q.allclose(P_plus_i, [[.5, -.5j], [.5j, .5]])  # 1/2 [[1,-i],[i,1]]
    P_minus_i = q.outer([s, -1j * s], [s, -1j * s])      # psi=(1,-i)/sqrt2: off-diagonal signs reverse
    assert q.allclose(P_minus_i, [[.5, .5j], [-.5j, .5]])
    assert q.is_projector(P_plus_i) and q.is_projector(P_minus_i) and not q.allclose(P_plus_i, P_minus_i)
    assert abs(q.trace(P_plus_i) - 1) < 1e-12
