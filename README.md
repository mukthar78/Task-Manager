# Task Manager / To-Do (Flask + SQLite)

A clean, beginner-friendly **To-Do** app built with **HTML/CSS/JS** (frontend) and **Python Flask** (backend) + **SQLite** DB.

## Features
- Register / Login / Logout (hashed passwords)
- Add tasks with **priority** (Low/Medium/High) and **due date**
- Search, filter by status / priority / due (today, overdue, upcoming)
- Mark complete / reopen
- Edit / Delete tasks

## Tech
- Backend: Flask
- DB: SQLite (`todo.db`, created automatically)
- Frontend: vanilla HTML, CSS, JS

## Setup
1. (Optional) Create & activate a virtualenv
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the server:
   ```bash
   python app.py
   ```
4. Open: http://127.0.0.1:5000
5. Create an account and start adding tasks.

## Notes
- Change `app.secret_key` in `app.py` for production.
- For MySQL/Postgres, replace the SQLite bits with SQLAlchemy (easy to swap).

Enjoy! 🚀
