from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.budget_service import BudgetService
from core.dependencies import get_current_user, get_db
from models.user import User
from repositories.budget_repository import BudgetRepository
from repositories.category_repository import CategoryRepository
from repositories.transaction_repository import TransactionRepository
from schemas.budget import (
    BudgetCreate,
    BudgetResponse,
    BudgetStatusResponse,
    BudgetUpdate,
)

router = APIRouter(prefix="/budgets", tags=["budgets"])
budget_service = BudgetService(
    BudgetRepository(),
    CategoryRepository(),
    TransactionRepository(),
)


@router.post("", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
async def create_budget(
    budget_in: BudgetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await budget_service.create_budget(db, current_user.id, budget_in)


@router.get("", response_model=list[BudgetResponse])
async def get_budgets(
    active_only: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await budget_service.get_budgets(db, current_user.id, active_only)


@router.get("/{budget_id}", response_model=BudgetResponse)
async def get_budget(
    budget_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await budget_service.get_budget(db, budget_id, current_user.id)


@router.get("/{budget_id}/status", response_model=BudgetStatusResponse)
async def get_budget_status(
    budget_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await budget_service.get_budget_status(db, budget_id, current_user.id)


@router.patch("/{budget_id}", response_model=BudgetResponse)
async def update_budget(
    budget_id: int,
    budget_in: BudgetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await budget_service.update_budget(db, budget_id, current_user.id, budget_in)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_budget(
    budget_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await budget_service.delete_budget(db, budget_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
