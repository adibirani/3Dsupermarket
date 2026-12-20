from datetime import date

import pytest

from app.calendars import add_calendar_months, to_gregorian, validate_product_date_range


def test_jalali_dates_and_months():
    assert to_gregorian("1403-01-01", "JALALI") == date(2024, 3, 20)
    assert to_gregorian("1403-12-30", "JALALI") == date(2025, 3, 20)
    assert to_gregorian("1404-01-01", "JALALI") == date(2025, 3, 21)
    with pytest.raises(ValueError):
        to_gregorian("1404-12-30", "JALALI")
    assert add_calendar_months("1403-06-31", 1, "JALALI") == "1403-07-30"
    assert add_calendar_months("1403-12-30", 12, "JALALI") == "1404-12-29"
    assert add_calendar_months("2024-02-29", 24, "GREGORIAN") == "2026-02-28"


@pytest.mark.parametrize("value,calendar", [
    ("1403-12-30", "JALALI"), ("1404-12-29", "JALALI"),
    ("1403-01-31", "JALALI"), ("2024-02-29", "GREGORIAN"),
])
def test_valid_dates(value, calendar):
    assert isinstance(to_gregorian(value, calendar), date)


@pytest.mark.parametrize("value,calendar", [
    ("1404-12-30", "JALALI"), ("1403-07-31", "JALALI"),
    ("2023-02-29", "GREGORIAN"), ("2024-04-31", "GREGORIAN"),
    ("2024-13-01", "GREGORIAN"), ("2024-2-01", "GREGORIAN"),
])
def test_invalid_dates(value, calendar):
    with pytest.raises(ValueError):
        to_gregorian(value, calendar)


@pytest.mark.parametrize("value,months,calendar,expected", [
    ("1403-12-30", 1, "JALALI", "1404-01-30"),
    ("1402-11-30", 1, "JALALI", "1402-12-29"),
    ("2023-12-31", 2, "GREGORIAN", "2024-02-29"),
    ("2024-01-31", 1, "GREGORIAN", "2024-02-29"),
])
def test_month_addition(value, months, calendar, expected):
    assert add_calendar_months(value, months, calendar) == expected


@pytest.mark.parametrize("value,calendar", [
    ("1403-12-30", "GREGORIAN"), ("2026-01-15", "JALALI"),
    ("1800-01-01", "GREGORIAN"),
])
def test_implausible_product_dates(value, calendar):
    with pytest.raises(ValueError):
        validate_product_date_range(value, calendar)


@pytest.mark.parametrize("value,calendar", [
    ("1403-12-30", "JALALI"), ("2026-01-15", "GREGORIAN"),
])
def test_plausible_product_dates(value, calendar):
    validate_product_date_range(value, calendar)
