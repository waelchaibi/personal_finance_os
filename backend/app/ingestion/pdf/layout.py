from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import pymupdf

DATE_LEFT = 55.0
NATURE_MIN = 55.0
NATURE_MAX = 280.0
VAL_MIN = 280.0
VAL_MAX = 380.0
DEB_MIN = 400.0
DEB_MAX = 500.0
CRED_MIN = 500.0


@dataclass(frozen=True)
class Word:
    x0: float
    y0: float
    text: str


@dataclass(frozen=True)
class PositionedRow:
    y: float
    words: list[Word]


def words_from_page(page: pymupdf.Page) -> list[Word]:
    return [Word(x0=w[0], y0=w[1], text=w[4]) for w in page.get_text("words")]


def cluster_rows(words: list[Word]) -> list[PositionedRow]:
    buckets: dict[float, list[Word]] = defaultdict(list)
    for word in words:
        buckets[round(word.y0, 1)].append(word)
    return [
        PositionedRow(y=y, words=sorted(bucket, key=lambda item: item.x0))
        for y, bucket in sorted(buckets.items())
    ]


def column_bucket(x0: float) -> str:
    if x0 < DATE_LEFT:
        return "op_date"
    if x0 < NATURE_MAX:
        return "nature"
    if x0 < VAL_MAX:
        return "value_date"
    if x0 < DEB_MAX:
        return "debit"
    return "credit"