from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.api import (
    accounts,
    budgets,
    categories,
    dashboard,
    health,
    reports,
    transactions,
    uikit,
)
from app.core.config import BASE_DIR, settings
from app.core.templates import templates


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

for module in (health, dashboard, accounts, categories, transactions, budgets, reports, uikit):
    app.include_router(module.router)


def wants_html(request: Request) -> bool:
    return "text/html" in request.headers.get("accept", "")


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and wants_html(request):
        return templates.TemplateResponse(request=request, name="errors/404.html", status_code=404)
    return await http_exception_handler(request, exc)


@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    return templates.TemplateResponse(request=request, name="errors/500.html", status_code=500)



if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)
