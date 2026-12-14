import re
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PASSWORD_MIN = 8
PASSWORD_MAX = 72
TX_TYPES = r"^(income|expense)$"


def blank_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def strip(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def comma_to_dot(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace(" ", "").replace(" ", "").replace(",", ".")
    return value


def check_email(value: str) -> str:
    value = value.strip().lower()
    if not EMAIL_RE.match(value) or len(value) > 255:
        raise PydanticCustomError("email", "Введите корректный email")
    return value


def check_password(value: str) -> str:
    if len(value) < PASSWORD_MIN:
        raise PydanticCustomError("password_short", f"Минимум {PASSWORD_MIN} символов")
    if len(value.encode()) > PASSWORD_MAX:
        raise PydanticCustomError("password_long", f"Максимум {PASSWORD_MAX} байта")
    return value


def check_same(value: str, info: ValidationInfo, other: str) -> str:
    if other in info.data and value != info.data[other]:
        raise PydanticCustomError("password_mismatch", "Пароли не совпадают")
    return value


class LoginForm(BaseModel):
    email: str
    password: str = Field(min_length=1)

    _email = field_validator("email")(check_email)


class RegisterForm(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str
    password: str
    password_confirm: str

    _strip = field_validator("name", mode="before")(strip)
    _email = field_validator("email")(check_email)
    _password = field_validator("password")(check_password)

    @field_validator("password_confirm")
    @classmethod
    def same_password(cls, value: str, info: ValidationInfo) -> str:
        return check_same(value, info, "password")


class ChangePasswordForm(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str
    new_password_confirm: str

    _password = field_validator("new_password")(check_password)

    @field_validator("new_password_confirm")
    @classmethod
    def same_password(cls, value: str, info: ValidationInfo) -> str:
        return check_same(value, info, "new_password")


class ResetRequestForm(BaseModel):
    email: str

    _email = field_validator("email")(check_email)


class ResetConfirmForm(BaseModel):
    email: str
    code: str
    new_password: str
    new_password_confirm: str

    _email = field_validator("email")(check_email)

    @field_validator("code", mode="before")
    @classmethod
    def six_digits(cls, value: Any) -> Any:
        value = strip(value)
        if not isinstance(value, str) or not re.fullmatch(r"\d{6}", value):
            raise PydanticCustomError("code", "Код состоит из 6 цифр")
        return value
    _password = field_validator("new_password")(check_password)

    @field_validator("new_password_confirm")
    @classmethod
    def same_password(cls, value: str, info: ValidationInfo) -> str:
        return check_same(value, info, "new_password")


class WalletForm(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    account_type: Literal["card", "cash"] = "card"
    currency: str = Field(default="BYN", pattern=r"^[A-Z]{3}$")
    balance: Decimal = Field(default=Decimal(0), ge=0, max_digits=13, decimal_places=2)

    _strip = field_validator("name", mode="before")(strip)

    @field_validator("currency", mode="before")
    @classmethod
    def upper_currency(cls, value: Any) -> Any:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("balance", mode="before")
    @classmethod
    def parse_balance(cls, value: Any) -> Any:
        return comma_to_dot(value) or "0"


class CategoryForm(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    type: str = Field(pattern=TX_TYPES)

    _strip = field_validator("name", mode="before")(strip)


class TransactionForm(BaseModel):
    wallet_id: int
    category_id: int
    transaction_type: str = Field(pattern=TX_TYPES)
    amount: Decimal = Field(gt=0, max_digits=13, decimal_places=2)
    date: date
    description: str | None = Field(default=None, max_length=500)

    _amount = field_validator("amount", mode="before")(comma_to_dot)

    @field_validator("description", mode="before")
    @classmethod
    def empty_description(cls, value: Any) -> Any:
        return blank_to_none(strip(value))


class BudgetForm(BaseModel):
    category_id: int
    amount: Decimal = Field(gt=0, max_digits=13, decimal_places=2)
    start_date: date
    end_date: date

    _amount = field_validator("amount", mode="before")(comma_to_dot)

    @field_validator("end_date")
    @classmethod
    def end_after_start(cls, value: date, info: ValidationInfo) -> date:
        start = info.data.get("start_date")
        if start is not None and value < start:
            raise PydanticCustomError("date_order", "Дата окончания раньше даты начала")
        return value


class TxQuery(BaseModel):
    q: str = Field(default="", max_length=100)
    wallet: int | None = None
    category: int | None = None
    type: str | None = Field(default=None, pattern=TX_TYPES)
    date_from: date | None = None
    date_to: date | None = None
    page: int = Field(default=1, ge=1)

    _q = field_validator("q", mode="before")(strip)
    _blank = field_validator(
        "wallet", "category", "type", "date_from", "date_to", mode="before"
    )(blank_to_none)

    def params(self) -> dict[str, Any]:
        return {
            "q": self.q,
            "wallet": self.wallet,
            "category": self.category,
            "type": self.type,
            "date_from": self.date_from,
            "date_to": self.date_to,
        }


class AnalyticsQuery(BaseModel):
    date_from: date | None = None
    date_to: date | None = None

    _blank = field_validator("date_from", "date_to", mode="before")(blank_to_none)
