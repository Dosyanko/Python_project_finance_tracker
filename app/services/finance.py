from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd

from app.core.dates import month_end, month_shift
from app.repositories.memory import Account, Budget, Category, MemoryStore, Transaction
from app.views.budgets import BudgetRow
from app.views.formatting import signed_amount
from app.views.styles import account_style, account_type_label

UNCATEGORIZED_COLOR = "#cbd5e1"


@dataclass(frozen=True)
class AccountCard:
    id: int
    name: str
    type: str
    type_label: str
    currency: str
    balance: Decimal
    tone: str
    icon: str


@dataclass(frozen=True)
class TxRow:
    id: int
    date: date
    description: str
    payee: str
    account_name: str
    category_id: int | None
    category_name: str
    category_color: str
    signed: Decimal
    currency: str


@dataclass(frozen=True)
class TxFilters:
    q: str = ""
    account: int | None = None
    category: int | None = None
    uncategorized: bool = False
    month: date | None = None


@dataclass(frozen=True)
class PayeeRow:
    payee: str
    total: Decimal
    count: int


def account_balance(store: MemoryStore, account: Account) -> Decimal:
    total = account.initial_balance
    for tx in store.transactions.values():
        if tx.account_id == account.id:
            total += signed_amount(tx.amount, tx.type)
    return total


def account_cards(store: MemoryStore) -> list[AccountCard]:
    cards = []
    for account in sorted(store.accounts.values(), key=lambda a: a.id):
        tone, icon = account_style(account.type)
        cards.append(AccountCard(
            id=account.id, name=account.name, type=account.type,
            type_label=account_type_label(account.type), currency=account.currency,
            balance=account_balance(store, account), tone=tone, icon=icon,
        ))
    return cards


def total_balance(store: MemoryStore) -> Decimal:
    return sum((account_balance(store, a) for a in store.accounts.values()), Decimal(0))


def sorted_categories(store: MemoryStore, kind: str | None = None) -> list[Category]:
    items = [c for c in store.categories.values() if kind is None or c.kind == kind]
    return sorted(items, key=lambda c: (c.kind != "expense", c.name.lower()))


def to_row(store: MemoryStore, tx: Transaction) -> TxRow:
    account = store.accounts.get(tx.account_id)
    category = store.categories.get(tx.category_id) if tx.category_id else None
    return TxRow(
        id=tx.id,
        date=tx.date,
        description=tx.description,
        payee=tx.payee,
        account_name=account.name if account else "—",
        category_id=tx.category_id,
        category_name=category.name if category else "Без категории",
        category_color=category.color if category else UNCATEGORIZED_COLOR,
        signed=signed_amount(tx.amount, tx.type),
        currency=account.currency if account else "BYN",
    )


def search_transactions(store: MemoryStore, filters: TxFilters) -> list[TxRow]:
    needle = filters.q.strip().lower()
    result = []
    for tx in store.transactions.values():
        if filters.account and tx.account_id != filters.account:
            continue
        if filters.uncategorized and tx.category_id is not None:
            continue
        if filters.category and tx.category_id != filters.category:
            continue
        if filters.month and not (filters.month <= tx.date <= month_end(filters.month)):
            continue
        if needle and needle not in f"{tx.description} {tx.payee}".lower():
            continue
        result.append(tx)
    result.sort(key=lambda t: (t.date, t.id), reverse=True)
    return [to_row(store, tx) for tx in result]


def recent_transactions(store: MemoryStore, limit: int = 8) -> list[TxRow]:
    return search_transactions(store, TxFilters())[:limit]


def uncategorized_count(store: MemoryStore) -> int:
    return sum(1 for t in store.transactions.values() if t.category_id is None)


def _in_range(tx: Transaction, start: date, end: date) -> bool:
    return start <= tx.date <= end


def period_totals(store: MemoryStore, start: date, end: date) -> tuple[Decimal, Decimal]:
    income = expenses = Decimal(0)
    for tx in store.transactions.values():
        if not _in_range(tx, start, end):
            continue
        if tx.type == "income":
            income += tx.amount
        elif tx.type == "expense":
            expenses += tx.amount
    return income, expenses


def monthly_totals(store: MemoryStore, start: date, end: date) -> pd.DataFrame:
    rows = [
        {"month": tx.date.replace(day=1),
         "income": float(tx.amount) if tx.type == "income" else 0.0,
         "expenses": float(tx.amount) if tx.type == "expense" else 0.0}
        for tx in store.transactions.values() if _in_range(tx, start, end)
    ]
    return pd.DataFrame(rows, columns=["month", "income", "expenses"])


def spending_by_category(store: MemoryStore, start: date, end: date) -> pd.DataFrame:
    totals: dict[int | None, Decimal] = defaultdict(Decimal)
    for tx in store.transactions.values():
        if tx.type == "expense" and _in_range(tx, start, end):
            totals[tx.category_id] += tx.amount
    rows = []
    for category_id, total in totals.items():
        category = store.categories.get(category_id) if category_id else None
        rows.append({
            "category": category.name if category else "Без категории",
            "total": float(total),
            "color": category.color if category else UNCATEGORIZED_COLOR,
        })
    return pd.DataFrame(rows, columns=["category", "total", "color"])


def top_payees(store: MemoryStore, start: date, end: date, limit: int = 8) -> list[PayeeRow]:
    expenses = pd.DataFrame(
        [{"payee": tx.payee or tx.description, "amount": tx.amount}
         for tx in store.transactions.values()
         if tx.type == "expense" and _in_range(tx, start, end)],
        columns=["payee", "amount"],
    )
    if expenses.empty:
        return []
    grouped = (expenses.groupby("payee")["amount"]
               .agg(total="sum", count="count")
               .sort_values("total", ascending=False)
               .head(limit))
    return [PayeeRow(str(payee), Decimal(row["total"]), int(row["count"]))
            for payee, row in grouped.iterrows()]


def budget_rows(store: MemoryStore, month: date) -> list[BudgetRow]:
    end = month_end(month)
    spent: dict[int, Decimal] = defaultdict(Decimal)
    for tx in store.transactions.values():
        if tx.type == "expense" and tx.category_id and _in_range(tx, month, end):
            spent[tx.category_id] += tx.amount
    rows = []
    for budget in store.budgets.values():
        if budget.month != month or budget.category_id not in store.categories:
            continue
        category = store.categories[budget.category_id]
        rows.append(BudgetRow(category.name, category.color, spent[budget.category_id],
                              budget.limit_amount, budget.id))
    return sorted(rows, key=lambda r: r.percent, reverse=True)


def copy_budgets(store: MemoryStore, month: date) -> int:
    previous = month_shift(month, -1)
    copied = 0
    for budget in list(store.budgets.values()):
        if budget.month == previous and store.find_budget(budget.category_id, month) is None:
            store.add_budget(budget.category_id, month, budget.limit_amount)
            copied += 1
    return copied


def save_budget(store: MemoryStore, category_id: int, month: date, limit: Decimal) -> Budget:
    existing = store.find_budget(category_id, month)
    if existing:
        existing.limit_amount = limit
        return existing
    return store.add_budget(category_id, month, limit)
