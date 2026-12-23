"""Decide what to do first and what to ask about.

No AI here on purpose: every ranking and message follows a rule that can be read and tested.
"""
from datetime import date


def score(task, today):
    """Return (points, reasons) for one open task. More points means do it sooner."""
    points, reasons = 0, []

    if task["due_date"]:
        days = (date.fromisoformat(task["due_date"]) - today).days
        if days < 0:
            points += 50
            reasons.append(f"overdue by {-days} day{'s' if days < -1 else ''}")
        elif days == 0:
            points += 40
            reasons.append("due today")
        elif days <= 2:
            points += 30
            reasons.append(f"due in {days} day{'s' if days > 1 else ''}")
        elif days <= 7:
            points += 20
            reasons.append("due this week")

    if task["priority"] == 1:
        points += 25
        reasons.append("high priority")
    elif task["priority"] == 3:
        points -= 10
        reasons.append("low priority")

    if task["owner"] == "Me":
        points += 10
        reasons.append("yours to do")
    elif not task["owner"]:
        points += 5
        reasons.append("nobody has taken it")
    else:
        reasons.append(f"check in with {task['owner']}")

    return points, reasons


def top_three(tasks, today):
    """The three open tasks with the most points. Tasks without proof are left out."""
    scored = []
    for task in tasks:
        if task["done"] or not task["verified"]:
            continue
        points, reasons = score(task, today)
        scored.append((-points, task["due_date"] or "9999", task["id"], {**task, "reasons": reasons}))
    return [entry[-1] for entry in sorted(scored, key=lambda entry: entry[:3])[:3]]


def follow_up(task):
    """A draft message asking only for what is missing."""
    what = task["task"].rstrip(".")
    said = f' The notes only say "{task["due_text"]}".' if task["due_text"] and not task["due_date"] else ""

    if task["owner"] == "Me":
        return f"Note to self: pick a date for '{what}'.{said}"
    if not task["owner"]:
        question = "Who is taking this" + ("?" if task["due_date"] else ", and by when?")
        return f"Hi all, about '{what}': {question}{said}"
    return f"Hi {task['owner']}, about '{what}': what date can you have it done by?{said}"


def needs_clarifying(tasks):
    """Open tasks with no owner or no exact date."""
    unclear = []
    for task in tasks:
        missing = [name for name, value in (("owner", task["owner"]), ("date", task["due_date"])) if not value]
        if missing and not task["done"]:
            unclear.append({**task, "missing": missing, "message": follow_up(task)})
    return unclear
