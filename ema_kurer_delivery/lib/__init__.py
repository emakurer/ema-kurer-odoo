"""Pure Python helpers for the EMA Kurer Odoo delivery module.

These modules do not import Odoo, so unit tests can run without a database.
"""

from .api_client import EmaApiClient, EmaApiError, ema_base_url, redact_secret
from .coverage import is_denmark, is_evening_postcode, is_sjaelland, normalize_postcode
from .cutoff import (
    DEFAULT_CUTOFF,
    TIMEZONE,
    checkout_label,
    delivery_sentence,
    is_before_cutoff,
    normalize_cutoff,
)
from .payload import MAX_WEIGHT_KG, SERVICE_TYPE, SOURCE, build_parcel_payload
from .price import DEFAULT_PRICE_DKK, parse_price_dkk
from .rating import rate_destination

__all__ = [
    "DEFAULT_CUTOFF",
    "DEFAULT_PRICE_DKK",
    "EmaApiClient",
    "EmaApiError",
    "MAX_WEIGHT_KG",
    "SERVICE_TYPE",
    "SOURCE",
    "TIMEZONE",
    "build_parcel_payload",
    "checkout_label",
    "delivery_sentence",
    "ema_base_url",
    "is_before_cutoff",
    "is_denmark",
    "is_evening_postcode",
    "is_sjaelland",
    "normalize_cutoff",
    "normalize_postcode",
    "parse_price_dkk",
    "rate_destination",
    "redact_secret",
]
