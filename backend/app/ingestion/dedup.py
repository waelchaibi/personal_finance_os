import hashlib
import uuid
from datetime import date
from decimal import Decimal

from app.ingestion.csv.normalize import normalize_description
from app.models.transaction import Transaction

SIMILAR_DAY_WINDOW = 3


def fingerprint(
    *,
    account_id: uuid.UUID,
    transaction_date: date,
    booking_date: date | None,
    amount: Decimal,
    currency: str,
    description_original: str,
) -> str:
    payload = "|".join(
        [
            str(account_id),
            transaction_date.isoformat(),
            booking_date.isoformat() if booking_date else "",
            format(amount, "f"),
            currency,
            normalize_description(description_original),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def descriptions_close(left: str, right: str) -> bool:
    first = normalize_description(left)
    second = normalize_description(right)
    return first == second or first in second or second in first


def find_similar_transaction(
    candidate_date: date,
    candidate_amount: Decimal,
    candidate_currency: str,
    candidate_description: str,
    existing: list[Transaction],
) -> Transaction | None:
    for transaction in existing:
        if transaction.amount != candidate_amount:
            continue
        if transaction.currency != candidate_currency:
            continue
        day_gap = abs((transaction.transaction_date - candidate_date).days)
        if day_gap == 0 or day_gap > SIMILAR_DAY_WINDOW:
            continue
        if descriptions_close(candidate_description, transaction.description_original):
            return transaction
    return None
