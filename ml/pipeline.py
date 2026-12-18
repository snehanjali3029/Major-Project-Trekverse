"""
TREKVERSE ML pipeline.

Workflow (matches the project proposal):
  schema checks -> feature engineering -> leakage review -> train/holdout split ->
  baseline -> candidate models -> 5-fold CV + small grid tuning -> final holdout evaluation ->
  error analysis -> versioned artifact.

Target : final_marks (0-100)  - NEVER used as an input feature.
Inputs : only information available BEFORE the final exam (attendance, previous CGPA, backlogs,
         internal marks, quiz marks, assignment marks).
"""
from __future__ import annotations

import warnings
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, r2_score, recall_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV, cross_val_score, train_test_split

warnings.filterwarnings("ignore")

FEATURES = ["attendance", "prev_cgpa", "backlogs", "internal", "quiz", "assignment"]
LABELS = ["Attendance %", "Previous CGPA", "Backlogs", "Internal (/40)", "Quiz (/10)", "Assignment (/10)"]
RANGES = {"attendance": (0, 100), "prev_cgpa": (0, 10), "backlogs": (0, 50),
          "internal": (0, 40), "quiz": (0, 10), "assignment": (0, 10)}
TARGET = "final_marks"
SUPPORT_CUTOFF = 50  # classification label: final marks below this => "needs support"
LEAKAGE_NOTE = ("final_marks is used only as the target. All inputs are available before the final exam; "
                "no post-exam information is used.")


def synthetic_dataset(n: int = 2000, seed: int = 42) -> pd.DataFrame:
    """Illustrative synthetic data so the system works out-of-the-box. Replace with real institutional data."""
    r = np.random.default_rng(seed)
    a = r.beta(4, 2, n)  # latent ability
    j = lambda: np.clip(a + r.normal(0, .12, n), 0, 1)
    df = pd.DataFrame({"attendance": 100 * j(), "prev_cgpa": 10 * j(), "backlogs": r.poisson(2 * (1 - a)),
                       "internal": 40 * j(), "quiz": 10 * j(), "assignment": 10 * j()})
    y = (.2 * df.attendance + 2.5 * df.prev_cgpa - 3 * df.backlogs + .8 * df.internal
         + df.quiz + df.assignment + r.normal(0, 4, n))
    df[TARGET] = np.clip(y, 0, 100)
    return df.round(2)


def validate_training_frame(df: pd.DataFrame) -> list[str]:
    errs = []
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        return [f"Missing columns: {missing}"]
    for c in FEATURES + [TARGET]:
        v = pd.to_numeric(df[c], errors="coerce")
        lo, hi = RANGES.get(c, (0, 100))
        bad = df.index[v.isna() | (v < lo) | (v > hi)].tolist()
        if bad:
            errs.append(f"{c}: {len(bad)} rows missing or outside {lo}-{hi} (first rows: {[b + 2 for b in bad[:5]]})")
    if len(df) < 60:
        errs.append("At least 60 rows are needed for a reliable train/validation/test split.")
    return errs


def _metrics(y, p):
    return {"MAE": mean_absolute_error(y, p), "RMSE": mean_squared_error(y, p) ** .5, "R2": r2_score(y, p)}


