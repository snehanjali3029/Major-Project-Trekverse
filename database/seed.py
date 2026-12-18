"""Demo data. Runs automatically on first start when the database is empty. All values are SYNTHETIC."""
import random
from datetime import date, timedelta

from backend.models import (Assessment, Attendance, Department, Faculty, Intervention, Mark, Result, Semester, Student,
                            Subject, Submission, Topic, User)
from backend.security import hash_password

SUBJECTS = [  # code, name, dept, faculty
    ("CS501", "Machine Learning", "CSE", "faculty"), ("CS502", "Database Management Systems", "CSE", "faculty"),
    ("CS503", "Computer Networks", "CSE", "faculty2"), ("EC501", "Digital Signal Processing", "ECE", "faculty3"),
    ("EC502", "VLSI Design", "ECE", "faculty3"), ("IT501", "Web Technologies", "IT", "faculty2"),
    ("IT502", "Cloud Computing", "IT", "faculty2")]
TOPICS = {"CS501": ["Regression", "Neural networks", "Model evaluation", "Clustering"],
          "CS502": ["Normalisation", "SQL joins", "Transactions", "Indexing"],
          "CS503": ["TCP/IP", "Routing", "Subnetting", "Network security"],
          "EC501": ["DFT and FFT", "FIR filters", "IIR filters", "Sampling"],
          "EC502": ["CMOS logic", "Timing analysis", "Layout design", "Low-power design"],
          "IT501": ["HTML and CSS", "JavaScript", "REST APIs", "Web security"],
          "IT502": ["Virtualisation", "Containers", "Serverless", "Cloud storage"]}
NAMES = ["Aarav", "Diya", "Rohan", "Ananya", "Vihaan", "Isha", "Kabir", "Meera", "Arjun", "Saanvi", "Rahul", "Priya", "Aditya",
         "Nisha", "Karthik", "Pooja", "Siddharth", "Lakshmi", "Varun", "Neha", "Harsh", "Tanvi", "Manish", "Kavya", "Yash",
         "Riya", "Dev", "Sneha", "Nikhil", "Anjali", "Imran", "Zoya", "Faisal", "Ayesha", "Tarun", "Bhavna", "Gaurav", "Swati",
         "Pranav", "Rekha", "Omkar", "Shreya", "Mohan", "Divya"]
SURNAMES = ["Sharma", "Reddy", "Patel", "Iyer", "Khan", "Nair", "Gupta", "Rao", "Das", "Singh", "Menon", "Joshi", "Verma", "Naidu"]


def seed(db) -> None:
    r = random.Random(7)
    for d in ("CSE", "ECE", "IT"):
        db.add(Department(name=d))
    for n in range(1, 9):
        db.add(Semester(number=n, label=f"Semester {n}"))
    db.add(User(username="admin", password_hash=hash_password("Admin@123"), role="admin", full_name="System Administrator"))
    for u, n, d in [("faculty", "Dr. Meera Iyer", "CSE"), ("faculty2", "Prof. Rahul Verma", "CSE"), ("faculty3", "Dr. Anita Desai", "ECE")]:
        db.add(User(username=u, password_hash=hash_password("Faculty@123"), role="faculty", full_name=n))
        db.add(Faculty(username=u, name=n, dept=d))
    db.flush()
    for code, name, dept, fac in SUBJECTS:
        db.add(Subject(code=code, name=name, dept=dept, semester=5, faculty=fac))
    db.flush()

    cohorts = [("CSE", "S", 30), ("ECE", "E", 8), ("IT", "I", 6)]
    today = date.today()
    days = [date(2026, 9, 1) + timedelta(2 * k) for k in range(48) if date(2026, 9, 1) + timedelta(2 * k) < today]
    k = 0
    for dept, prefix, count in cohorts:
        subs = [s for s in SUBJECTS if s[2] == dept]
        for i in range(1, count + 1):
            sid = f"{prefix}{i:03}"
            a = min(1.0, max(.28, r.betavariate(4, 2) * 1.08))
            name = f"{NAMES[k % len(NAMES)]} {SURNAMES[(k * 3) % len(SURNAMES)]}"; k += 1
            db.add(User(username=sid, password_hash=hash_password("Student@123"), role="student", full_name=name,
                        email=f"{sid.lower()}@campus.example"))
            db.add(Student(id=sid, name=name, dept=dept, semester=5, prev_cgpa=round(4.5 + 5 * a, 2), backlogs=int(a < .45),
                           email=f"{sid.lower()}@campus.example"))
            db.flush()
            for sem in range(1, 5):
                db.add(Result(student_id=sid, semester=sem, sgpa=round(min(10, max(4, 4.5 + 5 * a + r.uniform(-.7, .7) + .1 * sem)), 2)))
            f = lambda m: round(m * min(1, max(0, a + r.uniform(-.2, .15))), 1)
            for code, sname, _, _ in subs:
                db.add(Mark(student_id=sid, subject=code, internal=f(40), quiz=f(10), assignment=f(10)))
                for d in days:
                    db.add(Attendance(student_id=sid, subject=code, day=d, present=int(r.random() < .45 + .55 * a)))
                for t in TOPICS[code]:
                    db.add(Topic(student_id=sid, subject=code, topic=t, score=round(100 * min(1, max(0.05, a + r.uniform(-.3, .25))), 0)))
                for title in ("Assignment 1", "Assignment 2"):
                    st = r.choices(["Submitted", "Late", "Missing"], [a * 2, .5, (1 - a) * 1.5])[0]
                    db.add(Submission(student_id=sid, subject=code, title=title, status=st))
    for code, *_ in SUBJECTS:
        db.add(Assessment(subject=code, title="Unit Test 2", due=today + timedelta(days=5 + hash(code) % 6)))
        db.add(Assessment(subject=code, title="Mid-term Exam", due=today + timedelta(days=21)))
    db.flush()
    db.add(Intervention(student_id="S003", faculty="faculty", note="Spoke after class. Agreed a weekly revision plan for ML and DBMS.", status="In progress"))
    db.add(Intervention(student_id="S007", faculty="faculty", note="Low attendance - contacted student and mentor.", status="Open"))
    db.commit()
