import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from reports import pdf_generator as pdf
from ..database import get_db
from ..deps import audit, current_user, roles
from ..models import Mark, Student, User
from ..services import access, ml_service, scoring
from .insights import dashboard

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _csv(header, rows, name):
    b = io.StringIO(); w = csv.writer(b); w.writerow(header); w.writerows(rows)
    return Response(b.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _pdf(data: bytes, name: str):
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/student/{sid}.pdf")
def student_pdf(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = dashboard(sid, user, db)  # applies the same access rules as the dashboard
    b = ml_service.active_bundle(db)
    audit(db, user.username, "report_generated", sid)
    return _pdf(pdf.student_report(d, {"algorithm": b["algorithm"], "version": b["version"], "source": b["source"]}), f"{sid}_report.pdf")


def _dept_rows(db, user):
    df = scoring.scored_frame(db, access.visible_student_ids(db, user))
    if df.empty:
        return [], []
    detail = [[r.id, r.name, r.dept, r.semester, round(r.attendance, 1), round(r.estimate, 1), r.band] for r in df.itertuples()]
    g = df.groupby("dept").agg(students=("id", "count"), attendance=("attendance", "mean"), estimate=("estimate", "mean"),
                               high=("band", lambda s: int((s == "High").sum()))).round(1).reset_index()
    return detail, g.values.tolist()


@router.get("/department.csv")
def dept_csv(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    detail, _ = _dept_rows(db, user)
    audit(db, user.username, "export", "department.csv")
    return _csv(["Student ID", "Name", "Department", "Semester", "Attendance %", "Estimated final", "Support band"], detail, "department_report.csv")


@router.get("/department.pdf")
def dept_pdf(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    _, g = _dept_rows(db, user)
    audit(db, user.username, "export", "department.pdf")
    return _pdf(pdf.table_report("Department summary", ["Department", "Students", "Avg attendance %", "Avg estimate", "High support need"], g,
                                 "Estimates come from a statistical model and support human review; they are not decisions."), "department_report.pdf")


@router.get("/summary")
def summary(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    _, g = _dept_rows(db, user)
    return [dict(zip(["dept", "students", "attendance", "estimate", "high"], r)) for r in g]


@router.get("/marks.csv")
def marks_csv(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    codes = access.taught_subjects(db, user)
    rows = db.execute(select(Mark.student_id, Student.name, Mark.subject, Mark.internal, Mark.quiz, Mark.assignment)
                      .join(Student, Student.id == Mark.student_id).where(Mark.subject.in_(codes)).order_by(Mark.subject, Mark.student_id)).all()
    audit(db, user.username, "export", "marks.csv")
    return _csv(["student_id", "name", "subject", "internal", "quiz", "assignment"], [list(r) for r in rows], "marks.csv")


@router.get("/attendance.csv")
def attendance_csv(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    from ..models import Attendance
    from sqlalchemy import func
    codes = access.taught_subjects(db, user)
    q = (select(Attendance.student_id, Student.name, Attendance.subject, func.count(), func.sum(Attendance.present))
         .join(Student, Student.id == Attendance.student_id).where(Attendance.subject.in_(codes))
         .group_by(Attendance.student_id, Student.name, Attendance.subject).order_by(Attendance.subject, Attendance.student_id))
    rows = [[a, b, c, d, int(e), round(e / d * 100, 1)] for a, b, c, d, e in db.execute(q)]
    audit(db, user.username, "export", "attendance.csv")
    return _csv(["student_id", "name", "subject", "classes_held", "attended", "attendance_pct"], rows, "attendance_summary.csv")
