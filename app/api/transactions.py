from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse

from app.core.dates import parse_month
from app.core.dependencies import Store
from app.core.templates import templates
from app.repositories.memory import MemoryStore, Transaction
from app.schemas.forms import TransactionForm, TxQuery
from app.services import finance
from app.views.flash import flash
from app.views.form_utils import parse_form
from app.views.http import is_htmx, redirect
from app.views.pagination import paginate
from app.views.styles import TX_TYPE_LABELS

router = APIRouter(prefix="/transactions", include_in_schema=False)
PER_PAGE = 20


def to_filters(txq: TxQuery) -> finance.TxFilters:
    category = int(txq.category) if txq.category and txq.category.isdigit() else None
    return finance.TxFilters(
        q=txq.q,
        account=txq.account,
        category=category,
        uncategorized=txq.category == "none",
        month=parse_month(txq.month) if txq.month else None,
    )


def form_context(store: MemoryStore) -> dict:
    return {
        "account_options": [(a.id, a.name) for a in store.accounts.values()],
        "category_options": [(c.id, c.name) for c in finance.sorted_categories(store)],
        "type_options": list(TX_TYPE_LABELS.items()),
    }


def render_form(request: Request, store: MemoryStore, values: dict, errors: dict,
                tx: Transaction | None = None, status_code: int = 200):
    context = {"values": values, "errors": errors, "tx": tx, **form_context(store)}
    return templates.TemplateResponse(request=request, name="transactions/form.html",
                                      context=context, status_code=status_code)


def get_tx_or_404(store: MemoryStore, tx_id: int) -> Transaction:
    tx = store.transactions.get(tx_id)
    if tx is None:
        raise HTTPException(404)
    return tx


@router.get("", response_class=HTMLResponse)
async def transaction_list(request: Request, store: Store, txq: Annotated[TxQuery, Query()]):
    rows = finance.search_transactions(store, to_filters(txq))
    page = paginate(rows, txq.page, PER_PAGE, base_url="/transactions", params=txq.params())
    context = {"page": page, "q": txq, "categories": finance.sorted_categories(store),
               "accounts": list(store.accounts.values())}
    name = "partials/tx_table.html" if is_htmx(request) else "transactions/list.html"
    return templates.TemplateResponse(request=request, name=name, context=context)


@router.get("/new", response_class=HTMLResponse)
async def new_transaction(request: Request, store: Store):
    first_account = next(iter(store.accounts), "")
    values = {"type": "expense", "date": date.today().isoformat(), "account_id": str(first_account)}
    return render_form(request, store, values, {})


@router.post("/new")
async def create_transaction(request: Request, store: Store):
    form, errors, values = await parse_form(request, TransactionForm)
    if form is not None and form.account_id not in store.accounts:
        form, errors = None, {"account_id": "Счёт не найден"}
    if form is None:
        return render_form(request, store, values, errors, status_code=422)
    store.add_transaction(**form.model_dump())
    flash(request, "Транзакция добавлена")
    return redirect(request, "/transactions")


@router.get("/{tx_id}/edit", response_class=HTMLResponse)
async def edit_transaction(request: Request, tx_id: int, store: Store):
    tx = get_tx_or_404(store, tx_id)
    values = {"account_id": str(tx.account_id), "category_id": str(tx.category_id or ""),
              "type": tx.type, "amount": str(tx.amount), "date": tx.date.isoformat(),
              "description": tx.description, "payee": tx.payee}
    return render_form(request, store, values, {}, tx)


@router.post("/{tx_id}/edit")
async def update_transaction(request: Request, tx_id: int, store: Store):
    tx = get_tx_or_404(store, tx_id)
    form, errors, values = await parse_form(request, TransactionForm)
    if form is None:
        return render_form(request, store, values, errors, tx, status_code=422)
    for key, value in form.model_dump().items():
        setattr(tx, key, value)
    flash(request, "Транзакция сохранена")
    return redirect(request, "/transactions")


@router.post("/{tx_id}/category", response_class=HTMLResponse)
async def change_category(request: Request, tx_id: int, store: Store):
    tx = get_tx_or_404(store, tx_id)
    raw = (await request.form()).get("category_id", "")
    category_id = int(raw) if isinstance(raw, str) and raw.isdigit() else None
    tx.category_id = category_id if category_id in store.categories else None
    context = {"t": finance.to_row(store, tx), "categories": finance.sorted_categories(store)}
    return templates.TemplateResponse(request=request, name="partials/tx_row.html", context=context)


@router.post("/{tx_id}/delete")
async def delete_transaction(request: Request, tx_id: int, store: Store):
    get_tx_or_404(store, tx_id)
    del store.transactions[tx_id]
    flash(request, "Транзакция удалена", "warning")
    return redirect(request, "/transactions")
