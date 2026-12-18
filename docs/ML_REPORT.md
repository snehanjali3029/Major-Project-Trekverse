# ML report

**Task.** Regression of final marks (0-100) from information available before the final exam, plus an optional classifier for "final marks < 50".

**Data.** The bundled model uses 2,000 *synthetic* rows (`ml/pipeline.py::synthetic_dataset`). Replace it via *AI model → Train on your data*. Required columns: `attendance, prev_cgpa, backlogs, internal, quiz, assignment, final_marks`.

**Leakage review.** `final_marks` is the target only. No feature is computed after the exam.

**Method.** 80/20 split (holdout never used for tuning) → mean baseline → Linear Regression, Random Forest, Gradient Boosting; 5-fold CV and grid search on the training part → winner chosen by CV MAE → holdout MAE/RMSE/R² → residual analysis (90th-percentile error, bias, worst case) → saved as `ml/artifacts/vNNN.joblib`, metrics stored in the database.

**Typical result on the synthetic data.** Baseline MAE ≈ 15.5; selected model MAE ≈ 3.2, R² ≈ 0.96; classifier F1 ≈ 0.89, ROC-AUC ≈ 0.99. Linear Regression wins because the synthetic target is generated linearly. **These numbers demonstrate the pipeline, not accuracy on real students.** On real data tree models may win; the pipeline chooses automatically.

**Explainability.** SHAP gives each factor's effect in marks versus an average student. It describes the model, not causes.

**Support band.** A transparent, configurable rule combining the estimate and attendance (Administration → Settings). It supports human review and is never an automatic decision.

**Limitations.** Small cohorts, missing context (health, circumstances) and distribution shift reduce accuracy. The "likely range" is the 90th-percentile holdout error.
