import csv
import io
import os
import sqlite3
import time
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, g, Response
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "healthcare.db"))
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret-key")

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'admin'
    );
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_code TEXT UNIQUE,
        name TEXT NOT NULL,
        age INTEGER,
        gender TEXT,
        department TEXT,
        diagnosis TEXT,
        blood_pressure TEXT,
        blood_glucose REAL,
        cholesterol REAL,
        admission_date TEXT,
        contact TEXT
    );
    CREATE TABLE IF NOT EXISTS query_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        query_name TEXT NOT NULL,
        elapsed_ms REAL NOT NULL,
        executed_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT NOT NULL,
        detail TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_patients_department ON patients(department);
    CREATE INDEX IF NOT EXISTS idx_patients_diagnosis ON patients(diagnosis);
    CREATE INDEX IF NOT EXISTS idx_patients_code ON patients(patient_code);
    """)
    admin_username = os.environ.get("ADMIN_USERNAME", "admin")
    admin_password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
    user = db.execute("SELECT id FROM users WHERE username = ?", (admin_username,)).fetchone()
    if not user:
        db.execute("INSERT INTO users(username, password_hash, role) VALUES(?,?,?)",
                   (admin_username, generate_password_hash(admin_password), "admin"))
    count = db.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    if count == 0:
        sample = [
            ("P1001","Aarav Kumar",45,"Male","Cardiology","Hypertension","138/88",145,210,"2026-01-12",""),
            ("P1002","Meera Ravi",36,"Female","General Medicine","Diabetes", "126/82",168,190,"2026-01-15",""),
            ("P1003","Kavin S",52,"Male","Cardiology","High Cholesterol","142/90",112,245,"2026-02-02",""),
            ("P1004","Nila Devi",29,"Female","Endocrinology","Diabetes","118/78",None,175,"2026-02-10",""),
            ("P1005","Ishaan R",61,"Male","General Medicine","Hypertension","150/94",132,220,"2026-02-19",""),
            ("P1006","Ananya P",42,"Female","Neurology","Migraine","116/76",98,168,"2026-03-05",""),
            ("P1007","Test Duplicate",40,"Other","General Medicine","Observation","120/80",101,180,"2026-03-09",""),
            ("P1007","Test Duplicate",40,"Other","General Medicine","Observation","120/80",101,180,"2026-03-09",""),
        ]
        for row in sample:
            try:
                db.execute("""INSERT INTO patients(patient_code,name,age,gender,department,diagnosis,blood_pressure,blood_glucose,cholesterol,admission_date,contact)
                              VALUES(?,?,?,?,?,?,?,?,?,?,?)""", row)
            except sqlite3.IntegrityError:
                # The second P1007 is intentionally skipped because patient_code is unique.
                pass
    db.commit()
    db.close()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    departments = db.execute("SELECT COUNT(DISTINCT department) FROM patients WHERE department IS NOT NULL AND department != ''").fetchone()[0]
    diagnoses = db.execute("SELECT COUNT(DISTINCT diagnosis) FROM patients WHERE diagnosis IS NOT NULL AND diagnosis != ''").fetchone()[0]
    missing = db.execute("""SELECT COUNT(*) FROM patients WHERE age IS NULL OR gender IS NULL OR department IS NULL OR diagnosis IS NULL OR blood_glucose IS NULL OR cholesterol IS NULL""").fetchone()[0]
    by_diagnosis = db.execute("SELECT COALESCE(NULLIF(diagnosis,''),'Unknown') label, COUNT(*) value FROM patients GROUP BY diagnosis ORDER BY value DESC").fetchall()
    by_department = db.execute("SELECT COALESCE(NULLIF(department,''),'Unknown') label, COUNT(*) value FROM patients GROUP BY department ORDER BY value DESC").fetchall()
    return render_template("dashboard.html", total=total, departments=departments, diagnoses=diagnoses,
                           missing=missing, by_diagnosis=by_diagnosis, by_department=by_department)

@app.route("/patients")
@login_required
def patients():
    q = request.args.get("q", "").strip()
    db = get_db()
    if q:
        rows = db.execute("""SELECT * FROM patients WHERE patient_code LIKE ? OR name LIKE ? OR diagnosis LIKE ? OR department LIKE ? ORDER BY id DESC""",
                          tuple([f"%{q}%"]*4)).fetchall()
    else:
        rows = db.execute("SELECT * FROM patients ORDER BY id DESC").fetchall()
    return render_template("patients.html", patients=rows, q=q)

@app.route("/patients/new", methods=["GET", "POST"])
@app.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def patient_form(patient_id=None):
    db = get_db()
    patient = db.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone() if patient_id else None
    if request.method == "POST":
        form = request.form
        code = form.get("patient_code", "").strip() or None
        name = form.get("name", "").strip()
        if not name:
            flash("Patient name is required.", "error")
            return render_template("patient_form.html", patient=patient)
        def int_or_none(v):
            try: return int(v) if v.strip() else None
            except ValueError: return None
        def float_or_none(v):
            try: return float(v) if v.strip() else None
            except ValueError: return None
        values = (code, name, int_or_none(form.get("age","")), form.get("gender") or None,
                  form.get("department","").strip() or None, form.get("diagnosis","").strip() or None,
                  form.get("blood_pressure","").strip() or None, float_or_none(form.get("blood_glucose","")),
                  float_or_none(form.get("cholesterol","")), form.get("admission_date","").strip() or None,
                  form.get("contact","").strip() or None)
        try:
            if patient_id:
                db.execute("""UPDATE patients SET patient_code=?,name=?,age=?,gender=?,department=?,diagnosis=?,blood_pressure=?,blood_glucose=?,cholesterol=?,admission_date=?,contact=? WHERE id=?""", values + (patient_id,))
                action = "Updated patient"
            else:
                db.execute("""INSERT INTO patients(patient_code,name,age,gender,department,diagnosis,blood_pressure,blood_glucose,cholesterol,admission_date,contact) VALUES(?,?,?,?,?,?,?,?,?,?,?)""", values)
                action = "Added patient"
            db.execute("INSERT INTO audit_logs(action,detail) VALUES(?,?)", (action, name))
            db.commit()
            flash("Patient record saved.", "success")
            return redirect(url_for("patients"))
        except sqlite3.IntegrityError:
            db.rollback()
            flash("Patient ID already exists. Please use a unique Patient ID.", "error")
    return render_template("patient_form.html", patient=patient)

@app.route("/patients/<int:patient_id>/delete", methods=["POST"])
@login_required
def delete_patient(patient_id):
    db = get_db()
    row = db.execute("SELECT name FROM patients WHERE id=?", (patient_id,)).fetchone()
    if row:
        db.execute("INSERT INTO audit_logs(action,detail) VALUES(?,?)", ("Deleted patient", row["name"]))
        db.execute("DELETE FROM patients WHERE id=?", (patient_id,))
        db.commit()
        flash("Patient record deleted.", "success")
    return redirect(url_for("patients"))

@app.route("/data-quality")
@login_required
def data_quality():
    db = get_db()
    rows = db.execute("SELECT * FROM patients ORDER BY id").fetchall()
    fields = ["patient_code","name","age","gender","department","diagnosis","blood_pressure","blood_glucose","cholesterol","admission_date"]
    counts = {field: sum(1 for row in rows if row[field] is None or str(row[field]).strip()=="") for field in fields}
    duplicates = db.execute("""SELECT patient_code, COUNT(*) n FROM patients WHERE patient_code IS NOT NULL AND patient_code != '' GROUP BY patient_code HAVING COUNT(*) > 1""").fetchall()
    return render_template("data_quality.html", counts=counts, total=len(rows), duplicates=duplicates)

@app.route("/import", methods=["GET", "POST"])
@login_required
def import_data():
    if request.method == "POST":
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename.lower().endswith(".csv"):
            flash("Choose a CSV file.", "error")
            return redirect(url_for("import_data"))
        try:
            content = uploaded.stream.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(content))
            required = {"patient_code", "name"}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                flash("CSV must contain at least patient_code and name columns. See the sample CSV.", "error")
                return redirect(url_for("import_data"))
            db = get_db()
            inserted, skipped = 0, 0
            for row in reader:
                try:
                    def num(v):
                        try: return float(v) if v and v.strip() else None
                        except (ValueError, AttributeError): return None
                    age = num(row.get("age"))
                    db.execute("""INSERT INTO patients(patient_code,name,age,gender,department,diagnosis,blood_pressure,blood_glucose,cholesterol,admission_date,contact)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (row.get("patient_code") or None, row.get("name") or "Unnamed", int(age) if age is not None else None,
                         row.get("gender") or None, row.get("department") or None, row.get("diagnosis") or None,
                         row.get("blood_pressure") or None, num(row.get("blood_glucose")), num(row.get("cholesterol")),
                         row.get("admission_date") or None, row.get("contact") or None))
                    inserted += 1
                except sqlite3.IntegrityError:
                    skipped += 1
            db.execute("INSERT INTO audit_logs(action,detail) VALUES(?,?)", ("CSV import", f"{inserted} imported; {skipped} skipped"))
            db.commit()
            flash(f"Import complete: {inserted} added, {skipped} skipped (usually duplicate IDs).", "success")
        except UnicodeDecodeError:
            flash("Could not read the file. Save it as UTF-8 CSV and try again.", "error")
        return redirect(url_for("import_data"))
    return render_template("import_data.html")

