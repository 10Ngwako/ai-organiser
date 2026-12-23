"""Keep notes and tasks in a SQLite file, and decide what order to show them in."""
import json
import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta

PRIORITIES = {1: "High", 2: "Normal", 3: "Low"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL,
    note_date TEXT NOT NULL,
    summary TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    note_id INTEGER NOT NULL REFERENCES notes(id),
    task TEXT NOT NULL,
    owner TEXT,
    due_date TEXT,
    due_text TEXT,
    quote TEXT NOT NULL,
    verified INTEGER NOT NULL,
    warnings TEXT NOT NULL,
    priority INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
-- Changes the AI spotted. Nothing touches a task until the user agrees.
CREATE TABLE IF NOT EXISTS suggestions (
    id INTEGER PRIMARY KEY,
    note_id INTEGER NOT NULL REFERENCES notes(id),
    task_id INTEGER NOT NULL,
    change TEXT NOT NULL,
    item TEXT NOT NULL
);
"""


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return closing(db)


def starting_priority(quote):
    """High if the notes themselves say it is urgent. A plain rule, so it can be explained."""
    urgent = r"(?<!not )\b(urgent|urgently|asap|immediately|critical|important)\b"
    return 1 if re.search(urgent, quote.casefold()) else 2


def find_note(path, text):
    """Return the id of notes already saved with the same words, or None."""
    wanted = " ".join(text.split())
    with connect(path) as db:
        for row in db.execute("SELECT id, text FROM notes"):
            if " ".join(row["text"].split()) == wanted:
                return row["id"]
    return None


def save(path, text, note_date, result):
    with connect(path) as db, db:  # the second "db" saves everything or nothing
        note_id = db.execute(
            "INSERT INTO notes (text, note_date, summary) VALUES (?, ?, ?)",
            (text, note_date.isoformat(), result["summary"]),
        ).lastrowid
        for t in result["tasks"]:
            if t.get("change", "new") == "new":
                _add_task(db, note_id, t)
            else:
                db.execute(
                    "INSERT INTO suggestions (note_id, task_id, change, item) VALUES (?, ?, ?, ?)",
                    (note_id, t["existing_id"], t["change"], json.dumps(t)),
                )
    return note_id


def _add_task(db, note_id, t):
    db.execute(
        "INSERT INTO tasks (note_id, task, owner, due_date, due_text, quote,"
        " verified, warnings, priority, done) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (note_id, t["task"], t["owner"], t["due_date"], t["due_text"], t["quote"],
         t["verified"], json.dumps(t["warnings"]), starting_priority(t["quote"]), t.get("done", False)),
    )


def suggestions(path):
    """Changes waiting for an answer, each with the task it would change."""
    with connect(path) as db:
        rows = db.execute(
            "SELECT s.id, s.change, s.item, t.task, t.owner, t.due_date FROM suggestions s"
            " JOIN tasks t ON t.id = s.task_id ORDER BY s.id"
        ).fetchall()
    found = []
    for row in rows:
        item = json.loads(row["item"])
        # What would actually be different if the user agreed.
        differs = []
        if item["owner"] and item["owner"] != row["owner"]:
            differs.append(f"owner: {row['owner'] or 'not stated'} → {item['owner']}")
        new_date = item["due_date"] or (f'"{item["due_text"]}"' if item["due_text"] else None)
        if new_date and item["due_date"] != row["due_date"]:
            differs.append(f"due: {row['due_date'] or 'not stated'} → {new_date}")
        found.append({**dict(row), "item": item, "differs": differs})
    return found


def answer_suggestion(path, suggestion_id, answer):
    """answer is "accept", "new" (keep as a separate task) or "ignore"."""
    with connect(path) as db, db:
        row = db.execute("SELECT * FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()
        if not row:
            return
        item = json.loads(row["item"])
        if answer == "new":
            _add_task(db, row["note_id"], item)
        elif answer == "accept" and row["change"] == "done":
            db.execute("UPDATE tasks SET done = 1 WHERE id = ?", (row["task_id"],))
        elif answer == "accept":
            if item["owner"]:
                db.execute("UPDATE tasks SET owner = ? WHERE id = ?", (item["owner"], row["task_id"]))
            if item["due_date"] or item["due_text"]:
                db.execute(
                    "UPDATE tasks SET due_date = ?, due_text = ? WHERE id = ?",
                    (item["due_date"], item["due_text"], row["task_id"]),
                )
            # Show the line that justified the change as the task's proof.
            db.execute(
                "UPDATE tasks SET quote = ?, verified = ?, warnings = ?, note_id = ? WHERE id = ?",
                (item["quote"], item["verified"], json.dumps(item["warnings"]),
                 row["note_id"], row["task_id"]),
            )
        db.execute("DELETE FROM suggestions WHERE id = ?", (suggestion_id,))


def get_note(path, note_id):
    with connect(path) as db:
        row = db.execute(
            "SELECT notes.summary, COUNT(tasks.id) AS task_count FROM notes"
            " LEFT JOIN tasks ON tasks.note_id = notes.id WHERE notes.id = ? GROUP BY notes.id",
            (note_id,),
        ).fetchone()
    return dict(row) if row else None


def grouped_tasks(path, today):
    """All tasks in the groups shown on the page, most important first."""
    with connect(path) as db:
        rows = db.execute(
            "SELECT tasks.*, notes.note_date FROM tasks JOIN notes ON notes.id = tasks.note_id"
            # priority first, then the nearest date; tasks without a date go last
            " ORDER BY priority, due_date IS NULL, due_date, tasks.id"
        ).fetchall()

    groups = {name: [] for name in ("Overdue", "Due in the next 7 days", "Later", "No exact date", "Done")}
    soon = (today + timedelta(days=7)).isoformat()
    for row in rows:
        task = {**dict(row), "warnings": json.loads(row["warnings"])}
        if task["done"]:
            name = "Done"
        elif not task["due_date"]:
            name = "No exact date"
        elif task["due_date"] < today.isoformat():
            name = "Overdue"
        elif task["due_date"] <= soon:
            name = "Due in the next 7 days"
        else:
            name = "Later"
        groups[name].append(task)
    return groups


def set_done(path, task_id, done):
    with connect(path) as db, db:
        db.execute("UPDATE tasks SET done = ? WHERE id = ?", (done, task_id))


def set_priority(path, task_id, priority):
    if priority not in PRIORITIES:
        raise ValueError("Unknown priority")
    with connect(path) as db, db:
        db.execute("UPDATE tasks SET priority = ? WHERE id = ?", (priority, task_id))


def set_details(path, task_id, owner=None, due_date=None):
    """Fill in what the user found out. Anything left empty stays as it was."""
    with connect(path) as db, db:
        if owner:
            db.execute("UPDATE tasks SET owner = ? WHERE id = ?", (owner, task_id))
        if due_date:
            # Clear the old wording: this date came from the user, not from the notes.
            db.execute(
                "UPDATE tasks SET due_date = ?, due_text = NULL WHERE id = ?",
                (due_date.isoformat(), task_id),
            )


def delete_task(path, task_id):
    with connect(path) as db, db:
        db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        # SQLite can reuse an id, so old suggestions must go with the task.
        db.execute("DELETE FROM suggestions WHERE task_id = ?", (task_id,))
