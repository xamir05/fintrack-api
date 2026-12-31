from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Category, Transaction
from app.schemas.reports import CategorySpending, MonthlySummary
from app.schemas.transactions import DateRange
from app.services.transactions import date_filter_conditions


def get_monthly_summary(
    db: Session, user_id: UUID, year: int, month: int
) -> MonthlySummary:
    start = datetime(year, month, 1, tzinfo=UTC)
    next_month_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    end = datetime(next_month_year, next_month, 1, tzinfo=UTC)

    income = func.coalesce(
        func.sum(
            case(
                (Transaction.transaction_type == "income", Transaction.amount),
                else_=Decimal("0.00"),
            )
        ),
        Decimal("0.00"),
    )
    expenses = func.coalesce(
        func.sum(
            case(
                (Transaction.transaction_type == "expense", Transaction.amount),
                else_=Decimal("0.00"),
            )
        ),
        Decimal("0.00"),
    )
    income_total, expense_total = db.execute(
        select(income, expenses).where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= start,
            Transaction.occurred_at < end,
        )
    ).one()
    income_total = Decimal(income_total)
    expense_total = Decimal(expense_total)
    return MonthlySummary(
        year=year,
        month=month,
        income=income_total,
        expenses=expense_total,
        balance=income_total - expense_total,
    )


def get_spending_by_category(
    db: Session, user_id: UUID, date_range: DateRange
) -> list[CategorySpending]:
    conditions = date_filter_conditions(user_id, date_range)
    conditions.append(Transaction.transaction_type == "expense")
    rows = db.execute(
        select(
            Category.id.label("category_id"),
            Category.name.label("category_name"),
            func.sum(Transaction.amount).label("total"),
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .where(*conditions, Category.user_id == user_id)
        .group_by(Category.id, Category.name)
        .order_by(func.sum(Transaction.amount).desc(), Category.name)
    )
    return [
        CategorySpending(
            category_id=row.category_id,
            category_name=row.category_name,
            total=row.total,
        )
        for row in rows
    ]
