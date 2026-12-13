from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from exceptions import (BudgetNotFoundError,CategoryNotFoundError,InvalidBudgetCategoryError,)
from app.models.budget import Budget
from app.repositories.budget_repository import BudgetRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.budget import BudgetCreate


class BudgetService:
    def __init__(self,budget_repo: BudgetRepository,category_repo: CategoryRepository,transaction_repo: TransactionRepository,) -> None:
        self.budget_repo = budget_repo
        self.category_repo = category_repo
        self.transaction_repo = transaction_repo

    async def create_budget(self, db: AsyncSession, user_id: int, budget_in: BudgetCreate) -> Budget:
        category = await self.category_repo.get(db, id=budget_in.category_id)
        if not category:
            raise CategoryNotFoundError("Категория не найдена")

        if category.type != "expense":
            raise InvalidBudgetCategoryError("Бюджет можно установить только для категории расходов (expense)")

        budget_data = budget_in.model_dump()
        budget_data["user_id"] = user_id
        return await self.budget_repo.create(db, obj_in=budget_data)

    async def get_budgets(self, db: AsyncSession, user_id: int, active_only: bool = False) -> list[Budget]:
        if active_only:
            now = datetime.now(timezone.utc)
            return await self.budget_repo.get_active_budgets(db, user_id=user_id, current_date=now)
        return await self.budget_repo.get_user_budgets(db, user_id=user_id)

    async def get_budget_status(self, db: AsyncSession, budget_id: int, user_id: int) -> dict:
        budget = await self.budget_repo.get_user_budget(db, budget_id=budget_id, user_id=user_id)
        if not budget:
            raise BudgetNotFoundError("Бюджет не найден")

        spent: Decimal = await self.transaction_repo.get_spent_amount_by_category(
            db=db,
            user_id=user_id,
            category_id=budget.category_id,
            start_date=budget.start_date,
            end_date=budget.end_date,
        )
        remaining = budget.amount - spent

        return {
            "budget": budget,
            "limit": budget.amount,
            "spent": spent,
            "remaining": remaining,
            "is_exceeded": spent > budget.amount,
        }

    async def delete_budget(self, db: AsyncSession, budget_id: int, user_id: int) -> None:
        budget = await self.budget_repo.get_user_budget(db, budget_id=budget_id, user_id=user_id)
        if not budget:
            raise BudgetNotFoundError("Бюджет не найден")
        await self.budget_repo.delete(db, id=budget.id)