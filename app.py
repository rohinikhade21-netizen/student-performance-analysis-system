from flask import Flask, render_template, request, redirect, url_for, flash, send_file, jsonify
import sqlite3
from pathlib import Path
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "data" / "students.db"
CHART_DIR = BASE_DIR / "static" / "charts"
SUBJECTS = ["mathematics", "science", "english", "social_studies", "computer_science"]
SUBJECT_LABELS = {
    "mathematics": "Mathematics",
    "science": "Science",
    "english": "English",
    "social_studies": "Social Studies",
    "computer_science": "Computer Science",
}

app = Flask(__name__)
app.secret_key = "replace-this-with-a-secret-in-production"


def connect_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with connect_db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT UNIQUE,
            name TEXT NOT NULL,
            gender TEXT,
            class_name TEXT,
            email TEXT,
            attendance REAL NOT NULL DEFAULT 0,
            mathematics REAL NOT NULL DEFAULT 0,
            science REAL NOT NULL DEFAULT 0,
            english REAL NOT NULL DEFAULT 0,
            social_studies REAL NOT NULL DEFAULT 0,
            computer_science REAL NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)


def calculate_result(row):
    marks = [float(row[subject]) for subject in SUBJECTS]
    total = sum(marks)
    percentage = total / len(SUBJECTS)
    if percentage >= 90:
        grade = "A+"
    elif percentage >= 80:
        grade = "A"
    elif percentage >= 70:
        grade = "B"
    elif percentage >= 60:
        grade = "C"
    elif percentage >= 50:
        grade = "D"
    else:
        grade = "F"
    return total, percentage, grade, "Pass" if percentage >= 40 and min(marks) >= 40 else "Fail"


def student_dict(row):
    result = dict(row)
    result["total"], result["percentage"], result["grade"], result["status"] = calculate_result(row)
    return result


def generate_charts(records):
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    if not records:
        return

    frame = pd.DataFrame(records)

    averages = frame[SUBJECTS].mean()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar([SUBJECT_LABELS[column] for column in averages.index], averages.values, color="#6558d3")
    ax.set_ylim(0, 100)
    ax.set_title("Average Marks by Subject")
    ax.set_ylabel("Average marks")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "subject_averages.png", dpi=130)
    plt.close(fig)

    percentages = [calculate_result(row)[1] for row in records]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(percentages, bins=10, range=(0, 100), color="#25856d", edgecolor="white")
    ax.set_title("Student Percentage Distribution")
    ax.set_xlabel("Percentage")
    ax.set_ylabel("Number of students")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "percentage_distribution.png", dpi=130)
    plt.close(fig)

    if "attendance" in frame:
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.hist(frame["attendance"].clip(0, 100), bins=10, range=(0, 100), color="#e17a54", edgecolor="white")
        ax.set_title("Attendance Distribution")
        ax.set_xlabel("Attendance (%)")
        ax.set_ylabel("Number of students")
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        fig.savefig(CHART_DIR / "attendance_distribution.png", dpi=130)
        plt.close(fig)


@app.route("/")
def index():
    query = request.args.get("q", "").strip()
    class_filter = request.args.get("class", "").strip()

    with connect_db() as connection:
        sql = "SELECT * FROM students WHERE 1=1"
        parameters = []
        if query:
            sql += " AND (student_id LIKE ? OR name LIKE ? OR email LIKE ?)"
            parameters.extend([f"%{query}%"] * 3)
        if class_filter:
            sql += " AND class_name = ?"
            parameters.append(class_filter)
        sql += " ORDER BY name COLLATE NOCASE"
        rows = connection.execute(sql, parameters).fetchall()
        class_rows = connection.execute("SELECT DISTINCT class_name FROM students WHERE class_name IS NOT NULL AND class_name != '' ORDER BY class_name").fetchall()

    records = [student_dict(row) for row in rows]
    generate_charts(records)

    percentages = [row["percentage"] for row in records]
    attendances = [float(row["attendance"]) for row in records]
    summary = {
        "students": len(records),
        "average": sum(percentages) / len(percentages) if percentages else 0,
        "average_attendance": sum(attendances) / len(attendances) if attendances else 0,
        "passed": sum(row["status"] == "Pass" for row in records),
    }
    return render_template("index.html", students=records, summary=summary,
                           classes=[row["class_name"] for row in class_rows],
                           query=query, class_filter=class_filter,
                           subjects=SUBJECT_LABELS)


@app.route("/student/new", methods=["GET", "POST"])
def new_student():
    if request.method == "POST":
        values = _form_values(request)
        error = _validate(values)
        if error:
            flash(error, "error")
            return render_template("student_form.html", student=values, subjects=SUBJECT_LABELS)
        try:
            with connect_db() as connection:
                connection.execute("""
                    INSERT INTO students
                    (student_id, name, gender, class_name, email, attendance,
                     mathematics, science, english, social_studies, computer_science)
                    VALUES (:student_id, :name, :gender, :class_name, :email, :attendance,
                            :mathematics, :science, :english, :social_studies, :computer_science)
                """, values)
            flash("Student added successfully.", "success")
            return redirect(url_for("index"))
        except sqlite3.IntegrityError:
            flash("Student ID already exists.", "error")
    return render_template("student_form.html", student=None, subjects=SUBJECT_LABELS)


