from datetime import date
from decimal import Decimal

from views.formatting import amount_class, date_ru, money, month_label, percent_of, signed_amount


def test_money_usd():
    assert money(Decimal("-1245.8"), "USD", "en_US") == "-$1,245.80"


def test_money_default_byn_has_two_decimals():
    assert "1\u00a0245,80" in money(Decimal("1245.8"))


def test_signed_amount():
    assert signed_amount(Decimal("10"), "expense") == Decimal("-10")
    assert signed_amount(Decimal("10"), "income") == Decimal("10")


def test_amount_class():
    assert amount_class(Decimal("-1")) == "text-danger"
    assert amount_class(Decimal("0")) == "text-success"


def test_month_label_capitalized():
    assert month_label(date(2026, 12, 1)) == "Декабрь 2026"


def test_date_ru():
    assert date_ru(date(2026, 3, 7)) == "07.03.2026"


def test_percent_of():
    assert percent_of(Decimal("50"), Decimal("200")) == 25
    assert percent_of(Decimal("50"), Decimal("0")) == 0
