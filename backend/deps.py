from datetime import datetime

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuditLog, User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def audit(db: Session, username: str, action: str, detail: str = "") -> None:
    db.add(AuditLog(username=username, action=action, detail=detail[:500], at=datetime.utcnow()))
    db.commit()


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(401, "Not signed in")
    try:
        payload = decode_token(creds.credentials)
    except Exception:
        raise HTTPException(401, "Session expired. Please sign in again.")
    user = db.query(User).filter_by(username=payload["sub"]).first()
    if not user or not user.active:
        raise HTTPException(401, "Account disabled or not found")
    return user


def roles(*allowed: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(403, "You do not have permission for this action")
        return user
    return dep


def user_out(u: User) -> dict:
    return {"username": u.username, "role": u.role, "full_name": u.full_name or u.username, "email": u.email,
            "must_change_password": u.must_change_password}
