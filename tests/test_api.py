import io
import pandas as pd


def files(text, name="f.csv"):
    return {"file": (name, io.BytesIO(text.encode()), "text/csv")}


# ---------------- authentication ----------------
def test_login_bad_password(client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "nope"}).status_code == 401


def test_requires_token(client):
    assert client.get("/api/students").status_code == 401
    assert client.get("/api/students", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_lockout_after_failures(client):
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "S030", "password": "bad"})
    assert client.post("/api/auth/login", json={"username": "S030", "password": "Student@123"}).status_code == 429


def test_change_password_rules(client):
    h = client.post("/api/auth/login", json={"username": "S029", "password": "Student@123"}).json()["access_token"]
    h = {"Authorization": "Bearer " + h}
    assert client.post("/api/auth/change-password", json={"current": "wrong", "new": "Newpass123"}, headers=h).status_code == 400
    assert client.post("/api/auth/change-password", json={"current": "Student@123", "new": "short"}, headers=h).status_code == 422
    assert client.post("/api/auth/change-password", json={"current": "Student@123", "new": "Newpass123"}, headers=h).status_code == 200
    assert client.post("/api/auth/login", json={"username": "S029", "password": "Newpass123"}).status_code == 200


# ---------------- role-based access (server side) ----------------
def test_student_sees_only_self(client, student):
    assert client.get("/api/students/S001/dashboard", headers=student).status_code == 200
    assert client.get("/api/students/S002/dashboard", headers=student).status_code == 403
    assert client.get("/api/reports/student/S002.pdf", headers=student).status_code == 403
    assert client.get("/api/students", headers=student).status_code == 403          # staff only
    assert client.get("/api/analytics/overview", headers=student).status_code == 403
    assert client.get("/api/audit", headers=student).status_code == 403


def test_student_cannot_see_followups(client, student):
    assert "interventions" not in client.get("/api/students/S001/dashboard", headers=student).json()
    assert client.post("/api/students/S001/interventions", json={"note": "hi there"}, headers=student).status_code == 403


def test_faculty_scoped_to_assigned_classes(client, faculty3, faculty):
    ids = {s["id"] for s in client.get("/api/students", headers=faculty3).json()}
    assert ids and all(i.startswith("E") for i in ids)          # only ECE students
    assert client.get("/api/students/S001/dashboard", headers=faculty3).status_code == 403
    assert client.get("/api/subjects/CS501/roster", headers=faculty3).status_code == 403
    assert client.get("/api/subjects/CS501/roster", headers=faculty).status_code == 200
    assert client.get("/api/subjects/CS503/roster", headers=faculty).status_code == 403   # taught by faculty2


def test_faculty_cannot_use_admin_endpoints(client, faculty):
    assert client.post("/api/departments", json={"name": "X"}, headers=faculty).status_code == 403
    assert client.get("/api/users", headers=faculty).status_code == 403
    assert client.put("/api/settings", json={"attendance_threshold": 70, "high_risk_score": 40, "moderate_risk_score": 60, "internal_alert": 10}, headers=faculty).status_code == 403


# ---------------- attendance & marks ----------------
def test_attendance_roundtrip_and_validation(client, faculty, faculty3):
    r = client.get("/api/attendance/CS501?day=2026-12-01", headers=faculty).json()
    rows = [{"student_id": x["student_id"], "present": False} for x in r["rows"]]
    assert client.put("/api/attendance/CS501", json={"day": "2026-12-01", "records": rows}, headers=faculty).status_code == 200
    again = client.get("/api/attendance/CS501?day=2026-12-01", headers=faculty).json()
    assert again["recorded"] and not any(x["present"] for x in again["rows"])
    assert client.put("/api/attendance/CS501", json={"day": "2999-01-01", "records": rows}, headers=faculty).status_code == 422
    assert client.put("/api/attendance/CS501", json={"day": "2026-12-01", "records": rows}, headers=faculty3).status_code == 403


def test_marks_range_validation(client, faculty):
    bad = {"rows": [{"student_id": "S001", "internal": 99, "quiz": 5, "assignment": 5}]}
    assert client.put("/api/subjects/CS501/marks", json=bad, headers=faculty).status_code == 422
    ok = {"rows": [{"student_id": "S001", "internal": 30, "quiz": 8, "assignment": 9}]}
    assert client.put("/api/subjects/CS501/marks", json=ok, headers=faculty).status_code == 200


