#!/usr/bin/env python3
"""VCS pupil records: marks, grades and attendance (SQLite, standard library only)."""
import csv
import os
import sqlite3
from datetime import date

DB_PATH = os.environ.get("VCS_DB", "vcs.db")

# (minimum mark, grade, points). Change these to match the school's grading policy.
GRADE_SCALE = [(90, "D1", 1), (80, "D2", 2), (70, "C3", 3), (60, "C4", 4), (55, "C5", 5),
               (50, "C6", 6), (45, "P7", 7), (40, "P8", 8), (0, "F9", 9)]
# (highest aggregate, division) for the four core subjects
DIVISIONS = [(12, "1"), (23, "2"), (29, "3"), (34, "4"), (36, "U")]
CORE = ["English", "Mathematics", "Science", "Social Studies"]
STATUSES = {"P": "Present", "A": "Absent", "L": "Late", "E": "Excused"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS pupils (
    id INTEGER PRIMARY KEY,
    admission_no TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    class TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS marks (
    pupil_id INTEGER NOT NULL REFERENCES pupils(id),
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    year INTEGER NOT NULL,
    term INTEGER NOT NULL CHECK (term IN (1, 2, 3)),
    score REAL NOT NULL CHECK (score BETWEEN 0 AND 100),
    PRIMARY KEY (pupil_id, subject_id, year, term));
CREATE TABLE IF NOT EXISTS attendance (
    pupil_id INTEGER NOT NULL REFERENCES pupils(id),
    day TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('P', 'A', 'L', 'E')),
    PRIMARY KEY (pupil_id, day));
"""


def connect(path=DB_PATH):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    db.executemany("INSERT OR IGNORE INTO subjects (name) VALUES (?)", [(s,) for s in CORE])
    db.commit()
    return db


def grade(score):
    if not 0 <= score <= 100:
        raise ValueError("Mark must be between 0 and 100")
    return next((g, p) for low, g, p in GRADE_SCALE if score >= low)


def pupil_id(db, adm):
    row = db.execute("SELECT id FROM pupils WHERE admission_no = ?", (adm,)).fetchone()
    if not row:
        raise ValueError(f"No pupil with admission number {adm}")
    return row[0]


def add_pupil(db, adm, name, klass):
    if not (adm and name and klass):
        raise ValueError("Admission number, name and class are all required")
    with db:
        db.execute("INSERT INTO pupils (admission_no, name, class) VALUES (?, ?, ?)", (adm, name, klass))


def record_mark(db, adm, subject, year, term, score):
    grade(score)
    pid = pupil_id(db, adm)
    with db:
        db.execute("INSERT OR IGNORE INTO subjects (name) VALUES (?)", (subject,))
        sid = db.execute("SELECT id FROM subjects WHERE name = ?", (subject,)).fetchone()[0]
        db.execute("INSERT OR REPLACE INTO marks VALUES (?, ?, ?, ?, ?)", (pid, sid, year, term, score))


def mark_attendance(db, adm, status, day=None):
    day = date.fromisoformat(day).isoformat() if day else date.today().isoformat()
    status = status.upper()
    if status not in STATUSES:
        raise ValueError("Status must be P, A, L or E")
    pid = pupil_id(db, adm)
    with db:
        db.execute("INSERT OR REPLACE INTO attendance VALUES (?, ?, ?)", (pid, day, status))


def report(db, adm, year, term):
    pid = pupil_id(db, adm)
    rows = db.execute("""SELECT s.name, m.score FROM marks m JOIN subjects s ON s.id = m.subject_id
        WHERE m.pupil_id = ? AND m.year = ? AND m.term = ? ORDER BY s.name""", (pid, year, term)).fetchall()
    results = [(name, score, *grade(score)) for name, score in rows]
    core = [points for name, _, _, points in results if name in CORE]
    aggregate = sum(core) if len(core) == len(CORE) else None
    division = next(d for high, d in DIVISIONS if aggregate <= high) if aggregate else None
    average = round(sum(r[1] for r in results) / len(results), 1) if results else None
    return {"results": results, "average": average, "aggregate": aggregate, "division": division}


def attendance_summary(db, klass):
    """Late counts as attended; excused days are left out of the percentage."""
    return db.execute("""SELECT p.admission_no, p.name,
        COALESCE(SUM(a.status IN ('P','L')), 0), COALESCE(SUM(a.status = 'A'), 0),
        ROUND(100.0 * SUM(a.status IN ('P','L')) / NULLIF(SUM(a.status != 'E'), 0), 1)
        FROM pupils p LEFT JOIN attendance a ON a.pupil_id = p.id
        WHERE p.class = ? AND p.active = 1 GROUP BY p.id ORDER BY p.name""", (klass,)).fetchall()


def class_list(db, klass):
    return db.execute("SELECT admission_no, name FROM pupils WHERE class = ? AND active = 1 ORDER BY name",
                      (klass,)).fetchall()


def export_marks(db, path, year, term):
    rows = db.execute("""SELECT p.class, p.admission_no, p.name, s.name, m.score FROM marks m
        JOIN pupils p ON p.id = m.pupil_id JOIN subjects s ON s.id = m.subject_id
        WHERE m.year = ? AND m.term = ? ORDER BY p.class, p.name, s.name""", (year, term)).fetchall()
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["Class", "Admission No", "Name", "Subject", "Mark", "Grade"])
        out.writerows([*r, grade(r[4])[0]] for r in rows)
    return len(rows)


def menu():
    db = connect()
    ask = lambda q: input(q + ": ").strip()
    while True:
        print("\n1 Add pupil  2 Enter mark  3 Take class attendance  4 Report card"
              "\n5 Attendance summary  6 Export marks to CSV  0 Exit")
        try:
            choice = ask("Choose")
            if choice == "0":
                break
            elif choice == "1":
                add_pupil(db, ask("Admission no"), ask("Full name"), ask("Class (e.g. P5)"))
                print("Pupil added.")
            elif choice == "2":
                record_mark(db, ask("Admission no"), ask("Subject"), int(ask("Year")),
                            int(ask("Term (1-3)")), float(ask("Mark (0-100)")))
                print("Mark saved.")
            elif choice == "3":
                pupils = class_list(db, ask("Class"))
                day = ask("Date YYYY-MM-DD (blank = today)") or None
                for adm, name in pupils:
                    while True:
                        try:
                            mark_attendance(db, adm, ask(f"{name} (P/A/L/E)") or "P", day)
                            break
                        except ValueError as e:
                            print(e)
                print(f"{len(pupils)} pupils recorded.")
            elif choice == "4":
                r = report(db, ask("Admission no"), int(ask("Year")), int(ask("Term (1-3)")))
                for name, score, g, _ in r["results"]:
                    print(f"  {name:<20}{score:>6g}  {g}")
                print(f"Average: {r['average']}  Aggregate: {r['aggregate']}  Division: {r['division']}")
            elif choice == "5":
                for adm, name, present, absent, pct in attendance_summary(db, ask("Class")):
                    print(f"  {adm:<10}{name:<25}present {present}  absent {absent}  {pct}%")
            elif choice == "6":
                n = export_marks(db, "marks_export.csv", int(ask("Year")), int(ask("Term (1-3)")))
                print(f"{n} rows written to marks_export.csv")
        except (ValueError, sqlite3.IntegrityError) as e:
            print("Error:", e)
        except (EOFError, KeyboardInterrupt):
            break


if __name__ == "__main__":
    menu()