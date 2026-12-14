from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from core.templates import templates
from core.web_auth import Db, OptionalUser
from services import ledger
from views.dashboard import KpiCard
from views.formatting import money, month_label

router = APIRouter(include_in_schema=False)


def balance_card(balances: list[tuple[str, object]]) -> KpiCard:
    if not balances:
        return KpiCard("Баланс", money(0), "Кошельков пока нет",
                       link_url="/wallets/new", link_label="Добавить кошелёк →")
    main_currency, main_total = balances[0]
    others = ", ".join(money(total, currency) for currency, total in balances[1:])
    return KpiCard("Баланс", money(main_total, main_currency), others or "По всем кошелькам",
                   link_url="/wallets", link_label="Кошельки →")


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, user: OptionalUser, db: Db):
    if user is None:
        return templates.TemplateResponse(request=request, name="home/index.html")
    user_id = user.id
    start, end = ledger.month_bounds()
    income, expenses = await ledger.period_totals(db, user_id, start, end)
    budgets = await ledger.budget_cards(db, user_id, active_only=True)
    exceeded = sum(1 for b in budgets if b.is_over)
    month = month_label(date.today())
    kpis = [
        balance_card(await ledger.balances_by_currency(db, user_id)),
        KpiCard("Доходы за месяц", money(income), month),
        KpiCard("Расходы за месяц", money(expenses), month),
        KpiCard("Активные бюджеты", str(len(budgets)),
                f"Превышено: {exceeded}" if exceeded else "Всё в пределах лимитов",
                link_url="/budgets", link_label="Бюджеты →"),
    ]
    context = {
        "kpis": kpis,
        "recent": await ledger.recent_transactions(db, user_id),
        "budgets": sorted(budgets, key=lambda b: b.percent, reverse=True),
    }
    return templates.TemplateResponse(request=request, name="dashboard/index.html", context=context)
