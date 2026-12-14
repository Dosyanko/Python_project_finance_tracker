from helpers import add_tx, make_category, make_wallet

from services import ledger


async def test_empty_dashboard(db_client):
    page = await db_client.get("/")
    assert "Кошельков пока нет" in page.text
    assert "Пока нет операций" in page.text
    assert "Нет активных бюджетов" in page.text


async def test_dashboard_numbers(db_client, db_session):
    wallet = await make_wallet(db_client, db_session, balance="1000")
    await make_wallet(db_client, db_session, name="Доллары", balance="50")
    await db_client.post(f"/wallets/{wallet.id + 1}/edit",
                         data={"name": "Доллары", "currency": "USD"})
    food = await make_category(db_client, db_session, "Продукты")
    salary = await make_category(db_client, db_session, "Зарплата", "income")
    await add_tx(db_client, wallet, salary, "300", "income", description="аванс")
    await add_tx(db_client, wallet, food, "120", description="магазин")
    start, end = ledger.month_bounds()
    await db_client.post("/budgets/new", data={"category_id": str(food.id), "amount": "100",
                                               "start_date": start.isoformat(),
                                               "end_date": end.isoformat()})
    page = (await db_client.get("/")).text
    assert "1\xa0180,00" in page
    assert "50,00" in page and "$" in page
    assert "300,00" in page and "120,00" in page
    assert "Превышено: 1" in page
    assert "магазин" in page and "аванс" in page
    assert "Превышен" in page
