from decimal import Decimal

import pytest

from views.budgets import BudgetRow


@pytest.mark.parametrize("spent,percent,color", [
    ("200", 50, "success"),
    ("320", 80, "warning"),
    ("400", 100, "warning"),
    ("610", 153, "danger"),
])
def test_budget_row(spent, percent, color):
    row = BudgetRow("Fun", "#a855f7", Decimal(spent), Decimal("400"))
    assert row.percent == percent
    assert row.bar_color == color
    assert row.bar_width == min(percent, 100)


def test_remaining_and_over():
    row = BudgetRow("Fun", "#a855f7", Decimal("610"), Decimal("400"))
    assert row.remaining == Decimal("-210")
    assert row.is_over
