from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TransactionType = Literal["income", "expense"]


class TransactionCreate(BaseModel):
    wallet_id: int
    category_id: int
    amount: Decimal = Field(..., gt=Decimal("0"))
    transaction_type: TransactionType
    description: str | None = None
    date: datetime | None = None


class TransactionUpdate(BaseModel):
    category_id: int | None = None
    amount: Decimal | None = Field(default=None, gt=Decimal("0"))
    description: str | None = None
    date: datetime | None = None


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    category_id: int
    amount: Decimal
    transaction_type: TransactionType
    description: str | None
    date: datetime
