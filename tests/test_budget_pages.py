from datetime import date, timedelta
from decimal import Decimal

from helpers import add_tx, make_category, make_wallet
from sqlalchemy import select

from models.budget import Budget
from services import ledger


def budget_data(category, amount="100", start=None, end=None):
    month_start, month_end = ledger.month_bounds()
    return {"category_id": str(category.id), "amount": amount,
            "start_date": (start or month_start).isoformat(),
            "end_date": (end or month_end).isoformat()}


async def test_empty_states(db_client, db_session):
    page = await db_client.get("/budgets")
    assert "Нет категорий расходов" in page.text
    await make_category(db_client, db_session, "Продукты")
    page = await db_client.get("/budgets")
    assert "Действующих бюджетов нет" in page.text


async def test_new_form_defaults_to_current_month(db_client):
    start, end = ledger.month_bounds()
    page = await db_client.get("/budgets/new")
    assert f'value="{start.isoformat()}"' in page.text
    assert f'value="{end.isoformat()}"' in page.text


async def test_create_and_progress(db_client, db_session):
    wallet = await make_wallet(db_client, db_session)
    food = await make_category(db_client, db_session, "Продукты")
    response = await db_client.post("/budgets/new", data=budget_data(food, "200"))
    assert response.status_code == 303
    await add_tx(db_client, wallet, food, "150")
    page = await db_client.get("/budgets")
    assert "Бюджет создан" in page.text
    assert "75%" in page.text
    assert 'style="width: 75%"' in page.text
    assert "Осталось" in page.text
    assert "Превышен" not in page.text


async def test_exceeded_budget(db_client, db_session):
    wallet = await make_wallet(db_client, db_session)
    food = await make_category(db_client, db_session, "Продукты")
    await db_client.post("/budgets/new", data=budget_data(food, "100"))
    await add_tx(db_client, wallet, food, "130")
    page = await db_client.get("/budgets")
    assert "Превышен" in page.text
    assert "130%" in page.text
    assert 'style="width: 100%"' in page.text
    assert "bg-danger" in page.text
    assert "Перерасход" in page.text


async def test_validation_and_income_category(db_client, db_session):
    salary = await make_category(db_client, db_session, "Зарплата", "income")
    bad = await db_client.post("/budgets/new", data={"category_id": "", "amount": "0",
                                                     "start_date": "2026-12-31",
                                                     "end_date": "2026-12-01"})
    assert bad.status_code == 422
    assert "Дата окончания раньше даты начала" in bad.text
    income = await db_client.post("/budgets/new", data=budget_data(salary))
    assert income.status_code == 422
    assert "только для категории расходов" in income.text


async def test_edit_and_delete(db_client, db_session):
    food = await make_category(db_client, db_session, "Продукты")
    await db_client.post("/budgets/new", data=budget_data(food, "100"))
    budget = (await db_session.scalars(select(Budget))).one()
    response = await db_client.post(f"/budgets/{budget.id}/edit", data=budget_data(food, "250"))
    assert response.status_code == 303
    await db_session.refresh(budget)
    assert budget.amount == Decimal(250)
    deleted = await db_client.post(f"/budgets/{budget.id}/delete", headers={"HX-Request": "true"})
    assert deleted.headers["HX-Redirect"] == "/budgets"
    assert (await db_session.scalars(select(Budget))).all() == []


async def test_past_budget_listed_separately(db_client, db_session):
    food = await make_category(db_client, db_session, "Продукты")
    old_end = date.today().replace(day=1) - timedelta(days=1)
    await db_client.post("/budgets/new",
                         data=budget_data(food, start=old_end.replace(day=1), end=old_end))
    page = await db_client.get("/budgets")
    assert "Действующих бюджетов нет" in page.text
    assert "Прошедшие и будущие" in page.text


async def test_other_user_isolated(db_client, other_client, db_session):
    food = await make_category(db_client, db_session, "Продукты")
    await db_client.post("/budgets/new", data=budget_data(food))
    budget = (await db_session.scalars(select(Budget))).one()
    assert "Продукты" not in (await other_client.get("/budgets")).text.split("Действующие")[1]
    assert (await other_client.get(f"/budgets/{budget.id}/edit")).status_code == 404
    assert (await other_client.post(f"/budgets/{budget.id}/delete")).status_code == 404
