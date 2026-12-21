"""Semiannual par-curve bootstrap and frozen-tenor bond valuation."""

import numpy as np

NODES = np.array([0.5, 1, 2, 3, 5, 7, 10, 20, 30])
GRID = np.arange(0.5, 30.5, 0.5)
COLUMNS = ("6m", "1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y")
# Linear interpolation is applied to PAR rates before bootstrapping.
INTERPOLATION = np.stack([np.interp(GRID, NODES, col) for col in np.eye(len(NODES))])


def discount_factors(par):
    """Last axis contains annual decimal par yields at NODES. Return 60 DFs."""
    par = np.asarray(par, dtype=float)
    if par.shape[-1] != len(NODES) or not np.isfinite(par).all():
        raise ValueError("A full finite curve is required")
    semiannual = (par @ INTERPOLATION) / 2
    discount = np.empty_like(semiannual)
    running_sum = np.zeros(par.shape[:-1])
    for i in range(len(GRID)):
        coupon = semiannual[..., i]
        discount[..., i] = (1 - coupon * running_sum) / (1 + coupon)
        running_sum += discount[..., i]
    if not np.isfinite(discount).all() or np.any(discount <= 0):
        raise ValueError("Stressed par curve implies invalid discount factors")
    return discount


def prices(start, shocks, tenors):
    """Price par-at-start bullets per dollar of opening market value."""
    end_df = discount_factors(np.asarray(start) + shocks)
    annuities = end_df.cumsum(axis=-1)
    tenors = np.asarray(tenors)
    cols = np.array([list(NODES).index(t) for t in tenors])
    periods = (2 * tenors).astype(int) - 1
    return end_df[..., periods] + start[cols] / 2 * annuities[..., periods]
