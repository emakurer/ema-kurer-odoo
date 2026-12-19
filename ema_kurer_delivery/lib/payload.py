"""Request body for POST /api/v1/parcels.

Field names match the live customer API and the Shopify/WooCommerce integrations.
``source`` is ``api_v1`` because the API stores only ``api_v1``, ``woocommerce``
or ``shopify``. Any other value is stored as ``api_v1``.
"""

from __future__ import annotations

from typing import Any, Optional

SERVICE_TYPE = "SAME_DAY_EVENING"
SOURCE = "api_v1"
MAX_WEIGHT_KG = 11.0


def _trim(value: object) -> str:
    return str(value or "").strip()


def build_parcel_payload(fields: dict[str, Any]) -> dict[str, Any]:
    """Build the JSON body. Empty optional fields are omitted."""
    payload: dict[str, Any] = {
        "orderReference": _trim(fields.get("orderReference")),
        "recipientName": _trim(fields.get("recipientName")),
        "deliveryAddress": _trim(fields.get("deliveryAddress")),
        "deliveryCity": _trim(fields.get("deliveryCity")),
        "deliveryPostal": _trim(fields.get("deliveryPostal")),
        "serviceType": SERVICE_TYPE,
        "source": SOURCE,
    }
    phone = _trim(fields.get("recipientPhone"))
    if phone:
        payload["recipientPhone"] = phone
    email = _trim(fields.get("recipientEmail"))
    if email:
        payload["recipientEmail"] = email
    company = _trim(fields.get("recipientCompany"))
    if company:
        payload["recipientCompany"] = company
    care_of = _trim(fields.get("careOf"))
    if care_of:
        payload["careOf"] = care_of
    address2 = _trim(fields.get("deliveryAddress2"))
    if address2:
        payload["deliveryAddress2"] = address2
    weight = _optional_weight(fields.get("weightKg"))
    if weight is not None:
        payload["weightKg"] = weight
    return payload


def payload_is_complete(payload: dict[str, Any]) -> bool:
    return bool(
        payload.get("orderReference")
        and payload.get("recipientName")
        and payload.get("deliveryAddress")
        and payload.get("deliveryPostal")
    )


def weight_is_allowed(weight_kg: object) -> bool:
    if weight_kg is None or weight_kg == "":
        return True
    try:
        weight = float(weight_kg)
    except (TypeError, ValueError):
        return False
    if weight <= 0:
        return True
    return weight <= MAX_WEIGHT_KG


def _optional_weight(raw: object) -> Optional[float]:
    if raw is None or raw == "":
        return None
    try:
        weight = float(raw)
    except (TypeError, ValueError):
        return None
    if weight <= 0 or weight > MAX_WEIGHT_KG:
        return None
    return round(weight, 3)
