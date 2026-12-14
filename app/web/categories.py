from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from core.category_service import CategoryService
from core.exceptions import CategoryAlreadyExistsError, CategoryNotFoundError
from core.templates import templates
from core.web_auth import Db, WebUser
from models.category import Category
from repositories.category_repository import CategoryRepository
from schemas.category import CategoryCreate, CategoryUpdate
from schemas.web_forms import CategoryForm
from services import ledger
from views.flash import flash
from views.form_utils import parse_form
from views.http import redirect
from views.styles import CATEGORY_KIND_LABELS

router = APIRouter(prefix="/categories", include_in_schema=False)
category_repo = CategoryRepository()
category_service = CategoryService(category_repo)
TYPE_OPTIONS = list(CATEGORY_KIND_LABELS.items())
DEFAULT_CATEGORIES = [
    ("Продукты", "expense"), ("Кафе и рестораны", "expense"), ("Транспорт", "expense"),
    ("Жильё и коммуналка", "expense"), ("Связь и интернет", "expense"),
    ("Здоровье", "expense"), ("Развлечения", "expense"), ("Одежда", "expense"),
    ("Зарплата", "income"), ("Подработка", "income"), ("Подарки", "income"),
]


def render_form(request: Request, values: dict, errors: dict, category: Category | None = None,
                used: int = 0, status_code: int = 200) -> Response:
    context = {"values": values, "errors": errors, "category": category, "used": used,
               "type_options": TYPE_OPTIONS}
    return templates.TemplateResponse(request=request, name="categories/form.html",
                                      context=context, status_code=status_code)


async def get_category_or_404(db: Db, category_id: int) -> Category:
    try:
        return await category_service.get_category(db, category_id=category_id)
    except CategoryNotFoundError as exc:
        raise HTTPException(404) from exc


async def name_taken(db: Db, name: str, exclude_id: int | None = None) -> bool:
    existing = await category_repo.get_by_name(db, name=name)
    return existing is not None and existing.id != exclude_id


@router.get("", response_class=HTMLResponse)
async def category_list(request: Request, user: WebUser, db: Db):
    usage = await ledger.category_usage(db)
    groups = [(label, await ledger.categories(db, kind)) for kind, label in TYPE_OPTIONS]
    context = {"groups": groups, "usage": usage, "color_of": ledger.category_color}
    return templates.TemplateResponse(request=request, name="categories/list.html",
                                      context=context)


@router.get("/new", response_class=HTMLResponse)
async def new_category(request: Request, user: WebUser):
    return render_form(request, {"type": "expense"}, {})


@router.post("/new")
async def create_category(request: Request, user: WebUser, db: Db):
    form, errors, values = await parse_form(request, CategoryForm)
    if form is None:
        return render_form(request, values, errors, status_code=422)
    try:
        await category_service.create_category(db, CategoryCreate(name=form.name, type=form.type))
    except CategoryAlreadyExistsError as exc:
        return render_form(request, values, {"name": exc.message}, status_code=409)
    flash(request, f"Категория «{form.name}» создана")
    return redirect(request, "/categories")


@router.post("/defaults")
async def add_defaults(request: Request, user: WebUser, db: Db):
    added = 0
    for name, kind in DEFAULT_CATEGORIES:
        if not await name_taken(db, name):
            await category_service.create_category(db, CategoryCreate(name=name, type=kind))
            added += 1
    if added:
        flash(request, f"Добавлено категорий: {added}")
    else:
        flash(request, "Стандартные категории уже есть", "info")
    return redirect(request, "/categories")


@router.get("/{category_id}/edit", response_class=HTMLResponse)
async def edit_category(request: Request, category_id: int, user: WebUser, db: Db):
    category = await get_category_or_404(db, category_id)
    used = (await ledger.category_usage(db)).get(category.id, 0)
    return render_form(request, {"name": category.name, "type": category.type}, {},
                       category, used)


@router.post("/{category_id}/edit")
async def update_category(request: Request, category_id: int, user: WebUser, db: Db):
    category = await get_category_or_404(db, category_id)
    used = (await ledger.category_usage(db)).get(category.id, 0)
    form, errors, values = await parse_form(request, CategoryForm)
    if form is not None and await name_taken(db, form.name, exclude_id=category.id):
        form, errors = None, {"name": "Категория с таким названием уже существует"}
    if form is not None and used and form.type != category.type:
        form, errors = None, {"type": "Нельзя сменить тип: категория уже используется"}
    if form is None:
        return render_form(request, values, errors, category, used, status_code=422)
    await category_service.update_category(db, category.id,
                                           CategoryUpdate(name=form.name, type=form.type))
    flash(request, f"Категория «{form.name}» сохранена")
    return redirect(request, "/categories")


@router.post("/{category_id}/delete")
async def delete_category(request: Request, category_id: int, user: WebUser, db: Db):
    category = await get_category_or_404(db, category_id)
    used = (await ledger.category_usage(db)).get(category.id, 0)
    if used:
        flash(request, f"Категорию «{category.name}» нельзя удалить: "
                       f"она используется в операциях или бюджетах ({used})", "danger")
        return redirect(request, "/categories")
    name = category.name
    await category_service.delete_category(db, category.id)
    flash(request, f"Категория «{name}» удалена", "warning")
    return redirect(request, "/categories")
