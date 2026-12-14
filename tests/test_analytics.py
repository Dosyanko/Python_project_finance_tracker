from datetime import date, timedelta

from helpers import add_tx, make_category, make_wallet


async def test_empty_period(db_client):
    page = await db_client.get("/analytics")
    assert page.status_code == 200
    assert "Нет данных за период" in page.text
    assert "За выбранный период расходов нет" in page.text


async def test_charts_and_totals(db_client, db_session):
    wallet = await make_wallet(db_client, db_session)
    food = await make_category(db_client, db_session, "Продукты")
    cafe = await make_category(db_client, db_session, "Кафе")
    salary = await make_category(db_client, db_session, "Зарплата", "income")
    today = date.today()
    await add_tx(db_client, wallet, salary, "500", "income", today)
    await add_tx(db_client, wallet, food, "75", day=today)
    await add_tx(db_client, wallet, cafe, "25", day=today)

    url = f"/analytics?date_from={today - timedelta(days=6)}&date_to={today}"
    page = await db_client.get(url)
    assert page.text.count("Plotly.newPlot") == 2
    assert "500,00" in page.text
    assert "100,00" in page.text
    assert "400,00" in page.text
    assert "80.0%" in page.text
    assert "75.0%" in page.text
    assert page.text.index("Продукты") < page.text.index("Кафе")


async def test_period_filters_data(db_client, db_session):
    wallet = await make_wallet(db_client, db_session)
    food = await make_category(db_client, db_session, "Продукты")
    old = date.today() - timedelta(days=40)
    await add_tx(db_client, wallet, food, "60", day=old)
    page = await db_client.get(f"/analytics?date_from={date.today()}&date_to={date.today()}")
    assert "За выбранный период расходов нет" in page.text
    page = await db_client.get(f"/analytics?date_from={old}&date_to={old}")
    assert "60,00" in page.text


async def test_htmx_returns_partial_and_swaps_dates(db_client):
    response = await db_client.get("/analytics?date_from=2026-12-10&date_to=2026-12-01",
                                   headers={"HX-Request": "true"})
    assert "<html" not in response.text
    assert "Даты поменяны местами" in response.text
    assert "01.12.2026 — 10.12.2026" in response.text


async def test_presets_and_long_period(db_client):
    page = await db_client.get("/analytics?date_from=2020-01-01&date_to=2026-12-01")
    assert "Период сокращён" in page.text
    assert "Этот месяц" in page.text and "Этот год" in page.text


async def test_other_user_data_not_counted(db_client, other_client, db_session):
    wallet = await make_wallet(db_client, db_session)
    food = await make_category(db_client, db_session, "Продукты")
    await add_tx(db_client, wallet, food, "75")
    page = await other_client.get("/analytics")
    assert "За выбранный период расходов нет" in page.text
