"""Students, faculty and user accounts."""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user, roles
from ..models import Department, Faculty, Mark, Semester, Student, Subject, User
from ..security import hash_password, password_problem
from ..services import access, metrics, ml_service, scoring
from ml import pipeline

router = APIRouter(prefix="/api", tags=["people"])


class StudentIn(BaseModel):
    id: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=120)
    dept: str
    semester: int = Field(ge=1, le=12)
    prev_cgpa: float = Field(default=0, ge=0, le=10)
    backlogs: int = Field(default=0, ge=0, le=50)
    email: str = ""
    phone: str = ""
    subjects: list[str] | None = None


class StudentEdit(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    dept: str
    semester: int = Field(ge=1, le=12)
    prev_cgpa: float = Field(ge=0, le=10)
    backlogs: int = Field(ge=0, le=50)
    email: str = ""
    phone: str = ""


class Enroll(BaseModel):
    subjects: list[str]


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    full_name: str = ""
    email: str = ""
    role: str = Field(pattern="^(faculty|admin)$")
    dept: str = ""
    password: str | None = None


class UserPatch(BaseModel):
    active: bool | None = None
    reset_password: bool = False


def _check_dept_sem(db: Session, dept: str, sem: int):
    if not db.query(Department).filter_by(name=dept).first():
        raise HTTPException(422, f"Unknown department '{dept}'")
    if not db.get(Semester, sem):
        raise HTTPException(422, f"Semester {sem} is not configured")


@router.get("/students")
def list_students(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    ids = access.visible_student_ids(db, user)
    scored = scoring.scored_frame(db, ids)
    by_id = {r["id"]: r for r in scored.to_dict("records")}
    out = []
    for s in db.scalars(select(Student).where(Student.id.in_(ids)).order_by(Student.id)):
        r = by_id.get(s.id)
        out.append({"id": s.id, "name": s.name, "dept": s.dept, "semester": s.semester, "prev_cgpa": s.prev_cgpa,
                    "backlogs": s.backlogs, "email": s.email, "phone": s.phone,
                    "attendance": round(r["attendance"], 1) if r else None,
                    "estimate": round(r["estimate"], 1) if r else None, "band": r["band"] if r else None})
    return out


@router.post("/students", status_code=201)
def create_student(b: StudentIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    _check_dept_sem(db, b.dept, b.semester)
    if db.get(Student, b.id) or db.query(User).filter_by(username=b.id).first():
        raise HTTPException(409, "A user or student with this ID already exists")
    codes = b.subjects if b.subjects is not None else list(db.scalars(
        select(Subject.code).where(Subject.dept == b.dept, Subject.semester == b.semester)))
    for c in codes:
        if not db.get(Subject, c):
            raise HTTPException(422, f"Unknown subject {c}")
    pw = secrets.token_urlsafe(9)
    db.add(User(username=b.id, password_hash=hash_password(pw), role="student", full_name=b.name, email=b.email,
                must_change_password=True))
    db.add(Student(id=b.id, name=b.name, dept=b.dept, semester=b.semester, prev_cgpa=b.prev_cgpa, backlogs=b.backlogs,
                   email=b.email, phone=b.phone)); db.flush()
    for c in codes:
        db.add(Mark(student_id=b.id, subject=c))
    db.commit(); audit(db, user.username, "student_created", b.id)
    return {"id": b.id, "temporary_password": pw, "enrolled": codes}


@router.get("/students/{sid}")
def get_student(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = access.require_student(db, user, sid)
    enrolled = list(db.scalars(select(Mark.subject).where(Mark.student_id == sid)))
    return {"id": s.id, "name": s.name, "dept": s.dept, "semester": s.semester, "prev_cgpa": s.prev_cgpa,
            "backlogs": s.backlogs, "email": s.email, "phone": s.phone, "subjects": enrolled}


@router.put("/students/{sid}")
def update_student(sid: str, b: StudentEdit, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    s = db.get(Student, sid)
    if not s:
        raise HTTPException(404, "Student not found")
    _check_dept_sem(db, b.dept, b.semester)
    for k, v in b.model_dump().items():
        setattr(s, k, v)
    u = db.query(User).filter_by(username=sid).first()
    if u:
        u.full_name, u.email = b.name, b.email
    db.commit(); audit(db, user.username, "student_updated", sid)
    return {"ok": True}


@router.put("/students/{sid}/enrollments")
def set_enrollments(sid: str, b: Enroll, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if not db.get(Student, sid):
        raise HTTPException(404, "Student not found")
    for c in b.subjects:
        if not db.get(Subject, c):
            raise HTTPException(422, f"Unknown subject {c}")
    have = set(db.scalars(select(Mark.subject).where(Mark.student_id == sid)))
    for c in set(b.subjects) - have:
        db.add(Mark(student_id=sid, subject=c))
    for c in have - set(b.subjects):
        db.delete(db.get(Mark, (sid, c)))
    db.commit(); audit(db, user.username, "enrollment_changed", sid)
    return {"ok": True}


@router.delete("/students/{sid}")
def delete_student(sid: str, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    s = db.get(Student, sid)
    if not s:
        raise HTTPException(404, "Student not found")
    db.delete(s)
    u = db.query(User).filter_by(username=sid).first()
    if u:
        db.delete(u)
    db.commit(); audit(db, user.username, "student_deleted", sid)
    return {"ok": True}


# ---------------- faculty & user accounts (admin) ----------------
@router.get("/users")
def list_users(user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    fac = {f.username: f for f in db.scalars(select(Faculty))}
    return [{"username": u.username, "role": u.role, "full_name": u.full_name, "email": u.email, "active": u.active,
             "dept": fac[u.username].dept if u.username in fac else "",
             "subjects": list(db.scalars(select(Subject.code).where(Subject.faculty == u.username)))}
            for u in db.scalars(select(User).where(User.role != "student").order_by(User.role, User.username))]


@router.post("/users", status_code=201)
def create_user(b: UserIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if db.query(User).filter_by(username=b.username).first():
        raise HTTPException(409, "Username already exists")
    pw = b.password or secrets.token_urlsafe(9)
    if b.password and (p := password_problem(pw)):
        raise HTTPException(422, p)
    db.add(User(username=b.username, password_hash=hash_password(pw), role=b.role, full_name=b.full_name, email=b.email,
                must_change_password=True))
    if b.role == "faculty":
        db.add(Faculty(username=b.username, name=b.full_name or b.username, dept=b.dept, email=b.email))
    db.commit(); audit(db, user.username, "user_created", f"{b.username} ({b.role})")
    return {"username": b.username, "temporary_password": pw}


@router.patch("/users/{username}")
def patch_user(username: str, b: UserPatch, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    u = db.query(User).filter_by(username=username).first()
    if not u:
        raise HTTPException(404, "User not found")
    if u.username == user.username and b.active is False:
        raise HTTPException(400, "You cannot disable your own account")
    out = {"ok": True}
    if b.active is not None:
        u.active = b.active
    if b.reset_password:
        pw = secrets.token_urlsafe(9)
        u.password_hash = hash_password(pw); u.must_change_password = True; out["temporary_password"] = pw
    db.commit(); audit(db, user.username, "user_updated", username)
    return out
