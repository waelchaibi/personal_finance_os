from decimal import Decimal

from app.ingestion.banks.bnp_paribas.parser import parse_bnp_statement
from app.ingestion.pdf.extract import open_pdf_document
from tests.fixtures.pdf.synthetic_bnp_builder import build_known_totals_pdf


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