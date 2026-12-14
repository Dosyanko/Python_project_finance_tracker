from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from core.exceptions import WalletNotFoundError
from core.templates import templates
from core.wallet_service import WalletService
from core.web_auth import Db, WebUser
from models.wallet import Wallet
from repositories.wallet_repository import WalletRepository
from schemas.wallet import WalletCreate, WalletUpdate
from schemas.web_forms import WalletForm
from services import ledger
from views.flash import flash
from views.form_utils import parse_form
from views.http import redirect

router = APIRouter(prefix="/wallets", include_in_schema=False)
wallet_service = WalletService(WalletRepository())
CURRENCIES = ["BYN", "USD", "EUR", "RUB", "PLN"]
ACCOUNT_TYPES = {"card": "Карта", "cash": "Наличные"}


def currency_options(current: str = "") -> list[tuple[str, str]]:
    codes = CURRENCIES if not current or current in CURRENCIES else [*CURRENCIES, current]
    return [(code, code) for code in codes]


def render_form(request: Request, values: dict, errors: dict, wallet: Wallet | None = None,
                status_code: int = 200) -> Response:
    context = {"values": values, "errors": errors, "wallet": wallet,
               "currency_options": currency_options(values.get("currency", "")),
               "account_type_options": list(ACCOUNT_TYPES.items())}
    return templates.TemplateResponse(request=request, name="wallets/form.html",
                                      context=context, status_code=status_code)


async def get_wallet_or_404(db: Db, wallet_id: int, user_id: int) -> Wallet:
    try:
        return await wallet_service.get_wallet(db, wallet_id=wallet_id, user_id=user_id)
    except WalletNotFoundError as exc:
        raise HTTPException(404) from exc


@router.get("", response_class=HTMLResponse)
async def wallet_list(request: Request, user: WebUser, db: Db):
    context = {
        "wallets": await ledger.wallets(db, user.id),
        "totals": await ledger.balances_by_currency(db, user.id),
        "account_types": ACCOUNT_TYPES,
    }
    return templates.TemplateResponse(request=request, name="wallets/list.html", context=context)


@router.get("/new", response_class=HTMLResponse)
async def new_wallet(request: Request, user: WebUser):
    return render_form(request, {"account_type": "card", "currency": "BYN", "balance": "0"}, {})


@router.post("/new")
async def create_wallet(request: Request, user: WebUser, db: Db):
    form, errors, values = await parse_form(request, WalletForm)
    if form is None:
        return render_form(request, values, errors, status_code=422)
    wallet_in = WalletCreate(name=form.name, balance=form.balance, account_type=form.account_type,
                             currency=form.currency)
    await wallet_service.create_wallet(db, user.id, wallet_in)
    flash(request, f"Кошелёк «{form.name}» создан")
    return redirect(request, "/wallets")


@router.get("/{wallet_id}/edit", response_class=HTMLResponse)
async def edit_wallet(request: Request, wallet_id: int, user: WebUser, db: Db):
    wallet = await get_wallet_or_404(db, wallet_id, user.id)
    values = {"name": wallet.name, "account_type": wallet.account_type,
              "currency": wallet.currency, "balance": str(wallet.balance)}
    return render_form(request, values, {}, wallet)


@router.post("/{wallet_id}/edit")
async def update_wallet(request: Request, wallet_id: int, user: WebUser, db: Db):
    wallet = await get_wallet_or_404(db, wallet_id, user.id)
    form, errors, values = await parse_form(request, WalletForm)
    if form is None:
        return render_form(request, values, errors, wallet, status_code=422)
    wallet_in = WalletUpdate(name=form.name, account_type=form.account_type,
                             currency=form.currency)
    await wallet_service.update_wallet(db, wallet.id, user.id, wallet_in)
    flash(request, f"Кошелёк «{form.name}» сохранён")
    return redirect(request, "/wallets")


@router.post("/{wallet_id}/delete")
async def delete_wallet(request: Request, wallet_id: int, user: WebUser, db: Db):
    wallet = await get_wallet_or_404(db, wallet_id, user.id)
    name = wallet.name
    await wallet_service.delete_wallet(db, wallet.id, user.id)
    flash(request, f"Кошелёк «{name}» удалён", "warning")
    return redirect(request, "/wallets")
