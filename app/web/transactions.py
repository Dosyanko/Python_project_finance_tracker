from datetime import UTC, date, datetime, time
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response

from core.exceptions import (
    AppException,
    CategoryNotFoundError,
    InsufficientFundsError,
    InvalidTransactionTypeError,
    TransactionNotFoundError,
    WalletNotFoundError,
)
from core.templates import templates
from core.transaction_service import TransactionService
from core.web_auth import Db, WebUser
from models.category import Category
from models.transaction import Transaction
from repositories.category_repository import CategoryRepository
from repositories.transaction_repository import TransactionRepository
from repositories.wallet_repository import WalletRepository
from schemas.transaction import TransactionCreate, TransactionUpdate
from schemas.web_forms import TransactionForm, TxQuery
from services import ledger
from views.flash import flash
from views.form_utils import parse_form
from views.http import is_htmx, redirect
from views.pagination import Page
from views.styles import TX_TYPE_LABELS

router = APIRouter(prefix="/transactions", include_in_schema=False)
tx_service = TransactionService(TransactionRepository(), WalletRepository(), CategoryRepository())
PER_PAGE = 20
ERROR_FIELDS: list[tuple[type[AppException], str]] = [
    (InsufficientFundsError, "amount"),
    (InvalidTransactionTypeError, "category_id"),
    (CategoryNotFoundError, "category_id"),
    (WalletNotFoundError, "wallet_id"),
]


def to_moment(day: date) -> datetime:
    return datetime.combine(day, time(12), tzinfo=UTC)


def field_for(exc: AppException) -> str:
    return next((name for kind, name in ERROR_FIELDS if isinstance(exc, kind)), "form")


def to_search(txq: TxQuery) -> ledger.TxSearch:
    return ledger.TxSearch(q=txq.q, wallet_id=txq.wallet, category_id=txq.category,
                           tx_type=txq.type, date_from=txq.date_from, date_to=txq.date_to)


def by_type(categories: list[Category]) -> dict[str, list[Category]]:
    groups: dict[str, list[Category]] = {"expense": [], "income": []}
    for category in categories:
        groups.setdefault(category.type, []).append(category)
    return groups


async def render_form(request: Request, db: Db, user_id: int, values: dict, errors: dict,
                      tx: Transaction | None = None, status_code: int = 200) -> Response:
    categories = await ledger.categories(db)
    context = {
        "values": values,
        "errors": errors,
        "tx": tx,
        "wallet_options": [(w.id, f"{w.name} ({w.currency})")
                           for w in await ledger.wallets(db, user_id)],
        "category_options": [(c.id, f"{c.name} — {TX_TYPE_LABELS[c.type].lower()}")
                             for c in categories],
        "type_options": list(TX_TYPE_LABELS.items()),
    }
    return templates.TemplateResponse(request=request, name="transactions/form.html",
                                      context=context, status_code=status_code)


async def get_tx_or_404(db: Db, tx_id: int, user_id: int) -> Transaction:
    try:
        return await tx_service.get_transaction(db, transaction_id=tx_id, user_id=user_id)
    except TransactionNotFoundError as exc:
        raise HTTPException(404) from exc


async def render_row(request: Request, db: Db, user_id: int, tx_id: int,
                     error: str = "") -> Response:
    row = await ledger.get_transaction_row(db, user_id, tx_id)
    context = {"t": row, "categories_by_type": by_type(await ledger.categories(db)),
               "row_error": error}
    return templates.TemplateResponse(request=request, name="partials/tx_row.html",
                                      context=context)


