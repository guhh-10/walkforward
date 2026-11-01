"""Add review-queue demo transactions (additive, non-destructive).

Every other seed script sends `category_id`, which makes the API store the
row as CONFIRMED/MANUALLY_CORRECTED. These entries deliberately omit it, so
`transaction_service.create_transaction` keeps the classifier's guess and
stores status="PREDICTED" with the real confidence. That is what the review
card, its confidence bar, the top-bar bell dot and the "Needs review" tab read.

Usage (backend running on :8000):  python -m app.scripts.seed_demo_review
"""

import datetime as dt
from typing import Any

from app.scripts.seed_demo import call, month_start

# (type, description, base amount, month offset, day of month)
# The first block reuses the classifier's training vocabulary on purpose
# (confident guesses, >=0.8); the second is vague or POS-style noise so the
# spread reaches the lower tiers (0.5-0.8 and <0.5).
SUGGESTIONS: list[tuple[str, str, float, int, int]] = [
    # --- familiar wording: the model should be confident (>=0.8).
    ("expense", "Indomaret groceries", 165_000, 0, 6),
    ("expense", "Gojek ride to office", 32_000, 0, 7),
    ("expense", "Neighborhood coffee latte", 28_000, 0, 9),
    ("expense", "Grab bike", 24_000, 0, 21),
    ("expense", "Alfamart snacks", 47_000, 1, 4),
    ("expense", "Grab car to office", 58_000, 1, 11),
    ("expense", "Cafe lunch", 35_000, 1, 15),
    ("income", "client invoice paid", 1_500_000, 1, 20),
    ("expense", "supermarket vegetables", 92_000, 2, 3),
    ("expense", "coffee shop latte", 45_000, 2, 12),
    ("expense", "Indomaret mineral water", 18_000, 2, 18),
    ("income", "payroll deposit", 8_500_000, 2, 25),
    # --- ambiguous: short / merchant-agnostic strings the model has never seen.
    ("expense", "POS 88431", 78_000, 0, 5),
    ("expense", "Transfer 7782", 250_000, 0, 13),
    ("expense", "QR 0912", 61_000, 0, 17),
    ("expense", "Admin fee", 15_000, 0, 24),
    ("expense", "Unknown merchant", 132_000, 1, 8),
    ("expense", "Corner store", 88_000, 1, 19),
    ("expense", "Monthly payment", 210_000, 1, 23),
    ("expense", "Online store", 145_000, 2, 7),
    ("expense", "Debit 4512", 56_000, 2, 14),
    ("expense", "Misc payment", 99_000, 2, 22),
]


def tier_of(confidence: float) -> str:
    if confidence >= 0.8:
        return "high"
    return "medium" if confidence >= 0.5 else "low"


def main() -> None:
    today = dt.date.today()
    created: list[dict[str, Any]] = []
    for kind, description, amount, offset, day in SUGGESTIONS:
        date = month_start(offset, today).replace(day=day)
        if date > today:
            date = today
        # No category_id on purpose: the API keeps the prediction (PREDICTED).
        created.append(
            call(
                "POST",
                "/transactions",
                {
                    "amount": round(amount / 1000) * 1000,
                    "type": kind,
                    "date": date.isoformat(),
                    "description": description,
                },
            )
        )

    tiers = {"high": 0, "medium": 0, "low": 0}
    for txn in created:
        classification = txn.get("classification") or {}
        tiers[tier_of(classification.get("confidence", 0.0))] += 1

    pending = call("GET", "/transactions?status=PREDICTED&page_size=1")["total"]
    print(f"Created {len(created)} review-queue transactions.")
    summary = ", ".join(f"{tier}={count}" for tier, count in tiers.items())
    print(f"  confidence tiers: {summary}")
    print(f"  PREDICTED rows in the ledger now: {pending}")


if __name__ == "__main__":
    main()
