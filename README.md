# TREKVERSE – AI-Powered Smart Campus Management & Student Intelligence System

A full-stack, database-backed campus platform: **React** frontend · **FastAPI** backend · **SQL** database (SQLite by default, PostgreSQL/MySQL ready) · **scikit-learn + SHAP** ML service · **ReportLab** PDF reports.

![Dashboard](docs/screenshots/02_dashboard.png)

## Quick start (Python only – the React build is already included)

```bash
./run.sh          # Linux / macOS      (Windows: run.bat)
```
Open **http://localhost:8000**. The first start creates the database, loads synthetic demo data and trains the model (~20 s).
Interactive API docs: **http://localhost:8000/docs**

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `Admin@123` |
| Faculty (CS501, CS502) | `faculty` | `Faculty@123` |
| Faculty (CS503, IT501, IT502) | `faculty2` | `Faculty@123` |
| Faculty (EC501, EC502) | `faculty3` | `Faculty@123` |
| Student | `S001`…`S030`, `E001`…`E008`, `I001`…`I006` | `Student@123` |

> Demo data is **synthetic**. Change all passwords and set `SECRET_KEY` (see `.env.example`) before any real use.

### Frontend development mode (optional, Node 18+)
```bash
cd frontend && npm install && npm run dev      # http://localhost:5173 (proxies /api to :8000)
npm run build                                  # rebuilds frontend/dist, served by FastAPI
```

## Architecture
```
React SPA (Admin / Faculty / Student)  →  FastAPI (JWT auth + server-side RBAC)  →  SQLAlchemy / SQL DB
                                                   ├── ML service (versioned joblib models, SHAP)
                                                   ├── Import engine (CSV/XLSX → map → validate → commit)
                                                   └── Analytics + PDF/CSV report generator
```
Details and ER diagram: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Folder structure
```
backend/      main.py, config.py, database.py, models.py, security.py, deps.py
  routers/      auth, people, academics, attendance, insights, reports, imports, admin
  services/     access (RBAC), metrics (rules, planner), scoring, ml_service, importer
frontend/     React + Vite source (src/pages, src/components) and prebuilt dist/
ml/           pipeline.py (train, evaluate, explain), artifacts/ (versioned models)
database/     seed.py (demo data); the SQLite file is created here
reports/      pdf_generator.py
tests/        23 automated tests (access control, imports, ML, reports)
sample_data/  ready-to-upload CSV files for every import type
docs/         architecture, analysis of the original project, ML report, demo script, screenshots
```

## Feature map (proposal → implementation)
| Proposal module | Where |
|---|---|
| Student / Faculty management | Students page, Administration → Staff accounts, enrolments |
| Attendance management | Attendance register, CSV/XLSX import, low-attendance alerts, "classes needed" |
| Academic management | Marks grid, assessments, submissions, topic scores, semester results, subject catalogue |
| AI/ML prediction | AI estimate tab: estimate, likely range, support band, classifier probability |
| Explainability | SHAP chart per student; what-if simulator |
| Recommendation engine | Study plan: transparent weighted rules, editable and saved |
| Analytics dashboard | Overview + Analytics pages |
| Reports & export | Student PDF, department PDF/CSV, marks CSV, attendance CSV |
| Dataset import & validation | Import data: preview, column mapping, row-level errors, authorisation tick, atomic commit |
| Security & privacy | JWT, PBKDF2 hashing, server-side scoping, lockout, audit log, raw uploads never stored |

## Machine learning
Target `final_marks`; inputs: attendance, previous CGPA, backlogs, internal, quiz, assignment (all known **before** the final exam, so no leakage).
Workflow: validation → 80/20 holdout → mean baseline → Linear Regression / Random Forest / Gradient Boosting with 5-fold CV and grid tuning → model chosen by **CV only** → holdout MAE, RMSE, R² → error analysis → optional "needs support" classifier (precision, recall, F1, ROC-AUC, PR-AUC, confusion matrix) → versioned artefact.
Admins can **retrain on real data** by uploading a CSV (AI model → Train on your data) and switch versions. See [`docs/ML_REPORT.md`](docs/ML_REPORT.md).

## Testing
```bash
python -m pytest -q        # 23 tests, ~35 s, uses a temporary database
```

## Production notes
Set `SECRET_KEY` and `DATABASE_URL`, run behind HTTPS, use several workers, back up the database, and agree retention/deletion rules with the institution.
Predictions are estimates that support human review; they must not be the sole basis for penalties or progression decisions.