# ---------------- imports ----------------
def test_import_students_validation_then_commit(client, admin):
    bad = "student_id,name,dept,semester,prev_cgpa,backlogs\nT1,A,XYZ,5,8,0\nT1,B,CSE,99,11,0\n"
    r = client.post("/api/imports/validate", data={"kind": "students", "mapping": "{}"}, files=files(bad), headers=admin)
    assert r.status_code == 422                                   # needs column mapping
    prev = client.post("/api/imports/preview", data={"kind": "students"}, files=files(bad), headers=admin).json()
    m = prev["suggested_mapping"]; assert m["student_id"] == "student_id"
    v = client.post("/api/imports/validate", data={"kind": "students", "mapping": __import__("json").dumps(m)}, files=files(bad), headers=admin).json()
    assert not v["valid"] and v["error_count"] >= 4
    c = client.post("/api/imports/commit", data={"kind": "students", "mapping": __import__("json").dumps(m), "authorized": "true"}, files=files(bad), headers=admin)
    assert c.status_code == 422                                   # nothing silently imported
    assert client.get("/api/students/T1/dashboard", headers=admin).status_code == 404

    good = "Roll No,Student Name,Branch,Sem,CGPA,Arrears\nT100,Test One,CSE,5,8.2,0\nT101,Test Two,ECE,5,7.1,1\n"
    prev = client.post("/api/imports/preview", data={"kind": "students"}, files=files(good), headers=admin).json()
    m = __import__("json").dumps(prev["suggested_mapping"])
    assert client.post("/api/imports/commit", data={"kind": "students", "mapping": m, "authorized": "false"}, files=files(good), headers=admin).status_code == 400
    c = client.post("/api/imports/commit", data={"kind": "students", "mapping": m, "authorized": "true"}, files=files(good), headers=admin).json()
    assert c["created"] == 2 and len(c["credentials"]) == 2
    pw = c["credentials"][0]["temporary_password"]
    assert client.post("/api/auth/login", json={"username": "T100", "password": pw}).status_code == 200
    # enrolled automatically in CSE sem 5 subjects
    assert set(client.get("/api/students/T100", headers=admin).json()["subjects"]) == {"CS501", "CS502", "CS503"}


def test_import_marks_respects_faculty_scope(client, faculty):
    import json
    m = json.dumps({"student_id": "student_id", "subject": "subject", "internal": "internal", "quiz": "quiz", "assignment": "assignment"})
    mine = "student_id,subject,internal,quiz,assignment\nS002,CS501,33,9,9\n"
    other = "student_id,subject,internal,quiz,assignment\nS002,CS503,33,9,9\n"
    assert client.post("/api/imports/validate", data={"kind": "marks", "mapping": m}, files=files(mine), headers=faculty).json()["valid"]
    v = client.post("/api/imports/validate", data={"kind": "marks", "mapping": m}, files=files(other), headers=faculty).json()
    assert not v["valid"] and "not assigned" in v["errors"][0]["message"]
    assert client.post("/api/imports/commit", data={"kind": "marks", "mapping": m, "authorized": "true"}, files=files(mine), headers=faculty).json()["updated"] == 1


def test_import_attendance_and_bad_files(client, faculty):
    import json
    m = json.dumps({"student_id": "student_id", "subject": "subject", "date": "date", "present": "present"})
    csv = "student_id,subject,date,present\nS003,CS502,2026-12-03,Present\nS004,CS502,2026-12-03,A\n"
    assert client.post("/api/imports/commit", data={"kind": "attendance", "mapping": m, "authorized": "true"}, files=files(csv), headers=faculty).json()["created"] == 2
    dup = csv + "S003,CS502,2026-12-03,P\n"
    assert not client.post("/api/imports/validate", data={"kind": "attendance", "mapping": m}, files=files(dup), headers=faculty).json()["valid"]
    assert client.post("/api/imports/preview", data={"kind": "marks"}, files={"file": ("x.txt", io.BytesIO(b"hi"), "text/plain")}, headers=faculty).status_code == 400
    assert client.post("/api/imports/preview", data={"kind": "marks"}, files=files(""), headers=faculty).status_code == 400
    assert client.post("/api/imports/preview", data={"kind": "training"}, files=files("a\n1"), headers=faculty).status_code == 403   # admin only


def test_import_xlsx(client, admin):
    import json
    b = io.BytesIO(); pd.DataFrame({"student_id": ["S005"], "subject": ["CS501"], "internal": [20], "quiz": [5], "assignment": [6]}).to_excel(b, index=False); b.seek(0)
    m = json.dumps({k: k for k in ["student_id", "subject", "internal", "quiz", "assignment"]})
    r = client.post("/api/imports/validate", data={"kind": "marks", "mapping": m}, files={"file": ("m.xlsx", b, "application/octet-stream")}, headers=admin)
    assert r.json()["valid"]


