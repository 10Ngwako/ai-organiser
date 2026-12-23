"""Tests for the top three and the follow-up messages."""
from datetime import date

import app as web
import ranking
import store

TODAY = date(2026, 12, 23)


def task(id=1, **changes):
    base = {
        "id": id, "task": f"Task {id}", "owner": "Me", "due_date": None, "due_text": None,
        "priority": 2, "done": 0, "verified": 1,
    }
    return {**base, **changes}


def test_overdue_beats_high_priority_without_a_date():
    top = ranking.top_three([task(1, priority=1), task(2, due_date="2026-12-20")], TODAY)
    assert [t["id"] for t in top] == [2, 1]
    assert "overdue by 3 days" in top[0]["reasons"]


def test_only_three_open_tasks_with_proof():
    tasks = [task(1, done=1), task(2, verified=0)] + [task(i) for i in range(3, 8)]
    assert [t["id"] for t in ranking.top_three(tasks, TODAY)] == [3, 4, 5]


def test_clear_and_done_tasks_need_no_follow_up():
    tasks = [task(1, due_date="2026-12-25"), task(2, done=1, owner=None)]
    assert ranking.needs_clarifying(tasks) == []


def test_message_asks_only_for_what_is_missing():
    [no_owner] = ranking.needs_clarifying([task(owner=None, due_date="2026-12-25")])
    assert "Who is taking this?" in no_owner["message"] and "when" not in no_owner["message"]
    [no_date] = ranking.needs_clarifying([task(owner="Thandi", due_text="next week")])
    assert no_date["missing"] == ["date"]
    assert no_date["message"].startswith("Hi Thandi") and '"next week"' in no_date["message"]


def test_answering_clears_the_task_from_the_list(tmp_path):
    db = tmp_path / "test.db"
    found = {**task(owner=None, due_text="soon"), "quote": "fix it soon", "warnings": []}
    store.save(db, "notes", TODAY, {"summary": "", "tasks": [found]})
    web.app.config.update(TESTING=True, DATABASE=db)
    web.app.test_client().post("/tasks/1/details", data={"owner": "Sipho", "due_date": "2027-01-04"})
    [saved] = store.grouped_tasks(db, TODAY)["Later"]
    assert (saved["owner"], saved["due_date"], saved["due_text"]) == ("Sipho", "2027-01-04", None)
    assert ranking.needs_clarifying([saved]) == []
