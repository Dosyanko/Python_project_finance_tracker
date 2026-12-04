from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware


from fastapi.staticfiles import StaticFiles

from app.views.navigation import NAV_ITEMS, is_active

import uvicorn

from app.api.health import router as health_router
from app.core.config import BASE_DIR, settings




@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield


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


templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
templates.env.globals["settings"] = settings


templates.env.globals["nav_items"] = NAV_ITEMS
templates.env.globals["is_active"] = is_active

app.include_router(health_router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

if __name__ == "__main__":
    uvicorn.run("main:app",reload=True)
