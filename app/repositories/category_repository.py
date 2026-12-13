from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.category import Category
from repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    def __init__(self) -> None:
        super().__init__(Category)

    async def get_by_name(self, db: AsyncSession, name: str) -> Category | None:
        stmt = select(Category).where(Category.name == name)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_type(self, db: AsyncSession, category_type: str) -> list[Category]:
        stmt = select(Category).where(Category.type == category_type)
        result = await db.execute(stmt)
        return list(result.scalars().all())
