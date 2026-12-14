from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pandas as pd
from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.budget import Budget
from models.category import Category
from models.transaction import Transaction
from models.wallet import Wallet
from repositories.transaction_repository import TransactionRepository
from views.budgets import BudgetRow
from views.formatting import signed_amount

PALETTE = [
    "#2563eb", "#16a34a", "#ea580c", "#9333ea", "#0891b2",
    "#db2777", "#ca8a04", "#4f46e5", "#059669", "#dc2626",
]
ZERO = Decimal("0.00")


def category_color(category_id: int) -> str:
    return PALETTE[(category_id - 1) % len(PALETTE)]


def day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def day_end(day: date) -> datetime:
    return datetime.combine(day, time.max, tzinfo=UTC)


def to_date(moment: datetime) -> date:
    return moment.date()


@dataclass(frozen=True)
class TxRow:
    id: int
    date: date
    description: str
    wallet_id: int
    wallet_name: str
    currency: str
    category_id: int
    category_name: str
    category_color: str
    transaction_type: str
    amount: Decimal

    @property
    def signed(self) -> Decimal:
        return signed_amount(self.amount, self.transaction_type)


@dataclass(frozen=True)
class TxSearch:
    q: str = ""
    wallet_id: int | None = None
    category_id: int | None = None
    tx_type: str | None = None
    date_from: date | None = None
    date_to: date | None = None


@dataclass(frozen=True)
class BudgetCard(BudgetRow):
    start_date: date | None = None
    end_date: date | None = None

    @property
    def is_active(self) -> bool:
        today = date.today()
        return bool(self.start_date and self.end_date
                    and self.start_date <= today <= self.end_date)


async def wallets(db: AsyncSession, user_id: int) -> list[Wallet]:
    stmt = select(Wallet).where(Wallet.user_id == user_id).order_by(Wallet.name, Wallet.id)
    return list((await db.scalars(stmt)).all())


async def balances_by_currency(db: AsyncSession, user_id: int) -> list[tuple[str, Decimal]]:
    stmt = (
        select(Wallet.currency, func.sum(Wallet.balance))
        .where(Wallet.user_id == user_id)
        .group_by(Wallet.currency)
        .order_by(Wallet.currency)
    )
    return [(currency, Decimal(total)) for currency, total in (await db.execute(stmt)).all()]


async def categories(db: AsyncSession, category_type: str | None = None) -> list[Category]:
    stmt = select(Category).order_by(Category.type, Category.name)
    if category_type:
        stmt = stmt.where(Category.type == category_type)
    return list((await db.scalars(stmt)).all())


async def category_usage(db: AsyncSession) -> dict[int, int]:
    usage: dict[int, int] = {}
    for model in (Transaction, Budget):
        stmt = select(model.category_id, func.count()).group_by(model.category_id)
        for category_id, count in (await db.execute(stmt)).all():
            usage[category_id] = usage.get(category_id, 0) + count
    return usage


def _tx_conditions(user_id: int, search: TxSearch) -> list:
    conditions = [Wallet.user_id == user_id]
    if search.wallet_id is not None:
        conditions.append(Transaction.account_id == search.wallet_id)
    if search.category_id is not None:
        conditions.append(Transaction.category_id == search.category_id)
    if search.tx_type:
        conditions.append(Transaction.transaction_type == search.tx_type)
    if search.date_from:
        conditions.append(Transaction.date >= day_start(search.date_from))
    if search.date_to:
        conditions.append(Transaction.date <= day_end(search.date_to))
    if search.q:
        pattern = f"%{search.q}%"
        conditions.append(or_(Transaction.description.ilike(pattern),
                              Category.name.ilike(pattern)))
    return conditions


def _tx_base(user_id: int, search: TxSearch) -> Select:
    return (
        select(Transaction, Wallet.name, Wallet.currency, Category.name)
        .join(Wallet, Transaction.account_id == Wallet.id)
        .join(Category, Transaction.category_id == Category.id)
        .where(and_(*_tx_conditions(user_id, search)))
    )


def _to_row(tx: Transaction, wallet_name: str, currency: str, category_name: str) -> TxRow:
    return TxRow(
        id=tx.id,
        date=to_date(tx.date),
        description=tx.description or "",
        wallet_id=tx.account_id,
        wallet_name=wallet_name,
        currency=currency,
        category_id=tx.category_id,
        category_name=category_name,
        category_color=category_color(tx.category_id),
        transaction_type=tx.transaction_type,
        amount=tx.amount,
    )


