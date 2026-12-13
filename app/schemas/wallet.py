from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class WalletCreate(BaseModel):
    name: str
    balance: Decimal = Decimal("0.00")
    type: str = "BYN"


class WalletUpdate(BaseModel):
    name: str | None = None
    balance: Decimal | None = None
    type: str | None = None


class WalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    balance: Decimal
    type: str
    last_audit: datetime
