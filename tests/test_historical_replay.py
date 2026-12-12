from datetime import date, timedelta
import json

import numpy as np

from experiments.baseline import ROOT
from experiments.historical_replay import BOOKS, ledger, mark


def test_conditional_mark_retains_knock_in_at_maturity():
    args = (np.zeros((4, 1)), 0., .2, 0., 90., 75., 100., 900., 10., np.array([1]))
    assert mark(80., False, *args) == 910
    assert 809 < mark(80., True, *args) < 810


def test_matched_ledgers_cancel_and_carry_uses_calendar_days():
    config = json.loads((ROOT / "configs/historical.json").read_text())
    config.update(payments=2, sessions_per_payment=1, valuation_paths=64)
    start = date(2020, 1, 3)
    market = [(start + timedelta(days=offset), spot, .04, .2, 20.)
              for offset, spot in ((0, 100), (3, 101), (4, 99))]
    rows = list(ledger(market, 0, 2, config))
    assert max(abs(row["daily_pnl"]) for row in rows if row["book"] in BOOKS[1:3]) < 1e-8
    assert max(abs(row["unexplained_pnl"]) for row in rows) < 1e-8
    first, second = [row for row in rows if row["book"] == BOOKS[0]][:2]
    assert second["act_360_days"] == 3
    np.testing.assert_allclose(second["funding_cost"], first["market_value"]*.045*3/360)


def test_collateral_and_deferred_carry_closeout():
    from experiments.daily_pnl import roll_forward
    from experiments.pnl_validation import oracle

    config = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    config.update(json.loads((ROOT / "configs/historical.json").read_text()))
    config.update(payments=2, sessions_per_payment=1, valuation_paths=64)
    start = date(2020, 1, 3)
    market = [(start + timedelta(days=i), spot, .04, .2, 20.)
              for i, spot in enumerate((100, 99, 95))]
    rows = [row for row in ledger(market, 0, 2, config) if row["book"] == BOOKS[3]]
    rows = [{key: str(value) for key, value in row.items()} for row in rows]
    result = list(roll_forward(rows, config, {}))
    assert result[0]["vm_posted_usd"] > 0
    assert result[1]["funding_payable_usd"] > 0
    assert result[-1]["deferred_financing_cash_usd"] > 0
    assert result[-1]["funding_payable_usd"] == result[-1]["vm_posted_usd"] == 0
    assert max(abs(row["balance_sheet_error_usd"]) for row in result) < 1e-6
    fields = ("vm_posted_usd", "im_posted_usd", "deferred_financing_cash_usd",
              "funding_payable_usd", "cumulative_cash_usd", "cumulative_pnl_usd")
    np.testing.assert_allclose([[row[field] for field in fields] for row in result],
                               list(oracle(rows, config, config, {})), atol=1e-8, rtol=0)


def test_treasury_pool_reuses_surplus_across_trades_without_overfunding():
    from experiments.treasury_replay import external_balance, prior_lookup

    positions = [(100., 0.), (20., 200.)]
    assert external_balance(positions, 0., False) == (120., 0.)
    assert external_balance(positions, .5, False) == (100., 20.)
    assert external_balance(positions, 1., True) == (0., 120.)
    assert prior_lookup({"2020-01-01": 1., "2020-01-03": 2.})("2020-01-03") == 1.


def test_restricted_funding_keeps_im_and_legal_entities_separate():
    from experiments.regulatory_feasibility import allocate

    positions = [("a", "E1", "P1", 30., 10., 100.),
                 ("b", "E1", "P1", 15., 5., 0.),
                 ("c", "E2", "P1", 40., 10., 0.),
                 ("d", "E1", "P2", 20., 5., 0.)]
    assert allocate(positions, .5, False) == (105., 30.)
    assert allocate(positions, 1., True) == (90., 45.)


def test_joint_stress_uses_same_snapshot_for_capital_and_liquidity():
    from experiments.entity_stress import stress_snapshot, summarize

    positions = [("T", "E", "P", 50., 10., 50.)]
    terms = {"floor_usd": 20., "buffer_usd": 10., "line_usd": 60.}
    shock = {"loss": .10, "vm": .10, "im_multiplier": 1.5,
             "cash_haircut": .50, "line_cut": .50}
    result = stress_snapshot(positions, 200., [100.], 50., terms, shock, .05)
    assert result == {"stress_pnl_loss_usd": 20., "external_usd": 50.,
                      "capital_headroom_usd": -10., "line_headroom_usd": -20.}
    assert summarize([{"date": "2020-01-01", **result}])["joint_breach_days"] == 1


def test_forced_closeout_is_absorbing():
    from experiments.multiday_stress import Position, simulate

    anchor = date(2020, 1, 6)
    historical = json.loads((ROOT / "configs/historical.json").read_text())
    csa = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    cfg = json.loads((ROOT / "configs/multiday_stress.json").read_text())
    note = Position("T", "P", 0., 90., 75., 100., False, np.array([3]),
                    np.zeros((4, 3)), False, 10_000_000., True)
    rows = simulate("E", [note], (anchor, 100., .04, .2, 20.),
                    [anchor+timedelta(days=i) for i in (1, 2)],
                    {"line_usd": 0.}, cfg, historical, csa)
    assert [row["state"] for row in rows] == ["forced_closeout", "closed"]
    assert rows[0]["closeout_cost_usd"] > 0
    assert rows[1]["cumulative_pnl_usd"] == rows[0]["cumulative_pnl_usd"]


def test_closeout_waterfall_reconciles_given_collateral_and_debt():
    from experiments.closeout_reconciliation import waterfall

    result = waterfall({"T"}, [("T", "E", "P", 80., 20., 50.)],
                       {"T": [100., 100.]}, {"T": 10.}, -5., 50., 100.)
    assert result["pre_closeout_line_gap_usd"] == 5.
    assert result["repayment_usd"] == 43.
    assert result["closing_debt_usd"] == 7.
    assert result["cancelled_pending_margin_net_usd"] == 10.
    assert result["economic_equity_difference_usd"] == 0.
    assert result["independent_funding_difference_usd"] == 0.
