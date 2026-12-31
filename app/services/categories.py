from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category
from app.schemas.categories import CategoryCreate, CategoryUpdate


def create_category(db: Session, user_id: UUID, data: CategoryCreate) -> Category:
    category = Category(user_id=user_id, **data.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def list_categories(db: Session, user_id: UUID) -> list[Category]:
    return list(
        db.scalars(
            select(Category).where(Category.user_id == user_id).order_by(Category.name)
        )
    )


def get_category(db: Session, user_id: UUID, category_id: UUID) -> Category | None:
    return db.scalar(
        select(Category).where(Category.id == category_id, Category.user_id == user_id)
    )


def update_category(
    db: Session, user_id: UUID, category_id: UUID, data: CategoryUpdate
) -> Category | None:
    category = get_category(db, user_id, category_id)
    if category is None:
        return None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(category, field, value)
    db.commit()
    db.refresh(category)
    return category


def delete_category(db: Session, user_id: UUID, category_id: UUID) -> bool:
    category = get_category(db, user_id, category_id)
    if category is None:
        return False
    db.delete(category)
    db.commit()
    return True
