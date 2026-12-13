from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _comma_to_dot(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace(" ", "").replace(",", ".")
    return value


class AccountForm(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    type: str = Field(pattern=r"^(checking|savings|credit|cash)$")
    currency: str = Field(default="BYN", pattern=r"^[A-Z]{3}$")
    initial_balance: Decimal = Field(default=Decimal(0), max_digits=12, decimal_places=2)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("currency", mode="before")
    @classmethod
    def upper_currency(cls, value: Any) -> Any:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("initial_balance", mode="before")
    @classmethod
    def parse_balance(cls, value: Any) -> Any:
        return _comma_to_dot(value) or "0"


class CategoryForm(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    kind: str = Field(pattern=r"^(income|expense)$")
    color: str = Field(default="#64748b", pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class TransactionForm(BaseModel):
    account_id: int
    category_id: int | None = None
    type: str = Field(pattern=r"^(income|expense)$")
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    date: date
    description: str = Field(default="", max_length=200)
    payee: str = Field(default="", max_length=100)

    @field_validator("category_id", mode="before")
    @classmethod
    def empty_category(cls, value: Any) -> Any:
        return _blank_to_none(value)

    @field_validator("amount", mode="before")
    @classmethod
    def parse_amount(cls, value: Any) -> Any:
        return _comma_to_dot(value)


class BudgetForm(BaseModel):
    category_id: int
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    limit_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

    @field_validator("limit_amount", mode="before")
    @classmethod
    def parse_limit(cls, value: Any) -> Any:
        return _comma_to_dot(value)


class TxQuery(BaseModel):
    q: str = ""
    account: int | None = None
    category: str | None = None
    month: str | None = None
    page: int = Field(default=1, ge=1)

    @field_validator("account", "category", "month", mode="before")
    @classmethod
    def empty_to_none(cls, value: Any) -> Any:
        return _blank_to_none(value)

    def params(self) -> dict[str, Any]:
        return {"q": self.q, "account": self.account, "category": self.category,
                "month": self.month}
