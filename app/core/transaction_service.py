from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import (
    CategoryNotFoundError,
    InsufficientFundsError,
    InvalidTransactionTypeError,
    TransactionNotFoundError,
    WalletNotFoundError,
)
from models.transaction import Transaction
from repositories.category_repository import CategoryRepository
from repositories.transaction_repository import TransactionRepository
from repositories.wallet_repository import WalletRepository
from schemas.transaction import TransactionCreate, TransactionUpdate


class TransactionService:
    def __init__(
        self,
        transaction_repo: TransactionRepository,
        wallet_repo: WalletRepository,
        category_repo: CategoryRepository,
    ) -> None:
        self.transaction_repo = transaction_repo
        self.wallet_repo = wallet_repo
        self.category_repo = category_repo

    async def create_transaction(
        self,
        db: AsyncSession,
        user_id: int,
        transaction_in: TransactionCreate,
    ) -> Transaction:
        wallet = await self.wallet_repo.get_user_wallet(
            db, wallet_id=transaction_in.wallet_id, user_id=user_id
        )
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
        tx_data["account_id"] = tx_data.pop("wallet_id")
        if tx_data["date"] is None:
            tx_data["date"] = datetime.now(timezone.utc)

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

    async def get_transaction(
        self, db: AsyncSession, transaction_id: int, user_id: int
    ) -> Transaction:
        transaction = await self.transaction_repo.get_user_transaction(
            db, transaction_id=transaction_id, user_id=user_id
        )
        if not transaction:
            raise TransactionNotFoundError("Транзакция не найдена")
        return transaction

    async def update_transaction(
        self,
        db: AsyncSession,
        transaction_id: int,
        user_id: int,
        transaction_in: TransactionUpdate,
    ) -> Transaction:
        transaction = await self.get_transaction(
            db, transaction_id=transaction_id, user_id=user_id
        )
        update_data = transaction_in.model_dump(exclude_unset=True)

        if "category_id" in update_data:
            category = await self.category_repo.get(db, id=update_data["category_id"])
            if not category:
                raise CategoryNotFoundError("Категория не найдена")
            if category.type != transaction.transaction_type:
                raise InvalidTransactionTypeError(
                    "Тип категории не совпадает с типом транзакции"
                )

        if "amount" in update_data:
            new_amount: Decimal = update_data["amount"]
            wallet = await self.wallet_repo.get_user_wallet(
                db, wallet_id=transaction.account_id, user_id=user_id
            )
            if wallet:
                if transaction.transaction_type == "income":
                    new_balance = wallet.balance - transaction.amount + new_amount
                else:
                    new_balance = wallet.balance + transaction.amount - new_amount
                if new_balance < Decimal("0.00"):
                    raise InsufficientFundsError("Недостаточно средств на балансе кошелька")
                wallet.balance = new_balance
                db.add(wallet)

        return await self.transaction_repo.update(
            db, db_obj=transaction, obj_in=update_data
        )

    async def delete_transaction(
        self, db: AsyncSession, transaction_id: int, user_id: int
    ) -> None:
        transaction = await self.get_transaction(
            db, transaction_id=transaction_id, user_id=user_id
        )

        wallet = await self.wallet_repo.get_user_wallet(
            db, wallet_id=transaction.account_id, user_id=user_id
        )
        if wallet:
            if transaction.transaction_type == "income":
                if wallet.balance < transaction.amount:
                    raise InsufficientFundsError(
                        "Невозможно удалить доход: баланс кошелька станет отрицательным"
                    )
                wallet.balance -= transaction.amount
            elif transaction.transaction_type == "expense":
                wallet.balance += transaction.amount
            db.add(wallet)

        await self.transaction_repo.delete(db, id=transaction.id)
