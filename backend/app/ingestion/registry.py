from app.ingestion.generic_csv import GenericCsvAdapter


def csv_adapters() -> list[GenericCsvAdapter]:
    return [GenericCsvAdapter()]


def select_csv_adapter(
    *, filename: str, content_type: str, payload: bytes
) -> GenericCsvAdapter | None:
    for adapter in csv_adapters():
        detection = adapter.supports(filename=filename, content_type=content_type, payload=payload)
        if detection.supported:
            return adapter
    return None
