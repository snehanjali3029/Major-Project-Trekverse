from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user, user_out
from ..models import AuditLog, User
from ..security import create_token, hash_password, password_problem, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Login(BaseModel):
    username: str
    password: str


class ChangePw(BaseModel):
    current: str
    new: str


class Profile(BaseModel):
    full_name: str = ""
    email: str = ""


@router.post("/login")
def login(body: Login, db: Session = Depends(get_db)):
    since = datetime.utcnow() - timedelta(minutes=5)
    fails = db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.username == body.username, AuditLog.action == "failed_login", AuditLog.at > since))
    if fails >= 5:
        raise HTTPException(429, "Too many failed attempts. Try again in 5 minutes.")
    u = db.query(User).filter_by(username=body.username.strip()).first()
    if not u or not u.active or not verify_password(body.password, u.password_hash):
        audit(db, body.username[:64], "failed_login")
        raise HTTPException(401, "Invalid username or password")
    audit(db, u.username, "login")
    return {"access_token": create_token(u.username, u.role), "token_type": "bearer", "user": user_out(u)}


@router.get("/me")
def me(u: User = Depends(current_user)):
    return user_out(u)


@router.post("/change-password")
def change_password(body: ChangePw, u: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current, u.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    if (p := password_problem(body.new)):
        raise HTTPException(422, p)
    u.password_hash = hash_password(body.new); u.must_change_password = False; db.commit()
    audit(db, u.username, "password_changed")
    return {"ok": True}


@router.put("/profile")
def profile(body: Profile, u: User = Depends(current_user), db: Session = Depends(get_db)):
    u.full_name, u.email = body.full_name.strip(), body.email.strip(); db.commit()
    return user_out(u)
