from decimal import Decimal

from sqlalchemy import select

from models.wallet import Wallet


async def create_wallet(client, name="Карта", currency="BYN", balance="100,50"):
    return await client.post("/wallets/new",
                             data={"name": name, "currency": currency, "balance": balance})


async def test_empty_list(db_client):
    response = await db_client.get("/wallets")
    assert response.status_code == 200
    assert "Кошельков пока нет" in response.text


async def test_create_and_list(db_client, db_session):
    response = await create_wallet(db_client)
    assert response.status_code == 303
    assert response.headers["location"] == "/wallets"
    wallet = (await db_session.scalars(select(Wallet))).one()
    assert (wallet.name, wallet.currency, wallet.balance) == ("Карта", "BYN", Decimal("100.50"))
    page = await db_client.get("/wallets")
    assert "Кошелёк «Карта» создан" in page.text
    assert "100,50" in page.text


async def test_validation_errors(db_client):
    response = await create_wallet(db_client, name="К", currency="byn1", balance="abc")
    assert response.status_code == 422
    assert "Слишком короткое значение" in response.text
    assert "Введите число" in response.text


async def test_edit_keeps_balance(db_client, db_session):
    await create_wallet(db_client)
    wallet = (await db_session.scalars(select(Wallet))).one()
    response = await db_client.post(f"/wallets/{wallet.id}/edit",
                                    data={"name": "Зарплатная", "currency": "USD",
                                          "balance": "999"})
    assert response.status_code == 303
    await db_session.refresh(wallet)
    assert (wallet.name, wallet.currency, wallet.balance) == ("Зарплатная", "USD", Decimal("100.50"))


async def test_delete(db_client, db_session):
    await create_wallet(db_client)
    wallet = (await db_session.scalars(select(Wallet))).one()
    response = await db_client.post(f"/wallets/{wallet.id}/delete",
                                    headers={"HX-Request": "true"})
    assert response.headers["HX-Redirect"] == "/wallets"
    assert (await db_session.scalars(select(Wallet))).all() == []


async def test_other_user_cannot_see_or_change(db_client, other_client, db_session):
    await create_wallet(db_client, name="Моя карта")
    wallet = (await db_session.scalars(select(Wallet))).one()
    page = await other_client.get("/wallets")
    assert "Моя карта" not in page.text
    assert (await other_client.get(f"/wallets/{wallet.id}/edit")).status_code == 404
    assert (await other_client.post(f"/wallets/{wallet.id}/delete")).status_code == 404
    assert (await db_session.scalars(select(Wallet))).one().name == "Моя карта"


async def test_guest_redirected(db_engine):
    from httpx import ASGITransport, AsyncClient

    from main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as guest:
        response = await guest.get("/wallets/new")
    assert response.headers["location"] == "/login?next=/wallets/new"
