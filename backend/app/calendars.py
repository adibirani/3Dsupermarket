"""Calendar-specific ISO-shaped dates. Conversions are transient."""
from calendar import monthrange
from datetime import date
import re

import jdatetime


def detect_product_calendar(value: str) -> str:
    """Infer a modern retail calendar from the year, rejecting ambiguous years."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    year = int(value[:4])
    if 1300 <= year <= 1600:
        calendar = "JALALI"
    elif 1900 <= year <= 2200:
        calendar = "GREGORIAN"
    else:
        raise ValueError("سال تاریخ خارج از محدوده پشتیبانی فروشگاه است.")
    parse_parts(value, calendar)
    return calendar


def validate_product_date_range(value: str, calendar: str) -> None:
    """Reject dates that suggest a different calendar from the product."""
    likely_calendar = detect_product_calendar(value)
    if likely_calendar != calendar:
        label = "شمسی" if likely_calendar == "JALALI" else "میلادی"
        raise ValueError(f"تاریخ احتمالاً {label} است و با تقویم محصول مطابقت ندارد.")


def parse_parts(value: str, calendar: str) -> tuple[int, int, int]:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    year, month, day = map(int, value.split("-"))
    if calendar == "JALALI":
        jdatetime.date(year, month, day)
    elif calendar == "GREGORIAN":
        date(year, month, day)
    else:
        raise ValueError("Unknown calendar")
    return year, month, day


def month_length(year: int, month: int, calendar: str) -> int:
    if calendar == "GREGORIAN":
        return monthrange(year, month)[1]
    if calendar != "JALALI" or not 1 <= month <= 12:
        raise ValueError("Invalid calendar or month")
    if month <= 6:
        return 31
    if month <= 11:
        return 30
    return 30 if jdatetime.date(year, 1, 1).isleap() else 29


def to_gregorian(value: str, calendar: str) -> date:
    parts = parse_parts(value, calendar)
    return jdatetime.date(*parts).togregorian() if calendar == "JALALI" else date(*parts)


def add_calendar_months(value: str, months: int, calendar: str) -> str:
    year, month, day = parse_parts(value, calendar)
    year, month = divmod(year * 12 + month - 1 + months, 12)
    month += 1
    day = min(day, month_length(year, month, calendar))
    result = f"{year:04d}-{month:02d}-{day:02d}"
    parse_parts(result, calendar)
    return result
