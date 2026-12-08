import numpy as np

from experiments.economics import metrics
from src.fcn import Note
from src.valuation import continuation_grid, spread_samples


def test_single_period_par_note_with_unreachable_knock_in():
    note = Note(1000, 1, 90, 1, 100, .1, 1)
    grid, marks = continuation_grid(note, 21, .04, .02, .2)
    np.testing.assert_allclose(np.interp(100, grid, marks[0, 0]),
                               1100 * np.exp(-.04), atol=1e-8)


def test_fixed_notional_spread_annuity_stops_at_exit():
    note = Note(1000, 1, 90, 75, 100, .1, 2)
    times = np.array([.5, 1])
    values, annuity = spread_samples(note, np.array([[1050, 0]]),
                                     np.array([0]), times, np.array([[1000, 0, 0]]), 0)
    np.testing.assert_allclose(values, [50])
    np.testing.assert_allclose(annuity, [500])


def test_tail_uses_worst_losses_including_zero_mass():
    pnl = np.zeros(1000)
    pnl[0] = -100
    assert metrics(pnl)["es_97_5"] == 4
