"""Server-side access rules. Every router goes through these helpers, so hiding a page in the UI is never the only control."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Mark, Student, Subject, User


def taught_subjects(db: Session, user: User) -> list[str]:
    """Subject codes the user may WRITE to (admin: all, faculty: own, student: none)."""
    if user.role == "admin":
        return list(db.scalars(select(Subject.code)))
    if user.role == "faculty":
        return list(db.scalars(select(Subject.code).where(Subject.faculty == user.username)))
    return []


def readable_subjects(db: Session, user: User) -> list[str]:
    if user.role == "student":
        return list(db.scalars(select(Mark.subject).where(Mark.student_id == user.username)))
    return taught_subjects(db, user)


def visible_student_ids(db: Session, user: User) -> list[str]:
    if user.role == "admin":
        return list(db.scalars(select(Student.id).order_by(Student.id)))
    if user.role == "faculty":
        q = (select(Mark.student_id).join(Subject, Subject.code == Mark.subject)
             .where(Subject.faculty == user.username).distinct().order_by(Mark.student_id))
        return list(db.scalars(q))
    return [user.username] if db.get(Student, user.username) else []


def require_student(db: Session, user: User, sid: str) -> Student:
    s = db.get(Student, sid)
    if not s or sid not in set(visible_student_ids(db, user)):
        # Same response for "missing" and "forbidden" so IDs cannot be probed.
        raise HTTPException(403 if s else 404, "Not allowed" if s else "Student not found")
    return s


def require_subject_write(db: Session, user: User, code: str) -> None:
    if code not in taught_subjects(db, user):
        raise HTTPException(403, f"You are not allowed to modify subject {code}")


def staff_only(user: User) -> None:
    if user.role == "student":
        raise HTTPException(403, "Staff only")
