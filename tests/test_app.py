"""Tests for saving and listing tasks. The AI is replaced by a fake, and the database is temporary."""
from datetime import date

import pytest

import app as web
import store

TODAY = date(2026, 12, 23)


def task(name, due_date=None, quote="Please do this soon"):
    return {
        "task": name, "owner": None, "due_date": due_date, "due_text": due_date,
        "quote": quote, "verified": True, "warnings": [],
    }


@pytest.fixture
def db(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def client(db, monkeypatch):
    web.app.config.update(TESTING=True, DATABASE=db)
    fake = lambda notes, written, existing: {"summary": "A summary.", "tasks": [task("Send budget")]}
    monkeypatch.setattr(web, "extract", fake)
    return web.app.test_client()


def names(groups, group):
    return [t["task"] for t in groups[group]]


def test_tasks_from_different_notes_share_one_list(db):
    store.save(db, "first", TODAY, {"summary": "", "tasks": [task("late", "2026-12-01")]})
    store.save(db, "second", TODAY, {"summary": "", "tasks": [
        task("soon", "2026-12-25"), task("later", "2027-02-01"), task("someday")]})
    groups = store.grouped_tasks(db, TODAY)
    assert names(groups, "Overdue") == ["late"]
    assert names(groups, "Due in the next 7 days") == ["soon"]
    assert names(groups, "Later") == ["later"]
    assert names(groups, "No exact date") == ["someday"]


def test_urgent_wording_comes_first(db):
    store.save(db, "notes", TODAY, {"summary": "", "tasks": [
        task("earlier", "2026-12-24"), task("urgent", "2026-12-28", "URGENT: fix it")]})
    assert names(store.grouped_tasks(db, TODAY), "Due in the next 7 days") == ["urgent", "earlier"]


def test_not_urgent_is_not_high():
    assert store.starting_priority("this is not urgent") == 2


def test_done_priority_and_delete(client, db):
    client.post("/", data={"notes": "one", "note_date": "2026-12-23"})
    client.post("/tasks/1/priority", data={"priority": "3"})
    client.post("/tasks/1/done", data={"done": "1"})
    [saved] = store.grouped_tasks(db, TODAY)["Done"]
    assert saved["priority"] == 3
    client.post("/tasks/1/delete")
    assert not any(store.grouped_tasks(db, TODAY).values())


def test_same_notes_are_not_added_twice(client, db):
    client.post("/", data={"notes": "Thandi: budget", "note_date": "2026-12-23"})
    page = client.post("/", data={"notes": "  Thandi:   budget ", "note_date": "2026-12-23"})
    assert b"already saved" in page.data
    assert len(store.grouped_tasks(db, TODAY)["No exact date"]) == 1


def test_failed_ai_call_saves_nothing(client, db, monkeypatch):
    def broken(notes, written, existing):
        raise RuntimeError("Gemini did not answer.")
    monkeypatch.setattr(web, "extract", broken)
    page = client.post("/", data={"notes": "keep me", "note_date": "2026-12-23"})
    assert b"did not answer" in page.data and b"keep me" in page.data
    assert store.find_note(db, "keep me") is None


def test_other_websites_cannot_post(client):
    reply = client.post("/tasks/1/delete", headers={"Origin": "https://example.com"})
    assert reply.status_code == 403


def test_page_escapes_html_in_notes(client, monkeypatch):
    monkeypatch.setattr(web, "extract", lambda n, d, existing: {"summary": "", "tasks": [task("<script>x</script>")]})
    client.post("/", data={"notes": "n", "note_date": "2026-12-23"})
    assert b"<script>x</script>" not in client.get("/").data
