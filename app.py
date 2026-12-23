"""Web page: paste notes, then keep track of the tasks found in them."""
import socket
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, url_for

import ranking
import store
from extractor import extract

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200_000  # bytes, plenty for notes
app.config["DATABASE"] = Path(__file__).with_name("organiser.db")


@app.before_request
def block_other_websites():
    """Stop a web page open in the same browser from changing the task list."""
    origin = request.headers.get("Origin")
    if request.method == "POST" and origin and origin != request.host_url.rstrip("/"):
        abort(403)


@app.route("/", methods=["GET", "POST"])
def index():
    db = app.config["DATABASE"]
    notes = request.form.get("notes", "")
    note_date = request.form.get("note_date") or date.today().isoformat()
    error = None

    if request.method == "POST":
        if not notes.strip():
            error = "Paste some notes first."
        elif store.find_note(db, notes):
            error = "You have already saved these notes, so nothing was added."
        else:
            try:
                written = date.fromisoformat(note_date)
                groups = store.grouped_tasks(db, date.today())
                open_tasks = [t for name, group in groups.items() if name != "Done" for t in group]
                result = extract(notes, written, existing=open_tasks)
                note_id = store.save(db, notes, written, result)
                # Redirect so that refreshing the page does not send the notes again.
                return redirect(url_for("index", added=note_id))
            except RuntimeError as exc:
                error = str(exc)
            except Exception:
                app.logger.exception("Extraction failed")
                error = "The AI request failed. Check the terminal for details, then try again."

    added = store.get_note(db, request.args.get("added", type=int))
    today = date.today()
    groups = store.grouped_tasks(db, today)
    tasks = [task for group in groups.values() for task in group]
    return render_template(
        "index.html",
        notes=notes,
        note_date=note_date,
        error=error,
        added=added,
        groups=groups,
        top=ranking.top_three(tasks, today),
        unclear=ranking.needs_clarifying(tasks),
        priorities=store.PRIORITIES,
        suggestions=store.suggestions(db),
    )


@app.post("/suggestions/<int:suggestion_id>")
def suggestion(suggestion_id):
    answer = request.form.get("answer")
    if answer not in ("accept", "new", "ignore"):
        abort(400)
    store.answer_suggestion(app.config["DATABASE"], suggestion_id, answer)
    return redirect(url_for("index", _anchor="changes"))


@app.post("/tasks/<int:task_id>/details")
def details(task_id):
    owner = request.form.get("owner", "").strip()[:80]
    try:
        due = request.form.get("due_date")
        due = date.fromisoformat(due) if due else None
    except ValueError:
        abort(400)
    store.set_details(app.config["DATABASE"], task_id, owner, due)
    return redirect(url_for("index", _anchor="clarify"))


@app.post("/tasks/<int:task_id>/done")
def done(task_id):
    store.set_done(app.config["DATABASE"], task_id, request.form.get("done") == "1")
    return redirect(url_for("index", _anchor="tasks"))


@app.post("/tasks/<int:task_id>/priority")
def priority(task_id):
    value = request.form.get("priority", type=int)
    if value not in store.PRIORITIES:
        abort(400)
    store.set_priority(app.config["DATABASE"], task_id, value)
    return redirect(url_for("index", _anchor="tasks"))


@app.post("/tasks/<int:task_id>/delete")
def delete(task_id):
    store.delete_task(app.config["DATABASE"], task_id)
    return redirect(url_for("index", _anchor="tasks"))


def already_running(port):
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    # Windows lets a second copy start on the same port, and the old one keeps answering.
    if already_running(5000):
        sys.exit("The app is already running. Press Ctrl+C in its terminal first, then start it again.")
    app.run(host="127.0.0.1", port=5000)
