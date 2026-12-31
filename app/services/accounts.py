from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account
from app.schemas.accounts import AccountCreate, AccountUpdate


def create_account(db: Session, user_id: UUID, data: AccountCreate) -> Account:
    account = Account(user_id=user_id, **data.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def list_accounts(db: Session, user_id: UUID) -> list[Account]:
    return list(
        db.scalars(
            select(Account).where(Account.user_id == user_id).order_by(Account.name)
        )
    )


def get_account(db: Session, user_id: UUID, account_id: UUID) -> Account | None:
    return db.scalar(
        select(Account).where(Account.id == account_id, Account.user_id == user_id)
    )


def update_account(
    db: Session, user_id: UUID, account_id: UUID, data: AccountUpdate
) -> Account | None:
    account = get_account(db, user_id, account_id)
    if account is None:
        return None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


def delete_account(db: Session, user_id: UUID, account_id: UUID) -> bool:
    account = get_account(db, user_id, account_id)
    if account is None:
        return False
    db.delete(account)
    db.commit()
    return True
