from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

WalletAccountType = Literal["cash", "card"]


def _validate_currency(value: str) -> str:
    normalized = value.strip().upper()
    if len(normalized) != 3 or not normalized.isascii() or not normalized.isalpha():
        raise ValueError("Валюта должна состоять из 3 латинских букв")
    return normalized


class WalletCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    balance: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    account_type: WalletAccountType = "card"
    currency: str = Field(default="BYN")

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        return _validate_currency(value)


class WalletUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    balance: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    account_type: WalletAccountType | None = None
    currency: str | None = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_currency(value)


class WalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    balance: Decimal
    account_type: str
    currency: str
    last_audit: datetime
