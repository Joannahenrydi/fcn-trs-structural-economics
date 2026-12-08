"""Reconstruct filed contractual cash flows using public SPX closing data."""
from datetime import date
import json

from experiments.baseline import ROOT
from experiments.market_data import observations


def cashflows(terms, closes):
    initial = terms["initial_index_level"]
    if abs(closes[date.fromisoformat(terms["trade_date"])] - initial) > 0.01:
        raise ValueError("Public initial close does not match the filing")
    events = []
    for i, (observation, payment) in enumerate(terms["schedule"]):
        close = closes[date.fromisoformat(observation)]
        ratio = close / initial
        eligible = close >= terms["coupon_and_final_barrier_level"]
        final = i == len(terms["schedule"])-1
        call = not final and observation >= terms["first_call_observation"] and ratio >= terms["autocall_ratio"]
        coupon = terms["quarterly_coupon_usd"] if eligible else 0.
        principal = terms["face_usd"] * (ratio if final and not eligible else 1.) if call or final else 0.
        events.append({"observation": observation, "payment": payment,
                       "coupon_usd_per_note": coupon, "redemption_usd_per_note": principal,
                       "event": "autocall" if call else "maturity" if final else "observation"})
        if call or final:
            break
    return events


def main():
    terms = json.loads((ROOT / "configs/edgar_note.json").read_text())
    closes = observations(ROOT / "data/market", "SP500")
    result = {"source": terms["source"], "events": cashflows(terms, closes)}
    (ROOT / "results/edgar_note_replay.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
