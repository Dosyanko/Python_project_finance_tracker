from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.core.dependencies import Store
from app.core.templates import templates
from app.repositories.memory import Category
from app.schemas.forms import CategoryForm
from app.services import finance
from app.views.flash import flash
from app.views.form_utils import parse_form
from app.views.http import redirect
from app.views.styles import CATEGORY_KIND_LABELS

router = APIRouter(prefix="/categories", include_in_schema=False)
KIND_OPTIONS = list(CATEGORY_KIND_LABELS.items())


def render_form(request: Request, values: dict, errors: dict, category: Category | None = None,
                status_code: int = 200):
    context = {"values": values, "errors": errors, "category": category,
               "kind_options": KIND_OPTIONS}
    return templates.TemplateResponse(request=request, name="categories/form.html",
                                      context=context, status_code=status_code)


def get_category_or_404(store, category_id: int) -> Category:
    category = store.categories.get(category_id)
    if category is None:
        raise HTTPException(404)
    return category


@router.get("", response_class=HTMLResponse)
async def category_list(request: Request, store: Store):
    groups = [(label, finance.sorted_categories(store, kind)) for kind, label in KIND_OPTIONS]
    return templates.TemplateResponse(request=request, name="categories/list.html",
                                      context={"groups": groups})


@router.get("/new", response_class=HTMLResponse)
async def new_category(request: Request):
    return render_form(request, {"kind": "expense", "color": "#22c55e"}, {})


@router.post("/new")
async def create_category(request: Request, store: Store):
    form, errors, values = await parse_form(request, CategoryForm)
    if form is None:
        return render_form(request, values, errors, status_code=422)
    store.add_category(form.name, form.kind, form.color)
    flash(request, f"Категория «{form.name}» создана")
    return redirect(request, "/categories")


@router.get("/{category_id}/edit", response_class=HTMLResponse)
async def edit_category(request: Request, category_id: int, store: Store):
    category = get_category_or_404(store, category_id)
    values = {"name": category.name, "kind": category.kind, "color": category.color}
    return render_form(request, values, {}, category)


@router.post("/{category_id}/edit")
async def update_category(request: Request, category_id: int, store: Store):
    category = get_category_or_404(store, category_id)
    form, errors, values = await parse_form(request, CategoryForm)
    if form is None:
        return render_form(request, values, errors, category, status_code=422)
    category.name, category.kind, category.color = form.name, form.kind, form.color
    flash(request, f"Категория «{form.name}» сохранена")
    return redirect(request, "/categories")


@router.post("/{category_id}/delete")
async def delete_category(request: Request, category_id: int, store: Store):
    category = get_category_or_404(store, category_id)
    store.delete_category(category_id)
    flash(request, f"Категория «{category.name}» удалена", "warning")
    return redirect(request, "/categories")
