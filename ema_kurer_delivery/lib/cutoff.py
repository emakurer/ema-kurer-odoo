"""Store cut-off in Europe/Copenhagen.

The comparison is strict: 15:00 itself is no longer before a 15:00 cut-off.
Webshop delivery is Monday–Friday. After cut-off, and on Saturday or Sunday,
the promised evening is the next weekday.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

DEFAULT_CUTOFF = "15:00"
TIMEZONE = "Europe/Copenhagen"
COPENHAGEN = ZoneInfo(TIMEZONE)

_WEEKDAY_DA = {
    0: "mandag",
    1: "tirsdag",
    2: "onsdag",
    3: "torsdag",
    4: "fredag",
}
_WEEKDAY_EN = {
    0: "Monday",
    1: "Tuesday",
    2: "Wednesday",
    3: "Thursday",
    4: "Friday",
}


def normalize_cutoff(raw: object) -> str:
    value = raw.strip() if isinstance(raw, str) else ""
    parts = value.split(":")
    if len(parts) != 2:
        return DEFAULT_CUTOFF
    try:
        hour = int(parts[0], 10)
        minute = int(parts[1], 10)
    except ValueError:
        return DEFAULT_CUTOFF
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return DEFAULT_CUTOFF
    if len(parts[1]) != 2:
        return DEFAULT_CUTOFF
    return f"{hour:02d}:{minute:02d}"


def copenhagen_now(now: Optional[datetime] = None) -> datetime:
    instant = now if now is not None else datetime.now(tz=COPENHAGEN)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=COPENHAGEN)
    return instant.astimezone(COPENHAGEN)


def is_weekday(now: datetime) -> bool:
    return copenhagen_now(now).weekday() <= 4


def is_before_cutoff(cutoff: object, now: datetime) -> bool:
    limit = normalize_cutoff(cutoff)
    hour, minute = (int(part) for part in limit.split(":"))
    local = copenhagen_now(now)
    return local.hour * 60 + local.minute < hour * 60 + minute


def delivery_day(cutoff: object, now: datetime) -> datetime:
    local = copenhagen_now(now)
    day = local.replace(hour=0, minute=0, second=0, microsecond=0)
    if is_weekday(day) and is_before_cutoff(cutoff, local):
        return day
    if is_weekday(day):
        day = day + timedelta(days=1)
    while day.weekday() > 4:
        day = day + timedelta(days=1)
    return day


def checkout_label(cutoff: object, now: datetime, lang: str = "da") -> str:
    local = copenhagen_now(now)
    promised = delivery_day(cutoff, now)
    if promised.date() == local.date():
        if lang.startswith("en"):
            return "EMA Kurer – evening delivery"
        return "EMA Kurer – levering i aften"
    if lang.startswith("en"):
        return f"EMA Kurer – delivery {_WEEKDAY_EN[promised.weekday()]} evening"
    return f"EMA Kurer – levering {_WEEKDAY_DA[promised.weekday()]} aften"


def delivery_sentence(cutoff: object, now: datetime, lang: str = "da") -> str:
    local = copenhagen_now(now)
    promised = delivery_day(cutoff, now)
    if promised.date() == local.date():
        if lang.startswith("en"):
            return "Evening delivery 18:15–22:30."
        return "Levering i aften kl. 18:15–22:30."
    if lang.startswith("en"):
        weekday = _WEEKDAY_EN[promised.weekday()]
        return f"Delivery {weekday} evening 18:15–22:30."
    weekday = _WEEKDAY_DA[promised.weekday()]
    return f"Levering {weekday} aften kl. 18:15–22:30."
