from __future__ import annotations

import re
import unicodedata

_NON_MERCHANT = re.compile(r"[^a-z0-9&+]+")
_SPACE = re.compile(r"\s+")


def clean_description(value: str) -> str:
    folded = unicodedata.normalize("NFKC", value).casefold()
    return _SPACE.sub(" ", folded).strip()


def generic_merchant(description: str) -> str | None:
    cleaned = clean_description(description)
    merchant = _NON_MERCHANT.sub(" ", cleaned.replace("&", " & "))
    merchant = _SPACE.sub(" ", merchant).strip()
    return merchant or None


def merchant_is_safe(merchant: str | None, *, max_length: int = 200) -> bool:
    return merchant is None or len(merchant) <= max_length
