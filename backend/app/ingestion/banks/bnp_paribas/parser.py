from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pymupdf

from app.core.money import as_money
from app.ingestion.pdf.layout import (
    CRED_MIN,
    DATE_LEFT,
    DEB_MAX,
    DEB_MIN,
    VAL_MAX,
    VAL_MIN,
    PositionedRow,
    Word,
    cluster_rows,
    words_from_page,
)

DESC_MAX = DEB_MIN

DATE_TOKEN = re.compile(r"^(\d{2})\.(\d{2})(?:\.(\d{4}))?$")
AMOUNT_TOKEN = re.compile(r"^(\d[\d\s]*),(\d{2})$")
THOUSAND_GROUP = re.compile(r"^\d{1,3}$")
FULL_DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
SOLDE_AS_OF = re.compile(r"\bAU\s+(\d{2})\.(\d{2})\.(\d{4})\b", re.IGNORECASE)
# Libellé on this BNP layout sits a fraction of a point above the date row.
NEAR_LIBELLE_DY = 1.5
# After a near-libellé movement, later wraps stay close; a large gap is a page tail.
LAST_WRAP_GAP_MAX = 25.0


@dataclass(frozen=True)
class ReconciliationSummary:
    opening_balance: Decimal | None
    closing_balance: Decimal | None
    movements_total: Decimal
    balances_reconcile: bool | None
    warnings: list[str]
    opening_as_of: date | None = None
    closing_as_of: date | None = None


@dataclass(frozen=True)
class BnpParsedRow:
    source_row_number: int
    source_page: int
    source_snippet: str
    transaction_date: date | None
    booking_date: date | None
    description_original: str | None
    amount: Decimal | None
    warnings: list[str]
    valid: bool


@dataclass(frozen=True)
class BnpParseResult:
    rows: list[BnpParsedRow]
    reconciliation: ReconciliationSummary
    default_year: int
    parse_warnings: list[str]


def _parse_amount(token: str) -> Decimal | None:
    match = AMOUNT_TOKEN.match(token.replace("\u00a0", " "))
    if match is None:
        return None
    return as_money(match.group(1).replace(" ", "") + "." + match.group(2))


def _amount_from_column_words(words: list[Word]) -> Decimal | None:
    """Merge split thousand groups (e.g. '1' + '791,53') in debit/credit columns."""
    prefix: list[str] = []
    for word in sorted(words, key=lambda item: item.x0):
        token = word.text.replace("\u00a0", " ")
        if AMOUNT_TOKEN.match(token):
            combined = " ".join(prefix + [token]).strip()
            return _parse_amount(combined)
        if THOUSAND_GROUP.match(token):
            prefix.append(token)
        elif prefix:
            prefix = []
    return None


def _parse_date_token(token: str, default_year: int) -> date | None:
    match = DATE_TOKEN.match(token)
    if match is None:
        return None
    year = int(match.group(3)) if match.group(3) else default_year
    return date(year, int(match.group(2)), int(match.group(1)))


def infer_default_year(pages: list[pymupdf.Page]) -> int:
    for page in pages:
        match = FULL_DATE.search(page.get_text("text"))
        if match is not None:
            return int(match.group(3))
    return date.today().year


def _find_header_y(page: pymupdf.Page) -> float | None:
    for row in cluster_rows(words_from_page(page)):
        texts = [word.text for word in row.words]
        if any(re.search(r"D[ÉE]BIT", text, re.IGNORECASE) for text in texts) and any(
            re.search(r"CR[ÉE]DIT", text, re.IGNORECASE) for text in texts
        ):
            if any(DEB_MIN < word.x0 < DEB_MAX + 20 for word in row.words):
                return row.y
    return None


def _snippet(words: list[str], limit: int = 200) -> str:
    joined = " ".join(part for part in words if part).strip()
    return joined[:limit]


def _is_operation_anchor(words: list[Word]) -> bool:
    return any(word.x0 < DATE_LEFT and DATE_TOKEN.match(word.text) for word in words)


def _is_non_transaction_block(words: list[Word]) -> bool:
    joined = " ".join(word.text for word in words).upper()
    if "SOLDE" in joined:
        return True
    if "AUTORISATION" in joined or "TAEG" in joined:
        return True
    if "DEBITEURS POUR LA PERIODE" in joined:
        return True
    return False


