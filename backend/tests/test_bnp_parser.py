from decimal import Decimal

from app.ingestion.banks.bnp_paribas.parser import parse_bnp_statement
from app.ingestion.pdf.extract import open_pdf_document
from tests.fixtures.pdf.synthetic_bnp_builder import (
    build_description_line_above_date_pdf,
    build_far_wrapped_description_pdf,
    build_known_totals_pdf,
    build_neighbour_libelle_pdf,
    build_page_tail_after_last_movement_pdf,
    build_solde_before_movement_pdf,
    build_split_thousand_credit_pdf,
)


def test_synthetic_bnp_fixture_parses_totals() -> None:
    doc = open_pdf_document(build_known_totals_pdf())
    try:
        result = parse_bnp_statement([doc[0]])
    finally:
        doc.close()
    assert len(result.rows) == 2
    amounts = sorted(row.amount for row in result.rows if row.amount is not None)
    assert amounts == [Decimal("-3.50"), Decimal("120.00")]
    assert result.reconciliation.movements_total == Decimal("116.50")
    assert all(row.source_page == 1 for row in result.rows)


def test_description_line_above_date_row_is_captured() -> None:
    doc = open_pdf_document(build_description_line_above_date_pdf())
    try:
        result = parse_bnp_statement([doc[0]])
    finally:
        doc.close()
    assert len(result.rows) == 1
    assert result.rows[0].valid
    assert result.rows[0].description_original == "SYNTHETIC LIBELLE ABOVE DATE"
    assert result.rows[0].amount == Decimal("-9.99")


def test_far_wrapped_description_is_captured() -> None:
    doc = open_pdf_document(build_far_wrapped_description_pdf())
    try:
        result = parse_bnp_statement([doc[0]])
    finally:
        doc.close()
    assert len(result.rows) == 1
    assert result.rows[0].valid
    assert "SYNTHETIC WRAPPED" in (result.rows[0].description_original or "")


def test_split_thousand_group_in_credit_column_reconciles() -> None:
    doc = open_pdf_document(build_split_thousand_credit_pdf())
    try:
        result = parse_bnp_statement([doc[0], doc[1]])
    finally:
        doc.close()
    assert len(result.rows) == 1
    assert result.rows[0].amount == Decimal("1234.56")
    assert result.reconciliation.opening_balance == Decimal("-10.00")
    assert result.reconciliation.closing_balance == Decimal("1224.56")
    assert result.reconciliation.balances_reconcile is True


def test_opening_balance_not_taken_from_first_movement_line() -> None:
    doc = open_pdf_document(build_solde_before_movement_pdf())
    try:
        result = parse_bnp_statement([doc[0]])
    finally:
        doc.close()
    assert result.reconciliation.opening_balance is None
    assert len(result.rows) == 1
    assert result.rows[0].amount == Decimal("-4.00")


def test_neighbour_libelle_descriptions_stay_exclusive() -> None:
    doc = open_pdf_document(build_neighbour_libelle_pdf())
    try:
        result = parse_bnp_statement([doc[0]])
    finally:
        doc.close()
    assert len(result.rows) == 2
    first = result.rows[0].description_original or ""
    second = result.rows[1].description_original or ""
    assert "SYNTHMARKET" in first
    assert "SYNTHCAFE" not in first
    assert "SYNTHCAFE" in second
    assert "SYNTHMARKET" not in second
    assert result.rows[0].amount == Decimal("-9.99")
    assert result.rows[1].amount == Decimal("-4.50")


def test_page_tail_is_not_appended_to_last_near_libelle_movement() -> None:
    doc = open_pdf_document(build_page_tail_after_last_movement_pdf())
    try:
        result = parse_bnp_statement([doc[0]])
    finally:
        doc.close()
    assert len(result.rows) == 1
    description = result.rows[0].description_original or ""
    assert "SYNTHMARKET" in description
    assert "PAGE TAIL" not in description