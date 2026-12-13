from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.core.dates import month_shift
from app.core.dependencies import Store
from app.core.templates import templates
from app.services import finance
from app.views import charts
from app.views.dashboard import KpiCard
from app.views.data_prep import fill_empty_months, fold_small_categories
from app.views.formatting import money
from app.views.http import is_htmx

router = APIRouter(prefix="/reports", include_in_schema=False)
PERIOD_OPTIONS = [(3, "Последние 3 месяца"), (6, "Последние 6 месяцев"), (12, "Последние 12 месяцев")]


def savings_rate(income: Decimal, expenses: Decimal) -> str:
    if income <= 0:
        return "—"
    return f"{(income - expenses) / income * 100:.1f}%"


@router.get("", response_class=HTMLResponse)
async def report(request: Request, store: Store, months: int = 6):
    months = months if months in dict(PERIOD_OPTIONS) else 6
    today = date.today()
    start = month_shift(today.replace(day=1), -(months - 1))
    income, expenses = finance.period_totals(store, start, today)
    kpis = [
        KpiCard("Всего доходов", money(income)),
        KpiCard("Всего расходов", money(expenses)),
        KpiCard("Норма сбережений", savings_rate(income, expenses)),
    ]
    monthly = fill_empty_months(finance.monthly_totals(store, start, today), months, today)
    by_category = fold_small_categories(finance.spending_by_category(store, start, today))
    context = {
        "months": months,
        "period_options": PERIOD_OPTIONS,
        "kpis": kpis,
        "bar_chart": charts.income_vs_expenses(monthly),
        "donut_chart": charts.donut_by_category(by_category),
        "payees": finance.top_payees(store, start, today),
    }
    name = "partials/report_body.html" if is_htmx(request) else "reports/index.html"
    return templates.TemplateResponse(request=request, name=name, context=context)
