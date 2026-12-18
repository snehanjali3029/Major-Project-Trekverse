"""
CSV / Excel import engine: preview -> column mapping -> validation (row-level errors) -> atomic commit.
Raw uploads are processed in memory only and are never written to disk or logged.
"""
import io
import re
import secrets
from datetime import date

import pandas as pd
from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ml import pipeline
from ..config import MAX_UPLOAD_MB
from ..models import Attendance, Department, Mark, Semester, Student, Subject, User
from ..security import hash_password
from . import access

# field -> (required, synonyms)
SPEC = {
    "students": {
        "student_id": (True, ["id", "studentid", "rollno", "roll", "regno"]),
        "name": (True, ["studentname", "fullname"]),
        "dept": (True, ["department", "branch"]),
        "semester": (True, ["sem", "term"]),
        "prev_cgpa": (False, ["cgpa", "previouscgpa", "prevcgpa"]),
        "backlogs": (False, ["arrears", "backlog", "priorbacklogs"]),
        "email": (False, ["mail", "emailid"]),
        "phone": (False, ["mobile", "contact"]),
    },
    "marks": {
        "student_id": (True, ["id", "studentid", "rollno"]),
        "subject": (True, ["subjectcode", "course", "code"]),
        "internal": (True, ["internalmarks", "internals"]),
        "quiz": (True, ["quizmarks", "quizzes"]),
        "assignment": (True, ["assignmentmarks", "assignments"]),
    },
    "attendance": {
        "student_id": (True, ["id", "studentid", "rollno"]),
        "subject": (True, ["subjectcode", "course", "code"]),
        "date": (True, ["day", "attendancedate"]),
        "present": (True, ["status", "attendance", "ispresent"]),
    },
    "training": {c: (True, [c.replace("_", ""), {"attendance": "attendancepct", "prev_cgpa": "previouscgpa",
                                                   "final_marks": "finalmarks"}.get(c, c)]) for c in pipeline.FEATURES + [pipeline.TARGET]},
}
ROLES = {"students": {"admin"}, "marks": {"admin", "faculty"}, "attendance": {"admin", "faculty"}, "training": {"admin"}}
LIMITS = {"internal": (0, 40), "quiz": (0, 10), "assignment": (0, 10)}
PRESENT = {"1", "p", "present", "yes", "y", "true"}
ABSENT = {"0", "a", "absent", "no", "n", "false"}


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def read_upload(file: UploadFile) -> pd.DataFrame:
    name = (file.filename or "").lower()
    raw = file.file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {MAX_UPLOAD_MB} MB")
    if not raw:
        raise HTTPException(400, "The file is empty")
    try:
        if name.endswith(".csv"):
            try:
                df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, encoding="utf-8-sig")
            except UnicodeDecodeError:
                df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, encoding="latin-1")
        elif name.endswith(".xlsx"):
            df = pd.read_excel(io.BytesIO(raw), dtype=str, keep_default_na=False)
        else:
            raise HTTPException(400, "Unsupported file type. Upload a .csv or .xlsx file.")
    except HTTPException:
        raise
    except Exception as ex:
        raise HTTPException(400, f"Could not read the file: {ex}")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.startswith("Unnamed")]]
    df = df.apply(lambda col: col.astype(str).str.strip())
    df = df[(df != "").any(axis=1)].reset_index(drop=True)
    if df.empty:
        raise HTTPException(400, "No data rows found in the file")
    if len(df) > 20000:
        raise HTTPException(400, "Too many rows (max 20,000 per upload)")
    return df


def check_kind(kind: str, role: str) -> dict:
    if kind not in SPEC:
        raise HTTPException(404, "Unknown import type")
    if role not in ROLES[kind]:
        raise HTTPException(403, "Your role cannot run this import")
    return SPEC[kind]


def suggest_mapping(kind: str, columns: list[str]) -> dict:
    out, used = {}, set()
    for field, (_, syn) in SPEC[kind].items():
        keys = {_norm(field), *[_norm(s) for s in syn]}
        hit = next((c for c in columns if _norm(c) in keys and c not in used), None)
        if hit:
            out[field] = hit; used.add(hit)
    return out


