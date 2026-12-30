from typing import Literal

from pydantic import BaseModel, Field, model_validator


class CsvMapping(BaseModel):
    transaction_date: str
    booking_date: str | None = None
    description: str
    amount: str | None = None
    debit: str | None = None
    credit: str | None = None
    currency: str | None = None
    source_reference: str | None = None
    date_format: Literal["YYYY-MM-DD", "DD/MM/YYYY"]
    decimal_separator: Literal[".", ","]
    thousands_separator: Literal["", ".", ",", " "] = ""

    @model_validator(mode="after")
    def validate_amount_columns(self) -> "CsvMapping":
        signed = bool(self.amount)
        split = bool(self.debit or self.credit)
        if signed == split:
            raise ValueError("Map either a signed amount column or debit and credit columns")
        if split and not (self.debit and self.credit):
            raise ValueError("Debit and credit mappings must both be set")
        if self.decimal_separator == self.thousands_separator and self.thousands_separator:
            raise ValueError("Decimal and thousands separators must differ")
        return self

    def required_headers(self) -> list[str]:
        names = [self.transaction_date, self.description]
        for optional in (
            self.booking_date,
            self.amount,
            self.debit,
            self.credit,
            self.currency,
            self.source_reference,
        ):
            if optional:
                names.append(optional)
        return names


class CsvMappingRequest(CsvMapping):
    account_currency: str | None = Field(default=None, exclude=True)
