from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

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
            .join(Wallet, Transaction.wallet_id == Wallet.id)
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
        skip: int = 0,
        limit: int = 50,
    ) -> list[Transaction]:
        conditions = [Wallet.user_id == user_id]

        if wallet_id is not None:
            conditions.append(Transaction.wallet_id == wallet_id)
        if category_id is not None:
            conditions.append(Transaction.category_id == category_id)
        if start_date is not None:
            conditions.append(Transaction.created_at >= start_date)
        if end_date is not None:
            conditions.append(Transaction.created_at <= end_date)

        stmt = (
            select(Transaction)
            .join(Wallet, Transaction.wallet_id == Wallet.id)
            .where(and_(*conditions))
            .order_by(Transaction.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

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
            .join(Wallet, Transaction.wallet_id == Wallet.id)
            .where(
                and_(
                    Wallet.user_id == user_id,
                    Transaction.category_id == category_id,
                    Transaction.transaction_type == "expense",
                    Transaction.created_at >= start_date,
                    Transaction.created_at <= end_date,
                )
            )
        )
        result = await db.execute(stmt)
        total = result.scalar_one()
        return Decimal(str(total))
