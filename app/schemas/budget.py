from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BudgetCreate(BaseModel):
    category_id: int
    amount: Decimal = Field(..., gt=Decimal("0"))
    start_date: datetime
    end_date: datetime

    @model_validator(mode="after")
    def validate_date_range(self) -> "BudgetCreate":
        if self.end_date <= self.start_date:
            raise ValueError("end_date должна быть больше start_date")
        return self


class BudgetUpdate(BaseModel):
    category_id: int | None = None
    amount: Decimal | None = Field(default=None, gt=Decimal("0"))
    start_date: datetime | None = None
    end_date: datetime | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "BudgetUpdate":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date <= self.start_date
        ):
            raise ValueError("end_date должна быть больше start_date")
        return self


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
