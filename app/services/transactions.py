from datetime import UTC, datetime, time
from math import ceil
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import Account, Category, Transaction
from app.schemas.transactions import (
    DateRange,
    TransactionCreate,
    TransactionFilters,
    TransactionPage,
    TransactionQuery,
    TransactionUpdate,
)


def _account_belongs_to_user(db: Session, user_id: UUID, account_id: UUID) -> bool:
    return (
        db.scalar(
            select(Account.id).where(
                Account.id == account_id, Account.user_id == user_id
            )
        )
        is not None
    )


def _category_belongs_to_user(db: Session, user_id: UUID, category_id: UUID) -> bool:
    return (
        db.scalar(
            select(Category.id).where(
                Category.id == category_id, Category.user_id == user_id
            )
        )
        is not None
    )


def date_filter_conditions(
    user_id: UUID, filters: DateRange
) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [Transaction.user_id == user_id]
    if filters.start_date is not None:
        start = datetime.combine(filters.start_date, time.min, tzinfo=UTC)
        conditions.append(Transaction.occurred_at >= start)
    if filters.end_date is not None:
        end = datetime.combine(filters.end_date, time.max, tzinfo=UTC)
        conditions.append(Transaction.occurred_at <= end)
    return conditions


def transaction_filter_conditions(
    user_id: UUID, filters: TransactionFilters
) -> list[ColumnElement[bool]]:
    conditions = date_filter_conditions(user_id, filters)
    if filters.category_id is not None:
        conditions.append(Transaction.category_id == filters.category_id)
    if filters.transaction_type is not None:
        conditions.append(Transaction.transaction_type == filters.transaction_type)
    return conditions


def create_transaction(
    db: Session, user_id: UUID, data: TransactionCreate
) -> Transaction | None:
    values = data.model_dump()
    if not _account_belongs_to_user(db, user_id, values["account_id"]):
        return None
    if not _category_belongs_to_user(db, user_id, values["category_id"]):
        return None

    transaction = Transaction(user_id=user_id, **values)
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


def list_transactions(
    db: Session, user_id: UUID, query: TransactionQuery
) -> TransactionPage:
    conditions = transaction_filter_conditions(user_id, query)
    total = (
        db.scalar(select(func.count()).select_from(Transaction).where(*conditions)) or 0
    )
    items = list(
        db.scalars(
            select(Transaction)
            .where(*conditions)
            .order_by(Transaction.occurred_at.desc(), Transaction.id)
            .limit(query.limit)
            .offset(query.offset)
        )
    )
    return TransactionPage(
        items=items,
        total=total,
        limit=query.limit,
        offset=query.offset,
        page=query.offset // query.limit + 1,
        total_pages=ceil(total / query.limit),
    )


def export_transactions(
    db: Session, user_id: UUID, filters: TransactionFilters
) -> list[Transaction]:
    return list(
        db.scalars(
            select(Transaction)
            .where(*transaction_filter_conditions(user_id, filters))
            .order_by(Transaction.occurred_at.desc(), Transaction.id)
        )
    )


def get_transaction(
    db: Session, user_id: UUID, transaction_id: UUID
) -> Transaction | None:
    return db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user_id
        )
    )


def update_transaction(
    db: Session, user_id: UUID, transaction_id: UUID, data: TransactionUpdate
) -> Transaction | None:
    transaction = get_transaction(db, user_id, transaction_id)
    if transaction is None:
        return None

    updates = data.model_dump(exclude_unset=True)
    if "account_id" in updates and not _account_belongs_to_user(
        db, user_id, updates["account_id"]
    ):
        return None
    if "category_id" in updates and not _category_belongs_to_user(
        db, user_id, updates["category_id"]
    ):
        return None

    for field, value in updates.items():
        setattr(transaction, field, value)
    db.commit()
    db.refresh(transaction)
    return transaction


def delete_transaction(db: Session, user_id: UUID, transaction_id: UUID) -> bool:
    transaction = get_transaction(db, user_id, transaction_id)
    if transaction is None:
        return False
    db.delete(transaction)
    db.commit()
    return True
