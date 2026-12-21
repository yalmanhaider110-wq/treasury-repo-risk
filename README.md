# Treasury repo counterparty risk

**Credit committee decision · U.S. rates · Python**

A financing desk wants to advance **$150 million** against 30-year U.S. Treasury collateral at a **2% haircut**. The borrower already has $510 million outstanding under two separate close-out agreements. How much can the desk lend, on what terms, and which collateral can it actually use if the borrower defaults?

**Counter at 10%.** The requested terms produce **$18.15m** of peak unsecured exposure against an **$8m** hard limit. The counteroffer preserves the full advance and cuts peak exposure to **$6.50m**. It requires **$13.61m** more collateral at inception.

[Read the one-page committee memo](outputs/Treasury_Repo_Credit_Memo.pdf) · [Inspect the term sheets](outputs/terms.csv) · [See the methodology](docs/methodology.md)

![Peak exposure for the request and the committee counteroffer across five scenario families](outputs/stress-comparison.png)

## The decision turns on two things

**Close-out rights.** In the binding steepener, the new claim grows to $150.26m and the lender realizes $131.11m from selling the collateral. Existing trades in the same agreement provide a $1.00m surplus. The second agreement holds another $10.54m of surplus that the lender cannot apply to the first under the assumed contract terms. Pooling them would report **$7.62m** of exposure and incorrectly clear the hard limit.

**Time to liquidate.** The worst five-session historical replay produces $4.85m of exposure. Extending close-out to ten sessions raises the historical maximum to $10.27m. The hypothetical steepener is more severe at $18.15m. Its shocks raise the 10-year yield 65 bp and the 30-year yield 95 bp, with a 55 bp forced-sale discount on the long bond. [Scenario results](outputs/stress_by_family.csv)

| Proposed terms | New cash | Haircut | 2Y collateral weight | Peak exposure | Hard-limit headroom |
| --- | ---: | ---: | ---: | ---: | ---: |
| Desk request | $150m | 2.00% | 0% | $18.15m | −$10.15m |
| Minimum haircut inside hard limit | $150m | 9.25% | 0% | $7.68m | $0.32m |
| **Committee counteroffer** | **$150m** | **10.00%** | **0%** | **$6.50m** | **$1.50m** |
| Reduce the advance | $61m | 2.00% | 0% | $6.79m | $1.21m |
| Replace long collateral with short notes | $150m | 2.00% | 54% | $6.59m | $1.41m |

The illustrative origination policy caps a fresh quote at 85% of the hard limit, or **$6.80m**. The 9.25% floor leaves too little room to book a fresh trade under that policy. The last three options satisfy it. The substitution uses weights by opening collateral market value. Under a separate 14-calendar-day parallel shock with ordinary replay sale costs, the desk request exhausts the hard limit at **+51.9 bp**. The committee quote moves that boundary to **+84.1 bp**.

## Run the review

**Explore without installing Python.** Download and open [the offline term-sheet explorer](outputs/explorer.html) in a browser. Select **Committee quote**, then change the haircut to **9.25%** to see the difference between hard-limit compliance and a bookable new trade. The explorer recalculates the worst outcome across all 5,488 scenarios. GitHub's source view shows the HTML code.

**Rebuild with Python 3.12** from the repository root. The frozen data ships with the project. The model runs offline after installing dependencies.

```bash
python -m pip install -r requirements-lock.txt
python -m unittest discover -s tests -v
python -m repo_risk --out build
python tools/verify_outputs.py outputs build
```

The verification command compares every exported CSV row and the decision JSON against the reviewed run within numerical tolerance. GitHub Actions repeats these checks on pushes and pull requests. To study different assumptions, edit [the case file](data/case.json) and rebuild into a new output folder. Comparison against the frozen case is intended for unchanged inputs.

## Model challenge

The engine bootstraps semiannual discount factors from nine Treasury par-yield nodes on each shocked curve and reprices coupon cash flows. It replays **5,485 observed joint yield changes** over five and ten sessions and adds three hypothetical forward stresses. Overlapping replay windows describe scenarios and carry no assigned probabilities.

A separate walk-forward test evaluates the **30-year collateral price proxy** on **449 non-overlapping five-session outcomes**. At each origin, the historical model uses only 500 completed five-session shocks. A delta-normal challenger estimates daily volatility with exponentially declining weights.

| 99% price-loss forecast | Exceptions | Exception rate | Mean forecast | Quantile loss¹ |
| --- | ---: | ---: | ---: | ---: |
| Historical simulation | 7 / 449 | 1.56% | 5.34% | 7.47 bp |
| EWMA delta-normal | 3 / 449 | 0.67% | 5.00% | 5.35 bp |

¹ Lower quantile loss is better. Both descriptive 95% exception-rate intervals include 1%. The challenger scored better on this sample. Seven historical-model exceptions and a short tail sample make the separate severe-stress check important. Neither forecast tests borrower default or actual liquidation costs. [Validation results](outputs/validation_summary.csv)

![Historical market-loss forecasts against realized five-session price losses](outputs/coverage.png)

## Audit trail

| File | Purpose |
| --- | --- |
| [Complete close-out ledger](outputs/closeout_ledger.csv) | Recalculate any ticket from the cash-claim factor, sale factors and signed agreement balances for each scenario. |
| [Decision and netting bridge](outputs/decision.json) | Inspect the binding scenario, exact dollar amounts, reverse stresses and model diagnostics. |
| [Out-of-sample forecasts](outputs/backtest.csv) | See every forecast origin, realization date, loss and exception. Rates of loss are decimal fractions. |
| [Data provenance](data/README.md) | Trace the 2,750 daily observations to the U.S. Treasury and rebuild the pinned panel. |
| [Model specification](docs/methodology.md) | Check the haircut convention, pricing equations, netting assumptions, limitations and quote grids. |

The case date is **December 31, 2025**. Historical U.S. Treasury yields are observed. The borrower, agreements, portfolio, limits, financing rates, liquidity discounts and hypothetical shocks are illustrative. The case measures close-out exposure conditional on default and uses synthetic par bonds. It makes no claim about a bank's actual exposures, terms or capital requirements.
