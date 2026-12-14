from dataclasses import dataclass
from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from models.user import User
from repositories.user_repository import UserRepository

SESSION_USER_KEY = "user_id"

Db = Annotated[AsyncSession, Depends(get_db)]


@dataclass(frozen=True)
class UserInfo:
    id: int
    email: str
    name: str


class LoginRequired(Exception):
    def __init__(self, next_url: str) -> None:
        self.next_url = next_url
        super().__init__(next_url)


def safe_next(url: str | None) -> str:
    if not url or not url.startswith("/") or url.startswith("//"):
        return "/"
    return url


def login_url(next_url: str) -> str:
    return f"/login?next={quote(safe_next(next_url), safe='/?=&')}"


def log_in(request: Request, user: User) -> None:
    request.session[SESSION_USER_KEY] = user.id


def log_out(request: Request) -> None:
    request.session.pop(SESSION_USER_KEY, None)


async def get_optional_user(request: Request, db: Db) -> User | None:
    user_id = request.session.get(SESSION_USER_KEY)
    user = await UserRepository().get(db, id=int(user_id)) if user_id else None
    if user is None:
        log_out(request)
        return None
    request.state.user = UserInfo(id=user.id, email=user.email, name=user.name)
    return user


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


async def get_web_user(request: Request, user: OptionalUser) -> User:
    if user is None:
        next_url = request.url.path
        if request.url.query:
            next_url += "?" + request.url.query
        raise LoginRequired(next_url)
    return user


WebUser = Annotated[User, Depends(get_web_user)]
