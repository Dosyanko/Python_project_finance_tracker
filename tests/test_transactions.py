from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from models.category import Category
from models.transaction import Transaction
from models.wallet import Wallet


@pytest.fixture
async def setup(db_client, db_session):
    await db_client.post("/wallets/new", data={"name": "Карта", "currency": "BYN",
                                               "balance": "100"})
    await db_client.post("/categories/new", data={"name": "Продукты", "type": "expense"})
    await db_client.post("/categories/new", data={"name": "Кафе", "type": "expense"})
    await db_client.post("/categories/new", data={"name": "Зарплата", "type": "income"})
    wallet = (await db_session.scalars(select(Wallet))).one()
    cats = {c.name: c for c in (await db_session.scalars(select(Category))).all()}
    return wallet, cats


def tx_data(wallet, category, amount="10,50", kind="expense", day=None, description="кофе"):
    return {"wallet_id": str(wallet.id), "category_id": str(category.id),
            "transaction_type": kind, "amount": amount,
            "date": (day or date.today()).isoformat(), "description": description}


async def balance(db_session, wallet):
    await db_session.refresh(wallet)
    return wallet.balance


async def add_many(db_session, wallet, category, count):
    for i in range(count):
        db_session.add(Transaction(account_id=wallet.id, category_id=category.id,
                                   transaction_type="expense", amount=Decimal(1),
                                   description=f"покупка {i}",
                                   date=datetime(2026, 1, 1 + i % 28, 12, tzinfo=UTC)))
    await db_session.commit()


async def test_new_requires_wallet(db_client):
    response = await db_client.get("/transactions/new")
    assert response.headers["location"] == "/wallets/new"


async def test_create_updates_balance(db_client, db_session, setup):
    wallet, cats = setup
    response = await db_client.post("/transactions/new", data=tx_data(wallet, cats["Продукты"]))
    assert response.status_code == 303
    assert await balance(db_session, wallet) == Decimal("89.50")
    page = await db_client.get("/transactions")
    assert "Операция добавлена" in page.text
    assert "кофе" in page.text
    assert "10,50" in page.text


async def test_create_validation(db_client, setup):
    wallet, cats = setup
    data = tx_data(wallet, cats["Продукты"], amount="-5")
    data["date"] = ""
    response = await db_client.post("/transactions/new", data=data)
    assert response.status_code == 422
    assert "Должно быть больше 0" in response.text
    assert "Введите дату" in response.text


async def test_service_errors_shown_under_fields(db_client, db_session, setup):
    wallet, cats = setup
    too_much = await db_client.post("/transactions/new",
                                    data=tx_data(wallet, cats["Продукты"], amount="1000"))
    assert too_much.status_code == 422
    assert "Недостаточно средств" in too_much.text
    wrong_type = await db_client.post("/transactions/new",
                                      data=tx_data(wallet, cats["Зарплата"]))
    assert "не совпадает" in wrong_type.text
    assert await balance(db_session, wallet) == Decimal("100.00")


async def test_edit_recalculates_balance(db_client, db_session, setup):
    wallet, cats = setup
    await db_client.post("/transactions/new", data=tx_data(wallet, cats["Продукты"], "10"))
    tx = (await db_session.scalars(select(Transaction))).one()
    response = await db_client.post(f"/transactions/{tx.id}/edit",
                                    data=tx_data(wallet, cats["Кафе"], "25", description="обед"))
    assert response.status_code == 303
    await db_session.refresh(tx)
    assert (tx.amount, tx.category_id, tx.description) == (Decimal(25), cats["Кафе"].id, "обед")
    assert await balance(db_session, wallet) == Decimal("75.00")


async def test_delete_restores_balance(db_client, db_session, setup):
    wallet, cats = setup
    await db_client.post("/transactions/new", data=tx_data(wallet, cats["Продукты"], "40"))
    tx = (await db_session.scalars(select(Transaction))).one()
    response = await db_client.post(f"/transactions/{tx.id}/delete",
                                    headers={"HX-Request": "true"})
    assert response.headers["HX-Redirect"] == "/transactions"
    assert await balance(db_session, wallet) == Decimal("100.00")


async def test_change_category_inline(db_client, db_session, setup):
    wallet, cats = setup
    await db_client.post("/transactions/new", data=tx_data(wallet, cats["Продукты"]))
    tx = (await db_session.scalars(select(Transaction))).one()
    response = await db_client.post(f"/transactions/{tx.id}/category",
                                    data={"category_id": str(cats["Кафе"].id)},
                                    headers={"HX-Request": "true"})
    assert response.text.lstrip().startswith("<tr")
    await db_session.refresh(tx)
    assert tx.category_id == cats["Кафе"].id
    wrong = await db_client.post(f"/transactions/{tx.id}/category",
                                 data={"category_id": str(cats["Зарплата"].id)})
    assert "не совпадает" in wrong.text


async def test_search_filters_and_pagination(db_client, db_session, setup):
    wallet, cats = setup
    await add_many(db_session, wallet, cats["Продукты"], 25)
    await db_client.post("/transactions/new",
                         data=tx_data(wallet, cats["Кафе"], "3", description="Капучино"))

    page1 = await db_client.get("/transactions")
    assert "Найдено: 26" in page1.text
    assert "Страница 1 из 2" in page1.text
    page2 = await db_client.get("/transactions?page=2")
    assert page2.text.count('<tr id="tx-') == 6
    too_far = await db_client.get("/transactions?page=99")
    assert "Страница 2 из 2" in too_far.text

    found = await db_client.get("/transactions?q=Капуч", headers={"HX-Request": "true"})
    assert "<html" not in found.text
    assert "Найдено: 1" in found.text
    by_category = await db_client.get(f"/transactions?category={cats['Кафе'].id}")
    assert "Найдено: 1" in by_category.text
    by_date = await db_client.get("/transactions?date_from=2026-01-01&date_to=2026-01-02")
    assert "Найдено: 2" in by_date.text
    by_type = await db_client.get("/transactions?type=income")
    assert "Найдено: 0" in by_type.text
    link = await db_client.get(f"/transactions?category={cats['Продукты'].id}")
    assert f"category={cats['Продукты'].id}&amp;page=2" in link.text


async def test_other_user_isolated(db_client, other_client, db_session, setup):
    wallet, cats = setup
    await db_client.post("/transactions/new",
                         data=tx_data(wallet, cats["Продукты"], description="секрет"))
    tx = (await db_session.scalars(select(Transaction))).one()
    page = await other_client.get("/transactions")
    assert "секрет" not in page.text
    assert (await other_client.get(f"/transactions/{tx.id}/edit")).status_code == 404
    assert (await other_client.post(f"/transactions/{tx.id}/delete")).status_code == 404
    forged = await other_client.post("/transactions/new",
                                     data=tx_data(wallet, cats["Продукты"]))
    assert forged.status_code == 422
    assert len((await db_session.scalars(select(Transaction))).all()) == 1
