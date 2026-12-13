from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.core.dependencies import Store
from app.core.templates import templates
from app.repositories.memory import Account
from app.schemas.forms import AccountForm
from app.services import finance
from app.views.flash import flash
from app.views.form_utils import parse_form
from app.views.http import redirect
from app.views.styles import ACCOUNT_TYPE_LABELS

router = APIRouter(prefix="/accounts", include_in_schema=False)
TYPE_OPTIONS = list(ACCOUNT_TYPE_LABELS.items())


def render_form(request: Request, values: dict, errors: dict, account: Account | None = None,
                status_code: int = 200):
    context = {"values": values, "errors": errors, "account": account,
               "type_options": TYPE_OPTIONS}
    return templates.TemplateResponse(request=request, name="accounts/form.html",
                                      context=context, status_code=status_code)


def get_account_or_404(store, account_id: int) -> Account:
    account = store.accounts.get(account_id)
    if account is None:
        raise HTTPException(404)
    return account


@router.get("", response_class=HTMLResponse)
async def account_list(request: Request, store: Store):
    return templates.TemplateResponse(request=request, name="accounts/list.html",
                                      context={"cards": finance.account_cards(store)})


@router.get("/new", response_class=HTMLResponse)
async def new_account(request: Request):
    return render_form(request, {"type": "checking", "currency": "BYN", "initial_balance": "0"}, {})


@router.post("/new")
async def create_account(request: Request, store: Store):
    form, errors, values = await parse_form(request, AccountForm)
    if form is None:
        return render_form(request, values, errors, status_code=422)
    store.add_account(form.name, form.type, form.currency, form.initial_balance)
    flash(request, f"Счёт «{form.name}» создан")
    return redirect(request, "/accounts")


@router.get("/{account_id}/edit", response_class=HTMLResponse)
async def edit_account(request: Request, account_id: int, store: Store):
    account = get_account_or_404(store, account_id)
    values = {"name": account.name, "type": account.type, "currency": account.currency,
              "initial_balance": str(account.initial_balance)}
    return render_form(request, values, {}, account)


@router.post("/{account_id}/edit")
async def update_account(request: Request, account_id: int, store: Store):
    account = get_account_or_404(store, account_id)
    form, errors, values = await parse_form(request, AccountForm)
    if form is None:
        return render_form(request, values, errors, account, status_code=422)
    account.name, account.type = form.name, form.type
    account.currency, account.initial_balance = form.currency, form.initial_balance
    flash(request, f"Счёт «{form.name}» сохранён")
    return redirect(request, "/accounts")


@router.post("/{account_id}/delete")
async def delete_account(request: Request, account_id: int, store: Store):
    account = get_account_or_404(store, account_id)
    store.delete_account(account_id)
    flash(request, f"Счёт «{account.name}» удалён", "warning")
    return redirect(request, "/accounts")
