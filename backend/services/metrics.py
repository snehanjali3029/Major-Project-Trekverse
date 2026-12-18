"""Business rules: settings, features, risk bands, attendance maths and the study planner."""
import json
import math
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import DEFAULT_SETTINGS
from ..models import (Assessment, Attendance, Mark, Plan, Setting, Student, Subject, Topic)


def get_settings(db: Session) -> dict:
    s = dict(DEFAULT_SETTINGS)
    s.update({r.name: r.value for r in db.scalars(select(Setting))})
    return {k: float(v) if "." in str(v) else int(v) for k, v in s.items()}


def batch_features(db: Session, ids: list[str] | None = None) -> pd.DataFrame:
    """One row per student with the six model features. Students with incomplete records are omitted."""
    stu = pd.read_sql(select(Student.id, Student.name, Student.dept, Student.semester,
                             Student.prev_cgpa, Student.backlogs), db.connection())
    att = pd.read_sql(select(Attendance.student_id.label("id"), (func.avg(Attendance.present) * 100).label("attendance"))
                      .group_by(Attendance.student_id), db.connection())
    mk = pd.read_sql(select(Mark.student_id.label("id"), func.avg(Mark.internal).label("internal"),
                            func.avg(Mark.quiz).label("quiz"), func.avg(Mark.assignment).label("assignment"))
                     .group_by(Mark.student_id), db.connection())
    df = stu.merge(att, on="id", how="left").merge(mk, on="id", how="left")
    if ids is not None:
        df = df[df.id.isin(ids)]
    return df.dropna(subset=["attendance", "internal", "quiz", "assignment"]).reset_index(drop=True)


def student_features(db: Session, sid: str) -> list[float] | None:
    d = batch_features(db, [sid])
    if d.empty:
        return None
    r = d.iloc[0]
    return [float(r[c]) for c in ["attendance", "prev_cgpa", "backlogs", "internal", "quiz", "assignment"]]


def band(score: float, att: float, st: dict) -> tuple[str, list[str]]:
    """Configurable, transparent rule. Output supports human review; it is never an automatic decision."""
    reasons, flags = [], 0
    if score < st["high_risk_score"]:
        flags += 2; reasons.append(f"Estimated final marks ({score:.0f}) are below {st['high_risk_score']}")
    elif score < st["moderate_risk_score"]:
        flags += 1; reasons.append(f"Estimated final marks ({score:.0f}) are below {st['moderate_risk_score']}")
    if att < st["attendance_threshold"]:
        flags += 1; reasons.append(f"Attendance ({att:.0f}%) is below the {st['attendance_threshold']}% threshold")
    return ("High" if flags >= 2 else "Moderate" if flags else "Low"), reasons


def classes_needed(attended: int, held: int, target: float = 75) -> int:
    t = target / 100
    if t >= 1:
        return 0
    return max(0, math.ceil((t * held - attended) / (1 - t) - 1e-9))


def subject_table(db: Session, sid: str, threshold: float) -> list[dict]:
    rows = db.execute(select(Mark, Subject).join(Subject, Subject.code == Mark.subject)
                      .where(Mark.student_id == sid).order_by(Subject.code)).all()
    out = []
    for m, s in rows:
        held, att = db.execute(select(func.count(), func.coalesce(func.sum(Attendance.present), 0))
                               .where(Attendance.student_id == sid, Attendance.subject == s.code)).one()
        total = None
        if None not in (m.internal, m.quiz, m.assignment):
            total = round((m.internal / 40 + m.quiz / 10 + m.assignment / 10) / 3 * 100, 1)
        out.append({"code": s.code, "name": s.name, "internal": m.internal, "quiz": m.quiz, "assignment": m.assignment,
                    "score_pct": total, "held": held, "attended": int(att),
                    "attendance_pct": round(att / held * 100, 1) if held else None,
                    "classes_needed": classes_needed(int(att), held, threshold) if held else 0})
    return out


def build_plan(db: Session, sid: str, hours: int, goal: str = "") -> list[dict]:
    """Transparent rule-based planner: more hours for weaker subjects, weak topics and near deadlines."""
    subs = subject_table(db, sid, 75)
    if not subs:
        return []
    today = date.today()
    weights, extra = {}, {}
    for s in subs:
        base = 1 - (s["score_pct"] or 50) / 100
        weak = list(db.scalars(select(Topic.topic).where(Topic.student_id == sid, Topic.subject == s["code"],
                                                          Topic.score < 50).order_by(Topic.score)))
        nxt = db.scalars(select(Assessment).where(Assessment.subject == s["code"], Assessment.due >= today)
                         .order_by(Assessment.due)).first()
        boost = .15 if nxt and (nxt.due - today) <= timedelta(days=14) else 0
        weights[s["code"]] = max(base, .05) + boost + .05 * len(weak)
        extra[s["code"]] = (weak, nxt)
    tot = sum(weights.values())
    out = []
    for s in subs:
        weak, nxt = extra[s["code"]]
        focus = ", ".join(weak[:3]) if weak else "Revise recent lectures and practise past questions"
        out.append({"subject": s["name"], "code": s["code"], "hours": round(hours * weights[s["code"]] / tot, 1),
                    "focus": focus, "revise_before": nxt.due.isoformat() if nxt else "",
                    "task": f"Target: {goal}" if goal and weights[s["code"]] / tot > .4 else "Practice questions and short quizzes"})
    return sorted(out, key=lambda r: -r["hours"])


def saved_plan(db: Session, sid: str) -> Plan | None:
    return db.get(Plan, sid)


def plan_dict(p: Plan | None):
    return None if not p else {"goal": p.goal, "hours": p.hours, "plan": json.loads(p.plan_json),
                               "updated_at": p.updated_at.isoformat(timespec="minutes")}
