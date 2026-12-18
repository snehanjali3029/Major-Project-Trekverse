"""Academic structure, marks, assessments, submissions, topic scores and semester results."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user, roles
from ..models import (Assessment, Attendance, Department, Faculty, Mark, Result, Semester, Student, Subject,
                      Submission, Topic, User)
from ..services import access, metrics

router = APIRouter(prefix="/api", tags=["academics"])


class DeptIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class SemIn(BaseModel):
    number: int = Field(ge=1, le=12)
    label: str = ""


class SubjectIn(BaseModel):
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=120)
    dept: str = ""
    semester: int = Field(default=1, ge=1, le=12)
    faculty: str | None = None


class MarkRow(BaseModel):
    student_id: str
    internal: float | None = Field(default=None, ge=0, le=40)
    quiz: float | None = Field(default=None, ge=0, le=10)
    assignment: float | None = Field(default=None, ge=0, le=10)


class MarksIn(BaseModel):
    rows: list[MarkRow]


class AssessmentIn(BaseModel):
    subject: str
    title: str = Field(min_length=1, max_length=120)
    due: date


class SubmissionIn(BaseModel):
    subject: str
    title: str = Field(min_length=1, max_length=120)
    status: str = Field(pattern="^(Submitted|Late|Missing)$")


class TopicIn(BaseModel):
    subject: str
    topic: str = Field(min_length=1, max_length=120)
    score: float = Field(ge=0, le=100)


class ResultIn(BaseModel):
    semester: int = Field(ge=1, le=12)
    sgpa: float = Field(ge=0, le=10)


@router.get("/meta")
def meta(user: User = Depends(current_user), db: Session = Depends(get_db)):
    subs = db.scalars(select(Subject).order_by(Subject.code)).all()
    mine = set(access.readable_subjects(db, user))
    fac = {f.username: f.name for f in db.scalars(select(Faculty))}
    return {"departments": list(db.scalars(select(Department.name).order_by(Department.name))),
            "semesters": [{"number": s.number, "label": s.label} for s in db.scalars(select(Semester).order_by(Semester.number))],
            "subjects": [{"code": s.code, "name": s.name, "dept": s.dept, "semester": s.semester, "faculty": s.faculty,
                          "faculty_name": fac.get(s.faculty, ""), "mine": s.code in mine}
                         for s in subs if user.role == "admin" or s.code in mine or user.role == "faculty"],
            "faculty": [{"username": u, "name": n} for u, n in fac.items()] if user.role == "admin" else [],
            "settings": metrics.get_settings(db)}


# ---------------- structure (admin) ----------------
@router.post("/departments", status_code=201)
def add_dept(b: DeptIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if db.query(Department).filter_by(name=b.name.strip()).first():
        raise HTTPException(409, "Department already exists")
    db.add(Department(name=b.name.strip())); db.commit(); audit(db, user.username, "department_added", b.name)
    return {"ok": True}


@router.delete("/departments/{name}")
def del_dept(name: str, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if db.query(Student).filter_by(dept=name).count() or db.query(Subject).filter_by(dept=name).count():
        raise HTTPException(409, "Department is used by students or subjects")
    db.query(Department).filter_by(name=name).delete(); db.commit()
    return {"ok": True}


@router.post("/semesters", status_code=201)
def add_sem(b: SemIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if db.get(Semester, b.number):
        raise HTTPException(409, "Semester already exists")
    db.add(Semester(number=b.number, label=b.label or f"Semester {b.number}")); db.commit()
    return {"ok": True}


@router.delete("/semesters/{n}")
def del_sem(n: int, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if db.query(Student).filter_by(semester=n).count() or db.query(Subject).filter_by(semester=n).count():
        raise HTTPException(409, "Semester is used by students or subjects")
    db.query(Semester).filter_by(number=n).delete(); db.commit()
    return {"ok": True}


def _check_faculty(db, f):
    if f and not db.get(Faculty, f):
        raise HTTPException(422, f"Unknown faculty '{f}'")


@router.post("/subjects", status_code=201)
def add_subject(b: SubjectIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if db.get(Subject, b.code):
        raise HTTPException(409, "Subject code already exists")
    _check_faculty(db, b.faculty)
    db.add(Subject(**b.model_dump())); db.commit(); audit(db, user.username, "subject_added", b.code)
    return {"ok": True}


@router.put("/subjects/{code}")
def edit_subject(code: str, b: SubjectIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    s = db.get(Subject, code)
    if not s:
        raise HTTPException(404, "Subject not found")
    _check_faculty(db, b.faculty)
    s.name, s.dept, s.semester, s.faculty = b.name, b.dept, b.semester, b.faculty or None
    db.commit(); audit(db, user.username, "subject_updated", code)
    return {"ok": True}


@router.delete("/subjects/{code}")
def del_subject(code: str, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    s = db.get(Subject, code)
    if not s:
        raise HTTPException(404, "Subject not found")
    db.delete(s); db.commit(); audit(db, user.username, "subject_deleted", code)
    return {"ok": True}


# ---------------- roster & marks ----------------
@router.get("/subjects/{code}/roster")
def roster(code: str, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_subject_write(db, user, code)
    q = (select(Mark, Student).join(Student, Student.id == Mark.student_id)
         .where(Mark.subject == code).order_by(Student.id))
    att = {r[0]: (r[1], r[2]) for r in db.execute(select(
        Attendance.student_id, func.count(), func.coalesce(func.sum(Attendance.present), 0))
        .where(Attendance.subject == code).group_by(Attendance.student_id))}
    out = []
    for m, s in db.execute(q):
        held, pres = att.get(s.id, (0, 0))
        out.append({"student_id": s.id, "name": s.name, "internal": m.internal, "quiz": m.quiz, "assignment": m.assignment,
                    "held": held, "attended": int(pres), "attendance_pct": round(pres / held * 100, 1) if held else None})
    return out


@router.put("/subjects/{code}/marks")
def save_marks(code: str, b: MarksIn, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_subject_write(db, user, code)
    n = 0
    for r in b.rows:
        m = db.get(Mark, (r.student_id, code))
        if not m:
            raise HTTPException(422, f"{r.student_id} is not enrolled in {code}")
        m.internal, m.quiz, m.assignment = r.internal, r.quiz, r.assignment; n += 1
    db.commit(); audit(db, user.username, "marks_saved", f"{code}: {n} rows")
    return {"saved": n}


# ---------------- assessments, submissions, topics, results ----------------
@router.get("/assessments")
def list_assessments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    codes = access.readable_subjects(db, user)
    return [{"id": a.id, "subject": a.subject, "title": a.title, "due": a.due.isoformat()}
            for a in db.scalars(select(Assessment).where(Assessment.subject.in_(codes)).order_by(Assessment.due))]


@router.post("/assessments", status_code=201)
def add_assessment(b: AssessmentIn, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_subject_write(db, user, b.subject)
    if db.query(Assessment).filter_by(subject=b.subject, title=b.title).first():
        raise HTTPException(409, "This assessment already exists")
    db.add(Assessment(**b.model_dump())); db.commit()
    return {"ok": True}


@router.delete("/assessments/{aid}")
def del_assessment(aid: int, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    a = db.get(Assessment, aid)
    if not a:
        raise HTTPException(404, "Not found")
    access.require_subject_write(db, user, a.subject)
    db.delete(a); db.commit()
    return {"ok": True}


def _staff_student_subject(db, user, sid, subject):
    access.require_student(db, user, sid)
    access.require_subject_write(db, user, subject)
    if not db.get(Mark, (sid, subject)):
        raise HTTPException(422, f"{sid} is not enrolled in {subject}")


@router.put("/students/{sid}/submissions")
def put_submission(sid: str, b: SubmissionIn, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    _staff_student_subject(db, user, sid, b.subject)
    db.merge(Submission(student_id=sid, subject=b.subject, title=b.title, status=b.status)); db.commit()
    return {"ok": True}


@router.put("/students/{sid}/topics")
def put_topic(sid: str, b: TopicIn, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    _staff_student_subject(db, user, sid, b.subject)
    db.merge(Topic(student_id=sid, subject=b.subject, topic=b.topic, score=b.score)); db.commit()
    return {"ok": True}


@router.put("/students/{sid}/results")
def put_result(sid: str, b: ResultIn, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_student(db, user, sid)
    db.merge(Result(student_id=sid, semester=b.semester, sgpa=b.sgpa)); db.commit()
    audit(db, user.username, "result_saved", f"{sid} sem {b.semester}")
    return {"ok": True}