def train(df: pd.DataFrame, version: str, source: str, out_dir: Path, seed: int = 1) -> dict:
    X = df[FEATURES].astype(float).values
    y = df[TARGET].astype(float).values
    Xa, Xt, ya, yt = train_test_split(X, y, test_size=.2, random_state=seed)  # final holdout, never tuned on

    candidates = {
        "Linear Regression": (LinearRegression(), {}),
        "Random Forest": (RandomForestRegressor(random_state=seed, n_jobs=1),
                          {"n_estimators": [100, 200], "max_depth": [None, 8]}),
        "Gradient Boosting": (GradientBoostingRegressor(random_state=seed),
                              {"n_estimators": [100, 200], "learning_rate": [.05, .1], "max_depth": [2, 3]}),
    }
    base = DummyRegressor(strategy="mean").fit(Xa, ya)
    rows = [{"Model": "Baseline (mean)", "CV MAE": -cross_val_score(DummyRegressor(), Xa, ya, cv=5,
            scoring="neg_mean_absolute_error").mean(), **{f"Test {k}": v for k, v in _metrics(yt, base.predict(Xt)).items()}}]
    fitted = {}
    for name, (est, grid) in candidates.items():
        if grid:
            gs = GridSearchCV(est, grid, cv=5, scoring="neg_mean_absolute_error").fit(Xa, ya)
            best, cv_mae, params = gs.best_estimator_, -gs.best_score_, gs.best_params_
        else:
            best = est.fit(Xa, ya)
            cv_mae = -cross_val_score(est, Xa, ya, cv=5, scoring="neg_mean_absolute_error").mean()
            params = {}
        pt = best.predict(Xt)
        rows.append({"Model": name, "CV MAE": cv_mae, **{f"Test {k}": v for k, v in _metrics(yt, pt).items()},
                     "Params": str(params) if params else "-"})
        fitted[name] = (best, cv_mae)

    winner = min(fitted, key=lambda k: fitted[k][1])  # chosen by CV only, not by test score
    reg = fitted[winner][0]
    pt = reg.predict(Xt)
    resid = yt - pt
    err = {"q90_abs_error": float(np.quantile(np.abs(resid), .9)), "bias": float(resid.mean()),
           "worst_case_error": float(np.abs(resid).max())}

    # Importance (model-agnostic fallback to coefficients)
    imp = getattr(reg, "feature_importances_", None)
    if imp is None:
        imp = np.abs(reg.coef_) * Xa.std(0)
        imp = imp / imp.sum()
    importance = [{"feature": l, "importance": float(v)} for l, v in zip(LABELS, imp)]

    # Optional classifier: "needs support" = final < cutoff
    clf, cls_metrics = None, None
    la, lt = (ya < SUPPORT_CUTOFF).astype(int), (yt < SUPPORT_CUTOFF).astype(int)
    if la.min() != la.max() and lt.min() != lt.max():
        clf = RandomForestClassifier(200, class_weight="balanced", random_state=seed, n_jobs=1).fit(Xa, la)
        pr, pp = clf.predict(Xt), clf.predict_proba(Xt)[:, 1]
        tn, fp, fn, tp = confusion_matrix(lt, pr, labels=[0, 1]).ravel()
        cls_metrics = {"precision": precision_score(lt, pr), "recall": recall_score(lt, pr), "f1": f1_score(lt, pr),
                       "roc_auc": roc_auc_score(lt, pp), "pr_auc": average_precision_score(lt, pp),
                       "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
                       "positive_rate_test": float(lt.mean()), "label": f"final marks < {SUPPORT_CUTOFF}"}

    table = pd.DataFrame(rows).round(3).fillna("-")
    metrics = {"table": table.to_dict("records"), "winner": winner, "classification": cls_metrics,
               "importance": importance, "error": err,
               "split": {"train": int(len(Xa)), "holdout": int(len(Xt)), "cv_folds": 5},
               "leakage_review": LEAKAGE_NOTE}
    bundle = {"version": version, "algorithm": winner, "regressor": reg, "classifier": clf,
              "features": FEATURES, "background": Xa[:60], "metrics": metrics, "source": source,
              "n_rows": int(len(df)), "trained_at": datetime.utcnow().isoformat(timespec="seconds"),
              "mae": float(table.loc[table.Model == winner, "Test MAE"].iloc[0])}
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out_dir / f"{version}.joblib")
    return bundle


def predict_many(bundle: dict, X: np.ndarray) -> np.ndarray:
    return np.clip(bundle["regressor"].predict(np.asarray(X, dtype=float)), 0, 100)


def support_probability(bundle: dict, x) -> float | None:
    if not bundle.get("classifier"):
        return None
    return float(bundle["classifier"].predict_proba(np.asarray([x], dtype=float))[0, 1])


def explain(bundle: dict, x) -> list[dict]:
    """Per-feature contribution vs an average student (SHAP; occlusion fallback). Explanation, not causation."""
    x = np.asarray([x], dtype=float)
    try:
        import shap
        vals = shap.Explainer(bundle["regressor"].predict, bundle["background"])(x).values[0]
    except Exception:
        base = bundle["regressor"].predict(x)[0]
        mean = bundle["background"].mean(0)
        vals = []
        for i in range(x.shape[1]):
            z = x.copy(); z[0, i] = mean[i]
            vals.append(base - bundle["regressor"].predict(z)[0])
    return [{"factor": l, "effect": round(float(v), 2), "value": round(float(x[0, i]), 2)}
            for i, (l, v) in enumerate(zip(LABELS, vals))]
