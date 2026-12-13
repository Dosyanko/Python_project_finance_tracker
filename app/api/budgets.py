
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.core.dates import month_param, month_shift, parse_month
from app.core.dependencies import Store
from app.core.templates import templates
from app.repositories.memory import Budget, MemoryStore
from app.schemas.forms import BudgetForm
from app.services import finance
from app.views.flash import flash
from app.views.form_utils import parse_form
from app.views.http import redirect
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession



router = APIRouter(prefix="/budgets", include_in_schema=False)


def render_form(request: Request, store: MemoryStore, values: dict, errors: dict,
                budget: Budget | None = None, status_code: int = 200):
    options = [(c.id, c.name) for c in finance.sorted_categories(store, "expense")]
    context = {"values": values, "errors": errors, "budget": budget, "category_options": options}
    return templates.TemplateResponse(request=request, name="budgets/form.html",
                                      context=context, status_code=status_code)


def get_budget_or_404(store: MemoryStore, budget_id: int) -> Budget:
    budget = store.budgets.get(budget_id)
    if budget is None:
        raise HTTPException(404)
    return budget


@router.get("", response_class=HTMLResponse)
async def budget_list(request: Request, store: Store, month: str | None = None):
    current = parse_month(month)
    rows = finance.budget_rows(store, current)
    context = {
        "rows": rows,
        "month": current,
        "month_value": month_param(current),
        "prev_month": month_param(month_shift(current, -1)),
        "next_month": month_param(month_shift(current, 1)),
        "total_limit": sum((r.limit for r in rows), 0),
        "total_spent": sum((r.spent for r in rows), 0),
    }
    return templates.TemplateResponse(request=request, name="budgets/list.html", context=context)


@router.get("/new", response_class=HTMLResponse)
async def new_budget(request: Request, store: Store, month: str | None = None):
    return render_form(request, store, {"month": month_param(parse_month(month))}, {})


@router.post("/new")
async def create_budget(request: Request, store: Store):
    form, errors, values = await parse_form(request, BudgetForm)
    if form is not None and form.category_id not in store.categories:
        form, errors = None, {"category_id": "Категория не найдена"}
    if form is None:
        return render_form(request, store, values, errors, status_code=422)
    finance.save_budget(store, form.category_id, parse_month(form.month), form.limit_amount)
    flash(request, "Бюджет сохранён")
    return redirect(request, f"/budgets?month={form.month}")


@router.get("/{budget_id}/edit", response_class=HTMLResponse)
async def edit_budget(request: Request, budget_id: int, store: Store):
    budget = get_budget_or_404(store, budget_id)
    values = {"category_id": str(budget.category_id), "month": month_param(budget.month),
              "limit_amount": str(budget.limit_amount)}
    return render_form(request, store, values, {}, budget)


@router.post("/{budget_id}/edit")
async def update_budget(request: Request, budget_id: int, store: Store):
    budget = get_budget_or_404(store, budget_id)
    form, errors, values = await parse_form(request, BudgetForm)
    if form is None:
        return render_form(request, store, values, errors, budget, status_code=422)
    budget.category_id, budget.month = form.category_id, parse_month(form.month)
    budget.limit_amount = form.limit_amount
    flash(request, "Бюджет сохранён")
    return redirect(request, f"/budgets?month={form.month}")


@router.post("/{budget_id}/delete")
async def delete_budget(request: Request, budget_id: int, store: Store):
    budget = get_budget_or_404(store, budget_id)
    del store.budgets[budget_id]
    flash(request, "Бюджет удалён", "warning")
    return redirect(request, f"/budgets?month={month_param(budget.month)}")


@router.post("/copy")
async def copy_previous(request: Request, store: Store, month: str | None = None):
    current = parse_month(month)
    copied = finance.copy_budgets(store, current)
    if copied:
        flash(request, f"Скопировано бюджетов: {copied}")
    else:
        flash(request, "Нечего копировать: в прошлом месяце нет новых бюджетов", "info")
    return redirect(request, f"/budgets?month={month_param(current)}")
