from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class BudgetCreate(BaseModel):
    category_id: int
    amount: Decimal
    start_date: datetime
    end_date: datetime


class BudgetUpdate(BaseModel):
    category_id: int | None = None
    amount: Decimal | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None


class BudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category_id: int
    amount: Decimal
    start_date: datetime
    end_date: datetime


class BudgetStatusResponse(BaseModel):
    budget: BudgetResponse
    limit: Decimal
    spent: Decimal
    remaining: Decimal
    is_exceeded: bool
