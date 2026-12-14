from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI, Request, status
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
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
from core.templates import templates
from core.web_auth import LoginRequired, get_web_user, login_url
from views.http import redirect
from web import (
    accounts,
    budgets,
    categories,
    dashboard,
    reports,
    transactions,
    uikit,
    wallets,
)
from web import auth as auth_pages

API_PREFIX = "/api"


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

app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")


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


@app.exception_handler(LoginRequired)
async def login_required(request: Request, exc: LoginRequired):
    return redirect(request, login_url(exc.next_url))


def wants_html(request: Request) -> bool:
    is_api = request.url.path.startswith(API_PREFIX)
    return not is_api and "text/html" in request.headers.get("accept", "")


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and wants_html(request):
        return templates.TemplateResponse(request=request, name="errors/404.html", status_code=404)
    return await http_exception_handler(request, exc)


@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    if wants_html(request):
        return templates.TemplateResponse(request=request, name="errors/500.html", status_code=500)
    return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})


app.include_router(health_router)
app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(wallets_router, prefix=API_PREFIX)
app.include_router(categories_router, prefix=API_PREFIX)
app.include_router(transactions_router, prefix=API_PREFIX)
app.include_router(budgets_router, prefix=API_PREFIX)

for page in (auth_pages, dashboard, uikit):
    app.include_router(page.router)

for page in (wallets, accounts, categories, transactions, budgets, reports):
    app.include_router(page.router, dependencies=[Depends(get_web_user)])


if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)
