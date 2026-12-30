from decimal import Decimal

from app.ingestion.csv.mapping import CsvMapping
from app.ingestion.csv.normalize import normalize_row, parse_amount
from tests.import_helpers import DEBIT_CREDIT_MAPPING, SIGNED_MAPPING


def test_signed_amount_and_iso_date() -> None:
    mapping = CsvMapping.model_validate(SIGNED_MAPPING)
    row = normalize_row(
        headers=["Date", "Description", "Amount", "Currency"],
        row=["2026-11-03", "SYNTHETIC CSV MARKET", "-32.40", "EUR"],
        source_row_number=3,
        mapping=mapping,
        account_currency="EUR",
    )
    assert row.valid
    assert row.amount == Decimal("-32.40")
    assert row.transaction_date is not None
    assert row.transaction_date.isoformat() == "2026-11-03"


def test_comma_decimal_and_french_date() -> None:
    mapping = CsvMapping.model_validate(DEBIT_CREDIT_MAPPING)
    row = normalize_row(
        headers=["Date", "Description", "Debit", "Credit", "Currency"],
        row=["03/11/2026", "SYNTHETIC CSV MARKET", "32,40", "", "EUR"],
        source_row_number=3,
        mapping=mapping,
        account_currency="EUR",
    )
    assert row.valid
    assert row.amount == Decimal("-32.40")


def test_ambiguous_date_is_invalid_until_format_matches() -> None:
    mapping = CsvMapping.model_validate(SIGNED_MAPPING)
    row = normalize_row(
        headers=["Date", "Description", "Amount", "Currency"],
        row=["03/04/2026", "SYNTHETIC AMBIGUOUS DATE", "-1.00", "EUR"],
        source_row_number=2,
        mapping=mapping,
        account_currency="EUR",
    )
    assert not row.valid
    assert any("date" in warning.lower() for warning in row.warnings)


def test_parse_amount_rejects_wrong_separator() -> None:
    mapping = CsvMapping.model_validate(SIGNED_MAPPING)
    assert parse_amount("32,40", mapping) is None
