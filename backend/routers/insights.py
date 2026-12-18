"""Student dashboard, predictions, what-if, study planner, interventions, alerts and analytics."""
import json
from datetime import date, datetime, timedelta

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ml import pipeline
from ..database import get_db
from ..deps import audit, current_user, roles
from ..models import (Assessment, Attendance, Intervention, Mark, Plan, Prediction, Result, Student, Subject,
                      Submission, Topic, User)
from ..services import access, metrics, ml_service, scoring

router = APIRouter(prefix="/api", tags=["insights"])


class WhatIf(BaseModel):
    attendance: float | None = Field(default=None, ge=0, le=100)
    prev_cgpa: float | None = Field(default=None, ge=0, le=10)
    backlogs: float | None = Field(default=None, ge=0, le=50)
    internal: float | None = Field(default=None, ge=0, le=40)
    quiz: float | None = Field(default=None, ge=0, le=10)
    assignment: float | None = Field(default=None, ge=0, le=10)


class PlanGen(BaseModel):
    hours: int = Field(default=12, ge=1, le=80)
    goal: str = Field(default="", max_length=200)


class PlanSave(BaseModel):
    goal: str = Field(default="", max_length=200)
    hours: int = Field(default=12, ge=1, le=80)
    plan: list[dict]


class FollowUp(BaseModel):
    note: str = Field(min_length=2, max_length=1000)
    status: str = Field(default="Open", pattern="^(Open|In progress|Closed)$")


class FollowUpPatch(BaseModel):
    status: str = Field(pattern="^(Open|In progress|Closed)$")


def _alerts_for_student(sid, name, subs, st, band_name, upcoming):
    out = []
    for s in subs:
        if s["attendance_pct"] is not None and s["held"] >= 5 and s["attendance_pct"] < st["attendance_threshold"]:
            out.append({"type": "attendance", "severity": "high" if s["attendance_pct"] < st["attendance_threshold"] - 10 else "medium",
                        "student_id": sid, "name": name, "subject": s["code"],
                        "message": f"Attendance in {s['code']} is {s['attendance_pct']}% - attend {s['classes_needed']} more classes to reach {st['attendance_threshold']}%"})
        if s["internal"] is not None and s["internal"] < st["internal_alert"]:
            out.append({"type": "marks", "severity": "medium", "student_id": sid, "name": name, "subject": s["code"],
                        "message": f"Low internal marks in {s['code']} ({s['internal']:g}/40)"})
    if band_name == "High":
        out.append({"type": "risk", "severity": "high", "student_id": sid, "name": name, "subject": "",
                    "message": "High support need - faculty review recommended"})
    for a in upcoming:
        if (date.fromisoformat(a["due"]) - date.today()).days <= 7:
            out.append({"type": "deadline", "severity": "info", "student_id": sid, "name": name, "subject": a["subject"],
                        "message": f"{a['title']} ({a['subject']}) is due {a['due']}"})
    return out


def _monthly(rows):
    if not rows:
        return []
    df = pd.DataFrame(rows, columns=["day", "present"])
    df["month"] = pd.to_datetime(df.day).dt.strftime("%Y-%m")
    return [{"month": m, "pct": round(v * 100, 1)} for m, v in df.groupby("month").present.mean().items()]