@app.route("/analytics")
@login_required
def analytics():
    db = get_db()
    trends = db.execute("""SELECT COALESCE(admission_date,'Unknown') label, ROUND(AVG(blood_glucose),1) glucose, ROUND(AVG(cholesterol),1) cholesterol, COUNT(*) n
                           FROM patients GROUP BY admission_date ORDER BY admission_date""").fetchall()
    risks = db.execute("""SELECT * FROM patients WHERE (blood_glucose >= 140) OR (blood_pressure LIKE '14%' OR blood_pressure LIKE '15%' OR blood_pressure LIKE '16%') ORDER BY name""").fetchall()
    return render_template("analytics.html", trends=trends, risks=risks)

@app.route("/query-explorer", methods=["GET", "POST"])
@login_required
def query_explorer():
    db = get_db()
    choices = {
        "departments": ("Patients by department", "SELECT department, COUNT(*) AS patient_count FROM patients GROUP BY department ORDER BY patient_count DESC"),
        "diagnoses": ("Diagnosis counts", "SELECT diagnosis, COUNT(*) AS patient_count FROM patients GROUP BY diagnosis ORDER BY patient_count DESC"),
        "high_glucose": ("Patients with glucose at or above 140", "SELECT patient_code, name, blood_glucose, diagnosis FROM patients WHERE blood_glucose >= ? ORDER BY blood_glucose DESC"),
        "missing_glucose": ("Records with missing glucose", "SELECT patient_code, name, diagnosis FROM patients WHERE blood_glucose IS NULL")
    }
    result, columns, elapsed, chosen = None, [], None, "departments"
    if request.method == "POST":
        chosen = request.form.get("query", "departments")
        label, sql = choices.get(chosen, choices["departments"])
        start = time.perf_counter()
        if chosen == "high_glucose":
            cursor = db.execute(sql, (140,))
        else:
            cursor = db.execute(sql)
        result = cursor.fetchall()
        columns = [d[0] for d in cursor.description] if cursor.description else []
        elapsed = round((time.perf_counter() - start) * 1000, 3)
        db.execute("INSERT INTO query_logs(query_name,elapsed_ms) VALUES(?,?)", (label, elapsed))
        db.commit()
    return render_template("query_explorer.html", result=result, columns=columns, elapsed=elapsed, chosen=chosen, choices=choices)

