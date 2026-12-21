"""Historical shocks, forward stresses and agreement-level close-out mechanics."""

from dataclasses import dataclass
import csv
import json
from pathlib import Path

import numpy as np

from .curves import COLUMNS, NODES, prices

ROOT = Path(__file__).resolve().parents[1]


def load_case(data=ROOT / "data"):
    case = json.loads((data / "case.json").read_text())
    with (data / "treasury.csv").open() as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["date", *COLUMNS]:
            raise ValueError("Unexpected market data schema")
        rows = list(reader)
    dates = np.array([r["date"] for r in rows], dtype="datetime64[D]")
    rates = np.array([[float(r[n]) for n in COLUMNS] for r in rows]) / 100
    if (
        len(rows) < 510
        or np.any(np.diff(dates).astype(int) <= 0)
        or str(dates[-1]) != case["case_date"]
        or not np.isfinite(rates).all()
    ):
        raise ValueError("Incomplete, unordered or mismatched sample")
    tenors = case["cost_tenors"]
    if (
        sorted(set(tenors)) != tenors
        or any(t not in NODES for t in tenors)
        or len(tenors) != len(case["historical_sale_cost_bp"])
    ):
        raise ValueError("Invalid liquidation cost tenor map")
    for pos in [*case["positions"], case["ticket"]]:
        if (
            pos["tenor_years"] not in tenors
            or not 0 <= pos["haircut_pct"] < 100
            or not 0 < pos["cash_mm"] < np.inf
            or not pos["agreement"]
        ):
            raise ValueError("Invalid position")
    if (
        case["ticket"]["substitute_years"] not in tenors
        or not case["scenarios"]
        or not 0 < case["origination_target_pct_of_limit"] <= 100
        or not 0 < case["exposure_limit_mm"] < np.inf
        or not 0 < case["haircut_step_pct"] <= 5
        or not np.isfinite(case["repo_rate_pct"])
        or case["repo_rate_pct"] < 0
    ):
        raise ValueError("Invalid decision terms")
    for s in case["scenarios"]:
        if (
            len(s["shock_bp"]) != len(NODES)
            or not 0 < s["sessions"] <= s["calendar_days"]
        ):
            raise ValueError("Invalid scenario horizon or shock")
    return case, dates, rates


@dataclass
class Scenarios:
    names: list
    family: list
    sessions: np.ndarray
    days: np.ndarray
    sale_factors: np.ndarray
    claim_factors: np.ndarray


def scenarios(case, dates, rates):
    tenors = case["cost_tenors"]
    names, families, sessions, days, factors = [], [], [], [], []

    def append(labels, family, horizon, elapsed, shock, cost):
        bp = np.array(cost, dtype=float)
        if bp.shape != (len(tenors),) or not np.all((bp >= 0) & (bp < 10000)):
            raise ValueError("Invalid sale discount")
        names.extend(labels)
        families.extend([family] * len(labels))
        sessions.extend([horizon] * len(labels))
        days.extend(elapsed)
        factors.append(prices(rates[-1], shock, tenors) * (1 - bp / 10000))

    for h in (5, 10):
        labels = [f"{a} to {b}" for a, b in zip(dates[:-h], dates[h:])]
        append(
            labels,
            f"{h}-session replay",
            h,
            (dates[h:] - dates[:-h]).astype(int),
            rates[h:] - rates[:-h],
            case["historical_sale_cost_bp"],
        )
    for s in case["scenarios"]:
        append(
            [s["name"]],
            s["name"],
            s["sessions"],
            [s["calendar_days"]],
            np.array(s["shock_bp"])[None, :] / 10000,
            s["sale_cost_bp"],
        )
    days = np.asarray(days)
    return Scenarios(
        names,
        families,
        np.asarray(sessions),
        days,
        np.vstack(factors),
        1 + case["repo_rate_pct"] / 100 * days / 360,
    )


@dataclass
class DecisionBook:
    """Per-scenario uncollateralized balances, in USD millions before floors."""

    receiving: np.ndarray
    other_positive: np.ndarray
    other_signed: np.ndarray
    claim: np.ndarray
    long_sale: np.ndarray
    short_sale: np.ndarray

    def exposure(self, cash, haircut, short_share=0):
        if not 0 <= cash < np.inf or not 0 <= haircut < 1 or not 0 <= short_share <= 1:
            raise ValueError("Invalid trade terms")
        proceeds = self.long_sale * (1 - short_share) + self.short_sale * short_share
        residual = self.receiving + cash * (self.claim - proceeds / (1 - haircut))
        return self.other_positive + np.maximum(residual, 0)

    def pooled(self, cash, haircut):
        """Deliberately invalid pooling comparator for the legal-netting control."""
        return np.maximum(
            self.receiving
            + self.other_signed
            + cash * (self.claim - self.long_sale / (1 - haircut)),
            0,
        )


def book(case, s):
    tenors = case["cost_tenors"]
    ticket = case["ticket"]
    signed = {}
    for p in case["positions"]:
        residual = p["cash_mm"] * (
            s.claim_factors
            - s.sale_factors[:, tenors.index(p["tenor_years"])]
            / (1 - p["haircut_pct"] / 100)
        )
        signed[p["agreement"]] = signed.get(p["agreement"], 0) + residual
    zeros = np.zeros_like(s.claim_factors)
    target = signed.pop(ticket["agreement"], zeros)
    return DecisionBook(
        target,
        sum((np.maximum(x, 0) for x in signed.values()), zeros),
        sum(signed.values(), zeros),
        s.claim_factors,
        s.sale_factors[:, tenors.index(ticket["tenor_years"])],
        s.sale_factors[:, tenors.index(ticket["substitute_years"])],
    )