async def search_transactions(
    db: AsyncSession, user_id: int, search: TxSearch, offset: int = 0, limit: int = 20
) -> tuple[list[TxRow], int]:
    base = _tx_base(user_id, search)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    stmt = (base.order_by(Transaction.date.desc(), Transaction.id.desc())
            .offset(offset).limit(limit))
    rows = [_to_row(*row) for row in (await db.execute(stmt)).all()]
    return rows, total


async def recent_transactions(db: AsyncSession, user_id: int, limit: int = 8) -> list[TxRow]:
    rows, _ = await search_transactions(db, user_id, TxSearch(), limit=limit)
    return rows


async def get_transaction_row(db: AsyncSession, user_id: int, tx_id: int) -> TxRow | None:
    stmt = _tx_base(user_id, TxSearch()).where(Transaction.id == tx_id)
    row = (await db.execute(stmt)).first()
    return _to_row(*row) if row else None


async def period_totals(
    db: AsyncSession, user_id: int, start: date, end: date
) -> tuple[Decimal, Decimal]:
    def total_of(kind: str):
        return func.coalesce(
            func.sum(case((Transaction.transaction_type == kind, Transaction.amount))), ZERO
        )

    stmt = (
        select(total_of("income"), total_of("expense"))
        .join(Wallet, Transaction.account_id == Wallet.id)
        .where(Wallet.user_id == user_id,
               Transaction.date >= day_start(start),
               Transaction.date <= day_end(end))
    )
    income, expense = (await db.execute(stmt)).one()
    return Decimal(income), Decimal(expense)


async def daily_totals(db: AsyncSession, user_id: int, start: date, end: date) -> pd.DataFrame:
    stmt = (
        select(Transaction.date, Transaction.transaction_type, Transaction.amount)
        .join(Wallet, Transaction.account_id == Wallet.id)
        .where(Wallet.user_id == user_id,
               Transaction.date >= day_start(start),
               Transaction.date <= day_end(end))
    )
    days = pd.date_range(start, end, freq="D")
    frame = pd.DataFrame(0.0, index=days, columns=["income", "expenses"])
    for moment, kind, amount in (await db.execute(stmt)).all():
        column = "income" if kind == "income" else "expenses"
        frame.loc[pd.Timestamp(to_date(moment)), column] += float(amount)
    frame.index.name = "day"
    return frame.reset_index()


async def spending_by_category(
    db: AsyncSession, user_id: int, start: date, end: date
) -> pd.DataFrame:
    total = func.sum(Transaction.amount)
    stmt = (
        select(Category.id, Category.name, total)
        .join(Transaction, Transaction.category_id == Category.id)
        .join(Wallet, Transaction.account_id == Wallet.id)
        .where(Wallet.user_id == user_id,
               Transaction.transaction_type == "expense",
               Transaction.date >= day_start(start),
               Transaction.date <= day_end(end))
        .group_by(Category.id, Category.name)
        .order_by(total.desc())
    )
    rows = [
        {"category": name, "total": float(amount), "color": category_color(category_id)}
        for category_id, name, amount in (await db.execute(stmt)).all()
    ]
    return pd.DataFrame(rows, columns=["category", "total", "color"])


async def budget_cards(
    db: AsyncSession, user_id: int, active_only: bool = False
) -> list[BudgetCard]:
    stmt = (
        select(Budget, Category.name)
        .join(Category, Budget.category_id == Category.id)
        .where(Budget.user_id == user_id)
        .order_by(Budget.start_date.desc(), Category.name)
    )
    if active_only:
        now = datetime.now(UTC)
        stmt = stmt.where(Budget.start_date <= now, Budget.end_date >= now)
    tx_repo = TransactionRepository()
    cards = []
    for budget, category_name in (await db.execute(stmt)).all():
        spent = await tx_repo.get_spent_amount_by_category(
            db, user_id=user_id, category_id=budget.category_id,
            start_date=budget.start_date, end_date=budget.end_date,
        )
        cards.append(BudgetCard(
            category=category_name,
            cat_color=category_color(budget.category_id),
            spent=spent,
            limit=budget.amount,
            budget_id=budget.id,
            start_date=to_date(budget.start_date),
            end_date=to_date(budget.end_date),
        ))
    return cards


def month_bounds(today: date | None = None) -> tuple[date, date]:
    today = today or date.today()
    start = today.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return start, next_month - timedelta(days=1)