def apply_mapping(kind: str, df: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    missing = [f for f, (req, _) in SPEC[kind].items() if req and not mapping.get(f)]
    if missing:
        raise HTTPException(422, f"Map a column for: {', '.join(missing)}")
    bad = [c for c in mapping.values() if c and c not in df.columns]
    if bad:
        raise HTTPException(422, f"Mapped column not found in file: {bad}")
    return pd.DataFrame({f: df[mapping[f]] if mapping.get(f) else "" for f in SPEC[kind]})


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def validate(db: Session, user: User, kind: str, df: pd.DataFrame) -> tuple[list[dict], dict]:
    """Returns (row-level errors, context). Nothing is written."""
    errors, ctx, seen = [], {}, set()
    err = lambda r, f, m: errors.append({"row": r, "field": f, "message": m})

    if kind == "training":
        num = df.apply(pd.to_numeric, errors="coerce")
        for m in pipeline.validate_training_frame(num):
            err(0, "file", m)
        return errors, ctx

    depts = {d.lower(): d for d in db.scalars(select(Department.name))}
    sems = set(db.scalars(select(Semester.number)))
    subjects = {s.code.lower(): s for s in db.scalars(select(Subject))}
    visible = set(access.visible_student_ids(db, user))
    writable = set(access.taught_subjects(db, user))
    enrolled = {(m.student_id, m.subject) for m in db.scalars(select(Mark))}
    existing = set(db.scalars(select(Student.id)))
    ctx.update(existing=existing)

    for i, r in enumerate(df.to_dict("records"), start=2):
        sid = r["student_id"]
        if not sid:
            err(i, "student_id", "Required"); continue
        if kind == "students":
            if not re.fullmatch(r"[A-Za-z0-9_-]{2,32}", sid): err(i, "student_id", "Use 2-32 letters, digits, - or _")
            if sid in seen: err(i, "student_id", "Duplicate ID in this file")
            seen.add(sid)
            if not r["name"]: err(i, "name", "Required")
            if r["dept"].lower() not in depts: err(i, "dept", f"Unknown department '{r['dept']}'. Add it under Admin > Academic structure")
            s = _num(r["semester"])
            if s is None or int(s) != s or int(s) not in sems: err(i, "semester", "Must be a configured semester number")
            if r["prev_cgpa"] != "" and not (_num(r["prev_cgpa"]) is not None and 0 <= _num(r["prev_cgpa"]) <= 10): err(i, "prev_cgpa", "Must be 0-10")
            if r["backlogs"] != "" and not (_num(r["backlogs"]) is not None and _num(r["backlogs"]) >= 0 and _num(r["backlogs"]) == int(_num(r["backlogs"]))): err(i, "backlogs", "Must be a whole number >= 0")
            if r["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", r["email"]): err(i, "email", "Invalid email address")
            continue
        sub = r["subject"].lower()
        if sub not in subjects: err(i, "subject", f"Unknown subject '{r['subject']}'"); continue
        code = subjects[sub].code
        if code not in writable: err(i, "subject", f"You are not assigned to {code}"); continue
        if sid not in visible and user.role != "admin": err(i, "student_id", "Student is not in your classes"); continue
        if sid not in existing: err(i, "student_id", f"Unknown student '{sid}'"); continue
        if (sid, code) not in enrolled: err(i, "student_id", f"{sid} is not enrolled in {code}"); continue
        if kind == "marks":
            key = (sid, code)
            if key in seen: err(i, "student_id", "Duplicate student/subject in this file")
            seen.add(key)
            for f, (lo, hi) in LIMITS.items():
                v = _num(r[f])
                if v is None or not lo <= v <= hi: err(i, f, f"Must be a number from {lo} to {hi}")
        else:
            d = pd.to_datetime(r["date"], errors="coerce", dayfirst=False)
            key = (sid, code, str(d.date()) if not pd.isna(d) else r["date"])
            if pd.isna(d): err(i, "date", "Not a valid date (use YYYY-MM-DD)")
            elif d.date() > date.today(): err(i, "date", "Date is in the future")
            if key in seen: err(i, "date", "Duplicate student/subject/date in this file")
            seen.add(key)
            if r["present"].lower() not in PRESENT | ABSENT: err(i, "present", "Use 1/0, P/A or Present/Absent")
    return errors, ctx


def commit(db: Session, user: User, kind: str, df: pd.DataFrame, ctx: dict) -> dict:
    """Apply a fully validated file atomically."""
    result = {"created": 0, "updated": 0, "credentials": []}
    try:
        if kind == "students":
            depts = {d.lower(): d for d in db.scalars(select(Department.name))}
            for r in df.to_dict("records"):
                sid, dept, sem = r["student_id"], depts[r["dept"].lower()], int(float(r["semester"]))
                vals = dict(name=r["name"], dept=dept, semester=sem, prev_cgpa=_num(r["prev_cgpa"]) or 0,
                            backlogs=int(_num(r["backlogs"]) or 0), email=r["email"], phone=r["phone"])
                st = db.get(Student, sid)
                if st:
                    for k, v in vals.items(): setattr(st, k, v)
                    result["updated"] += 1
                else:
                    pw = secrets.token_urlsafe(9)
                    db.add(User(username=sid, password_hash=hash_password(pw), role="student", full_name=r["name"],
                                email=r["email"], must_change_password=True))
                    db.add(Student(id=sid, **vals)); db.flush()
                    for code in db.scalars(select(Subject.code).where(Subject.dept == dept, Subject.semester == sem)):
                        db.add(Mark(student_id=sid, subject=code))
                    result["credentials"].append({"username": sid, "temporary_password": pw})
                    result["created"] += 1
        elif kind == "marks":
            subj = {s.code.lower(): s.code for s in db.scalars(select(Subject))}
            for r in df.to_dict("records"):
                m = db.get(Mark, (r["student_id"], subj[r["subject"].lower()]))
                m.internal, m.quiz, m.assignment = _num(r["internal"]), _num(r["quiz"]), _num(r["assignment"])
                result["updated"] += 1
        elif kind == "attendance":
            subj = {s.code.lower(): s.code for s in db.scalars(select(Subject))}
            for r in df.to_dict("records"):
                key = (r["student_id"], subj[r["subject"].lower()], pd.to_datetime(r["date"]).date())
                row = db.get(Attendance, key)
                val = 1 if r["present"].lower() in PRESENT else 0
                if row: row.present = val; result["updated"] += 1
                else: db.add(Attendance(student_id=key[0], subject=key[1], day=key[2], present=val)); result["created"] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


TEMPLATES = {
    "students": "student_id,name,dept,semester,prev_cgpa,backlogs,email,phone\nSTU201,Asha Rao,CSE,5,8.1,0,asha@example.edu,\n",
    "marks": "student_id,subject,internal,quiz,assignment\nS001,CS501,32,8,9\n",
    "attendance": "student_id,subject,date,present\nS001,CS501,2026-12-01,1\nS002,CS501,2026-12-01,0\n",
    "training": "attendance,prev_cgpa,backlogs,internal,quiz,assignment,final_marks\n82,7.8,0,31,8,9,74\n",
}
