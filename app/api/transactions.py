from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_current_user, get_db
from core.transaction_service import TransactionService
from models.user import User
from repositories.category_repository import CategoryRepository
from repositories.transaction_repository import TransactionRepository
from repositories.wallet_repository import WalletRepository
from schemas.transaction import (
    TransactionCreate,
    TransactionResponse,
    TransactionUpdate,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])
transaction_repository = TransactionRepository()
transaction_service = TransactionService(
    transaction_repository,
    WalletRepository(),
    CategoryRepository(),
)


class PaginatedTransactionsResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    pages: int


@router.post(
    "", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED
)
async def create_transaction(
    transaction_in: TransactionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await transaction_service.create_transaction(
        db, current_user.id, transaction_in
    )


@router.get("", response_model=PaginatedTransactionsResponse)
async def get_transactions(
    q: str | None = Query(
        default=None,
        description="Поиск по описанию, названию категории и названию счёта",
    ),
    page: int = Query(default=1, ge=1, description="Номер страницы"),
    page_size: int = Query(default=20, ge=1, le=100, description="Размер страницы"),
    wallet_id: int | None = None,
    category_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await transaction_repository.get_filtered_paginated(
        db=db,
        user_id=current_user.id,
        wallet_id=wallet_id,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await transaction_service.get_transaction(
        db, transaction_id, current_user.id
    )


@router.patch("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: int,
    transaction_in: TransactionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await transaction_service.update_transaction(
        db, transaction_id, current_user.id, transaction_in
    )


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await transaction_service.delete_transaction(db, transaction_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
