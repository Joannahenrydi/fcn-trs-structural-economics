import numpy as np

from src.fcn import Note
from src.trs import synthetic_ledger


def test_barrier_and_termination_cashflows():
    note = Note(900, 1, 90, 75, 100, 0.12, 2)
    spots = np.array([[74, 100, 40, 30], [76, 91, 80, 80],
                      [75, 95, 81, 80], [74, 95, 89, 95]])
    _, exit_index, coupons, principal = note.cashflows(spots)
    np.testing.assert_array_equal(exit_index, [0, 1, 1, 1])
    np.testing.assert_allclose(coupons, [[54, 0], [54, 54], [54, 54], [54, 54]])
    np.testing.assert_allclose(principal, [[900, 0], [0, 900], [0, 800], [0, 900]])


def test_trs_redemption_counted_once_with_nonpar_marks():
    distributions = np.array([[2, 93], [103, 0]])
    marks = np.array([[99, 94, 0], [99, 0, 0]])
    times = np.array([0.25, 1.0])
    initial, trs, cash = synthetic_ledger(distributions, marks, times, 0.04)
    np.testing.assert_allclose(initial, [-99, -99])
    np.testing.assert_allclose(trs + cash, distributions, atol=1e-12, rtol=0)
    np.testing.assert_allclose(trs[1, 1], 0)
