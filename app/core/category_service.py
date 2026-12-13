from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CategoryAlreadyExistsError, CategoryNotFoundError
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreate


class CategoryService:
    def __init__(self, category_repo: CategoryRepository) -> None:
        self.category_repo = category_repo

    async def create_category(self, db: AsyncSession, category_in: CategoryCreate) -> Category:
        existing = await self.category_repo.get_by_name(db, name=category_in.name)
        if existing:
            raise CategoryAlreadyExistsError("Категория с таким названием уже существует")
        return await self.category_repo.create(db, obj_in=category_in.model_dump())

    async def get_categories(self, db: AsyncSession, category_type: str | None = None) -> list[Category]:
        if category_type:
            return await self.category_repo.get_by_type(db, category_type=category_type)
        return await self.category_repo.get_all(db, skip=0, limit=100)

    async def get_category(self, db: AsyncSession, category_id: int) -> Category:
        category = await self.category_repo.get(db, id=category_id)
        if not category:
            raise CategoryNotFoundError("Категория не найдена")
        return category

    async def delete_category(self, db: AsyncSession, category_id: int) -> None:
        category = await self.get_category(db, category_id=category_id)
        await self.category_repo.delete(db, id=category.id)