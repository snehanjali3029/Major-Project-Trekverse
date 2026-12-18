"""Upload workflow: preview -> map columns -> validate -> commit. Used for students, marks, attendance and ML training data."""
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ml import pipeline
from ..database import get_db
from ..deps import audit, current_user, roles
from ..models import User
from ..services import importer, ml_service

router = APIRouter(prefix="/api/imports", tags=["imports"])


def _mapping(raw: str) -> dict:
    try:
        m = json.loads(raw or "{}")
        assert isinstance(m, dict)
        return m
    except Exception:
        raise HTTPException(422, "Invalid column mapping")


@router.get("/kinds")
def kinds(user: User = Depends(current_user)):
    desc = {"students": "Register or update students and create their logins", "marks": "Internal, quiz and assignment marks",
            "attendance": "Daily attendance records by subject", "training": "Historical records with final marks to retrain the AI model"}
    return [{"kind": k, "description": desc[k], "fields": [{"name": f, "required": r} for f, (r, _) in importer.SPEC[k].items()]}
            for k in importer.SPEC if user.role in importer.ROLES[k]]


@router.get("/template/{kind}.csv")
def template(kind: str, user: User = Depends(current_user)):
    importer.check_kind(kind, user.role)
    return Response(importer.TEMPLATES[kind], media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{kind}_template.csv"'})


@router.post("/preview")
def preview(kind: str = Form(...), file: UploadFile = File(...), user: User = Depends(current_user)):
    importer.check_kind(kind, user.role)
    df = importer.read_upload(file)
    return {"columns": list(df.columns), "rows": len(df), "sample": df.head(8).to_dict("records"),
            "suggested_mapping": importer.suggest_mapping(kind, list(df.columns))}


@router.post("/validate")
def validate(kind: str = Form(...), mapping: str = Form("{}"), file: UploadFile = File(...),
             user: User = Depends(current_user), db: Session = Depends(get_db)):
    importer.check_kind(kind, user.role)
    df = importer.apply_mapping(kind, importer.read_upload(file), _mapping(mapping))
    errors, ctx = importer.validate(db, user, kind, df)
    new = 0
    if kind == "students" and not errors:
        new = int((~df.student_id.isin(ctx["existing"])).sum())
    return {"rows": len(df), "valid": not errors, "error_count": len(errors), "errors": errors[:200],
            "new_students": new, "updates": len(df) - new if kind == "students" else None}


@router.post("/commit")
def commit(kind: str = Form(...), mapping: str = Form("{}"), authorized: bool = Form(False), file: UploadFile = File(...),
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    importer.check_kind(kind, user.role)
    if not authorized:
        raise HTTPException(400, "Confirm that you are authorised to process this data")
    df = importer.apply_mapping(kind, importer.read_upload(file), _mapping(mapping))
    errors, ctx = importer.validate(db, user, kind, df)  # re-validated server-side; never trust the client
    if errors:
        raise HTTPException(422, {"message": f"{len(errors)} validation error(s). Nothing was imported.", "errors": errors[:200]})
    if kind == "training":
        num = df.apply(__import__("pandas").to_numeric)
        mv = ml_service.train_new(db, num, f"Uploaded dataset ({len(num)} rows) by {user.username}", user.username)
        audit(db, user.username, "model_trained", f"{mv.version} on {len(num)} rows")
        return {"model_version": mv.version, "algorithm": mv.algorithm, "rows": len(num)}
    res = importer.commit(db, user, kind, df, ctx)
    audit(db, user.username, f"import_{kind}", f"{len(df)} rows: {res['created']} created, {res['updated']} updated")
    return res
