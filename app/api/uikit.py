from decimal import Decimal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.core.config import settings
from app.core.templates import templates
from app.views.budgets import BudgetRow
from app.views.dashboard import KpiCard
from app.views.formatting import money

router = APIRouter(include_in_schema=False)


@router.get("/ui-kit", response_class=HTMLResponse)
async def ui_kit(request: Request):
    if not settings.is_development:
        raise HTTPException(404)
    rows = [
        BudgetRow("Groceries", "#22c55e", Decimal("230.50"), Decimal(500)),
        BudgetRow("Transport", "#f59e0b", Decimal("350.00"), Decimal(400)),
        BudgetRow("Fun", "#a855f7", Decimal("610.00"), Decimal(400)),
    ]
    kpis = [
        KpiCard("Общий баланс", money(Decimal("16864.70")), "По всем счетам"),
        KpiCard("Доходы", money(Decimal(5250)), "Декабрь 2026"),
        KpiCard("Расходы", money(Decimal("3847.32")), "Декабрь 2026"),
        KpiCard("Без категории", "15",
                link_url="/transactions?category=none", link_label="Разобрать →"),
    ]
    amounts = [Decimal(4500), Decimal("-87.42"), Decimal(0)]
    context = {"rows": rows, "kpis": kpis, "amounts": amounts}
    return templates.TemplateResponse(request=request, name="ui_kit.html", context=context)
