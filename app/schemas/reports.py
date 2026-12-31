from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class MonthlySummary(BaseModel):
    year: int
    month: int
    income: Decimal
    expenses: Decimal
    balance: Decimal


class CategorySpending(BaseModel):
    category_id: UUID
    category_name: str
    total: Decimal
