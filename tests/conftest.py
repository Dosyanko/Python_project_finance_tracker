from datetime import date
from decimal import Decimal

import pytest
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from core.dependencies import get_db, get_store
from core.web_auth import get_optional_user
from main import app
from models import Base
from models.user import User
from repositories.memory import MemoryStore, seed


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
    def fake_user(request: Request) -> User:
        user = User(id=1, email="test@example.com", name="Тест", password="")
        request.state.user = user
        return user

    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_optional_user] = fake_user
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"accept": "text/html"}) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
async def db_engine():
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine):
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


async def register(c: AsyncClient, email: str) -> None:
    response = await c.post("/register", data={"name": "Тест", "email": email,
                                               "password": "secret123",
                                               "password_confirm": "secret123"})
    assert response.status_code == 303


@pytest.fixture
async def db_client(db_engine):
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)

    async def override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"accept": "text/html"}) as c:
        await register(c, "owner@example.com")
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
async def other_client(db_client):
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test",
                           headers={"accept": "text/html"}) as c:
        await register(c, "other@example.com")
        yield c
