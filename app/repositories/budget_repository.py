from datetime import datetime

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.budget import Budget
from repositories.base import BaseRepository


class BudgetRepository(BaseRepository[Budget]):
    def __init__(self) -> None:
        super().__init__(Budget)

    async def get_user_budgets(self, db: AsyncSession, user_id: int) -> list[Budget]:
        stmt = select(Budget).where(Budget.user_id == user_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_user_budget(
        self, db: AsyncSession, budget_id: int, user_id: int
    ) -> Budget | None:
        stmt = select(Budget).where(
            and_(Budget.id == budget_id, Budget.user_id == user_id)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_budgets(
        self, db: AsyncSession, user_id: int, current_date: datetime
    ) -> list[Budget]:
        stmt = select(Budget).where(
            and_(
                Budget.user_id == user_id,
                Budget.start_date <= current_date,
                Budget.end_date >= current_date,
            )
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())