@router.get("/students/{sid}/dashboard")
def dashboard(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = access.require_student(db, user, sid)
    st = metrics.get_settings(db)
    subs = metrics.subject_table(db, sid, st["attendance_threshold"])
    codes = [x["code"] for x in subs]
    x = metrics.student_features(db, sid)
    pred = None
    if x:
        b = ml_service.active_bundle(db)
        est = float(pipeline.predict_many(b, [x])[0])
        band, reasons = metrics.band(est, x[0], st)
        q90 = b["metrics"]["error"]["q90_abs_error"]
        sp = pipeline.support_probability(b, x)
        pred = {"estimate": round(est, 1), "low": round(max(0, est - q90), 1), "high": round(min(100, est + q90), 1),
                "band": band, "reasons": reasons, "model": b["algorithm"], "version": b["version"],
                "typical_error": round(b["mae"], 1), "support_probability": None if sp is None else round(sp, 3),
                "factors": pipeline.explain(b, x), "features": dict(zip(pipeline.FEATURES, [round(v, 2) for v in x])),
                "data_source": b["source"]}
    att_rows = [(a.day, a.present) for a in db.scalars(select(Attendance).where(Attendance.student_id == sid))]
    upcoming = [{"subject": a.subject, "title": a.title, "due": a.due.isoformat()} for a in db.scalars(
        select(Assessment).where(Assessment.subject.in_(codes), Assessment.due >= date.today()).order_by(Assessment.due))]
    out = {
        "student": {"id": s.id, "name": s.name, "dept": s.dept, "semester": s.semester, "prev_cgpa": s.prev_cgpa,
                    "backlogs": s.backlogs, "email": s.email, "phone": s.phone},
        "subjects": subs, "prediction": pred, "incomplete": x is None,
        "attendance_trend": _monthly(att_rows),
        "overall_attendance": round(sum(p for _, p in att_rows) / len(att_rows) * 100, 1) if att_rows else None,
        "topics": [{"subject": t.subject, "topic": t.topic, "score": t.score} for t in db.scalars(
            select(Topic).where(Topic.student_id == sid).order_by(Topic.score))],
        "submissions": [{"subject": q.subject, "title": q.title, "status": q.status} for q in db.scalars(
            select(Submission).where(Submission.student_id == sid))],
        "upcoming": upcoming,
        "results": [{"semester": r.semester, "sgpa": r.sgpa} for r in db.scalars(
            select(Result).where(Result.student_id == sid).order_by(Result.semester))],
        "plan": metrics.plan_dict(db.get(Plan, sid)),
        "history": [{"at": p.at.isoformat(timespec="minutes"), "score": p.score, "band": p.band, "model": p.model_version}
                    for p in db.scalars(select(Prediction).where(Prediction.student_id == sid).order_by(Prediction.at.desc()).limit(10))],
        "alerts": _alerts_for_student(sid, s.name, subs, st, pred["band"] if pred else None, upcoming),
        "settings": st,
    }
    if user.role != "student":
        out["interventions"] = _interventions(db, sid)
    return out


def _interventions(db, sid):
    return [{"id": i.id, "day": i.day.isoformat(), "faculty": i.faculty, "note": i.note, "status": i.status}
            for i in db.scalars(select(Intervention).where(Intervention.student_id == sid).order_by(Intervention.id.desc()))]


@router.post("/students/{sid}/whatif")
def whatif(sid: str, b: WhatIf, user: User = Depends(current_user), db: Session = Depends(get_db)):
    access.require_student(db, user, sid)
    x = metrics.student_features(db, sid)
    if not x:
        raise HTTPException(422, "Incomplete records - marks and attendance are required")
    z = list(x)
    for i, f in enumerate(pipeline.FEATURES):
        v = getattr(b, f)
        if v is not None:
            z[i] = v
    bundle = ml_service.active_bundle(db)
    est = float(pipeline.predict_many(bundle, [z])[0])
    band, _ = metrics.band(est, z[0], metrics.get_settings(db))
    return {"estimate": round(est, 1), "band": band,
            "note": "Simulation of model behaviour - not a guarantee of results."}


@router.post("/students/{sid}/predictions", status_code=201)
def record_prediction(sid: str, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_student(db, user, sid)
    x = metrics.student_features(db, sid)
    if not x:
        raise HTTPException(422, "Incomplete records - marks and attendance are required")
    b = ml_service.active_bundle(db)
    est = float(pipeline.predict_many(b, [x])[0])
    band, _ = metrics.band(est, x[0], metrics.get_settings(db))
    db.add(Prediction(student_id=sid, model_version=b["version"], score=round(est, 2), band=band, by=user.username)); db.commit()
    audit(db, user.username, "prediction_recorded", sid)
    return {"estimate": round(est, 1), "band": band}


# ---------------- study planner ----------------
@router.post("/students/{sid}/plan/generate")
def plan_generate(sid: str, b: PlanGen, user: User = Depends(current_user), db: Session = Depends(get_db)):
    access.require_student(db, user, sid)
    return {"goal": b.goal, "hours": b.hours, "plan": metrics.build_plan(db, sid, b.hours, b.goal)}


@router.put("/students/{sid}/plan")
def plan_save(sid: str, b: PlanSave, user: User = Depends(current_user), db: Session = Depends(get_db)):
    access.require_student(db, user, sid)
    clean = [{k: r.get(k, "") for k in ("subject", "code", "hours", "focus", "revise_before", "task")} for r in b.plan]
    db.merge(Plan(student_id=sid, goal=b.goal, hours=b.hours, plan_json=json.dumps(clean), updated_at=datetime.utcnow())); db.commit()
    return {"ok": True}


# ---------------- interventions ----------------
@router.post("/students/{sid}/interventions", status_code=201)
def add_followup(sid: str, b: FollowUp, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    access.require_student(db, user, sid)
    db.add(Intervention(student_id=sid, faculty=user.username, note=b.note.strip(), status=b.status)); db.commit()
    audit(db, user.username, "follow_up_added", sid)
    return _interventions(db, sid)


@router.patch("/interventions/{iid}")
def patch_followup(iid: int, b: FollowUpPatch, user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    i = db.get(Intervention, iid)
    if not i:
        raise HTTPException(404, "Not found")
    access.require_student(db, user, i.student_id)
    i.status = b.status; db.commit()
    return _interventions(db, i.student_id)


# ---------------- alerts & analytics (staff) ----------------
@router.get("/alerts")
def alerts(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    ids = access.visible_student_ids(db, user)
    st = metrics.get_settings(db)
    sc = scoring.scored_frame(db, ids)
    bands = {r["id"]: r["band"] for r in sc.to_dict("records")}
    names = {s.id: s.name for s in db.scalars(select(Student).where(Student.id.in_(ids)))}
    out = []
    for sid in ids:
        out += _alerts_for_student(sid, names[sid], metrics.subject_table(db, sid, st["attendance_threshold"]), st, bands.get(sid), [])
    rank = {"high": 0, "medium": 1, "info": 2}
    return sorted(out, key=lambda a: rank[a["severity"]])


@router.get("/analytics/overview")
def overview(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    ids = access.visible_student_ids(db, user)
    codes = access.readable_subjects(db, user)
    st = metrics.get_settings(db)
    df = scoring.scored_frame(db, ids)
    empty = df.empty
    risk = {k: int((df.band == k).sum()) if not empty else 0 for k in ("Low", "Moderate", "High")}

    mk = pd.read_sql(select(Mark.student_id, Mark.subject, Mark.internal, Mark.quiz, Mark.assignment)
                     .where(Mark.subject.in_(codes), Mark.student_id.in_(ids)), db.connection())
    att = pd.read_sql(select(Attendance.student_id, Attendance.subject, Attendance.day, Attendance.present)
                      .where(Attendance.subject.in_(codes), Attendance.student_id.in_(ids)), db.connection())
    names = {s.code: s.name for s in db.scalars(select(Subject))}
    subj = []
    for c in sorted(set(mk.subject)):
        m = mk[mk.subject == c]; a = att[att.subject == c]
        subj.append({"code": c, "name": names.get(c, c), "students": int(len(m)),
                     "internal": round(m.internal.mean() / 40 * 100, 1) if m.internal.notna().any() else None,
                     "quiz": round(m.quiz.mean() * 10, 1) if m.quiz.notna().any() else None,
                     "assignment": round(m.assignment.mean() * 10, 1) if m.assignment.notna().any() else None,
                     "attendance": round(a.present.mean() * 100, 1) if len(a) else None})
    trend = []
    if len(att):
        att["month"] = pd.to_datetime(att.day).dt.strftime("%Y-%m")
        trend = [{"month": m, "pct": round(v * 100, 1)} for m, v in att.groupby("month").present.mean().items()]

    dept, buckets, hist, attn = [], [], [], []
    if not empty:
        for d, g in df.groupby("dept"):
            dept.append({"dept": d, "students": len(g), "attendance": round(g.attendance.mean(), 1),
                         "estimate": round(g.estimate.mean(), 1), "Low": int((g.band == "Low").sum()),
                         "Moderate": int((g.band == "Moderate").sum()), "High": int((g.band == "High").sum())})
        edges = [(0, 60), (60, 70), (70, 75), (75, 85), (85, 101)]
        labels = ["<60%", "60-70%", "70-75%", "75-85%", "85%+"]
        buckets = [{"range": l, "students": int(((df.attendance >= lo) & (df.attendance < hi)).sum())} for l, (lo, hi) in zip(labels, edges)]
        hist = [{"range": f"{lo}-{lo + 10}", "students": int(((df.estimate >= lo) & (df.estimate < lo + 10 + (1 if lo == 90 else 0))).sum())} for lo in range(0, 100, 10)]
        attn = [{"id": r.id, "name": r.name, "dept": r.dept, "attendance": round(r.attendance, 1), "estimate": round(r.estimate, 1), "band": r.band}
                for r in df.assign(k=df.band.map({"High": 0, "Moderate": 1, "Low": 2})).sort_values(["k", "estimate"]).head(8).itertuples()]
    res = pd.read_sql(select(Result.student_id, Result.semester, Result.sgpa).where(Result.student_id.in_(ids)), db.connection())
    sem = [{"semester": int(k), "sgpa": round(v, 2)} for k, v in res.groupby("semester").sgpa.mean().items()] if len(res) else []
    return {
        "kpis": {"students": len(ids), "scored": int(len(df)), "avg_attendance": round(df.attendance.mean(), 1) if not empty else None,
                 "avg_estimate": round(df.estimate.mean(), 1) if not empty else None, "high": risk["High"],
                 "low_attendance": int((df.attendance < st["attendance_threshold"]).sum()) if not empty else 0,
                 "subjects": len(codes)},
        "risk": risk, "subjects": subj, "attendance_trend": trend, "departments": dept, "attendance_buckets": buckets,
        "estimate_histogram": hist, "semester_progress": sem, "attention": attn, "threshold": st["attendance_threshold"],
    }
