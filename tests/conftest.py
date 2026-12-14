import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from core.dependencies import get_db
from main import app
from models import Base

PASSWORD = "secret123"


@pytest.fixture
async def db_engine():
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    yield engine
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine):
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


def new_client() -> AsyncClient:
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test",
                       headers={"accept": "text/html"})


async def register(c: AsyncClient, email: str) -> None:
    response = await c.post("/register", data={"name": "Тест", "email": email,
                                               "password": PASSWORD,
                                               "password_confirm": PASSWORD})
    assert response.status_code == 303


@pytest.fixture
async def guest(db_engine):
    async with new_client() as c:
        yield c


@pytest.fixture
async def db_client(db_engine):
    async with new_client() as c:
        await register(c, "owner@example.com")
        yield c


@pytest.fixture
async def other_client(db_engine):
    async with new_client() as c:
        await register(c, "other@example.com")
        yield c
