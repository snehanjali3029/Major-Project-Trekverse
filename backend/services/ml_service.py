"""Loads / trains versioned models and keeps the active one in memory."""
import json
from datetime import datetime

import joblib
from sqlalchemy.orm import Session

from ml import pipeline
from ..config import ARTIFACT_DIR
from ..models import ModelVersion

_cache: dict[str, dict] = {}


def _next_version(db: Session) -> str:
    n = db.query(ModelVersion).count() + 1
    return f"v{n:03d}"


def register(db: Session, bundle: dict, by: str, activate: bool = True) -> ModelVersion:
    if activate:
        db.query(ModelVersion).update({"active": False})
    mv = ModelVersion(version=bundle["version"], algorithm=bundle["algorithm"], source=bundle["source"],
                      n_rows=bundle["n_rows"], metrics_json=json.dumps(bundle["metrics"]), active=activate, trained_by=by,
                      trained_at=datetime.fromisoformat(bundle["trained_at"]))
    db.add(mv); db.commit()
    _cache[bundle["version"]] = bundle
    return mv


def train_new(db: Session, df, source: str, by: str, activate: bool = True) -> ModelVersion:
    bundle = pipeline.train(df, _next_version(db), source, ARTIFACT_DIR)
    return register(db, bundle, by, activate)


def ensure_model(db: Session) -> None:
    if not db.query(ModelVersion).filter_by(active=True).first():
        train_new(db, pipeline.synthetic_dataset(), "Synthetic demo data (2000 rows) - replace with institutional data", "system")


def active_bundle(db: Session) -> dict:
    mv = db.query(ModelVersion).filter_by(active=True).first()
    if not mv:
        ensure_model(db)
        mv = db.query(ModelVersion).filter_by(active=True).first()
    if mv.version not in _cache:
        _cache[mv.version] = joblib.load(ARTIFACT_DIR / f"{mv.version}.joblib")
    return _cache[mv.version]


def activate(db: Session, version: str) -> ModelVersion:
    mv = db.query(ModelVersion).filter_by(version=version).first()
    if not mv:
        raise KeyError(version)
    db.query(ModelVersion).update({"active": False}); mv.active = True; db.commit()
    return mv
