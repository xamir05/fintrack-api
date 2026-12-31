from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.api.dependencies import AuthenticatedUser, DatabaseSession
from app.schemas.accounts import AccountCreate, AccountPublic, AccountUpdate
from app.services import accounts

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("", response_model=AccountPublic, status_code=status.HTTP_201_CREATED)
def create(
    data: AccountCreate,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> AccountPublic:
    return accounts.create_account(db, current_user.id, data)


@router.get("", response_model=list[AccountPublic])
def list_all(
    db: DatabaseSession, current_user: AuthenticatedUser
) -> list[AccountPublic]:
    return accounts.list_accounts(db, current_user.id)


@router.get("/{account_id}", response_model=AccountPublic)
def get_one(
    account_id: UUID,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> AccountPublic:
    account = accounts.get_account(db, current_user.id, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.patch("/{account_id}", response_model=AccountPublic)
def update(
    account_id: UUID,
    data: AccountUpdate,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> AccountPublic:
    account = accounts.update_account(db, current_user.id, account_id, data)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    account_id: UUID,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> Response:
    if not accounts.delete_account(db, current_user.id, account_id):
        raise HTTPException(status_code=404, detail="Account not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
