from app.ingestion.banks.bnp_paribas.adapter import BnpParibasPdfAdapter
from app.ingestion.generic_csv import GenericCsvAdapter
from app.ingestion.pdf.extract import ExtractedPdf


def csv_adapters() -> list[GenericCsvAdapter]:
    return [GenericCsvAdapter()]


def pdf_adapters() -> list[BnpParibasPdfAdapter]:
    return [BnpParibasPdfAdapter()]


def select_csv_adapter(
    *, filename: str, content_type: str, payload: bytes
) -> GenericCsvAdapter | None:
    for adapter in csv_adapters():
        detection = adapter.supports(filename=filename, content_type=content_type, payload=payload)
        if detection.supported:
            return adapter
    return None


def select_pdf_adapter(extraction: ExtractedPdf) -> BnpParibasPdfAdapter | None:
    for adapter in pdf_adapters():
        detection = adapter.supports(extraction.pages)
        if detection.supported:
            return adapter
    return None