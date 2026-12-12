import numpy as np

from src.fcn import Note
from src.gbm import spot_paths
from src.stochastic_vol import heston_paths


def test_constant_heston_variance_reduces_to_exact_gbm():
    rng = np.random.default_rng(7)
    z, independent = rng.standard_normal((2, 8, 12))
    actual = heston_paths(100., .02, .0625, 2., .0625, 0., -.65, 1., z, independent, 2)
    expected = spot_paths(100., .02, .25, 1/12, z)[:, 1::2]
    np.testing.assert_allclose(actual, expected, rtol=1e-14)


def test_worst_of_needs_every_name_to_call_and_any_name_can_knock_in():
    note = Note(900, 1, 90, 75, 100, .10, 2)
    a = np.array([[80, 105, 90, 105]])
    b = np.array([[74, 95, 85, 80]])
    _, exits, _, principal = note.cashflows(np.minimum(a, b))
    assert exits[0] == 1
    assert principal.sum() == 800