@app.route("/optimization")
@login_required
def optimization():
    db = get_db()
    tests = []
    cases = [
        ("Search by patient ID", "SELECT * FROM patients WHERE patient_code = ?", ("P1001",)),
        ("Search by department", "SELECT * FROM patients WHERE department = ?", ("Cardiology",)),
        ("Count diagnoses", "SELECT diagnosis, COUNT(*) FROM patients GROUP BY diagnosis", ())
    ]
    for label, sql, params in cases:
        start = time.perf_counter()
        rows = db.execute(sql, params).fetchall()
        elapsed = round((time.perf_counter()-start)*1000, 3)
        tests.append({"label": label, "elapsed": elapsed, "rows": len(rows)})
    logs = db.execute("SELECT * FROM query_logs ORDER BY id DESC LIMIT 10").fetchall()
    return render_template("optimization.html", tests=tests, logs=logs)

@app.route("/reports")
@login_required
def reports():
    db = get_db()
    logs = db.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 30").fetchall()
    return render_template("reports.html", logs=logs)

@app.route("/export.csv")
@login_required
def export_csv():
    rows = get_db().execute("SELECT patient_code,name,age,gender,department,diagnosis,blood_pressure,blood_glucose,cholesterol,admission_date FROM patients ORDER BY id").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["patient_code","name","age","gender","department","diagnosis","blood_pressure","blood_glucose","cholesterol","admission_date"])
    for row in rows:
        writer.writerow(list(row))
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment; filename=patient_records.csv"})

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
