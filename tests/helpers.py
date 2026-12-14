from datetime import date

from sqlalchemy import select

from models.category import Category
from models.wallet import Wallet


async def make_wallet(client, db_session, name="Карта", balance="1000"):
    await client.post("/wallets/new", data={"name": name, "currency": "BYN", "balance": balance})
    stmt = select(Wallet).where(Wallet.name == name).order_by(Wallet.id.desc())
    return (await db_session.scalars(stmt)).first()


async def make_category(client, db_session, name, kind="expense"):
    await client.post("/categories/new", data={"name": name, "type": kind})
    return (await db_session.scalars(select(Category).where(Category.name == name))).one()


async def add_tx(client, wallet, category, amount, kind="expense", day=None, description=""):
    response = await client.post("/transactions/new", data={
        "wallet_id": str(wallet.id), "category_id": str(category.id),
        "transaction_type": kind, "amount": amount,
        "date": (day or date.today()).isoformat(), "description": description,
    })
    assert response.status_code == 303, response.text