# ---------------- AI ----------------
def test_prediction_payload(client, faculty):
    d = client.get("/api/students/S003/dashboard", headers=faculty).json()
    p = d["prediction"]
    assert 0 <= p["estimate"] <= 100 and p["low"] <= p["estimate"] <= p["high"] and p["band"] in ("Low", "Moderate", "High")
    assert len(p["factors"]) == 6
    w = client.post("/api/students/S003/whatif", json={"attendance": 100, "internal": 40}, headers=faculty).json()
    assert w["estimate"] > p["estimate"]


def test_model_trains_on_uploaded_data_and_activates(client, admin):
    import json
    from ml import pipeline
    df = pipeline.synthetic_dataset(400, seed=5)
    csv = df.to_csv(index=False)
    m = json.dumps({c: c for c in df.columns})
    bad = df.copy(); bad.loc[0, "attendance"] = 400
    v = client.post("/api/imports/validate", data={"kind": "training", "mapping": m}, files=files(bad.to_csv(index=False)), headers=admin).json()
    assert not v["valid"]
    r = client.post("/api/imports/commit", data={"kind": "training", "mapping": m, "authorized": "true"}, files=files(csv), headers=admin).json()
    assert r["model_version"] == "v002"
    info = client.get("/api/model", headers=admin).json()
    assert info["active"]["version"] == "v002" and not info["synthetic"]
    assert client.post("/api/model/activate/v001", headers=admin).status_code == 200
    assert client.post("/api/model/activate/v999", headers=admin).status_code == 404


def test_model_beats_baseline(client, admin):
    t = client.get("/api/model", headers=admin).json()["active"]["metrics"]["table"]
    base = next(r for r in t if r["Model"].startswith("Baseline")); best = min((r for r in t if not r["Model"].startswith("Baseline")), key=lambda r: r["Test MAE"])
    assert best["Test MAE"] < base["Test MAE"] and best["Test R2"] > .7


# ---------------- settings, reports, analytics ----------------
def test_settings_validation_and_effect(client, admin):
    bad = {"attendance_threshold": 75, "high_risk_score": 70, "moderate_risk_score": 60, "internal_alert": 16}
    assert client.put("/api/settings", json=bad, headers=admin).status_code == 422
    ok = dict(bad, high_risk_score=30, moderate_risk_score=40)
    assert client.put("/api/settings", json=ok, headers=admin).status_code == 200
    assert client.get("/api/analytics/overview", headers=admin).json()["risk"]["High"] <= 5
    client.put("/api/settings", json={"attendance_threshold": 75, "high_risk_score": 50, "moderate_risk_score": 65, "internal_alert": 16}, headers=admin)


def test_reports(client, admin, student, faculty3):
    r = client.get("/api/reports/student/S001.pdf", headers=student)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert client.get("/api/reports/department.pdf", headers=admin).content[:4] == b"%PDF"
    csv = client.get("/api/reports/department.csv", headers=faculty3).text
    assert "E001" in csv and "S001" not in csv                      # exports respect scope


def test_analytics_scoped(client, admin, faculty3):
    assert client.get("/api/analytics/overview", headers=admin).json()["kpis"]["students"] >= 44
    k = client.get("/api/analytics/overview", headers=faculty3).json()["kpis"]["students"]
    assert 8 <= k < 20          # only ECE cohort (plus any ECE students imported by earlier tests)


def test_plan_and_followups(client, faculty, student):
    g = client.post("/api/students/S001/plan/generate", json={"hours": 10, "goal": "75+"}, headers=student).json()
    assert abs(sum(r["hours"] for r in g["plan"]) - 10) < .6
    assert client.put("/api/students/S001/plan", json=g, headers=student).status_code == 200
    assert client.get("/api/students/S001/dashboard", headers=student).json()["plan"]["goal"] == "75+"
    r = client.post("/api/students/S003/interventions", json={"note": "Check-in done", "status": "Open"}, headers=faculty).json()
    assert r[0]["note"] == "Check-in done"
    assert client.patch(f"/api/interventions/{r[0]['id']}", json={"status": "Closed"}, headers=faculty).json()[0]["status"] == "Closed"


def test_admin_user_management(client, admin):
    r = client.post("/api/users", json={"username": "newfac", "role": "faculty", "full_name": "New Fac", "dept": "CSE"}, headers=admin).json()
    assert client.post("/api/auth/login", json={"username": "newfac", "password": r["temporary_password"]}).status_code == 200
    assert client.patch("/api/users/newfac", json={"active": False}, headers=admin).status_code == 200
    assert client.post("/api/auth/login", json={"username": "newfac", "password": r["temporary_password"]}).status_code == 401
    assert client.patch("/api/users/admin", json={"active": False}, headers=admin).status_code == 400


def test_security_headers_and_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.headers["x-content-type-options"] == "nosniff"
