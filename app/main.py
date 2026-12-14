from contextlib import asynccontextmanager
from typing import AsyncIterator

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from api.auth import router as auth_router
from api.budgets import router as budgets_router
from api.categories import router as categories_router
from api.health import router as health_router
from api.transactions import router as transactions_router
from api.wallets import router as wallets_router
from core.config import BASE_DIR, settings
from core.dependencies import engine
from core.exceptions import (
    AppException,
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from views.navigation import NAV_ITEMS, is_active


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="session",
    max_age=settings.session_max_age,
    same_site="lax",
    https_only=settings.session_https_only,
)


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    status_code = status.HTTP_400_BAD_REQUEST

    if isinstance(exc, NotFoundError):
        status_code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, ConflictError):
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(exc, AuthenticationError):
        status_code = status.HTTP_401_UNAUTHORIZED
    elif isinstance(exc, ValidationError):
        status_code = status.HTTP_400_BAD_REQUEST

    return JSONResponse(
        status_code=status_code,
        content={"detail": exc.message},
    )


app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
templates.env.globals["settings"] = settings
templates.env.globals["nav_items"] = NAV_ITEMS
templates.env.globals["is_active"] = is_active

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(wallets_router)
app.include_router(categories_router)
app.include_router(transactions_router)
app.include_router(budgets_router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)
