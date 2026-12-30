import csv
from io import StringIO

from app.ingestion.contracts import CsvInspection

ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
DELIMITERS = (",", ";", "\t")


class CsvInspectError(ValueError):
    pass


def decode_csv_bytes(payload: bytes) -> tuple[str, str]:
    if payload.startswith(b"%PDF"):
        raise CsvInspectError("PDF files are not supported in Phase 2")
    last_error: Exception | None = None
    for encoding in ENCODINGS:
        try:
            return payload.decode(encoding), encoding
        except UnicodeDecodeError as error:
            last_error = error
    raise CsvInspectError("CSV encoding could not be detected") from last_error


def detect_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:20])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="".join(DELIMITERS))
        if dialect.delimiter in DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass
    counts = {delimiter: sample.count(delimiter) for delimiter in DELIMITERS}
    delimiter, count = max(counts.items(), key=lambda item: item[1])
    if count == 0:
        raise CsvInspectError("CSV delimiter could not be detected")
    return delimiter


def parse_csv_rows(text: str, delimiter: str) -> list[list[str]]:
    reader = csv.reader(StringIO(text), delimiter=delimiter)
    rows = [[cell.strip() for cell in row] for row in reader]
    return [row for row in rows if any(cell for cell in row)]


def inspect_csv_bytes(
    payload: bytes, *, sample_size: int = 5, max_rows: int = 10_000
) -> CsvInspection:
    text, encoding = decode_csv_bytes(payload)
    if not text.strip():
        raise CsvInspectError("CSV file is empty")
    delimiter = detect_delimiter(text)
    rows = parse_csv_rows(text, delimiter)
    if not rows:
        raise CsvInspectError("CSV file has no rows")
    headers = rows[0]
    if not any(headers):
        raise CsvInspectError("CSV header row is empty")
    data_rows = rows[1:]
    if len(data_rows) > max_rows:
        raise CsvInspectError(f"CSV exceeds the {max_rows} row limit")
    return CsvInspection(
        encoding=encoding,
        delimiter=delimiter,
        headers=headers,
        sample_rows=data_rows[:sample_size],
        row_count=len(data_rows),
    )


def read_csv_table(
    payload: bytes, encoding: str, delimiter: str
) -> tuple[list[str], list[list[str]]]:
    text = payload.decode(encoding)
    rows = parse_csv_rows(text, delimiter)
    if not rows:
        raise CsvInspectError("CSV file has no rows")
    return rows[0], rows[1:]
