from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (CategoryNotFoundError,InsufficientFundsError,InvalidTransactionTypeError,TransactionNotFoundError,WalletNotFoundError,)
from app.models.transaction import Transaction
from app.repositories.category_repository import CategoryRepository
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.wallet_repository import WalletRepository
from app.schemas.transaction import TransactionCreate


class TransactionService:
    def __init__(self,transaction_repo: TransactionRepository,wallet_repo: WalletRepository,category_repo: CategoryRepository,) -> None:
        self.transaction_repo = transaction_repo
        self.wallet_repo = wallet_repo
        self.category_repo = category_repo

    async def create_transaction(self,db: AsyncSession,user_id: int,transaction_in: TransactionCreate,) -> Transaction:
        wallet = await self.wallet_repo.get_user_wallet(db, wallet_id=transaction_in.wallet_id, user_id=user_id)
        if not wallet:
            raise WalletNotFoundError("Кошелёк не найден")

        category = await self.category_repo.get(db, id=transaction_in.category_id)
        if not category:
            raise CategoryNotFoundError("Категория не найдена")

        if category.type != transaction_in.transaction_type:
            raise InvalidTransactionTypeError(
                f"Тип транзакции ({transaction_in.transaction_type}) не совпадает "
                f"с типом категории ({category.type})"
            )

        amount: Decimal = transaction_in.amount

        if transaction_in.transaction_type == "expense":
            if wallet.balance < amount:
                raise InsufficientFundsError("Недостаточно средств на балансе кошелька")
            new_balance = wallet.balance - amount
        elif transaction_in.transaction_type == "income":
            new_balance = wallet.balance + amount
        else:
            raise InvalidTransactionTypeError("Некорректный тип транзакции")

        wallet.balance = new_balance
        db.add(wallet)

        tx_data = transaction_in.model_dump()
        return await self.transaction_repo.create(db, obj_in=tx_data)

    async def get_transactions(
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
        return await self.transaction_repo.get_filtered(
            db=db,
            user_id=user_id,
            wallet_id=wallet_id,
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            skip=skip,
            limit=limit,
        )

    async def delete_transaction(self, db: AsyncSession, transaction_id: int, user_id: int) -> None:
        transaction = await self.transaction_repo.get_user_transaction(
            db, transaction_id=transaction_id, user_id=user_id
        )
        if not transaction:
            raise TransactionNotFoundError("Транзакция не найдена")

        wallet = await self.wallet_repo.get_user_wallet(db, wallet_id=transaction.wallet_id, user_id=user_id)
        if wallet:
            if transaction.transaction_type == "income":
                if wallet.balance < transaction.amount:
                    raise InsufficientFundsError("Невозможно удалить доход: баланс кошелька станет отрицательным")
                wallet.balance -= transaction.amount
            elif transaction.transaction_type == "expense":
                wallet.balance += transaction.amount
            db.add(wallet)

        await self.transaction_repo.delete(db, id=transaction.id)