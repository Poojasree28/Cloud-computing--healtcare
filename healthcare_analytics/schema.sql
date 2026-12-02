CREATE TABLE users (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 username TEXT UNIQUE NOT NULL,
 password_hash TEXT NOT NULL,
 role TEXT NOT NULL DEFAULT 'admin'
);
CREATE TABLE patients (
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
CREATE TABLE query_logs (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 query_name TEXT NOT NULL,
 elapsed_ms REAL NOT NULL,
 executed_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE audit_logs (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 action TEXT NOT NULL,
 detail TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_patients_department ON patients(department);
CREATE INDEX idx_patients_diagnosis ON patients(diagnosis);
CREATE INDEX idx_patients_code ON patients(patient_code);