@app.route("/student/<int:student_pk>/edit", methods=["GET", "POST"])
def edit_student(student_pk):
    with connect_db() as connection:
        row = connection.execute("SELECT * FROM students WHERE id = ?", (student_pk,)).fetchone()
    if row is None:
        flash("Student not found.", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        values = _form_values(request)
        values["id"] = student_pk
        error = _validate(values)
        if error:
            flash(error, "error")
            return render_template("student_form.html", student=row, subjects=SUBJECT_LABELS)
        try:
            with connect_db() as connection:
                connection.execute("""
                    UPDATE students SET student_id=:student_id, name=:name, gender=:gender,
                    class_name=:class_name, email=:email, attendance=:attendance,
                    mathematics=:mathematics, science=:science, english=:english,
                    social_studies=:social_studies, computer_science=:computer_science,
                    updated_at=CURRENT_TIMESTAMP WHERE id=:id
                """, values)
            flash("Student updated successfully.", "success")
            return redirect(url_for("index"))
        except sqlite3.IntegrityError:
            flash("Student ID already exists.", "error")
    return render_template("student_form.html", student=row, subjects=SUBJECT_LABELS)


@app.post("/student/<int:student_pk>/delete")
def delete_student(student_pk):
    with connect_db() as connection:
        connection.execute("DELETE FROM students WHERE id = ?", (student_pk,))
    flash("Student deleted successfully.", "success")
    return redirect(url_for("index"))


@app.get("/student/<int:student_pk>/report")
def student_report(student_pk):
    with connect_db() as connection:
        row = connection.execute("SELECT * FROM students WHERE id = ?", (student_pk,)).fetchone()
    if row is None:
        flash("Student not found.", "error")
        return redirect(url_for("index"))
    student = student_dict(row)
    subject_marks = [(SUBJECT_LABELS[s], float(student[s])) for s in SUBJECTS]
    return render_template("report.html", student=student, subject_marks=subject_marks)


@app.route("/import", methods=["GET", "POST"])
def import_records():
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename:
            flash("Choose a CSV or Excel file.", "error")
            return redirect(url_for("import_records"))
        try:
            if file.filename.lower().endswith(".csv"):
                frame = pd.read_csv(file)
            elif file.filename.lower().endswith((".xlsx", ".xls")):
                frame = pd.read_excel(file)
            else:
                raise ValueError("Only CSV, XLSX, and XLS files are supported.")
            frame.columns = [str(column).strip().lower().replace(" ", "_") for column in frame.columns]
            required = {"student_id", "name", "attendance", *SUBJECTS}
            missing = required - set(frame.columns)
            if missing:
                raise ValueError("Missing columns: " + ", ".join(sorted(missing)))

            imported = 0
            skipped = 0
            with connect_db() as connection:
                for _, row in frame.iterrows():
                    values = {
                        "student_id": str(row["student_id"]).strip(),
                        "name": str(row["name"]).strip(),
                        "gender": str(row.get("gender", "")).strip(),
                        "class_name": str(row.get("class_name", "")).strip(),
                        "email": str(row.get("email", "")).strip(),
                        "attendance": _bounded_number(row["attendance"]),
                    }
                    for subject in SUBJECTS:
                        values[subject] = _bounded_number(row[subject])
                    if not values["student_id"] or not values["name"]:
                        skipped += 1
                        continue
                    try:
                        connection.execute("""
                            INSERT INTO students
                            (student_id, name, gender, class_name, email, attendance,
                             mathematics, science, english, social_studies, computer_science)
                            VALUES (:student_id, :name, :gender, :class_name, :email, :attendance,
                                    :mathematics, :science, :english, :social_studies, :computer_science)
                        """, values)
                        imported += 1
                    except sqlite3.IntegrityError:
                        skipped += 1
            flash(f"Imported {imported} record(s); skipped {skipped} duplicate or invalid record(s).", "success")
        except Exception as error:
            flash(str(error), "error")
        return redirect(url_for("index"))
    return render_template("import.html")


@app.get("/export")
def export_records():
    with connect_db() as connection:
        rows = connection.execute("SELECT * FROM students ORDER BY name COLLATE NOCASE").fetchall()
    records = [student_dict(row) for row in rows]
    frame = pd.DataFrame(records)
    if frame.empty:
        flash("There are no records to export.", "error")
        return redirect(url_for("index"))

    columns = ["student_id", "name", "gender", "class_name", "email", "attendance", *SUBJECTS,
               "total", "percentage", "grade", "status"]
    frame = frame[[column for column in columns if column in frame.columns]]
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Students", index=False)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name="student_performance_report.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _bounded_number(value):
    number = float(value)
    if number < 0 or number > 100:
        raise ValueError("Marks and attendance must be between 0 and 100.")
    return number


def _form_values(form):
    values = {
        "student_id": form.form.get("student_id", "").strip(),
        "name": form.form.get("name", "").strip(),
        "gender": form.form.get("gender", "").strip(),
        "class_name": form.form.get("class_name", "").strip(),
        "email": form.form.get("email", "").strip(),
    }
    values["attendance"] = float(form.form.get("attendance") or 0)
    for subject in SUBJECTS:
        values[subject] = float(form.form.get(subject) or 0)
    return values


def _validate(values):
    if not values["student_id"]:
        return "Student ID is required."
    if not values["name"]:
        return "Student name is required."
    if values["attendance"] < 0 or values["attendance"] > 100:
        return "Attendance must be between 0 and 100."
    for subject in SUBJECTS:
        if values[subject] < 0 or values[subject] > 100:
            return f"{SUBJECT_LABELS[subject]} must be between 0 and 100."
    return None


init_db()

if __name__ == "__main__":
    app.run(debug=True)
