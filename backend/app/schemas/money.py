from decimal import Decimal
from typing import Annotated

from pydantic import PlainSerializer

from app.core.money import money_to_string

MoneyStr = Annotated[
    Decimal,
    PlainSerializer(money_to_string, return_type=str, when_used="json"),
]
