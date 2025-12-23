from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import User
from ..auth_utils import get_current_user
from pydantic import BaseModel

router = APIRouter(prefix="/users", tags=["Users"])


# ---------------- DB Dependency ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMA ----------------
class UpdateUserSchema(BaseModel):
    email: str | None = None
    role: str | None = None


# ---------------- ADMIN CHECK ----------------
def admin_only(current_user: User = Depends(get_current_user)):
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


# ---------------- ROUTES ----------------

# GET /users → List all users (ADMIN)
@router.get("/")
def get_all_users(
    db: Session = Depends(get_db),
    _: User = Depends(admin_only)
):
    return db.query(User).all()


# GET /users/{user_id} → Get user by ID (ADMIN)
@router.get("/{user_id}")
def get_user_by_id(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(admin_only)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# PUT /users/{user_id} → Update user info / role (ADMIN)
@router.put("/{user_id}")
def update_user(
    user_id: int,
    data: UpdateUserSchema,
    db: Session = Depends(get_db),
    _: User = Depends(admin_only)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if data.email:
        user.email = data.email
    if data.role:
        user.role = data.role

    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "email": user.email,
        "role": user.role
    }


# DELETE /users/{user_id} → Delete user (ADMIN)
@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(admin_only)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    db.delete(user)
    db.commit()

    return {"message": "User deleted successfully"}
