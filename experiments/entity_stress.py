"""Ring-fenced entity diagnostics and simultaneous market/liquidity shocks."""
import csv
from collections import defaultdict
from datetime import date
import json

from experiments.baseline import ROOT
from experiments.historical_replay import BOOKS
from experiments.regulatory_feasibility import allocate
from experiments.treasury_replay import prior_lookup


def stress_snapshot(positions, gross, note_gross, capital, terms, scenario, charge_rate):
    stressed = [(t, e, p, vm + scenario["vm"] * hedge, im * scenario["im_multiplier"],
                 cash * (1-scenario["cash_haircut"]))
                for (t, e, p, vm, im, cash), hedge in zip(positions, note_gross, strict=True)]
    external, _ = allocate(stressed, 1., True)
    loss = gross * scenario["loss"]
    return {
        "stress_pnl_loss_usd": loss,
        "external_usd": external,
        "capital_headroom_usd": capital-loss-gross*charge_rate-terms["floor_usd"]-terms["buffer_usd"],
        "line_headroom_usd": terms["line_usd"]*(1-scenario["line_cut"])-external,
    }


def summarize(rows):
    joint = [row["date"] for row in rows if row["capital_headroom_usd"] < 0
             and row["line_headroom_usd"] < 0]
    return {
        "dates": len(rows),
        "capital_breach_days": sum(row["capital_headroom_usd"] < 0 for row in rows),
        "line_breach_days": sum(row["line_headroom_usd"] < 0 for row in rows),
        "joint_breach_days": len(joint),
        "first_joint_breach": joint[0] if joint else None,
        "worst_capital": min(rows, key=lambda r: r["capital_headroom_usd"]),
        "worst_line": min(rows, key=lambda r: r["line_headroom_usd"]),
        "peak_external_usd": max(row["external_usd"] for row in rows),
    }


def main():
    cfg = json.loads((ROOT / "configs/entity_stress.json").read_text())
    funding = json.loads((ROOT / "configs/daily_pnl.json").read_text())
    directory = ROOT / "data/market"
    hibor = prior_lookup(json.loads((directory / "hibor_overnight.json").read_text()))
    with (directory / "DEXHKUS.csv").open() as file:
        fx = prior_lookup({r["observation_date"]: float(r["DEXHKUS"]) for r in csv.DictReader(file)
                           if r["DEXHKUS"] not in ("", ".")})
    replay, entries = defaultdict(list), {}
    with (ROOT / "results/daily_pnl_ledger.csv").open() as file:
        for row in csv.DictReader(file):
            if row["book"] == BOOKS[3]:
                replay[row["date"]].append(row)
                if row["date"] == row["effective_date"]:
                    entries[row["trade_id"]] = float(row["note_entry_cash"])
    metadata = {trade: (f"entity_{i%2}", f"pool_{(i//2)%2}", (i//4)%4 != 0)
                for i, trade in enumerate(sorted(entries))}
    state = {entity: [terms["opening_capital_usd"], 0., 0.] for entity, terms in cfg["entities"].items()}
    histories = defaultdict(list)
    previous = None
    for day, rows in sorted(replay.items()):
        dt = (date.fromisoformat(day)-date.fromisoformat(previous)).days/360 if previous else 0.
        r = float(max(rows, key=lambda row: float(row["act_360_days"]))["prior_sofr"])
        old_fx, new_fx = fx(previous or day), fx(day)
        weight = funding["hkd_funding_fraction"]
        for entity, terms in cfg["entities"].items():
            capital, external, reused = state[entity]
            liability = external*weight*old_fx
            carry = dt*(external*(1-weight)*(r+funding["collateral_funding_spread"])
                        +reused*r+liability*hibor(previous or day)/100/new_fx-(external+reused)*r)
            capital += liability*(1/old_fx-1/new_fx)-carry
            positions, note_gross = [], []
            gross = 0.
            for row in rows:
                trade = row["trade_id"]
                owner, pool, eligible = metadata[trade]
                if owner != entity:
                    continue
                cash = entries[trade] if eligible and row["note_live"] == "True" else 0.
                positions.append((trade, entity, pool, float(row["vm_posted_usd"]),
                                  float(row["im_posted_usd"]), cash))
                hedge = abs(float(row["hedge_note_mark"]))
                note_gross.append(hedge)
                gross += hedge+abs(float(row["trs_reference_mark"]))
                capital += (float(row["market_and_contract_residual_usd"])-float(row["funding_cost"])
                            +float(row["collateral_net_carry_usd"])+float(row["funding_compounding_usd"]))
            state[entity] = [capital, *allocate(positions, 1., True)]
            for scenario, shock in cfg["scenarios"].items():
                snapshot = stress_snapshot(positions, gross, note_gross, capital, terms,
                                           shock, cfg["gross_mark_charge"])
                histories[scenario, entity].append({"date": day, **snapshot})
        previous = day
    results = {}
    for scenario in cfg["scenarios"]:
        entity_rows = [histories[scenario, entity] for entity in cfg["entities"]]
        results[scenario] = {entity: summarize(rows) for entity, rows in
                             zip(cfg["entities"], entity_rows, strict=True)}
        aligned = list(zip(*entity_rows, strict=True))
        for key in ("capital_headroom_usd", "line_headroom_usd"):
            results[scenario]["pooled_pass_masks_entity_breach_" + key] = sum(
                sum(row[key] for row in same_day) >= 0 > min(row[key] for row in same_day)
                for same_day in aligned)
    (ROOT / "results/entity_stress.json").write_text(json.dumps({
        "assumptions": cfg, "results": results}, indent=2)+"\n")


if __name__ == "__main__":
    main()