def _description_tokens(words: list[Word]) -> list[str]:
    parts: list[str] = []
    for word in words:
        if word.x0 >= DESC_MAX:
            continue
        if VAL_MIN <= word.x0 < VAL_MAX and DATE_TOKEN.match(word.text):
            continue
        if word.x0 < DATE_LEFT and DATE_TOKEN.match(word.text):
            continue
        if AMOUNT_TOKEN.match(word.text.replace("\u00a0", " ")):
            continue
        text = word.text.strip()
        if text:
            parts.append(text)
    return parts


def _row_amount(words: list) -> tuple[Decimal | None, list[str]]:
    warnings: list[str] = []
    debit_words = [word for word in words if DEB_MIN < word.x0 < DEB_MAX]
    credit_words = [word for word in words if word.x0 > CRED_MIN]
    debit_amount = _amount_from_column_words(debit_words)
    credit_amount = _amount_from_column_words(credit_words)
    if debit_amount is not None and credit_amount is not None:
        warnings.append("Both debit and credit amounts present on one line")
        return None, warnings
    if debit_amount is not None:
        return -debit_amount, warnings
    if credit_amount is not None:
        return credit_amount, warnings
    warnings.append("Missing debit/credit amount")
    return None, warnings


def _near_libelle_index(body: list[PositionedRow], anchor_index: int) -> int | None:
    anchor_y = body[anchor_index].y
    best: int | None = None
    best_dy = NEAR_LIBELLE_DY + 1
    for index, row in enumerate(body):
        if index == anchor_index:
            continue
        if _is_operation_anchor(row.words) or _is_non_transaction_block(row.words):
            continue
        if not _description_tokens(row.words):
            continue
        delta = abs(row.y - anchor_y)
        if delta <= NEAR_LIBELLE_DY and delta < best_dy:
            best = index
            best_dy = delta
    return best


def _owned_description_parts(
    body: list[PositionedRow],
    anchors: list[int],
    near_by_anchor: dict[int, int | None],
    anchor_pos: int,
) -> list[str]:
    anchor_index = anchors[anchor_pos]
    anchor = body[anchor_index]
    near_index = near_by_anchor[anchor_index]
    parts: list[str] = []
    last_owned_y = anchor.y
    if near_index is not None and body[near_index].y < anchor.y:
        parts.extend(_description_tokens(body[near_index].words))
        last_owned_y = body[near_index].y
    parts.extend(_description_tokens(anchor.words))
    if near_index is not None and body[near_index].y > anchor.y:
        parts.extend(_description_tokens(body[near_index].words))
        last_owned_y = body[near_index].y

    stop_y: float | None = None
    if anchor_pos + 1 < len(anchors):
        next_anchor = anchors[anchor_pos + 1]
        next_near = near_by_anchor[next_anchor]
        stop_y = body[next_near].y if next_near is not None else body[next_anchor].y

    has_near_libelle = near_index is not None
    cursor = anchor_index + 1
    while cursor < len(body):
        row = body[cursor]
        if stop_y is not None and row.y >= stop_y - 0.05:
            break
        if _is_operation_anchor(row.words) or _is_non_transaction_block(row.words):
            break
        tokens = _description_tokens(row.words)
        if not tokens:
            cursor += 1
            continue
        if stop_y is None and has_near_libelle and row.y - last_owned_y > LAST_WRAP_GAP_MAX:
            break
        parts.extend(tokens)
        last_owned_y = row.y
        cursor += 1
    return parts


def _parse_transactions_on_page(
    page: pymupdf.Page, page_number: int, default_year: int, start_index: int
) -> tuple[list[BnpParsedRow], int]:
    header_y = _find_header_y(page)
    if header_y is None:
        return [], start_index
    body = [row for row in cluster_rows(words_from_page(page)) if row.y > header_y]
    anchors = [index for index, row in enumerate(body) if _is_operation_anchor(row.words)]
    near_by_anchor = {index: _near_libelle_index(body, index) for index in anchors}
    parsed: list[BnpParsedRow] = []
    index = start_index
    for anchor_pos, anchor_index in enumerate(anchors):
        row = body[anchor_index]
        op_date_words = [
            word for word in row.words if word.x0 < DATE_LEFT and DATE_TOKEN.match(word.text)
        ]
        amount, amount_warnings = _row_amount(row.words)
        value_words = [
            word.text
            for word in row.words
            if VAL_MIN < word.x0 < VAL_MAX and DATE_TOKEN.match(word.text)
        ]
        nature_parts = _owned_description_parts(body, anchors, near_by_anchor, anchor_pos)
        transaction_date = _parse_date_token(op_date_words[0].text, default_year)
        booking_date = _parse_date_token(value_words[0], default_year) if value_words else None
        description = " ".join(part for part in nature_parts if part).strip() or None
        warnings = list(amount_warnings)
        if transaction_date is None:
            warnings.append("Could not parse transaction date")
        if not description:
            warnings.append("Missing description")
        valid = transaction_date is not None and description is not None and amount is not None
        if amount is None and "Missing debit/credit amount" not in warnings:
            warnings.append("Missing debit/credit amount")
        parsed.append(
            BnpParsedRow(
                source_row_number=index,
                source_page=page_number,
                source_snippet=_snippet([op_date_words[0].text, description or "", str(amount)]),
                transaction_date=transaction_date,
                booking_date=booking_date,
                description_original=description,
                amount=amount,
                warnings=warnings,
                valid=valid,
            )
        )
        index += 1
    return parsed, index


