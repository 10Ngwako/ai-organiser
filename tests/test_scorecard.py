"""The scorecard itself must count correctly."""
from scorecard import compare

FOUND = [{"task": "Send budget", "quote": "send the budget", "owner": "Sam", "verified": True}]


def test_right_answer_counts():
    assert compare([{"find": "budget", "owner": "Sam"}], FOUND) == (1, [])


def test_wrong_missed_and_extra_are_reported():
    assert compare([{"find": "budget", "owner": "Priya"}], FOUND)[0] == 0
    right, problems = compare([{"find": "room"}], FOUND)
    assert right == 0 and len(problems) == 2
