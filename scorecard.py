"""Run the sample notes through the real AI and compare with answers written by hand.

Uses your API key: one request per sample. Writes samples/scorecard.md.
"""
import json
import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from extractor import DEFAULT_MODEL, extract

SAMPLES = Path(__file__).with_name("samples")


def compare(expected, found):
    """Return (number of expected tasks that are fully right, list of problems)."""
    left = list(found)
    right, problems = 0, []

    for want in expected:
        match = next((t for t in left if want["find"] in f"{t['task']} {t['quote']}".lower()), None)
        if match is None:
            problems.append(f"missed the task about '{want['find']}'")
            continue
        left.remove(match)
        wrong = [
            f"{field} should be {value!r}, got {match.get(field)!r}"
            for field, value in want.items()
            if field != "find" and match.get(field) != value
        ]
        if not match["verified"]:
            wrong.append("proof was not found in the notes")
        if wrong:
            problems.append(f"'{want['find']}': {'; '.join(wrong)}")
        else:
            right += 1

    problems += [f"extra task: '{t['task']}'" for t in left]
    return right, problems


def main():
    load_dotenv()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    lines = [f"# Scorecard", "", f"Model: `{model}`. Run on {date.today().isoformat()}.", ""]
    total_right = total = 0

    for sample in json.loads((SAMPLES / "expected.json").read_text(encoding="utf-8")):
        notes = (SAMPLES / sample["file"]).read_text(encoding="utf-8")
        found = extract(notes, date.fromisoformat(sample["written"]), existing=sample.get("saved", []))["tasks"]
        right, problems = compare(sample["tasks"], found)
        total_right += right
        total += len(sample["tasks"])
        lines.append(f"## {sample['file']}: {right} of {len(sample['tasks'])} right")
        lines += [""] + ([f"- {p}" for p in problems] or ["- no problems"]) + [""]

    lines.insert(4, f"**{total_right} of {total} expected tasks fully right.**\n")
    report = "\n".join(lines)
    (SAMPLES / "scorecard.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
