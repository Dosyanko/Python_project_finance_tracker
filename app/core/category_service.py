from core.exceptions import (
    CategoryAlreadyExistsError,
    CategoryInUseError,
    CategoryNotFoundError,
)
from models.category import Category
from repositories.category_repository import CategoryRepository
from schemas.category import CategoryCreate, CategoryUpdate
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


class CategoryService:
    def __init__(self, category_repo: CategoryRepository) -> None:
        self.category_repo = category_repo

    async def create_category(
        self, db: AsyncSession, category_in: CategoryCreate
    ) -> Category:
        existing = await self.category_repo.get_by_name(db, name=category_in.name)
        if existing:
            raise CategoryAlreadyExistsError("Категория с таким названием уже существует")
        return await self.category_repo.create(db, obj_in=category_in.model_dump())

    async def get_categories(
        self, db: AsyncSession, category_type: str | None = None
    ) -> list[Category]:
        if category_type:
            return await self.category_repo.get_by_type(db, category_type=category_type)
        return await self.category_repo.get_all(db, skip=0, limit=100)

    async def get_category(self, db: AsyncSession, category_id: int) -> Category:
        category = await self.category_repo.get(db, id=category_id)
        if not category:
            raise CategoryNotFoundError("Категория не найдена")
        return category

    async def update_category(
        self, db: AsyncSession, category_id: int, category_in: CategoryUpdate
    ) -> Category:
        category = await self.get_category(db, category_id=category_id)
        update_data = category_in.model_dump(exclude_unset=True)

        if "name" in update_data:
            existing = await self.category_repo.get_by_name(db, name=update_data["name"])
            if existing and existing.id != category.id:
                raise CategoryAlreadyExistsError("Категория с таким названием уже существует")

        if (
            "type" in update_data
            and update_data["type"] != category.type
            and await self.category_repo.is_in_use(db, category_id=category.id)
        ):
            raise CategoryInUseError(
                "Невозможно изменить тип категории, которая используется в транзакциях или бюджетах"
            )

        return await self.category_repo.update(db, db_obj=category, obj_in=update_data)

    async def delete_category(self, db: AsyncSession, category_id: int) -> None:
        category = await self.get_category(db, category_id=category_id)
        if await self.category_repo.is_in_use(db, category_id=category.id):
            raise CategoryInUseError(
                "Невозможно удалить категорию: она используется в транзакциях или бюджетах"
            )

        try:
            await self.category_repo.delete(db, id=category.id)
        except IntegrityError as exc:
            await db.rollback()
            raise CategoryInUseError(
                "Невозможно удалить категорию: она используется в транзакциях или бюджетах"
            ) from exc
