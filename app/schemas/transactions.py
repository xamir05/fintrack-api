from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TransactionCreate(BaseModel):
    account_id: UUID
    category_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    transaction_type: Literal["income", "expense"]
    description: str | None = Field(default=None, max_length=500)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TransactionUpdate(BaseModel):
    account_id: UUID | None = None
    category_id: UUID | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    transaction_type: Literal["income", "expense"] | None = None
    description: str | None = Field(default=None, max_length=500)
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def require_changes(self) -> "TransactionUpdate":
        if not self.model_fields_set or any(
            getattr(self, name) is None
            for name in self.model_fields_set - {"description"}
        ):
            raise ValueError("Provide at least one valid field to update")
        return self


class TransactionPublic(BaseModel):
    id: UUID
    account_id: UUID
    category_id: UUID
    amount: Decimal
    transaction_type: Literal["income", "expense"]
    description: str | None
    occurred_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DateRange(BaseModel):
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "DateRange":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.start_date > self.end_date
        ):
            raise ValueError("start_date must be on or before end_date")
        return self


class TransactionFilters(DateRange):
    category_id: UUID | None = None
    transaction_type: Literal["income", "expense"] | None = None


class TransactionQuery(TransactionFilters):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class TransactionPage(BaseModel):
    items: list[TransactionPublic]
    total: int
    limit: int
    offset: int
    page: int
    total_pages: int
