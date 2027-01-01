"""Taskboard: a small kanban app. Flask serves the page and a JSON API over SQLite."""
import sqlite3
from datetime import date
from pathlib import Path

from flask import Flask, current_app, g, jsonify, request

STATUSES = ("todo", "doing", "done")
PRIORITIES = ("low", "medium", "high")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    title    TEXT    NOT NULL,
    notes    TEXT    NOT NULL DEFAULT '',
    status   TEXT    NOT NULL DEFAULT 'todo',
    priority TEXT    NOT NULL DEFAULT 'medium',
    due      TEXT,                          -- YYYY-MM-DD or NULL
    position INTEGER NOT NULL DEFAULT 0     -- order within its column
);
"""


class ValidationError(Exception):
    """Raised when the client sends bad task data; becomes a 400 response."""


def get_db():
    """Open one connection per request and reuse it."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def clean(data, creating=False):
    """Validate client input and return only the fields we accept."""
    if not isinstance(data, dict):
        raise ValidationError("Expected a JSON object.")
    out = {}

    if creating or "title" in data:
        title = data.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ValidationError("Title is required.")
        if len(title.strip()) > 120:
            raise ValidationError("Title must be 120 characters or fewer.")
        out["title"] = title.strip()

    if "notes" in data:
        if not isinstance(data["notes"], str) or len(data["notes"]) > 2000:
            raise ValidationError("Notes must be text of 2000 characters or fewer.")
        out["notes"] = data["notes"].strip()

    for field, allowed in (("status", STATUSES), ("priority", PRIORITIES)):
        if field in data:
            if data[field] not in allowed:
                raise ValidationError(f"{field.title()} must be one of: {', '.join(allowed)}.")
            out[field] = data[field]

    if "due" in data:
        due = data["due"] or None
        if due is not None:
            try:
                due = date.fromisoformat(due).isoformat()
            except (TypeError, ValueError):
                raise ValidationError("Due date must look like YYYY-MM-DD.") from None
        out["due"] = due

    if "position" in data:
        position = data["position"]
        if type(position) is not int or position < 0:
            raise ValidationError("Position must be a whole number, 0 or more.")
        out["position"] = position
    return out


def fetch_task(db, task_id):
    return db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()


def place(db, task_id, status, index=None):
    """Put a task at `index` in a column (the end if None) and renumber the column."""
    rows = db.execute(
        "SELECT id FROM tasks WHERE status = ? AND id != ? ORDER BY position, id",
        (status, task_id),
    )
    ids = [row["id"] for row in rows]
    ids.insert(len(ids) if index is None else index, task_id)
    db.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
    db.executemany("UPDATE tasks SET position = ? WHERE id = ?", list(enumerate(ids)))


def create_app(database=None):
    app = Flask(__name__, static_folder="docs", static_url_path="")
    app.config["DATABASE"] = str(database or Path(__file__).with_name("taskboard.db"))

    db = sqlite3.connect(app.config["DATABASE"])
    db.executescript(SCHEMA)
    db.close()

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.errorhandler(ValidationError)
    def bad_input(error):
        return jsonify(error=str(error)), 400

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/config.js")
    def config():
        """Override docs/config.js so the page uses this API instead of localStorage."""
        return "const USE_SERVER = true;", {"Content-Type": "text/javascript"}

    @app.get("/api/tasks")
    def list_tasks():
        rows = get_db().execute("SELECT * FROM tasks ORDER BY position, id")
        return jsonify([dict(row) for row in rows])

    @app.post("/api/tasks")
    def create_task():
        task = clean(request.get_json(), creating=True)
        db = get_db()
        with db:  # one transaction: commits, or rolls back on error
            cursor = db.execute(
                "INSERT INTO tasks (title, notes, priority, due) VALUES (?, ?, ?, ?)",
                (task["title"], task.get("notes", ""), task.get("priority", "medium"), task.get("due")),
            )
            place(db, cursor.lastrowid, task.get("status", "todo"), task.get("position"))
        return jsonify(dict(fetch_task(db, cursor.lastrowid))), 201

    @app.patch("/api/tasks/<int:task_id>")
    def update_task(task_id):
        changes = clean(request.get_json())
        db = get_db()
        current = fetch_task(db, task_id)
        if current is None:
            return jsonify(error="Task not found."), 404

        status = changes.pop("status", current["status"])
        position = changes.pop("position", None)
        with db:
            # Column names come from clean(), never from the client, so this is injection-safe.
            for column, value in changes.items():
                db.execute(f"UPDATE tasks SET {column} = ? WHERE id = ?", (value, task_id))
            if position is not None or status != current["status"]:
                place(db, task_id, status, position)
        return jsonify(dict(fetch_task(db, task_id)))

    @app.delete("/api/tasks/<int:task_id>")
    def delete_task(task_id):
        db = get_db()
        with db:
            deleted = db.execute("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount
        if not deleted:
            return jsonify(error="Task not found."), 404
        return "", 204

    return app


if __name__ == "__main__":
    create_app().run(port=5000)
