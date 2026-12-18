# Architecture

## Request flow
```mermaid
flowchart LR
  UI[React SPA<br/>Admin · Faculty · Student] -->|JWT| API[FastAPI routers]
  API --> RBAC[services/access.py<br/>role + class scoping]
  RBAC --> DB[(SQL database)]
  API --> ML[ml_service<br/>active model + SHAP]
  API --> IMP[importer<br/>map → validate → commit]
  API --> RPT[PDF / CSV reports]
  ML --> ART[(ml/artifacts<br/>versioned .joblib)]
```

## ER diagram
```mermaid
erDiagram
  users ||--o| students : "username = id"
  users ||--o| faculty : username
  departments ||--o{ subjects : has
  faculty ||--o{ subjects : teaches
  students ||--o{ marks : "enrolled (row = enrolment)"
  subjects ||--o{ marks : has
  students ||--o{ attendance : has
  subjects ||--o{ attendance : has
  subjects ||--o{ assessments : schedules
  students ||--o{ submissions : makes
  students ||--o{ topics : scores
  students ||--o{ results : "SGPA per semester"
  students ||--o| plans : owns
  students ||--o{ predictions : history
  students ||--o{ interventions : "faculty follow-ups"
  users ||--o{ audit_logs : generates
  model_versions ||--o{ predictions : produced
```
Tables: users, departments, semesters, students, faculty, subjects, marks, attendance, assessments, submissions, topics, results, plans, predictions, interventions, audit_logs, settings, model_versions.

## Access rules (`backend/services/access.py`)
| Role | Can read | Can write |
|---|---|---|
| Student | Own record only | Own study plan, password and profile |
| Faculty | Students enrolled in subjects they teach | Marks, attendance, topics, submissions for their subjects; follow-ups |
| Admin | Everything | Users, structure, settings, enrolments, imports, model training |

Unauthorised requests get 403 (404 for missing IDs). Hiding a page in the UI is never the only control; `tests/test_api.py` verifies the rules.

## API overview (full docs at `/docs`)
`/api/auth/*` · `/api/students`, `/api/students/{id}/dashboard|whatif|plan|interventions` · `/api/subjects/{code}/roster|marks` · `/api/attendance/{subject}` · `/api/imports/preview|validate|commit|template/{kind}.csv` · `/api/analytics/overview` · `/api/alerts` · `/api/reports/*` · `/api/model*` · `/api/settings` · `/api/audit` · `/api/users`
