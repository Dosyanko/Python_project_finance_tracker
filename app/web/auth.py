from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from core.config import settings
from core.exceptions import InvalidCredentialsError, UserAlreadyExistsError
from core.password_reset import reset_codes, send_reset_code
from core.templates import templates
from core.user_service import UserService
from core.web_auth import SESSION_USER_KEY, Db, WebUser, log_in, log_out, safe_next
from repositories.user_repository import UserRepository
from schemas.user import UserCreate, UserLogin
from schemas.web_forms import (
    ChangePasswordForm,
    LoginForm,
    RegisterForm,
    ResetConfirmForm,
    ResetRequestForm,
)
from views.flash import flash
from views.form_utils import parse_form
from views.http import redirect

router = APIRouter(include_in_schema=False)
user_repo = UserRepository()
user_service = UserService(user_repo)

SECRET_FIELDS = {"password", "password_confirm", "current_password",
                 "new_password", "new_password_confirm"}


def public_values(values: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in values.items() if k not in SECRET_FIELDS}


def render(request: Request, name: str, values: dict | None = None,
           errors: dict | None = None, status_code: int = 200, **extra) -> Response:
    context = {"values": public_values(values or {}), "errors": errors or {}, **extra}
    return templates.TemplateResponse(request=request, name=f"auth/{name}.html",
                                      context=context, status_code=status_code)


def already_logged_in(request: Request) -> bool:
    return bool(request.session.get(SESSION_USER_KEY))


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, next: str = "/"):
    if already_logged_in(request):
        return redirect(request, safe_next(next))
    return render(request, "login", next_url=safe_next(next))


@router.post("/login")
async def login(request: Request, db: Db):
    form, errors, values = await parse_form(request, LoginForm)
    next_url = safe_next(values.get("next"))
    if form is None:
        return render(request, "login", values, errors, 422, next_url=next_url)
    try:
        user = await user_service.authenticate_user(
            db, UserLogin(email=form.email, password=form.password)
        )
    except InvalidCredentialsError as exc:
        return render(request, "login", values, {"form": exc.message}, 400, next_url=next_url)
    log_in(request, user)
    flash(request, f"Добро пожаловать, {user.name or user.email}!")
    return redirect(request, next_url)


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    if already_logged_in(request):
        return redirect(request, "/")
    return render(request, "register")


@router.post("/register")
async def register(request: Request, db: Db):
    form, errors, values = await parse_form(request, RegisterForm)
    if form is None:
        return render(request, "register", values, errors, 422)
    try:
        user = await user_service.register_user(
            db, UserCreate(email=form.email, password=form.password, name=form.name)
        )
    except UserAlreadyExistsError as exc:
        return render(request, "register", values, {"email": exc.message}, 409)
    log_in(request, user)
    flash(request, "Аккаунт создан. Добавьте первый кошелёк.")
    return redirect(request, "/wallets")


@router.post("/logout")
async def logout(request: Request):
    log_out(request)
    flash(request, "Вы вышли из аккаунта", "info")
    return redirect(request, "/login")


@router.get("/account/password", response_class=HTMLResponse)
async def change_password_page(request: Request, user: WebUser):
    return render(request, "password_change")


@router.post("/account/password")
async def change_password(request: Request, user: WebUser, db: Db):
    form, errors, values = await parse_form(request, ChangePasswordForm)
    if form is not None and not user_service.verify_password(form.current_password,
                                                             user.password):
        form, errors = None, {"current_password": "Неверный текущий пароль"}
    if form is None:
        return render(request, "password_change", values, errors, 422)
    await user_repo.update(db, db_obj=user,
                           obj_in={"password": user_service.hash_password(form.new_password)})
    flash(request, "Пароль изменён")
    return redirect(request, "/")


@router.get("/password/forgot", response_class=HTMLResponse)
async def forgot_page(request: Request):
    return render(request, "password_forgot")


@router.post("/password/forgot")
async def forgot(request: Request, db: Db):
    form, errors, values = await parse_form(request, ResetRequestForm)
    if form is None:
        return render(request, "password_forgot", values, errors, 422)
    user = await user_repo.get_by_email(db, email=form.email)
    if user is not None:
        code = reset_codes.issue(form.email)
        send_reset_code(form.email, code)
        if settings.app_env == "development":
            flash(request, f"Режим разработки: код сброса {code}", "warning")
    flash(request, "Если такой email зарегистрирован, код отправлен. "
                   "Он действует 15 минут.", "info")
    return redirect(request, "/password/reset?" + urlencode({"email": form.email}))


@router.get("/password/reset", response_class=HTMLResponse)
async def reset_page(request: Request, email: str = ""):
    return render(request, "password_reset", {"email": email})


@router.post("/password/reset")
async def reset(request: Request, db: Db):
    form, errors, values = await parse_form(request, ResetConfirmForm)
    if form is None:
        return render(request, "password_reset", values, errors, 422)
    user = await user_repo.get_by_email(db, email=form.email)
    if user is None or not reset_codes.verify(form.email, form.code):
        return render(request, "password_reset", values,
                      {"code": "Неверный или просроченный код"}, 400)
    await user_repo.update(db, db_obj=user,
                           obj_in={"password": user_service.hash_password(form.new_password)})
    flash(request, "Пароль обновлён. Войдите с новым паролем.")
    return redirect(request, "/login")
