
from fastapi import Depends, HTTPException, Header
from jose import jwt
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import User
from .auth_utils import SECRET, ALGO

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def get_current_user(token: str = Header(...), db: Session = Depends(get_db)):
    try:
        data = jwt.decode(token, SECRET, algorithms=[ALGO])
        user = db.query(User).get(data["user_id"])
        if not user: raise Exception()
        return user
    except:
        raise HTTPException(401, "Invalid token")

def allow(*roles):
    def check(user=Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(403, "Forbidden")
        return user
    return check
