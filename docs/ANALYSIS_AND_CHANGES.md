# Analysis of the original project and what changed

## What the original `trekverse` folder contained
A Streamlit app (`app.py`, `core.py`, `extra.py`, `ml.py`, `report.py`), a small read-only FastAPI (`api.py`), a SQLite file with demo data, two sample CSVs and 5 tests. The zip also contained a 789 MB `venv`, three database backups and a pytest cache.

## Problems found
| # | Finding | Impact |
|---|---|---|
| 1 | UI, business logic and SQL mixed in a few dense files; no frontend/backend separation | Hard to explain, test or extend; did not match the proposal's architecture |
| 2 | Faculty "visibility" returned **all** students whenever a faculty member had any subject | Violated the rule that faculty see only assigned students |
| 3 | Upload supported marks only; no student or attendance import; fragile column mapping | Upload covered a fraction of the requirement |
| 4 | Model retrained on synthetic data at every start; no persistence, versioning, baseline or real-data training | No reproducibility; metrics undocumented |
| 5 | Hard-coded default password for new students; API tokens kept in memory | Security weakness; sessions lost on restart |
| 6 | Read-only API; no CRUD for faculty, subjects, departments | Admin features missing |
| 7 | No audit trail, partial settings, no follow-up history | Proposal items missing |
| 8 | `venv`, DB backups and caches shipped in the zip | 789 MB; confusing |

## What was built
Every feature in the proposal: FastAPI backend with JWT and scoped RBAC, React frontend with role-specific pages, 18 SQLAlchemy tables, versioned ML pipeline (baseline, CV, holdout, SHAP, classifier), import engine for 4 data types with row-level errors and atomic commit, study planner, follow-up tracking, audit log, PDF/CSV reports, 23 automated tests.

## Verified in a real browser (Chromium)
Login for all roles; every page rendered with no console errors; marks, attendance, student and training uploads (including an error file that imported nothing); attendance and marks editing; study plan save; PDF download; mobile layout.

## Not carried over
The old SQLite database (synthetic demo rows only). Real data can be loaded through **Import data** using the column-mapping step.
