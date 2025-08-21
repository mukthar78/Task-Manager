from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "change_this_secret_key"

DB_PATH = os.path.join(os.path.dirname(__file__), "todo.db")

# ---------- Database helpers ----------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        notes TEXT,
        priority TEXT CHECK(priority IN ('Low','Medium','High')) DEFAULT 'Low',
        due_date TEXT,
        done INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id);
    """)
    conn.commit()
    conn.close()

# @app.before_first_request
# def setup():
#     init_db()

# ---------- Auth utilities ----------
def current_user():
    if "user_id" in session:
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        conn.close()
        return user
    return None

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please login to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

# ---------- Routes: Auth ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if not name or not email or not password:
            flash("All fields are required.", "warning")
            return redirect(url_for("register"))
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name,email,password_hash,created_at) VALUES (?,?,?,?)",
                (name, email, generate_password_hash(password), datetime.utcnow().isoformat())
            )
            conn.commit()
            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email already registered.", "danger")
        finally:
            conn.close()
    return render_template("register.html", user=current_user())

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash(f"Welcome, {user['name']}!", "success")
            return redirect(url_for("tasks"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html", user=current_user())

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("login"))

# ---------- Routes: Tasks ----------
@app.route("/")
@login_required
def tasks():
    user = current_user()
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")
    due = request.args.get("due", "")  # upcoming, overdue, today

    conn = get_db()
    query = "SELECT * FROM tasks WHERE user_id=?"
    params = [user["id"]]

    if q:
        query += " AND (title LIKE ? OR notes LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like])
    if status in ("done", "open"):
        query += " AND done=?"
        params.append(1 if status == "done" else 0)
    if priority in ("Low", "Medium", "High"):
        query += " AND priority=?"
        params.append(priority)
    if due in ("today", "overdue", "upcoming"):
        today = datetime.utcnow().date().isoformat()
        if due == "today":
            query += " AND due_date=?"
            params.append(today)
        elif due == "overdue":
            query += " AND due_date < ? AND done=0"
            params.append(today)
        elif due == "upcoming":
            query += " AND due_date > ?"
            params.append(today)

    query += " ORDER BY done ASC, CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END, COALESCE(due_date,'9999-12-31') ASC, id DESC"
    items = conn.execute(query, params).fetchall()
    conn.close()

    return render_template("tasks.html", tasks=items, user=user)

@app.route("/task/new", methods=["POST"])
@login_required
def task_new():
    user = current_user()
    title = request.form["title"].strip()
    notes = request.form.get("notes", "").strip()
    priority = request.form.get("priority", "Low")
    due_date = request.form.get("due_date") or None
    if not title:
        flash("Title cannot be empty.", "warning")
        return redirect(url_for("tasks"))
    conn = get_db()
    conn.execute("""INSERT INTO tasks (user_id, title, notes, priority, due_date, done, created_at) 
                    VALUES (?,?,?,?,?,0,?)""",
                 (user["id"], title, notes, priority, due_date, datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()
    flash("Task added.", "success")
    return redirect(url_for("tasks"))

@app.route("/task/<int:task_id>/toggle", methods=["POST"])
@login_required
def task_toggle(task_id):
    conn = get_db()
    row = conn.execute("SELECT done FROM tasks WHERE id=? AND user_id=?", (task_id, current_user()["id"])).fetchone()
    if row:
        new_done = 0 if row["done"] else 1
        conn.execute("UPDATE tasks SET done=?, updated_at=? WHERE id=?", (new_done, datetime.utcnow().isoformat(), task_id))
        conn.commit()
    conn.close()
    return redirect(url_for("tasks"))

@app.route("/task/<int:task_id>/update", methods=["POST"])
@login_required
def task_update(task_id):
    title = request.form["title"].strip()
    notes = request.form.get("notes", "").strip()
    priority = request.form.get("priority", "Low")
    due_date = request.form.get("due_date") or None
    conn = get_db()
    conn.execute("""UPDATE tasks SET title=?, notes=?, priority=?, due_date=?, updated_at=? 
                    WHERE id=? AND user_id=?""",
                 (title, notes, priority, due_date, datetime.utcnow().isoformat(), task_id, current_user()["id"]))
    conn.commit()
    conn.close()
    flash("Task updated.", "success")
    return redirect(url_for("tasks"))

@app.route("/task/<int:task_id>/delete", methods=["POST"])
@login_required
def task_delete(task_id):
    conn = get_db()
    conn.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (task_id, current_user()["id"]))
    conn.commit()
    conn.close()
    flash("Task deleted.", "info")
    return redirect(url_for("tasks"))

# Health check
@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    with app.app_context():
        init_db()   # initialize DB before running
    app.run(debug=True)

