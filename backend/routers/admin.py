import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ml import pipeline
from ..config import DEFAULT_SETTINGS
from ..database import get_db
from ..deps import audit, current_user, roles
from ..models import AuditLog, ModelVersion, Setting, User
from ..services import metrics, ml_service

router = APIRouter(prefix="/api", tags=["admin"])


class SettingsIn(BaseModel):
    attendance_threshold: int = Field(ge=40, le=95)
    high_risk_score: int = Field(ge=10, le=80)
    moderate_risk_score: int = Field(ge=20, le=90)
    internal_alert: int = Field(ge=0, le=40)


@router.get("/settings")
def get_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return metrics.get_settings(db)


@router.put("/settings")
def put_settings(b: SettingsIn, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    if b.high_risk_score >= b.moderate_risk_score:
        raise HTTPException(422, "The high-risk cut-off must be lower than the moderate-risk cut-off")
    for k, v in b.model_dump().items():
        db.merge(Setting(name=k, value=str(v)))
    db.commit(); audit(db, user.username, "settings_changed", json.dumps(b.model_dump()))
    return metrics.get_settings(db)


@router.get("/audit")
def audit_log(limit: int = 100, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500)))
    return [{"at": r.at.isoformat(sep=" ", timespec="seconds"), "username": r.username, "action": r.action, "detail": r.detail} for r in rows]


@router.get("/model")
def model_info(user: User = Depends(roles("admin", "faculty")), db: Session = Depends(get_db)):
    versions = db.scalars(select(ModelVersion).order_by(ModelVersion.id.desc())).all()
    active = next((v for v in versions if v.active), None)
    return {"versions": [{"version": v.version, "algorithm": v.algorithm, "source": v.source, "rows": v.n_rows, "active": v.active,
                          "trained_at": v.trained_at.isoformat(timespec="minutes"), "trained_by": v.trained_by,
                          "mae": next((r["Test MAE"] for r in json.loads(v.metrics_json)["table"] if r["Model"] == v.algorithm), None)} for v in versions],
            "active": None if not active else {"version": active.version, "algorithm": active.algorithm, "source": active.source,
                                               "metrics": json.loads(active.metrics_json), "features": pipeline.LABELS},
            "synthetic": bool(active and "Synthetic" in active.source)}


@router.post("/model/retrain-demo")
def retrain_demo(user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    mv = ml_service.train_new(db, pipeline.synthetic_dataset(seed=len(db.query(ModelVersion).all()) + 42),
                              "Synthetic demo data (2000 rows) - replace with institutional data", user.username)
    audit(db, user.username, "model_trained", mv.version)
    return {"version": mv.version}


@router.post("/model/activate/{version}")
def activate(version: str, user: User = Depends(roles("admin")), db: Session = Depends(get_db)):
    try:
        ml_service.activate(db, version)
    except KeyError:
        raise HTTPException(404, "Unknown model version")
    audit(db, user.username, "model_activated", version)
    return {"ok": True}
