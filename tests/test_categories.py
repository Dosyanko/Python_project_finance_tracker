from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from models.category import Category
from models.transaction import Transaction
from models.wallet import Wallet


async def create(client, name="Продукты", kind="expense"):
    return await client.post("/categories/new", data={"name": name, "type": kind})


async def get_category(db_session, name):
    return (await db_session.scalars(select(Category).where(Category.name == name))).one()


async def use_category(db_session, category):
    wallet = Wallet(user_id=1, name="Карта", balance=Decimal(100), currency="BYN")
    db_session.add(wallet)
    await db_session.flush()
    db_session.add(Transaction(account_id=wallet.id, category_id=category.id,
                               transaction_type=category.type, amount=Decimal(5),
                               date=datetime.now(UTC)))
    await db_session.commit()


async def test_list_groups(db_client):
    await create(db_client, "Продукты", "expense")
    await create(db_client, "Зарплата", "income")
    page = await db_client.get("/categories")
    assert page.status_code == 200
    assert 'class="nav-link active"\n     href="/categories"' in page.text
    assert page.text.index("Продукты") < page.text.index("Зарплата")


async def test_create_and_duplicate(db_client, db_session):
    assert (await create(db_client)).status_code == 303
    assert (await get_category(db_session, "Продукты")).type == "expense"
    duplicate = await create(db_client)
    assert duplicate.status_code == 409
    assert "уже существует" in duplicate.text


async def test_validation(db_client):
    response = await create(db_client, name="П", kind="other")
    assert response.status_code == 422
    assert "Слишком короткое значение" in response.text
    assert "Недопустимое значение" in response.text


async def test_edit(db_client, db_session):
    await create(db_client)
    category = await get_category(db_session, "Продукты")
    response = await db_client.post(f"/categories/{category.id}/edit",
                                    data={"name": "Еда", "type": "expense"})
    assert response.status_code == 303
    await db_session.refresh(category)
    assert category.name == "Еда"


async def test_edit_rejects_taken_name(db_client, db_session):
    await create(db_client, "Продукты")
    await create(db_client, "Кафе")
    category = await get_category(db_session, "Кафе")
    response = await db_client.post(f"/categories/{category.id}/edit",
                                    data={"name": "Продукты", "type": "expense"})
    assert response.status_code == 422
    assert "уже существует" in response.text


async def test_used_category_keeps_type_and_cannot_be_deleted(db_client, db_session):
    await create(db_client)
    category = await get_category(db_session, "Продукты")
    await use_category(db_session, category)

    response = await db_client.post(f"/categories/{category.id}/edit",
                                    data={"name": "Продукты", "type": "income"})
    assert response.status_code == 422
    assert "Нельзя сменить тип" in response.text

    response = await db_client.post(f"/categories/{category.id}/delete")
    assert response.status_code == 303
    page = await db_client.get("/categories")
    assert "нельзя удалить" in page.text
    assert (await get_category(db_session, "Продукты")) is not None


async def test_delete_unused(db_client, db_session):
    await create(db_client)
    category = await get_category(db_session, "Продукты")
    response = await db_client.post(f"/categories/{category.id}/delete",
                                    headers={"HX-Request": "true"})
    assert response.headers["HX-Redirect"] == "/categories"
    assert (await db_session.scalars(select(Category))).all() == []


async def test_defaults_added_once(db_client, db_session):
    await db_client.post("/categories/defaults")
    count = len((await db_session.scalars(select(Category))).all())
    assert count == 11
    await db_client.post("/categories/defaults")
    assert len((await db_session.scalars(select(Category))).all()) == count
    page = await db_client.get("/categories")
    assert "уже есть" in page.text


async def test_missing_category_is_404(db_client):
    assert (await db_client.get("/categories/999/edit")).status_code == 404
