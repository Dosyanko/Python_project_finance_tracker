from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.core.dates import month_end, month_shift
from app.core.dependencies import Store
from app.core.templates import templates
from app.services import finance
from app.views import charts
from app.views.dashboard import KpiCard
from app.views.data_prep import fill_empty_months
from app.views.formatting import money, month_label

router = APIRouter(include_in_schema=False)


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, store: Store):
    today = date.today()
    month = today.replace(day=1)
    income, expenses = finance.period_totals(store, month, month_end(month))
    uncategorized = finance.uncategorized_count(store)
    kpis = [
        KpiCard("Общий баланс", money(finance.total_balance(store)),
                "По всем счетам"),
        KpiCard("Доходы за месяц", money(income), month_label(month)),
        KpiCard("Расходы за месяц", money(expenses), month_label(month)),
        KpiCard("Без категории", str(uncategorized),
                link_url="/transactions?category=none", link_label="Разобрать →"),
    ]
    start = month_shift(month, -5)
    monthly = fill_empty_months(finance.monthly_totals(store, start, today), 6, today)
    context = {
        "kpis": kpis,
        "bar_chart": charts.income_vs_expenses(monthly),
        "recent": finance.recent_transactions(store),
    }
    return templates.TemplateResponse(request=request, name="dashboard/index.html", context=context)
