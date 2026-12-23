"""Tests for the proof checks. They use a fake model, so no API key is needed."""
from datetime import date

from extractor import build_prompt, check_task, extract

NOTES = """Project sync
Thandi will send the budget by Friday.
I'll book the room.
We should probably fix the login bug soon."""


def task(**changes):
    base = {
        "task": "Send the budget",
        "owner": "Thandi",
        "due_text": "by Friday",
        "due_date": "2026-12-25",
        "quote": "Thandi will send the budget by Friday.",
    }
    return {**base, **changes}


def test_good_task_passes():
    checked = check_task(task(), NOTES)
    assert checked["verified"] and not checked["warnings"]
    assert checked["owner"] == "Thandi" and checked["due_date"] == "2026-12-25"


def test_invented_quote_is_flagged():
    assert not check_task(task(quote="Thandi must send the budget today."), NOTES)["verified"]


def test_one_word_quote_is_not_proof():
    assert not check_task(task(quote="the"), NOTES)["verified"]


def test_case_spacing_and_curly_quotes_are_ignored():
    assert check_task(task(quote="i’ll   BOOK the room.", owner="Me"), NOTES)["verified"]


def test_invented_owner_is_removed():
    assert check_task(task(owner="Sipho"), NOTES)["owner"] is None


def test_me_needs_first_person_wording():
    assert check_task(task(owner="Me"), NOTES)["owner"] is None


def test_invented_deadline_is_removed():
    checked = check_task(task(due_text="next Monday", due_date="2026-12-28"), NOTES)
    assert checked["due_date"] is None and checked["due_text"] is None


def test_impossible_date_is_removed():
    assert check_task(task(due_date="2027-02-30"), NOTES)["due_date"] is None


def test_prompt_has_the_right_weekday():
    assert "Friday 2026-12-25" in build_prompt(NOTES, date(2026, 12, 23))


def test_extract_checks_every_task():
    fake = lambda prompt: {"summary": "A sync.", "tasks": [task(), task(owner="Sipho")]}
    result = extract(NOTES, date(2026, 12, 23), model=fake)
    assert [t["owner"] for t in result["tasks"]] == ["Thandi", None]
