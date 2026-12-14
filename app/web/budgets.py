from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from core.budget_service import BudgetService
from core.exceptions import AppException, BudgetNotFoundError
from core.templates import templates
from core.web_auth import Db, WebUser
from models.budget import Budget
from repositories.budget_repository import BudgetRepository
from repositories.category_repository import CategoryRepository
from repositories.transaction_repository import TransactionRepository
from schemas.budget import BudgetCreate, BudgetUpdate
from schemas.web_forms import BudgetForm
from services import ledger
from views.flash import flash
from views.form_utils import parse_form
from views.http import redirect

router = APIRouter(prefix="/budgets", include_in_schema=False)
budget_service = BudgetService(BudgetRepository(), CategoryRepository(), TransactionRepository())


async def render_form(request: Request, db: Db, values: dict, errors: dict,
                      budget: Budget | None = None, status_code: int = 200) -> Response:
    options = [(c.id, c.name) for c in await ledger.categories(db, "expense")]
    context = {"values": values, "errors": errors, "budget": budget, "category_options": options}
    return templates.TemplateResponse(request=request, name="budgets/form.html",
                                      context=context, status_code=status_code)


async def get_budget_or_404(db: Db, budget_id: int, user_id: int) -> Budget:
    try:
        return await budget_service.get_budget(db, budget_id=budget_id, user_id=user_id)
    except BudgetNotFoundError as exc:
        raise HTTPException(404) from exc


def to_dates(form: BudgetForm) -> dict:
    return {"category_id": form.category_id, "amount": form.amount,
            "start_date": ledger.day_start(form.start_date),
            "end_date": ledger.day_end(form.end_date)}


@router.get("", response_class=HTMLResponse)
async def budget_list(request: Request, user: WebUser, db: Db):
    cards = await ledger.budget_cards(db, user.id)
    active = [c for c in cards if c.is_active]
    context = {
        "active": sorted(active, key=lambda c: c.percent, reverse=True),
        "other": [c for c in cards if not c.is_active],
        "total_limit": sum((c.limit for c in active), ledger.ZERO),
        "total_spent": sum((c.spent for c in active), ledger.ZERO),
        "has_categories": bool(await ledger.categories(db, "expense")),
    }
    return templates.TemplateResponse(request=request, name="budgets/list.html", context=context)


@router.get("/new", response_class=HTMLResponse)
async def new_budget(request: Request, user: WebUser, db: Db):
    start, end = ledger.month_bounds()
    values = {"start_date": start.isoformat(), "end_date": end.isoformat()}
    return await render_form(request, db, values, {})


@router.post("/new")
async def create_budget(request: Request, user: WebUser, db: Db):
    user_id = user.id
    form, errors, values = await parse_form(request, BudgetForm)
    if form is None:
        return await render_form(request, db, values, errors, status_code=422)
    try:
        await budget_service.create_budget(db, user_id, BudgetCreate(**to_dates(form)))
    except AppException as exc:
        await db.rollback()
        return await render_form(request, db, values, {"category_id": exc.message},
                                 status_code=422)
    flash(request, "Бюджет создан")
    return redirect(request, "/budgets")


@router.get("/{budget_id}/edit", response_class=HTMLResponse)
async def edit_budget(request: Request, budget_id: int, user: WebUser, db: Db):
    budget = await get_budget_or_404(db, budget_id, user.id)
    values = {"category_id": str(budget.category_id), "amount": str(budget.amount),
              "start_date": ledger.to_date(budget.start_date).isoformat(),
              "end_date": ledger.to_date(budget.end_date).isoformat()}
    return await render_form(request, db, values, {}, budget)


@router.post("/{budget_id}/edit")
async def update_budget(request: Request, budget_id: int, user: WebUser, db: Db):
    user_id = user.id
    budget = await get_budget_or_404(db, budget_id, user_id)
    form, errors, values = await parse_form(request, BudgetForm)
    if form is None:
        return await render_form(request, db, values, errors, budget, status_code=422)
    try:
        await budget_service.update_budget(db, budget_id, user_id, BudgetUpdate(**to_dates(form)))
    except AppException as exc:
        await db.rollback()
        budget = await get_budget_or_404(db, budget_id, user_id)
        return await render_form(request, db, values, {"category_id": exc.message}, budget,
                                 status_code=422)
    flash(request, "Бюджет сохранён")
    return redirect(request, "/budgets")


@router.post("/{budget_id}/delete")
async def delete_budget(request: Request, budget_id: int, user: WebUser, db: Db):
    await get_budget_or_404(db, budget_id, user.id)
    await budget_service.delete_budget(db, budget_id, user.id)
    flash(request, "Бюджет удалён", "warning")
    return redirect(request, "/budgets")
