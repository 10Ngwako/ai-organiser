"""Tests for spotting changes to tasks that are already saved."""
from datetime import date

import pytest

import store
from extractor import extract

TODAY = date(2026, 12, 23)
FIRST = "Thandi will send the budget by Friday."
SECOND = "Budget moved to next Monday."


def item(**changes):
    base = {
        "task": "Send the budget", "owner": None, "due_text": "next Monday",
        "due_date": "2026-12-28", "quote": SECOND, "change": "update", "existing_id": 1,
    }
    return {**base, **changes}


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    old = item(owner="Thandi", due_text="by Friday", due_date="2026-12-25", quote=FIRST,
               change="new", existing_id=None)
    store.save(path, FIRST, TODAY, extract(FIRST, TODAY, model=lambda p: {"summary": "", "tasks": [old]}))
    return path


def only_task(db):
    [task] = [t for group in store.grouped_tasks(db, TODAY).values() for t in group]
    return task


def add_second(db, found, notes=SECOND):
    existing = [only_task(db)]
    result = extract(notes, TODAY, model=lambda p: {"summary": "", "tasks": [found]}, existing=existing)
    store.save(db, notes, TODAY, result)


def test_nothing_changes_until_confirmed(db):
    add_second(db, item())
    assert only_task(db)["due_date"] == "2026-12-25"
    [waiting] = store.suggestions(db)
    assert waiting["differs"] == ["due: 2026-12-25 → 2026-12-28"]


def test_accepting_moves_the_date_and_keeps_the_owner(db):
    add_second(db, item())
    store.answer_suggestion(db, 1, "accept")
    task = only_task(db)
    assert (task["owner"], task["due_date"], task["quote"]) == ("Thandi", "2026-12-28", SECOND)
    assert store.suggestions(db) == []


def test_finished_task_is_marked_done_on_accept(db):
    notes = "The budget has been sent."
    add_second(db, item(change="done", quote=notes, due_text=None, due_date=None), notes)
    assert not only_task(db)["done"]
    store.answer_suggestion(db, 1, "accept")
    assert only_task(db)["done"]


def test_can_keep_it_as_a_separate_task(db):
    add_second(db, item())
    store.answer_suggestion(db, 1, "new")
    assert len(store.grouped_tasks(db, TODAY)["Due in the next 7 days"]) == 2


def test_link_to_an_unknown_task_becomes_a_new_task(db):
    add_second(db, item(existing_id=99))
    assert store.suggestions(db) == []
    assert len(store.grouped_tasks(db, TODAY)["Due in the next 7 days"]) == 2


def test_deleting_a_task_removes_its_suggestions(db):
    add_second(db, item())
    store.delete_task(db, 1)
    assert store.suggestions(db) == []


@pytest.mark.parametrize("unmatched_id", [None, 99])
def test_finished_item_with_no_saved_task_goes_to_done(tmp_path, unmatched_id):
    db = tmp_path / "test.db"
    notes = "I booked the demo room already"
    found = item(task="Book the demo room", quote=notes, due_text=None, due_date=None,
                 change="done", existing_id=unmatched_id)
    store.save(db, notes, TODAY, extract(notes, TODAY, model=lambda p: {"summary": "", "tasks": [found]}))
    groups = store.grouped_tasks(db, TODAY)
    assert [t["task"] for t in groups["Done"]] == ["Book the demo room"]
    assert not groups["No exact date"]
