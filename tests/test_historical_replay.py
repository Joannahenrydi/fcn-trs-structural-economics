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
