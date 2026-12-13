from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import (
    BudgetNotFoundError,
    CategoryNotFoundError,
    InvalidBudgetCategoryError,
)
from models.budget import Budget
from repositories.budget_repository import BudgetRepository
from repositories.category_repository import CategoryRepository
from repositories.transaction_repository import TransactionRepository
from schemas.budget import BudgetCreate, BudgetUpdate


class BudgetService:
    def __init__(
        self,
        budget_repo: BudgetRepository,
        category_repo: CategoryRepository,
        transaction_repo: TransactionRepository,
    ) -> None:
        self.budget_repo = budget_repo
        self.category_repo = category_repo
        self.transaction_repo = transaction_repo

    async def create_budget(
        self, db: AsyncSession, user_id: int, budget_in: BudgetCreate
    ) -> Budget:
        category = await self.category_repo.get(db, id=budget_in.category_id)
        if not category:
            raise CategoryNotFoundError("Категория не найдена")

        if category.type != "expense":
            raise InvalidBudgetCategoryError(
                "Бюджет можно установить только для категории расходов (expense)"
            )

        budget_data = budget_in.model_dump()
        budget_data["user_id"] = user_id
        return await self.budget_repo.create(db, obj_in=budget_data)

    async def get_budgets(
        self, db: AsyncSession, user_id: int, active_only: bool = False
    ) -> list[Budget]:
        if active_only:
            now = datetime.now(timezone.utc)
            return await self.budget_repo.get_active_budgets(
                db, user_id=user_id, current_date=now
            )
        return await self.budget_repo.get_user_budgets(db, user_id=user_id)

    async def get_budget(
        self, db: AsyncSession, budget_id: int, user_id: int
    ) -> Budget:
        budget = await self.budget_repo.get_user_budget(
            db, budget_id=budget_id, user_id=user_id
        )
        if not budget:
            raise BudgetNotFoundError("Бюджет не найден")
        return budget

    async def update_budget(
        self,
        db: AsyncSession,
        budget_id: int,
        user_id: int,
        budget_in: BudgetUpdate,
    ) -> Budget:
        budget = await self.get_budget(db, budget_id=budget_id, user_id=user_id)
        update_data = budget_in.model_dump(exclude_unset=True)

        if "category_id" in update_data:
            category = await self.category_repo.get(db, id=update_data["category_id"])
            if not category:
                raise CategoryNotFoundError("Категория не найдена")
            if category.type != "expense":
                raise InvalidBudgetCategoryError(
                    "Бюджет можно установить только для категории расходов (expense)"
                )

        return await self.budget_repo.update(db, db_obj=budget, obj_in=update_data)

    async def get_budget_status(
        self, db: AsyncSession, budget_id: int, user_id: int
    ) -> dict:
        budget = await self.get_budget(db, budget_id=budget_id, user_id=user_id)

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

    async def delete_budget(
        self, db: AsyncSession, budget_id: int, user_id: int
    ) -> None:
        budget = await self.get_budget(db, budget_id=budget_id, user_id=user_id)
        await self.budget_repo.delete(db, id=budget.id)
