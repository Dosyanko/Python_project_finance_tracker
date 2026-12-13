from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class TransactionCreate(BaseModel):
    wallet_id: int
    category_id: int
    amount: Decimal
    transaction_type: str
    description: str | None = None
    date: datetime | None = None


class TransactionUpdate(BaseModel):
    category_id: int | None = None
    amount: Decimal | None = None
    description: str | None = None
    date: datetime | None = None


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    category_id: int
    amount: Decimal
    transaction_type: str
    description: str | None
    date: datetime
