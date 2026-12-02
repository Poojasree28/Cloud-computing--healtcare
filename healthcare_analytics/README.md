# Intelligent Healthcare Data Integration and Clinical Query Analytics System

Beginner-friendly Flask + SQLite demo for a college capstone project. Use synthetic demonstration records only.

## Requirements
- Python 3.10 or newer
- VS Code

## Setup on Windows
1. Open this folder in VS Code.
2. Open **Terminal > New Terminal**.
3. Create a virtual environment:
   ```powershell
   python -m venv .venv
   ```
   If `python` does not work, try `py -m venv .venv`.
4. Activate it:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, use Command Prompt terminal and run:
   ```bat
   .venv\Scripts\activate.bat
   ```
5. Install packages:
   ```powershell
   python -m pip install -r requirements.txt
   ```
6. Run:
   ```powershell
   python app.py
   ```
7. Open the URL printed in the terminal, usually http://127.0.0.1:5000

## Demo login
- Username: `admin`
- Password: `ChangeMe123!`

Change the demo password and secret key before any deployment. This project is for local educational use, not production healthcare use.

## Deploy to Render
1. Push this project to GitHub.
2. In Render, choose **New + > Blueprint** and select the repository. Render will use `render.yaml`.
   The Blueprint uses the `healthcare_analytics` folder as the service root.
3. Enter a strong value for `ADMIN_PASSWORD` when prompted. Render generates `SECRET_KEY`.
4. Deploy, then open the Render URL and sign in with username `admin` and the password you entered.

The SQLite database is created on startup and is not committed to Git. Render's free service does not provide durable local storage, so database changes may be lost when the service restarts or is redeployed. Use a persistent disk or managed database before relying on saved data. Never use real patient information; this educational demo is not designed for production healthcare use.

## Modules
- **Module 1:** Patient record CRUD, CSV import, missing-value checks, duplicate-ID checks, predefined SQL queries.
- **Module 2:** Clinical trend summaries, illustrative rule-based patterns, query timing, dashboard charts.

## CSV format
See `static/sample_data/patients.csv`. Required columns: `patient_code`, `name`. Other columns may be blank.

## Notes
- SQLite database `healthcare.db` is created automatically on first run.
- The unique patient code constraint prevents duplicate IDs; the data-quality page reports missing values.
- The risk rules are illustrative examples only, not medical advice or validated diagnoses.
- The query explorer uses predefined read-only queries rather than accepting arbitrary SQL.
