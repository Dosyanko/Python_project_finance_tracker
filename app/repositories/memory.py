from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class Account:
    id: int
    user_id: int
    name: str
    type: str
    currency: str
    initial_balance: Decimal


@dataclass
class Category:
    id: int
    user_id: int
    name: str
    kind: str
    color: str


@dataclass
class Transaction:
    id: int
    user_id: int
    account_id: int
    category_id: int | None
    type: str
    amount: Decimal
    date: date
    description: str
    payee: str = ""


@dataclass
class Budget:
    id: int
    user_id: int
    category_id: int
    month: date
    limit_amount: Decimal


@dataclass
class MemoryStore:
    accounts: dict[int, Account] = field(default_factory=dict)
    categories: dict[int, Category] = field(default_factory=dict)
    transactions: dict[int, Transaction] = field(default_factory=dict)
    budgets: dict[int, Budget] = field(default_factory=dict)
    _next_id: int = 0

    def next_id(self) -> int:
        self._next_id += 1
        return self._next_id

    def add_account(self, name: str, type: str, currency: str, initial_balance: Decimal) -> Account:
        account = Account(self.next_id(), name, type, currency, initial_balance)
        self.accounts[account.id] = account
        return account

    def delete_account(self, account_id: int) -> None:
        self.accounts.pop(account_id, None)
        for tx_id in [t.id for t in self.transactions.values() if t.account_id == account_id]:
            del self.transactions[tx_id]

    def add_category(self, name: str, kind: str, color: str) -> Category:
        category = Category(self.next_id(), name, kind, color)
        self.categories[category.id] = category
        return category

    def delete_category(self, category_id: int) -> None:
        self.categories.pop(category_id, None)
        for tx in self.transactions.values():
            if tx.category_id == category_id:
                tx.category_id = None
        for budget_id in [b.id for b in self.budgets.values() if b.category_id == category_id]:
            del self.budgets[budget_id]

    def add_transaction(self, **fields) -> Transaction:
        tx = Transaction(id=self.next_id(), **fields)
        self.transactions[tx.id] = tx
        return tx

    def add_budget(self, category_id: int, month: date, limit_amount: Decimal) -> Budget:
        budget = Budget(self.next_id(), category_id, month, limit_amount)
        self.budgets[budget.id] = budget
        return budget

    def find_budget(self, category_id: int, month: date) -> Budget | None:
        for budget in self.budgets.values():
            if budget.category_id == category_id and budget.month == month:
                return budget
        return None


EXPENSE_CATEGORIES = [
    ("Groceries", "#22c55e", 450),
    ("Transportation", "#3b82f6", 220),
    ("Dining Out", "#f97316", 150),
    ("Subscriptions", "#ec4899", 50),
    ("Shopping", "#eab308", 200),
    ("Housing", "#8b5cf6", 600),
]


def seed(store: MemoryStore, today: date | None = None) -> None:
    first_of_month = (today or date.today()).replace(day=1)
    store.add_category("Salary", "income", "#0ea5e9")
    store.add_category("Freelance", "income", "#14b8a6")
    for name, color, limit in EXPENSE_CATEGORIES:
        category = store.add_category(name, "expense", color)
        store.add_budget(category.id, first_of_month, Decimal(limit))


store = MemoryStore()
seed(store)
