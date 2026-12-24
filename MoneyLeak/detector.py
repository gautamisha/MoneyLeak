"""Heuristic recurring-payment detection for MoneyLeak.

This is intentionally explainable, rule-based logic rather than a black-box
prediction. Results are potential patterns, not proof of an active subscription.
"""
from __future__ import annotations

import re
from collections import defaultdict
from statistics import median
from typing import Any

import pandas as pd


def normalize_merchant(description: str) -> str:
    """Normalize noisy transaction descriptions into a rough merchant key."""
    text = str(description).upper()
    text = re.sub(r"\b(UPI|IMPS|NEFT|POS|ECOM|ECOMM|TXN|REF|ID|PAYMENT|DEBIT)\b", " ", text)
    text = re.sub(r"\b\d{5,}\b", " ", text)
    text = re.sub(r"[^A-Z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or "UNKNOWN MERCHANT"


def analyze_transactions(df: pd.DataFrame) -> dict[str, Any]:
    """Return recurring candidates, possible price increases and summary metrics.

    Required normalized columns: date, description, amount.
    Positive amounts are treated as outgoing expenses.
    """
    if df.empty:
        return {
            "transactions": 0, "recurring": [], "price_increases": [],
            "small_repeats": [], "monthly_recurring_total": 0.0,
            "potential_annual_total": 0.0, "total_spend": 0.0,
            "merchant_groups": 0,
        }

    work = df.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce")
    work["amount"] = pd.to_numeric(work["amount"], errors="coerce")
    work["description"] = work["description"].fillna("").astype(str)
    work = work.dropna(subset=["date", "amount"])
    work = work[work["amount"] > 0].copy()
    work["merchant"] = work["description"].map(normalize_merchant)
    work = work.sort_values("date")

    groups: dict[str, pd.DataFrame] = {
        name: group.sort_values("date")
        for name, group in work.groupby("merchant")
        if name != "UNKNOWN MERCHANT"
    }

    recurring = []
    price_increases = []
    small_repeats = []

    
    # Detect recurring payment candidates using consistent intervals.
    everyday_purchase_keywords = (
        "COFFEE", "GROCERY", "MART", "SUPERMARKET",
        "RESTAURANT", "CAFE", "FOOD", "BAKERY",
        "FUEL", "PETROL", "MARKET"
    )

    frequency_rules = [
        ("Weekly", 6, 8, 4.33),
        ("Monthly", 25, 35, 1.0),
        ("Quarterly", 85, 100, 1 / 3),
        ("Yearly", 350, 380, 1 / 12),
    ]

    for merchant, group in groups.items():
        # Avoid classifying common everyday purchases as subscriptions.
        if any(word in merchant for word in everyday_purchase_keywords):
            continue

        dates = (
            group["date"]
            .sort_values()
            .drop_duplicates()
        )

        # Require at least four separate payment dates.
        if len(dates) < 4:
            continue

        gaps = dates.diff().dropna().dt.days.tolist()

        if len(gaps) < 3:
            continue

        # Every interval must fit the same frequency range.
        matched_rule = next(
            (
                rule for rule in frequency_rules
                if all(rule[1] <= gap <= rule[2] for gap in gaps)
            ),
            None
        )

        if matched_rule is None:
            continue

        frequency, min_gap, max_gap, monthly_factor = matched_rule

        amounts = group["amount"].astype(float).tolist()

        # Check that earlier payment amounts are reasonably consistent.
        baseline_amounts = amounts[:-1]
        baseline = float(median(baseline_amounts))

        if baseline <= 0:
            continue

        variation = (
            max(baseline_amounts) - min(baseline_amounts)
        ) / baseline

        if variation > 0.25:
            continue

        typical = float(median(amounts))
        latest = float(group.iloc[-1]["amount"])
        monthly_estimate = latest * monthly_factor

        item = {
            "merchant": merchant.title(),
            "frequency": frequency,
            "payments": int(len(group)),
            "typical_amount": round(typical, 2),
            "latest_amount": round(latest, 2),
            "monthly_estimate": round(monthly_estimate, 2),
            "first_seen": group["date"].min().strftime("%d %b %Y"),
            "last_seen": group["date"].max().strftime("%d %b %Y"),
            "confidence": (
                "Higher"
                if len(gaps) >= 4 and max(gaps) - min(gaps) <= 5
                else "Possible"
            ),
        }

        recurring.append(item)

        
    # Detect possible price increases independently of recurring detection.
    for merchant, group in groups.items():
        if len(group) < 3:
            continue

        amounts = group["amount"].astype(float).tolist()

        earlier_amounts = amounts[:-1]
        baseline = float(median(earlier_amounts))
        latest = float(amounts[-1])

        if baseline <= 0:
            continue

        if latest >= baseline * 1.10 and latest - baseline >= 5:
            price_increases.append({
                "merchant": merchant.title(),
                "previous_amount": round(baseline, 2),
                "latest_amount": round(latest, 2),
                "increase": round(latest - baseline, 2),
                "increase_percent": round(
                    (latest - baseline) / baseline * 100, 1
                ),
            })



    # Repeated small expenses: same normalized merchant, 2+ transactions,
    # each <= ₹200; not necessarily subscriptions.
    for merchant, group in groups.items():
        if len(group) >= 2 and float(group["amount"].median()) <= 200:
            small_repeats.append({
                "merchant": merchant.title(),
                "payments": int(len(group)),
                "total": round(float(group["amount"].sum()), 2),
                "average": round(float(group["amount"].mean()), 2),
            })

    recurring.sort(key=lambda x: x["monthly_estimate"], reverse=True)
    small_repeats.sort(key=lambda x: x["total"], reverse=True)
    monthly_total = sum(x["monthly_estimate"] for x in recurring)

    return {
        "transactions": int(len(work)),
        "recurring": recurring,
        "price_increases": price_increases,
        "small_repeats": small_repeats[:10],
        "monthly_recurring_total": round(monthly_total, 2),
        "potential_annual_total": round(monthly_total * 12, 2),
        "total_spend": round(float(work["amount"].sum()), 2),
        "merchant_groups": len(groups),
    }
