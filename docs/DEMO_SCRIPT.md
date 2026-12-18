# Demonstration flow (about 10 minutes)
1. **Admin** (`admin`): Overview → Administration (staff, structure, settings, audit) → Import data → Students → upload `sample_data/students_sample.csv` → download credentials.
2. **Validation:** as `faculty`, upload `sample_data/marks_with_errors.csv` → show row-level errors → then upload `marks_sample.csv`.
3. **Faculty** (`faculty`): My students (scoped list) → Attendance register → Marks grid → open `S003` → AI estimate (range, SHAP, what-if) → add a follow-up.
4. **Student** (`S001`): own dashboard only → generate, edit and save the study plan → download the PDF report. Opening `/students/S002` is blocked.
5. **AI model** (admin): comparison table vs baseline, classifier metrics, upload `training_sample.csv` → new version activates.
6. **Explain:** architecture, RBAC, leakage review, limitations.

Be ready to explain: why Linear Regression won on synthetic data; why CV (not the test set) picks the model; why SHAP is not causation; how access control is enforced server-side; what happens on a bad upload (nothing is saved).
