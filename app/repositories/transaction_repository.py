from datetime import datetime
from decimal import Decimal
import math
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.category import Category
from models.transaction import Transaction
from models.wallet import Wallet
from repositories.base import BaseRepository


class TransactionRepository(BaseRepository[Transaction]):
    def __init__(self) -> None:
        super().__init__(Transaction)

    async def get_user_transaction(
        self, db: AsyncSession, transaction_id: int, user_id: int
    ) -> Transaction | None:
        stmt = (
            select(Transaction)
            .join(Wallet, Transaction.account_id == Wallet.id)
            .where(
                and_(
                    Transaction.id == transaction_id,
                    Wallet.user_id == user_id,
                )
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_filtered(
        self,
        db: AsyncSession,
        user_id: int,
        wallet_id: int | None = None,
        category_id: int | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        q: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[Transaction]:
        conditions = [Wallet.user_id == user_id]

        if wallet_id is not None:
            conditions.append(Transaction.account_id == wallet_id)
        if category_id is not None:
            conditions.append(Transaction.category_id == category_id)
        if start_date is not None:
            conditions.append(Transaction.date >= start_date)
        if end_date is not None:
            conditions.append(Transaction.date <= end_date)
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            conditions.append(
                or_(
                    Transaction.description.ilike(pattern),
                    Category.name.ilike(pattern),
                    Wallet.name.ilike(pattern),
                )
            )

        stmt = (
            select(Transaction)
            .join(Wallet, Transaction.account_id == Wallet.id)
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(and_(*conditions))
            .order_by(Transaction.date.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().unique().all())

    async def get_filtered_paginated(
        self,
        db: AsyncSession,
        user_id: int,
        wallet_id: int | None = None,
        category_id: int | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        conditions = [Wallet.user_id == user_id]

        if wallet_id is not None:
            conditions.append(Transaction.account_id == wallet_id)
        if category_id is not None:
            conditions.append(Transaction.category_id == category_id)
        if start_date is not None:
            conditions.append(Transaction.date >= start_date)
        if end_date is not None:
            conditions.append(Transaction.date <= end_date)
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            conditions.append(
                or_(
                    Transaction.description.ilike(pattern),
                    Category.name.ilike(pattern),
                    Wallet.name.ilike(pattern),
                )
            )

        count_stmt = (
            select(func.count(func.distinct(Transaction.id)))
            .select_from(Transaction)
            .join(Wallet, Transaction.account_id == Wallet.id)
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(and_(*conditions))
        )
        total = int((await db.execute(count_stmt)).scalar_one() or 0)
        pages = math.ceil(total / page_size) if total > 0 else 0

        offset = (page - 1) * page_size
        items_stmt = (
            select(Transaction)
            .join(Wallet, Transaction.account_id == Wallet.id)
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(and_(*conditions))
            .order_by(Transaction.date.desc(), Transaction.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list((await db.execute(items_stmt)).scalars().unique().all())

        return {
            "items": items,
            "total": total,
            "page": page,
            "pages": pages,
        }

    async def get_spent_amount_by_category(
        self,
        db: AsyncSession,
        user_id: int,
        category_id: int,
        start_date: datetime,
        end_date: datetime,
    ) -> Decimal:
        stmt = (
            select(func.coalesce(func.sum(Transaction.amount), Decimal("0.00")))
            .join(Wallet, Transaction.account_id == Wallet.id)
            .where(
                and_(
                    Wallet.user_id == user_id,
                    Transaction.category_id == category_id,
                    Transaction.transaction_type == "expense",
                    Transaction.date >= start_date,
                    Transaction.date <= end_date,
                )
            )
        )
        result = await db.execute(stmt)
        total = result.scalar_one()
        return Decimal(str(total))
