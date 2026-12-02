# Student Performance Analysis System

A Python Flask application for managing student records, calculating grades, tracking attendance, analyzing academic performance, and generating charts and Excel reports.

## Features

- Add, edit, delete, search, and filter student records
- Calculate total, percentage, grade, and pass/fail status
- Track attendance by student
- Dashboard summaries and subject averages
- Matplotlib charts for score and attendance analysis
- CSV and Excel import/export support
- SQLite database with no external database setup
- Responsive HTML, CSS, and JavaScript interface

## Default subject columns

The system uses these five subjects:

- Mathematics
- Science
- English
- Social Studies
- Computer Science

## Setup

Python 3.10 or later is required.

```bash
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Activate on macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the application:

```bash
python app.py
```

Open `http://127.0.0.1:5000`.

## Data storage

The SQLite database is stored at `data/students.db`. It is created automatically on first run.

## Import format

CSV or Excel files should contain these columns:

```text
student_id,name,class_name,attendance,mathematics,science,english,social_studies,computer_science
```

Optional `gender` and `email` columns are also supported. Marks must be between 0 and 100.

## Privacy

Do not add real student personal data to a public repository. The application is for educational use and does not replace institution-specific security or privacy controls.

## License

MIT
