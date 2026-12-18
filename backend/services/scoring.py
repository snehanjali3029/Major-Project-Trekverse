"""Batch scoring helper: features -> estimate -> support band for many students at once."""
import pandas as pd
from sqlalchemy.orm import Session

from ml import pipeline
from . import metrics, ml_service


def scored_frame(db: Session, ids: list[str]) -> pd.DataFrame:
    df = metrics.batch_features(db, ids)
    if df.empty:
        return df.assign(estimate=[], band=[])
    b = ml_service.active_bundle(db)
    st = metrics.get_settings(db)
    df["estimate"] = pipeline.predict_many(b, df[pipeline.FEATURES].values)
    df["band"] = [metrics.band(e, a, st)[0] for e, a in zip(df.estimate, df.attendance)]
    return df