@router.get("", response_class=HTMLResponse)
async def transaction_list(request: Request, user: WebUser, db: Db,
                           txq: Annotated[TxQuery, Query()]):
    search = to_search(txq)
    rows, total = await ledger.search_transactions(
        db, user.id, search, offset=(txq.page - 1) * PER_PAGE, limit=PER_PAGE)
    last_page = max(1, -(-total // PER_PAGE))
    page_number = min(txq.page, last_page)
    if page_number != txq.page:
        rows, total = await ledger.search_transactions(
            db, user.id, search, offset=(page_number - 1) * PER_PAGE, limit=PER_PAGE)
    categories = await ledger.categories(db)
    context = {
        "page": Page(rows, page_number, PER_PAGE, total, base_url="/transactions",
                     params=txq.params()),
        "q": txq,
        "wallets": await ledger.wallets(db, user.id),
        "categories": categories,
        "categories_by_type": by_type(categories),
        "type_options": list(TX_TYPE_LABELS.items()),
    }
    name = "partials/tx_table.html" if is_htmx(request) else "transactions/list.html"
    return templates.TemplateResponse(request=request, name=name, context=context)


@router.get("/new", response_class=HTMLResponse)
async def new_transaction(request: Request, user: WebUser, db: Db):
    wallets = await ledger.wallets(db, user.id)
    if not wallets:
        flash(request, "Сначала создайте кошелёк", "info")
        return redirect(request, "/wallets/new")
    if not await ledger.categories(db):
        flash(request, "Сначала добавьте категории", "info")
        return redirect(request, "/categories")
    values = {"transaction_type": "expense", "date": date.today().isoformat(),
              "wallet_id": str(wallets[0].id)}
    return await render_form(request, db, user.id, values, {})


@router.post("/new")
async def create_transaction(request: Request, user: WebUser, db: Db):
    user_id = user.id
    form, errors, values = await parse_form(request, TransactionForm)
    if form is None:
        return await render_form(request, db, user_id, values, errors, status_code=422)
    tx_in = TransactionCreate(
        wallet_id=form.wallet_id, category_id=form.category_id, amount=form.amount,
        transaction_type=form.transaction_type, description=form.description,
        date=to_moment(form.date),
    )
    try:
        await tx_service.create_transaction(db, user_id, tx_in)
    except AppException as exc:
        await db.rollback()
        return await render_form(request, db, user_id, values,
                                 {field_for(exc): exc.message}, status_code=422)
    flash(request, "Операция добавлена")
    return redirect(request, "/transactions")


@router.get("/{tx_id}/edit", response_class=HTMLResponse)
async def edit_transaction(request: Request, tx_id: int, user: WebUser, db: Db):
    tx = await get_tx_or_404(db, tx_id, user.id)
    values = {"wallet_id": str(tx.account_id), "category_id": str(tx.category_id),
              "transaction_type": tx.transaction_type, "amount": str(tx.amount),
              "date": ledger.to_date(tx.date).isoformat(), "description": tx.description or ""}
    return await render_form(request, db, user.id, values, {}, tx)


@router.post("/{tx_id}/edit")
async def update_transaction(request: Request, tx_id: int, user: WebUser, db: Db):
    user_id = user.id
    tx = await get_tx_or_404(db, tx_id, user_id)
    form, errors, values = await parse_form(request, TransactionForm)
    values.update(wallet_id=str(tx.account_id), transaction_type=tx.transaction_type)
    if form is None:
        return await render_form(request, db, user_id, values, errors, tx, status_code=422)
    tx_in = TransactionUpdate(category_id=form.category_id, amount=form.amount,
                              description=form.description, date=to_moment(form.date))
    try:
        await tx_service.update_transaction(db, tx.id, user_id, tx_in)
    except AppException as exc:
        await db.rollback()
        tx = await get_tx_or_404(db, tx_id, user_id)
        return await render_form(request, db, user_id, values,
                                 {field_for(exc): exc.message}, tx, status_code=422)
    flash(request, "Операция сохранена")
    return redirect(request, "/transactions")


@router.post("/{tx_id}/category", response_class=HTMLResponse)
async def change_category(request: Request, tx_id: int, user: WebUser, db: Db):
    user_id = user.id
    tx = await get_tx_or_404(db, tx_id, user_id)
    raw = (await request.form()).get("category_id", "")
    if not isinstance(raw, str) or not raw.isdigit():
        return await render_row(request, db, user_id, tx_id, "Выберите категорию")
    try:
        await tx_service.update_transaction(db, tx.id, user_id,
                                            TransactionUpdate(category_id=int(raw)))
    except AppException as exc:
        await db.rollback()
        return await render_row(request, db, user_id, tx_id, exc.message)
    return await render_row(request, db, user_id, tx_id)


@router.post("/{tx_id}/delete")
async def delete_transaction(request: Request, tx_id: int, user: WebUser, db: Db):
    user_id = user.id
    tx = await get_tx_or_404(db, tx_id, user_id)
    try:
        await tx_service.delete_transaction(db, tx.id, user_id)
    except AppException as exc:
        await db.rollback()
        flash(request, exc.message, "danger")
        return redirect(request, "/transactions")
    flash(request, "Операция удалена", "warning")
    return redirect(request, "/transactions")
