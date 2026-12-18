from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, roles
from ..models import Attendance, Mark, Student, User
from ..services import access

router = APIRouter(prefix="/api/attendance", tags=["attendance"])


class Rec(BaseModel):
    student_id: str
    present: bool


class Sheet(BaseModel):
    day: date
    records: list[Rec]


@router.get("/{subject}")
def get_sheet(subject: str, day: date, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_subject_write(db, user, subject)
    existing = {a.student_id: a.present for a in db.scalars(select(Attendance).where(Attendance.subject == subject, Attendance.day == day))}
    rows = db.execute(select(Student.id, Student.name).join(Mark, Mark.student_id == Student.id)
                      .where(Mark.subject == subject).order_by(Student.id)).all()
    return {"recorded": bool(existing), "rows": [{"student_id": i, "name": n,
            "present": bool(existing[i]) if i in existing else True} for i, n in rows]}


@router.put("/{subject}")
def save_sheet(subject: str, b: Sheet, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_subject_write(db, user, subject)
    if b.day > date.today():
        raise HTTPException(422, "Attendance cannot be recorded for a future date")
    enrolled = set(db.scalars(select(Mark.student_id).where(Mark.subject == subject)))
    for r in b.records:
        if r.student_id not in enrolled:
            raise HTTPException(422, f"{r.student_id} is not enrolled in {subject}")
        db.merge(Attendance(student_id=r.student_id, subject=subject, day=b.day, present=int(r.present)))
    db.commit(); audit(db, user.username, "attendance_saved", f"{subject} {b.day} ({len(b.records)})")
    return {"saved": len(b.records)}


@router.get("/{subject}/days")
def days(subject: str, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_subject_write(db, user, subject)
    q = (select(Attendance.day, func.count(), func.sum(Attendance.present)).where(Attendance.subject == subject)
         .group_by(Attendance.day).order_by(Attendance.day.desc()).limit(30))
    return [{"day": d.isoformat(), "total": t, "present": int(p), "pct": round(p / t * 100, 1)} for d, t, p in db.execute(q)]
