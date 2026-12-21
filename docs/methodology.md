# Model specification

## Decision and units

Evaluate a USD cash lender's proposed reverse repo immediately after the latest successful margin exchange. Existing loans total $260m under Master A and $250m under Master B. The new $150m ticket belongs to Master A. Each master agreement permits internal close-out netting. The two agreements have no cross-agreement right of set-off in this fictional case. All balances in the engine and CSV exports are USD millions. A positive signed agreement balance is an amount owed to the lender.

The hard limit is $8m of peak stressed unsecured exposure for this borrower across both agreements. A new quote must use at most 85% of the hard limit. This illustrative policy leaves $1.20m of capacity for execution uncertainty. It is a management assumption. The report also shows the minimum threshold with the buffer removed.

## Market data and pricing

Nine daily Treasury constant-maturity par yields cover six months and 1, 2, 3, 5, 7, 10, 20 and 30 years. Input CSV rates are annual percentages. The engine converts them to decimals and interpolates *par* yields linearly at every semiannual maturity. The same coupon applies to every payment on each synthetic bond. For semiannual period number `i`:

```text
c[i] = interpolated annual par yield at tenor i / 2
D[i] = (1 − c[i] × sum(D[j] for j < i)) / (1 + c[i])
P(stress, T) = D[2T] + (opening annual par coupon at T / 2) × sum(D[1:2T] inclusive)
```

The opening bond prices at par. The new curve changes the discount factors while the bond retains its opening coupon. This captures curve shape and convexity within the proxy. Nonpositive discount factors or missing market rates fail valuation. The source series is a fitted par curve. Individual CUSIP prices can diverge from the proxies because of coupon, maturity, repo specialness and liquidity.

Holding time is expressed in observed Treasury sessions. The market repricing freezes time-to-maturity and excludes coupon carry, accrued bond interest, coupon payments and rolldown. The cash claim accrues simple financing interest. This asymmetric treatment omits positive carry for these starting coupons. Security-level dirty prices and exact calendars are needed for an executable close-out estimate.

## Joint stress library

For horizon `h`, take the vector difference between each curve and the curve `h` observations earlier. Add that whole vector to the case-date curve. All tenors, securities and agreements experience the **same** joint shock per scenario. A move from 2022 is applied to the year-end 2025 book. The result is a replay and does not represent a realized 2022 bank loss.

| Family | Horizon | Definition |
| --- | ---: | --- |
| Historical | 5 sessions | 2,745 overlapping vector shocks, ordinary liquidation discounts. |
| Historical | 10 sessions | 2,740 overlapping vector shocks, ordinary liquidation discounts. |
| Parallel selloff | 5 sessions / 7 calendar days | +60 bp across the curve. |
| Disorderly steepener | 10 sessions / 14 calendar days | +15 bp at 2Y, +35 bp at 5Y, +65 bp at 10Y, +95 bp at 30Y. |
| Front-end repricing | 10 sessions / 14 calendar days | +120 bp at 2Y, +90 bp at 5Y, +55 bp at 10Y, +30 bp at 30Y. |

The replay sale discounts are 3, 5, 10 and 20 bp on *market value* for 2Y, 5Y, 10Y and 30Y collateral. Forward stresses specify wider execution discounts. In particular, the steepener discounts 30Y sale proceeds by 55 bp. A sale discount is a percentage of price, while a yield shock changes discount rates. Each full vector and cost is in the [case configuration](../data/case.json).

## From haircut to unsecured exposure

For loan principal `C` and haircut `h`, collateral posted is `C/(1−h)`. Increasing the haircut holds cash principal constant and increases the amount pledged. The outstanding claim is `C × (1 + r × days/360)`. The assumed annual repo rate is 4.5%. Historical windows use their actual elapsed calendar days. No subsequent variation margin, reinvestment or new collateral is available after the margin failure.

Multiply each opening collateral amount by its stressed price ratio and by one minus its scenario sale discount. For each legal agreement, sum claims minus proceeds, then floor at zero. Add the agreement-level exposures, then maximize across scenarios. The invalid pooling control applies a single floor across both agreements. With zero recovery the positive shortfall would also equal the assumed loss on default. The engine does not estimate probability of default, expected loss, regulatory EAD, margin requirements or regulatory capital.

## Quote search and reverse stress

The desk can post extra collateral, reduce the cash advance or substitute two-year notes for 30-year bonds. In each case the whole existing portfolio is revalued under all joint shocks. Each alternative changes one thing at a time.

- The haircut search checks the desk's quote and then absolute 25 bp increments up to 20%. The lowest passing haircut is reported for each limit.
- Cash sizing tests whole millions down from the requested advance and returns the largest size inside the origination target.
- Collateral substitution tests weights from 0% to 100% in one-point steps and returns the first passing mix. The same haircut applies to both maturities.
- Reverse stress revalues a parallel shock with 14 calendar days of funding accrual and ordinary replay liquidation costs. Bisection finds the first hard-limit crossing over 0 to +250 bp for the case book. A blank boundary means the bracket does not reach a breach. Parallel stress and a steepener have different curve shapes and sale costs.

A grid floor is a feasible term under specified assumptions. No client utility, collateral availability or funding economics are observed, so the menu does not rank alternatives by client profitability.

## Walk-forward market-model challenge

At each forecast origin, the long bond is reset to par at the observed 30-year coupon. Historical simulation applies the last 500 completed five-session curve shocks to the origin curve. The 99% forecast uses the higher empirical quantile of repriced losses. Training windows may overlap. The evaluation clock advances five observations per origin, so adjacent realized windows share one end point but no returns.

The challenger assumes zero-mean yield changes with daily second moment estimated from the latest 250 daily changes at 30Y, exponentially weighted with decay 0.94 and normalized weights. Its five-session forecast multiplies daily volatility by the normal 99% quantile, the square root of five and the par bond's first-order yield sensitivity. For an opening par bond that sensitivity is half the sum of discount factors. Square-root scaling and normality are material approximations.

Realized loss is opening price minus frozen-tenor repriced value divided by opening price; gains produce negative values. Each forecast sees data through the origin only. Outputs are forecast and realized fractions before liquidation costs, financing or haircut benefits. The first origin is January 6, 2017. The final realized close is December 31, 2025.

An exception means realized loss strictly exceeds forecast. Quantile loss is the mean of `max(q × e, (q−1) × e)`, where `e = realized loss − forecast`. Multiply by 10,000 for basis points of opening value. Wilson intervals describe the sample exception frequency and assume independent exceptions. Volatility clustering can undermine that assumption. Sparse exceptions limit comparative conclusions. The test validates the price-risk component only.

## Conditions for live use

Legal would confirm actual enforceability for each counterparty and agreement. Operations would reconcile CUSIPs, dirty prices, settlement timing, margin frequency and collateral eligibility. Credit would obtain borrower exposures, concentration limits and default/liquidity dependencies. Risk would recalibrate liquidation costs with executable prices and test wrong-way risk, failed settlement, coupon cash flows and slower close-outs. Returns may be more extreme than any shock in this bounded library.

## Reference material

- Treasury publishes its par-curve methodology and quotes. [U.S. Treasury](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology)
- Treasury Market Practices Group discusses the repo haircut convention and the interaction of haircuts, position limits and enforceable documentation. [TMPG white paper, May 2025](https://www.newyorkfed.org/medialibrary/Microsites/tmpg/files/TMPG-White-Paper-05222025.pdf)
- The New York Fed discusses margining and credit-risk practices in Treasury repo. [New York Fed, June 2025](https://www.newyorkfed.org/newsevents/speeches/2025/nor250624)
