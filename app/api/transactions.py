from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.api.dependencies import AuthenticatedUser, DatabaseSession
from app.schemas.transactions import (
    TransactionCreate,
    TransactionPublic,
    TransactionUpdate,
)
from app.services import transactions

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("", response_model=TransactionPublic, status_code=status.HTTP_201_CREATED)
def create(
    data: TransactionCreate,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> TransactionPublic:
    transaction = transactions.create_transaction(db, current_user.id, data)
    if transaction is None:
        raise HTTPException(status_code=404, detail="Account or category not found")
    return transaction


@router.get("", response_model=list[TransactionPublic])
def list_all(
    db: DatabaseSession, current_user: AuthenticatedUser
) -> list[TransactionPublic]:
    return transactions.list_transactions(db, current_user.id)


@router.get("/{transaction_id}", response_model=TransactionPublic)
def get_one(
    transaction_id: UUID,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> TransactionPublic:
    transaction = transactions.get_transaction(db, current_user.id, transaction_id)
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return transaction


@router.patch("/{transaction_id}", response_model=TransactionPublic)
def update(
    transaction_id: UUID,
    data: TransactionUpdate,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> TransactionPublic:
    transaction = transactions.update_transaction(
        db, current_user.id, transaction_id, data
    )
    if transaction is None:
        raise HTTPException(
            status_code=404,
            detail="Transaction, account, or category not found",
        )
    return transaction


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    transaction_id: UUID,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> Response:
    if not transactions.delete_transaction(db, current_user.id, transaction_id):
        raise HTTPException(status_code=404, detail="Transaction not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
