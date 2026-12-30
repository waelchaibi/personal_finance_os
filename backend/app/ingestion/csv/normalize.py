from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.core.money import as_money
from app.ingestion.contracts import NormalizedTransaction
from app.ingestion.csv.mapping import CsvMapping

DATE_FORMATS = {
    "YYYY-MM-DD": "%Y-%m-%d",
    "DD/MM/YYYY": "%d/%m/%Y",
}


def normalize_description(value: str) -> str:
    return " ".join(value.casefold().split())


def cell_for(headers: list[str], row: list[str], column: str | None) -> str:
    if not column:
        return ""
    try:
        index = headers.index(column)
    except ValueError:
        return ""
    if index >= len(row):
        return ""
    return row[index].strip()


def parse_date(value: str, date_format: str) -> date | None:
    if not value:
        return None
    pattern = DATE_FORMATS.get(date_format)
    if pattern is None:
        return None
    try:
        return datetime.strptime(value, pattern).date()
    except ValueError:
        return None


def parse_amount(value: str, mapping: CsvMapping) -> Decimal | None:
    if not value:
        return None
    text = value.replace(" ", "").replace("\u00a0", "")
    if mapping.thousands_separator:
        text = text.replace(mapping.thousands_separator, "")
    if mapping.decimal_separator == ",":
        if "." in text:
            return None
        text = text.replace(",", ".")
    elif "," in text:
        return None
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return None
    if isinstance(parsed, float):
        raise TypeError("money values must not use float")
    return as_money(parsed)


def signed_amount_from_row(
    headers: list[str], row: list[str], mapping: CsvMapping
) -> tuple[Decimal | None, list[str]]:
    warnings: list[str] = []
    if mapping.amount:
        amount = parse_amount(cell_for(headers, row, mapping.amount), mapping)
        if amount is None:
            warnings.append("Amount could not be parsed")
        return amount, warnings

    debit_text = cell_for(headers, row, mapping.debit)
    credit_text = cell_for(headers, row, mapping.credit)
    debit = parse_amount(debit_text, mapping) if debit_text else None
    credit = parse_amount(credit_text, mapping) if credit_text else None
    if debit_text and debit is None:
        warnings.append("Debit could not be parsed")
    if credit_text and credit is None:
        warnings.append("Credit could not be parsed")
    if debit is not None and credit is not None:
        warnings.append("Debit and credit are both set")
        return None, warnings
    if debit is None and credit is None:
        warnings.append("Debit and credit are both empty")
        return None, warnings
    if debit is not None:
        if debit < 0:
            warnings.append("Debit amount must be unsigned")
            return None, warnings
        return as_money(-debit), warnings
    assert credit is not None
    if credit < 0:
        warnings.append("Credit amount must be unsigned")
        return None, warnings
    return credit, warnings


def normalize_row(
    *,
    headers: list[str],
    row: list[str],
    source_row_number: int,
    mapping: CsvMapping,
    account_currency: str,
) -> NormalizedTransaction:
    warnings: list[str] = []
    date_text = cell_for(headers, row, mapping.transaction_date)
    transaction_date = parse_date(date_text, mapping.date_format)
    if transaction_date is None:
        warnings.append("Transaction date is missing or does not match the confirmed format")

    booking_date = None
    if mapping.booking_date:
        booking_text = cell_for(headers, row, mapping.booking_date)
        if booking_text:
            booking_date = parse_date(booking_text, mapping.date_format)
            if booking_date is None:
                warnings.append("Booking date does not match the confirmed format")

    description = cell_for(headers, row, mapping.description)
    if not description:
        warnings.append("Description is missing")

    amount, amount_warnings = signed_amount_from_row(headers, row, mapping)
    warnings.extend(amount_warnings)

    currency_text = (
        cell_for(headers, row, mapping.currency) if mapping.currency else account_currency
    )
    currency = currency_text.upper() if currency_text else ""
    if not currency:
        warnings.append("Currency is missing")
    elif currency != account_currency:
        warnings.append("Currency does not match the account")

    source_reference = cell_for(headers, row, mapping.source_reference) or None
    valid = (
        transaction_date is not None
        and bool(description)
        and amount is not None
        and currency == account_currency
        and not any("Booking date" in warning for warning in warnings)
    )
    return NormalizedTransaction(
        source_row_number=source_row_number,
        raw_cells=row,
        transaction_date=transaction_date,
        booking_date=booking_date,
        description_original=description or None,
        amount=amount,
        currency=currency or None,
        source_reference=source_reference,
        warnings=warnings,
        valid=valid,
    )