def _amount_from_words(words: list, *, debitor: bool) -> Decimal | None:
    amount = _amount_from_column_words(words)
    if amount is None:
        return None
    if debitor:
        return -amount
    return amount


def _balance_amount_from_neighbors(
    neighbors: list, *, debitor: bool, creditor: bool
) -> Decimal | None:
    for neighbor in neighbors:
        if _is_operation_anchor(neighbor.words) or _is_non_transaction_block(neighbor.words):
            continue
        column_words = [
            word for word in neighbor.words if DEB_MIN < word.x0 < DEB_MAX or word.x0 > CRED_MIN
        ]
        amount = _amount_from_words(column_words, debitor=debitor and not creditor)
        if amount is not None:
            return amount
    return None


def _date_from_full_match(match: re.Match[str]) -> date:
    return date(int(match.group(3)), int(match.group(2)), int(match.group(1)))


def _solde_as_of_from_text(texts: str) -> date | None:
    match = SOLDE_AS_OF.search(texts)
    if match is None:
        return None
    return _date_from_full_match(match)


def _balance_from_solde_line(page: pymupdf.Page) -> tuple[Decimal | None, date | None]:
    clustered = cluster_rows(words_from_page(page))
    for index, row in enumerate(clustered):
        texts = " ".join(word.text for word in row.words)
        upper = texts.upper()
        if "SOLDE" not in upper:
            continue
        as_of = _solde_as_of_from_text(texts)
        debitor = "DEBIT" in upper or "DEBITEUR" in upper
        creditor = "CREDIT" in upper or "CREDITEUR" in upper
        amount = _amount_from_words(row.words, debitor=debitor and not creditor)
        if amount is not None:
            return amount, as_of
        neighbors: list = []
        if index > 0:
            neighbors.append(clustered[index - 1])
        if index + 1 < len(clustered):
            neighbors.append(clustered[index + 1])
        amount = _balance_amount_from_neighbors(
            neighbors, debitor=debitor, creditor=creditor
        )
        if amount is not None:
            return amount, as_of
        if as_of is not None:
            return None, as_of
    return None, None


def parse_bnp_statement(pages: list[pymupdf.Page]) -> BnpParseResult:
    default_year = infer_default_year(pages)
    all_rows: list[BnpParsedRow] = []
    row_index = 1
    for page_number, page in enumerate(pages, start=1):
        page_rows, row_index = _parse_transactions_on_page(
            page, page_number, default_year, row_index
        )
        all_rows.extend(page_rows)
    movements_total = sum(
        (row.amount for row in all_rows if row.amount is not None), Decimal("0.00")
    )
    opening, opening_as_of = _balance_from_solde_line(pages[0]) if pages else (None, None)
    closing, closing_as_of = _balance_from_solde_line(pages[-1]) if pages else (None, None)
    recon_warnings: list[str] = []
    balances_reconcile: bool | None = None
    if opening is not None and closing is not None:
        expected = opening + movements_total
        balances_reconcile = expected == closing
        if not balances_reconcile:
            recon_warnings.append(
                "Opening balance plus movements does not equal closing balance on the statement"
            )
    elif opening is None or closing is None:
        recon_warnings.append("Statement balances were not fully detected for reconciliation")
    parse_warnings: list[str] = []
    if not all_rows:
        parse_warnings.append("No transaction rows were parsed from this PDF layout")
    return BnpParseResult(
        rows=all_rows,
        reconciliation=ReconciliationSummary(
            opening_balance=opening,
            closing_balance=closing,
            movements_total=movements_total,
            balances_reconcile=balances_reconcile,
            warnings=recon_warnings,
            opening_as_of=opening_as_of,
            closing_as_of=closing_as_of,
        ),
        default_year=default_year,
        parse_warnings=parse_warnings,
    )