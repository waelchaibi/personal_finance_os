"""Strip BNP operation metadata so merchant matching can use the remaining text."""

from __future__ import annotations

import re

from app.services.categorization.normalize import generic_merchant

_PREFIX = re.compile(
    r"^(?:\*?commissions?|\*?interets?|facture(?:\(s\))?|carte|cb|prlv|prelevement|"
    r"vir(?:ement)?|retrait|cheque|paiement|cotisation|echeance|remise|avoir)\b",
    re.IGNORECASE,
)
_PACKED_DU = re.compile(r"\bdu\s+\d{6}\b", re.IGNORECASE)
_LONG_REF = re.compile(r"\b(?:ref|id|rum)?\s*[a-z0-9]*\d{6,}[a-z0-9]*\b", re.IGNORECASE)
_MASKED = re.compile(r"[x*]{4,}", re.IGNORECASE)
_TRAILING_META = re.compile(
    r"\b(?:fra|nld|bel|deu|esp|ita|lux|che|gbr|usa|paris|france)\b$",
    re.IGNORECASE,
)
_FACTURE = re.compile(r"\bfacture\b", re.IGNORECASE)


def looks_mixed_bnp_description(description: str) -> bool:
    """True when a stored libellé still contains more than one operation."""
    if len(_PACKED_DU.findall(description)) >= 2:
        return True
    if len(_FACTURE.findall(description)) >= 2:
        return True
    return False


def normalize_bnp_merchant(description: str) -> str | None:
    working = description.strip()
    previous = None
    while working != previous:
        previous = working
        working = _PREFIX.sub(" ", working).strip()
        working = _PACKED_DU.sub(" ", working).strip()
        working = _MASKED.sub(" ", working).strip()
        working = _LONG_REF.sub(" ", working).strip()
    merchant = generic_merchant(working)
    if merchant is None:
        return None
    previous = None
    while merchant != previous:
        previous = merchant
        merchant = _TRAILING_META.sub("", merchant).strip()
    return merchant or None
