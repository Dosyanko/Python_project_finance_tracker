from models.budget import Budget
from models.category import Category
from models.transaction import Transaction
from repositories.base import BaseRepository
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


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

    async def is_in_use(self, db: AsyncSession, category_id: int) -> bool:
        tx_stmt = (
            select(Transaction.id)
            .where(Transaction.category_id == category_id)
            .limit(1)
        )
        tx_result = await db.execute(tx_stmt)
        if tx_result.scalar_one_or_none() is not None:
            return True

        budget_stmt = (
            select(Budget.id)
            .where(Budget.category_id == category_id)
            .limit(1)
        )
        budget_result = await db.execute(budget_stmt)
        return budget_result.scalar_one_or_none() is not None
