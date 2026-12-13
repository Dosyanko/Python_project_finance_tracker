from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from babel.dates import format_date
from babel.numbers import format_currency

DEFAULT_CURRENCY = "BYN"
DEFAULT_LOCALE = "ru_RU"


def money(amount, currency: str = DEFAULT_CURRENCY, locale_name: str = DEFAULT_LOCALE) -> str:
    return format_currency(amount, currency, locale=locale_name)


def signed_amount(amount: Decimal, tx_type: str) -> Decimal:
    return -amount if tx_type == "expense" else amount


def amount_class(signed: Decimal) -> str:
    return "text-success" if signed >= 0 else "text-danger"


def month_label(day: date, locale_name: str = DEFAULT_LOCALE) -> str:
    label = format_date(day, "LLLL yyyy", locale=locale_name)
    return label[0].upper() + label[1:]


def short_month_label(day: date, locale_name: str = DEFAULT_LOCALE) -> str:
    label = format_date(day, "LLL yy", locale=locale_name)
    return label[0].upper() + label[1:]


def date_ru(day: date) -> str:
    return day.strftime("%d.%m.%Y")


def percent_of(part: Decimal, total: Decimal) -> int:
    if total <= 0:
        return 0
    return int((Decimal(part) / Decimal(total) * 100).quantize(Decimal(1), ROUND_HALF_UP))
