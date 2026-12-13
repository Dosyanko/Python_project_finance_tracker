from typing import Annotated

from fastapi import Depends

from app.repositories.memory import MemoryStore, store


def get_store() -> MemoryStore:
    return store


Store = Annotated[MemoryStore, Depends(get_store)]


# это я не трогаю .Міша.
from collections.abc import AsyncGenerator

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.config import settings
from core.exceptions import AuthenticationError
from models.user import User
from repositories.user_repository import UserRepository

engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise AuthenticationError("Пользователь не авторизован")

    user = await UserRepository().get(db, id=int(user_id))
    if not user:
        request.session.clear()
        raise AuthenticationError("Пользователь не найден")

    return user
