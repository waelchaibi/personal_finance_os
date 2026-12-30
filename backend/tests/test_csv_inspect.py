from app.ingestion.csv.inspect import CsvInspectError, inspect_csv_bytes
from tests.import_helpers import fixture_bytes


def test_inspect_comma_csv() -> None:
    inspection = inspect_csv_bytes(fixture_bytes("known_signed.csv"))
    assert inspection.delimiter == ","
    assert inspection.headers == ["Date", "Description", "Amount", "Currency"]
    assert inspection.row_count == 3
    assert inspection.sample_rows[0][1] == "SYNTHETIC CSV SALARY"


def test_inspect_semicolon_csv() -> None:
    inspection = inspect_csv_bytes(fixture_bytes("known_debit_credit.csv"))
    assert inspection.delimiter == ";"
    assert inspection.headers[2] == "Debit"
    assert inspection.row_count == 3


def test_inspect_rejects_pdf_bytes() -> None:
    try:
        inspect_csv_bytes(b"%PDF-1.4 synthetic")
    except CsvInspectError as error:
        assert "PDF" in str(error)
    else:
        raise AssertionError("PDF bytes should be rejected")
