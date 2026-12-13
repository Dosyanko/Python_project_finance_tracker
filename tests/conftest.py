from datetime import date
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.dependencies import get_store
from app.main import app
from app.repositories.memory import MemoryStore, seed


@pytest.fixture
def store() -> MemoryStore:
    fresh = MemoryStore()
    seed(fresh)
    account = fresh.add_account("Тестовая карта", "checking", "BYN", Decimal(100))
    groceries = next(c for c in fresh.categories.values() if c.name == "Groceries")
    today = date.today()
    fresh.add_transaction(account_id=account.id, category_id=groceries.id, type="expense",
                          amount=Decimal("15.99"), date=today, description="Подписка",
                          payee="Netflix")
    fresh.add_transaction(account_id=account.id, category_id=None, type="expense",
                          amount=Decimal("7.50"), date=today, description="Оплата картой")
    return fresh


@pytest.fixture
async def client(store: MemoryStore):
    app.dependency_overrides[get_store] = lambda: store
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"accept": "text/html"}) as c:
        yield c
    app.dependency_overrides.clear()
