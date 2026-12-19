"""Zealand evening-delivery coverage.

Same postcode rules as ``distribution-os/packages/shared/src/zealand-coverage.ts``,
the Shopify carrier callback and the WooCommerce plugin.

Road-connected Sjælland, including Møn and Bogø.
Bornholm, Greenland, ferry islands without a bridge, Lolland-Falster, Fyn and
Jylland are excluded.
"""

from __future__ import annotations

import re
from typing import Optional

FERRY_ISLANDS = frozenset({4244, 4245, 4305, 4592})
_POSTCODE_RE = re.compile(r"^(\d{4})$")
_DK_PREFIX_RE = re.compile(r"^DK[-\s]?", re.IGNORECASE)


def normalize_postcode(raw: object) -> Optional[int]:
    """Return a four-digit Danish postcode, or None when the value is invalid."""
    if raw is None:
        return None
    text = str(raw).strip().upper()
    if not text:
        return None
    text = _DK_PREFIX_RE.sub("", text)
    text = re.sub(r"\s+", "", text)
    match = _POSTCODE_RE.match(text)
    if not match:
        return None
    return int(match.group(1), 10)


def is_denmark(country: object) -> bool:
    code = str(country or "").strip().upper()
    return code in {"DK", "DNK", "DENMARK", "DANMARK"}


def is_sjaelland(postcode: int) -> bool:
    if 3700 <= postcode <= 3799:
        return False
    if postcode in FERRY_ISLANDS:
        return False
    if 1000 <= postcode <= 3699:
        return True
    if 4000 <= postcode <= 4799:
        return True
    return False


def is_evening_postcode(country: object, postcode: object) -> bool:
    if not is_denmark(country):
        return False
    zip_code = normalize_postcode(postcode)
    return zip_code is not None and is_sjaelland(zip_code)
