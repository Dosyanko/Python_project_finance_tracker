from dataclasses import dataclass
from decimal import Decimal

from app.views.formatting import percent_of


@dataclass(frozen=True)
class BudgetRow:
    category: str
    cat_color: str
    spent: Decimal
    limit: Decimal
    budget_id: int = 0

    @property
    def percent(self) -> int:
        return percent_of(self.spent, self.limit)

    @property
    def bar_width(self) -> int:
        return min(self.percent, 100)

    @property
    def bar_color(self) -> str:
        if self.percent > 100:
            return "danger"
        if self.percent >= 80:
            return "warning"
        return "success"

    @property
    def remaining(self) -> Decimal:
        return self.limit - self.spent

    @property
    def is_over(self) -> bool:
        return self.spent > self.limit
