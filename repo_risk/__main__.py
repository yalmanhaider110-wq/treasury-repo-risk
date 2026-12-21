"""Rebuild the credit review from frozen inputs. All paths are local."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .dashboard import write_dashboard
from .engine import ROOT, book, load_case, scenarios
from .policy import evaluate, worst
from .reporting import committee_pdf, figures
from .validation import backtest, summarize


def write_csv(path, records):
    iterator = iter(records)
    first = next(iterator)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(first), lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(iterator)


def run(out):
    case, dates, rates = load_case()
    sc = scenarios(case, dates, rates)
    portfolio = book(case, sc)
    terms, families = evaluate(case, sc, portfolio, rates[-1])
    t = case["ticket"]
    cash, h = t["cash_mm"], t["haircut_pct"] / 100
    request = portfolio.exposure(cash, h)
    wrong = portfolio.pooled(cash, h)
    peak = int(np.argmax(request))
    detail = {
        "invalid_pooled_peak_mm": float(wrong.max()),
        "invalid_pooled_scenario": worst(wrong, sc)["scenario"],
        "request_binding_scenario": sc.names[peak],
        "existing_receiving_signed_mm": float(portfolio.receiving[peak]),
        "other_signed_mm": float(portfolio.other_signed[peak]),
        "other_positive_mm": float(portfolio.other_positive[peak]),
        "ticket_claim_mm": float(cash * portfolio.claim[peak]),
        "ticket_liquidation_proceeds_mm": float(
            cash / (1 - h) * portfolio.long_sale[peak]
        ),
    }
    bt = backtest(dates, rates, t["tenor_years"])
    stats = summarize(bt)
    summary = {
        "as_of": str(dates[-1]),
        "first_observation": str(dates[0]),
        "observations": len(dates),
        "joint_scenarios": len(sc.names),
        "hard_limit_mm": case["exposure_limit_mm"],
        "origination_target_mm": case["exposure_limit_mm"]
        * case["origination_target_pct_of_limit"]
        / 100,
        "terms": terms,
        "netting_control": detail,
        "backtest": stats,
    }

    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        (stage / "decision.json").write_text(
            json.dumps(summary, indent=2, allow_nan=False) + "\n"
        )
        write_csv(stage / "terms.csv", terms)
        write_csv(stage / "stress_by_family.csv", families)
        write_csv(stage / "backtest.csv", bt)
        write_csv(stage / "validation_summary.csv", stats)
        write_csv(
            stage / "closeout_ledger.csv",
            (
                {
                    "family": sc.family[i],
                    "scenario": name,
                    "sessions": sc.sessions[i],
                    "calendar_days": sc.days[i],
                    "receiving_signed_before_ticket_mm": portfolio.receiving[i],
                    "other_sets_positive_mm": portfolio.other_positive[i],
                    "other_sets_signed_mm": portfolio.other_signed[i],
                    "cash_claim_factor": portfolio.claim[i],
                    "long_sale_factor": portfolio.long_sale[i],
                    "short_sale_factor": portfolio.short_sale[i],
                    "requested_exposure_mm": request[i],
                    "invalid_pooled_mm": wrong[i],
                }
                for i, name in enumerate(sc.names)
            ),
        )
        write_dashboard(stage / "explorer.html", case, sc, portfolio, terms)
        figures(stage, case, terms, families, bt)
        committee_pdf(
            stage / "Treasury_Repo_Credit_Memo.pdf", case, terms, detail, stats
        )
        for f in stage.iterdir():
            f.replace(out / f.name)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()
    s = run(args.out)
    for term in s["terms"]:
        print(
            f"{term['option']:<23}  peak ${term['exposure_mm']:6.2f}m   "
            f"headroom ${term['headroom_mm']:6.2f}m"
        )
    print(
        f"{s['observations']:,} curve dates and {s['joint_scenarios']:,} scenarios. Reports: {args.out}"
    )
