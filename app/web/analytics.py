from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from core.templates import templates
from core.web_auth import Db, WebUser
from schemas.web_forms import AnalyticsQuery
from services import ledger
from views import charts
from views.dashboard import KpiCard
from views.data_prep import fold_small_categories
from views.formatting import money
from views.http import is_htmx

router = APIRouter(prefix="/analytics", include_in_schema=False)
MAX_DAYS = 366


@dataclass(frozen=True)
class Preset:
    label: str
    date_from: date
    date_to: date


def presets(today: date) -> list[Preset]:
    month_start, _ = ledger.month_bounds(today)
    prev_end = month_start - timedelta(days=1)
    return [
        Preset("Этот месяц", month_start, today),
        Preset("Прошлый месяц", prev_end.replace(day=1), prev_end),
        Preset("30 дней", today - timedelta(days=29), today),
        Preset("90 дней", today - timedelta(days=89), today),
        Preset("Этот год", today.replace(month=1, day=1), today),
    ]


def resolve_period(query: AnalyticsQuery, today: date) -> tuple[date, date, str]:
    start = query.date_from or ledger.month_bounds(today)[0]
    end = query.date_to or today
    note = ""
    if start > end:
        start, end = end, start
        note = "Даты поменяны местами: начало было позже конца."
    if (end - start).days >= MAX_DAYS:
        start = end - timedelta(days=MAX_DAYS - 1)
        note = f"Период сокращён до {MAX_DAYS} дней."
    return start, end, note


def savings_rate(income: Decimal, expenses: Decimal) -> str:
    if income <= 0:
        return "—"
    return f"{(income - expenses) / income * 100:.1f}%"


@router.get("", response_class=HTMLResponse)
async def analytics(request: Request, user: WebUser, db: Db,
                    query: Annotated[AnalyticsQuery, Query()]):
    today = date.today()
    start, end, note = resolve_period(query, today)
    income, expenses = await ledger.period_totals(db, user.id, start, end)
    by_category = await ledger.spending_by_category(db, user.id, start, end)
    total = float(by_category["total"].sum()) if not by_category.empty else 0.0
    rows = [
        {"category": r.category, "color": r.color, "total": r.total,
         "share": r.total / total * 100 if total else 0}
        for r in by_category.itertuples()
    ]
    context = {
        "date_from": start,
        "date_to": end,
        "note": note,
        "presets": presets(today),
        "kpis": [
            KpiCard("Доходы", money(income)),
            KpiCard("Расходы", money(expenses)),
            KpiCard("Итог", money(income - expenses)),
            KpiCard("Норма сбережений", savings_rate(income, expenses)),
        ],
        "daily_chart": charts.daily_income_vs_expenses(
            await ledger.daily_totals(db, user.id, start, end)),
        "donut_chart": charts.donut_by_category(fold_small_categories(by_category)),
        "category_rows": rows,
    }
    name = "partials/analytics_body.html" if is_htmx(request) else "analytics/index.html"
    return templates.TemplateResponse(request=request, name=name, context=context)
