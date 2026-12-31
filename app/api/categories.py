from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.api.dependencies import AuthenticatedUser, DatabaseSession
from app.schemas.categories import CategoryCreate, CategoryPublic, CategoryUpdate
from app.services import categories

router = APIRouter(prefix="/categories", tags=["categories"])


@router.post("", response_model=CategoryPublic, status_code=status.HTTP_201_CREATED)
def create(
    data: CategoryCreate,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> CategoryPublic:
    return categories.create_category(db, current_user.id, data)


@router.get("", response_model=list[CategoryPublic])
def list_all(
    db: DatabaseSession, current_user: AuthenticatedUser
) -> list[CategoryPublic]:
    return categories.list_categories(db, current_user.id)


@router.get("/{category_id}", response_model=CategoryPublic)
def get_one(
    category_id: UUID,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> CategoryPublic:
    category = categories.get_category(db, current_user.id, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.patch("/{category_id}", response_model=CategoryPublic)
def update(
    category_id: UUID,
    data: CategoryUpdate,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> CategoryPublic:
    category = categories.update_category(db, current_user.id, category_id, data)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    category_id: UUID,
    db: DatabaseSession,
    current_user: AuthenticatedUser,
) -> Response:
    if not categories.delete_category(db, current_user.id, category_id):
        raise HTTPException(status_code=404, detail="Category not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
