from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import AuthenticatedUser, DatabaseSession
from app.schemas.reports import CategorySpending, MonthlySummary
from app.schemas.transactions import DateRange
from app.services import reports

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/monthly-summary", response_model=MonthlySummary)
def monthly_summary(
    year: Annotated[int, Query(ge=1, le=9998)],
    month: Annotated[int, Query(ge=1, le=12)],
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> MonthlySummary:
    return reports.get_monthly_summary(db, current_user.id, year, month)


@router.get("/spending-by-category", response_model=list[CategorySpending])
def spending_by_category(
    db: DatabaseSession,
    current_user: AuthenticatedUser,
    date_range: Annotated[DateRange, Query()],
) -> list[CategorySpending]:
    return reports.get_spending_by_category(db, current_user.id, date_range)
