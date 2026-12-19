"""Shipping price entered by the merchant, in DKK."""

from __future__ import annotations

import re
from typing import Optional

DEFAULT_PRICE_DKK = 49.0
_PRICE_CLEAN_RE = re.compile(r"kr\.?|dkk", re.IGNORECASE)


def parse_price_dkk(raw: object) -> Optional[str]:
    """Parse a shop-entered price to a two-decimal string, or None when invalid."""
    if raw is None or isinstance(raw, bool):
        return None
    if not isinstance(raw, (str, int, float)):
        return None
    value = str(raw).strip()
    if not value:
        return None
    value = _PRICE_CLEAN_RE.sub("", value)
    value = re.sub(r"\s+", "", value).replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d+)?", value):
        return None
    number = float(value)
    if number < 0:
        return None
    return f"{number:.2f}"
