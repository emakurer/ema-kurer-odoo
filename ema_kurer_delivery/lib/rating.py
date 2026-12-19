"""Checkout rating rules shared by the Odoo carrier and the unit tests."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from .coverage import is_denmark, is_evening_postcode, normalize_postcode
from .cutoff import checkout_label, delivery_sentence
from .payload import MAX_WEIGHT_KG, weight_is_allowed
from .price import parse_price_dkk


def rate_destination(
    *,
    country: object,
    postcode: object,
    price: object,
    cutoff: object,
    now: datetime,
    weight_kg: object = None,
    currency: object = "DKK",
    lang: str = "da",
) -> dict[str, Any]:
    """Return an Odoo-style rate dict without talking to the EMA API.

    The customer API has no quote endpoint. The merchant sets the DKK price.
    """
    parsed_price = parse_price_dkk(price)
    if parsed_price is None:
        return _fail(_message(lang, "invalid_price"))

    currency_code = str(currency or "DKK").strip().upper() or "DKK"
    if currency_code != "DKK":
        return _fail(_message(lang, "currency"))

    if not is_denmark(country):
        return _fail(_message(lang, "not_denmark"))

    if normalize_postcode(postcode) is None:
        return _fail(_message(lang, "invalid_postcode"))

    if not is_evening_postcode(country, postcode):
        return _fail(_message(lang, "outside_zealand"))

    if not weight_is_allowed(weight_kg):
        return _fail(_message(lang, "weight", max_kg=MAX_WEIGHT_KG))

    description = f"{checkout_label(cutoff, now, lang=lang)}. {delivery_sentence(cutoff, now, lang=lang)}"
    return {
        "success": True,
        "price": float(parsed_price),
        "error_message": False,
        "warning_message": description,
        "carrier_price": float(parsed_price),
    }


def _fail(message: str) -> dict[str, Any]:
    return {
        "success": False,
        "price": 0.0,
        "error_message": message,
        "warning_message": False,
    }


def _message(lang: str, key: str, max_kg: Optional[float] = None) -> str:
    danish = not str(lang or "da").lower().startswith("en")
    kg = 11 if max_kg is None else max_kg
    messages = {
        "invalid_price": (
            "EMA Kurer-prisen mangler eller er ugyldig.",
            "The EMA Kurer price is missing or invalid.",
        ),
        "currency": (
            "EMA Kurer tilbydes kun i DKK.",
            "EMA Kurer is only offered in DKK.",
        ),
        "not_denmark": (
            "EMA Kurer leverer kun i Danmark.",
            "EMA Kurer only delivers in Denmark.",
        ),
        "invalid_postcode": (
            "Postnummeret skal være 4 danske cifre.",
            "The postcode must be four Danish digits.",
        ),
        "outside_zealand": (
            "EMA Kurer aftenlevering dækker kun Sjælland (ikke Bornholm, øer uden bro, Lolland-Falster, Fyn eller Jylland).",
            "EMA Kurer evening delivery covers Zealand only (not Bornholm, ferry islands, Lolland-Falster, Funen or Jutland).",
        ),
        "weight": (
            f"EMA Kurer tager kun tørre pakker på højst {kg:.0f} kg.",
            f"EMA Kurer accepts dry parcels of at most {kg:.0f} kg.",
        ),
    }
    da, en = messages[key]
    return da if danish else en
