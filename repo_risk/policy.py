"""Enumerate enforceable term sheets and retain all joint-scenario constraints."""

import math
import numpy as np

from .curves import prices
from .engine import Scenarios, book


def worst(values, scenarios):
    i = int(np.argmax(values))
    return {
        "scenario": scenarios.names[i],
        "family": scenarios.family[i],
        "exposure_mm": float(values[i]),
        "sessions": int(scenarios.sessions[i]),
    }


def term_sheets(case, portfolio):
    """Return the first passing quote on each trade desk's discrete grid."""
    t = case["ticket"]
    limit = case["exposure_limit_mm"]
    cash, ask = t["cash_mm"], t["haircut_pct"] / 100
    if np.max(portfolio.exposure(0, ask)) > limit:
        raise ValueError(
            "Existing portfolio breaches limit; escalate before quoting new terms"
        )
    step = case["haircut_step_pct"] / 100
    # Haircuts are absolute quote-grid values. Always consider the request itself.
    haircuts = [ask] + [
        i * step
        for i in range(math.ceil(ask / step), int(0.20 / step + 1e-9) + 1)
        if i * step > ask
    ]
    target = limit * case["origination_target_pct_of_limit"] / 100
    terms = [("Existing only", 0.0, ask, 0.0), ("Desk request", cash, ask, 0.0)]
    for label, threshold in [("Hard-limit floor", limit), ("Committee quote", target)]:
        for h in haircuts:
            if np.max(portfolio.exposure(cash, h)) <= threshold:
                terms.append((label, cash, h, 0.0))
                break
    # At a fixed haircut every scenario is affine before the agreement floor.
    # Since zero cash passes, feasible sizes form one interval containing zero.
    for size in [cash, *range(math.floor(cash), -1, -1)]:
        if np.max(portfolio.exposure(size, ask)) <= target:
            terms.append(("Resize ticket", float(size), ask, 0.0))
            break
    for percent in range(101):
        share = percent / 100
        if np.max(portfolio.exposure(cash, ask, share)) <= target:
            terms.append(("Substitute collateral", cash, ask, share))
            break
    return terms


def parallel_boundary(case, end_rates, cash, haircut, short_share):
    """Parallel upward shock (bp) hitting the cap at 14 days and replay sale costs."""
    t = case["cost_tenors"]
    costs = np.array(case["historical_sale_cost_bp"]) / 10000
    claim = np.array([1 + case["repo_rate_pct"] / 100 * 14 / 360])

    def shortfall(bp):
        sale = prices(end_rates, np.full((1, len(end_rates)), bp / 10000), t) * (
            1 - costs
        )
        s = Scenarios(
            ["parallel"], ["parallel"], np.array([10]), np.array([14]), sale, claim
        )
        return float(book(case, s).exposure(cash, haircut, short_share)[0])

    lo, hi = 0.0, 250.0
    limit = case["exposure_limit_mm"]
    if shortfall(lo) >= limit:
        return 0.0
    if shortfall(hi) < limit:
        return None
    for _ in range(36):
        mid = (lo + hi) / 2
        if shortfall(mid) < limit:
            lo = mid
        else:
            hi = mid
    return hi


def evaluate(case, scenarios, portfolio, end_rates):
    results, by_family = [], []
    families = np.array(scenarios.family)
    for label, cash, h, short in term_sheets(case, portfolio):
        exposure = portfolio.exposure(cash, h, short)
        peak = worst(exposure, scenarios)
        results.append(
            {
                "option": label,
                "cash_mm": cash,
                "haircut_pct": 100 * h,
                "short_share_pct": 100 * short,
                "collateral_mm": cash / (1 - h),
                "headroom_mm": case["exposure_limit_mm"] - peak["exposure_mm"],
                "parallel_boundary_bp": parallel_boundary(
                    case, end_rates, cash, h, short
                ),
                **peak,
            }
        )
        for family in dict.fromkeys(scenarios.family):
            indices = np.flatnonzero(families == family)
            i = indices[np.argmax(exposure[indices])]
            by_family.append(
                {
                    "option": label,
                    "family": family,
                    "scenario": scenarios.names[i],
                    "exposure_mm": float(exposure[i]),
                    "days": int(scenarios.days[i]),
                }
            )
    return results, by_family
