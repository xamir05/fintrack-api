import csv
from io import StringIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.dependencies import AuthenticatedUser, DatabaseSession
from app.schemas.transactions import (
    TransactionCreate,
    TransactionFilters,
    TransactionPage,
    TransactionPublic,
    TransactionQuery,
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


@router.get("/export", response_class=Response)
def export_csv(
    db: DatabaseSession,
    current_user: AuthenticatedUser,
    filters: Annotated[TransactionFilters, Query()],
) -> Response:
    rows = transactions.export_transactions(db, current_user.id, filters)
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "occurred_at",
            "transaction_type",
            "amount",
            "account_id",
            "category_id",
            "description",
        ]
    )
    for transaction in rows:
        description = transaction.description or ""
        if description.lstrip().startswith(("=", "+", "-", "@")):
            description = f"'{description}"
        writer.writerow(
            [
                str(transaction.id),
                transaction.occurred_at.isoformat(),
                transaction.transaction_type,
                format(transaction.amount, "f"),
                str(transaction.account_id),
                str(transaction.category_id),
                description,
            ]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="transactions.csv"'},
    )


@router.get("", response_model=TransactionPage)
def list_all(
    db: DatabaseSession,
    current_user: AuthenticatedUser,
    query: Annotated[TransactionQuery, Query()],
) -> TransactionPage:
    return transactions.list_transactions(db, current_user.id, query)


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
