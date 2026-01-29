from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from jose import jwt, JWTError

from ..database import SessionLocal
from ..models import User
from ..security import hash_password, verify_password
from ..auth_utils import create_token, get_current_user, SECRET, ALGO

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMAS ----------------
class RegisterSchema(BaseModel):
    email: str
    password: str
    role: str   # ADMIN / USER


class LoginSchema(BaseModel):
    email: str
    password: str


class RefreshSchema(BaseModel):
    refresh_token: str


# ---------------- LOGIN ----------------
@router.post("/login")
def login(data: LoginSchema, db: Session = Depends(get_db)):

    user = db.query(User).filter(User.email == data.email).first()

    if not user or not verify_password(data.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_token(
        {"user_id": user.id, "role": user.role},
        minutes=30
    )

    refresh_token = create_token(
        {"user_id": user.id},
        minutes=1440
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


# ---------------- REGISTER (ADMIN ONLY) ----------------
@router.post("/register")
def register(
    data: RegisterSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin only")

    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already exists")

    user = User(
        email=data.email,
        password=hash_password(data.password),
        role=data.role.upper()
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "email": user.email,
        "role": user.role
    }


# ---------------- REFRESH ----------------
@router.post("/refresh")
def refresh(data: RefreshSchema):
    try:
        payload = jwt.decode(data.refresh_token, SECRET, algorithms=[ALGO])
        user_id = payload.get("user_id")

        new_access_token = create_token(
            {"user_id": user_id},
            minutes=30
        )

        return {"access_token": new_access_token}

    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")


# ---------------- ME ----------------
@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role
    }


#------------------Logout--------------------------------------
@router.post("/logout")
def logout(current_user : User = Depends(get_current_user)):
    return{
        "message" : "Logout sucessful please delete acccess and refresh tokens on Client Side."
    }
