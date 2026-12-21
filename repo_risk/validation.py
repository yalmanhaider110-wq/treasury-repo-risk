"""Walk-forward tests of the unhaircut market-loss proxy, before sale costs."""

from statistics import NormalDist
import math
import numpy as np

from .curves import NODES, discount_factors, prices

HORIZON = 5
WINDOW = 500
CONFIDENCE = 0.99


def forecast(history, tenor=30):
    """Forecast using only yields observed at or before the valuation close."""
    h = HORIZON
    if len(history) < WINDOW + h:
        raise ValueError("Insufficient completed observations")
    start = history[-1]
    training = history[-(WINDOW + h) :]
    shocks = training[h:] - training[:-h]
    losses = 1 - prices(start, shocks, [tenor])[:, 0]
    hs = float(np.quantile(losses, CONFIDENCE, method="higher"))

    # First-order sensitivity to the bond's own par node for a par-at-start issue.
    annuity = discount_factors(start)[: 2 * tenor].sum() / 2
    changes = np.diff(history[-251:, list(NODES).index(tenor)])
    weights = 0.94 ** np.arange(len(changes) - 1, -1, -1)
    daily_sigma = math.sqrt(float(np.average(changes**2, weights=weights)))
    normal = NormalDist().inv_cdf(CONFIDENCE) * annuity * daily_sigma * math.sqrt(h)
    return hs, normal


def backtest(dates, rates, tenor=30):
    rows = []
    for i in range(WINDOW + HORIZON - 1, len(rates) - HORIZON, HORIZON):
        hs, ewma = forecast(rates[: i + 1], tenor)
        j = i + HORIZON
        loss = 1 - float(prices(rates[i], rates[j] - rates[i], [tenor])[0])
        rows.append(
            {
                "origin": str(dates[i]),
                "end": str(dates[j]),
                "realized_loss": loss,
                "hs_var": hs,
                "ewma_var": ewma,
                "hs_breach": int(loss > hs),
                "ewma_breach": int(loss > ewma),
            }
        )
    return rows


def summarize(rows):
    stats = []
    for label, key in [("Historical simulation", "hs"), ("EWMA delta-normal", "ewma")]:
        losses = np.array([r["realized_loss"] for r in rows])
        pred = np.array([r[key + "_var"] for r in rows])
        error = losses - pred
        n = len(rows)
        count = int(np.sum(error > 0))
        p = count / n
        z = NormalDist().inv_cdf(0.975)
        center = (p + z * z / (2 * n)) / (1 + z * z / n)
        half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        stats.append(
            {
                "model": label,
                "windows": n,
                "exceptions": count,
                "exception_rate_pct": 100 * p,
                "wilson95_lower_pct": 100 * (center - half),
                "wilson95_upper_pct": 100 * (center + half),
                "mean_forecast_pct": float(pred.mean() * 100),
                "pinball_bp": float(
                    10000
                    * np.mean(np.maximum(CONFIDENCE * error, (CONFIDENCE - 1) * error))
                ),
            }
        )
    return stats
