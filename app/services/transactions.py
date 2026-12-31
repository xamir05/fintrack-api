from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Category, Transaction
from app.schemas.transactions import TransactionCreate, TransactionUpdate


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


def list_transactions(db: Session, user_id: UUID) -> list[Transaction]:
    return list(
        db.scalars(
            select(Transaction)
            .where(Transaction.user_id == user_id)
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
