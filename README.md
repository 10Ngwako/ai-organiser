# AI organiser

An organiser that shows its proof and never guesses. Paste messy notes and get a summary and a task list kept across all your notes.

- **Proof on every task.** Each task shows the line it came from, and code checks that the line exists.
- **No guessing.** An owner or deadline wording that is not in your notes is removed, with a warning.
- **Needs clarifying.** Tasks without an owner or date get a draft follow-up message.
- **Spots changes.** Later notes that move, repeat or finish a task are shown for you to confirm.
- **Today's top three.** Ranked by due date, priority and owner, with the reason shown.

## Run it (Windows)

Needs Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Create a free key at https://aistudio.google.com/apikey, put it in `.env`, then start the app:

```powershell
.venv\Scripts\python app.py
```

Open http://127.0.0.1:5000 and paste in a file from `samples/`. To see changes being spotted, paste `01-team-meeting.txt` first, then `03-follow-up.txt`.

Your notes and open tasks are sent to Google Gemini. On the free tier Google may use them to improve its products, so do not paste private text.

## Test it

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python scorecard.py
```

The tests use a fake AI and need no key. `scorecard.py` sends the four sample notes to the real AI, compares the answers with `samples/expected.json` and writes [samples/scorecard.md](samples/scorecard.md).

The latest run got 17 of 17 expected tasks right. Read that with care: the samples are small, made up, written by the same AI assistant that helped write the prompt, and it was one run. It does not show how well this works on real, messier notes.

## How it works

| File | Job |
|---|---|
| `extractor.py` | Asks the AI, then checks its answer against the notes |
| `store.py` | Saves notes, tasks and suggested changes in SQLite |
| `ranking.py` | Top three and follow-up messages |
| `app.py`, `templates/index.html` | The web page |

## Decisions and why

- **The AI reads, code decides.** The AI turns messy text into tasks. Ranking and follow-up messages are plain rules, so they can be explained and tested.
- **Nothing is changed without asking.** The AI can match the wrong task, so updates wait for confirmation.
- **Flask and SQLite.** Small, familiar, and no database server to set up.
- **`gemini-3.5-flash-lite`.** The first model tried, `gemini-3.8-flash`, timed out. The lighter one answered in seconds. Set `GEMINI_MODEL` in `.env` to use another.

## What does not work yet

- A quote being real does not prove the task was read correctly.
- The AI works out dates from words like "Friday". The page shows the original words so you can check.
- A task has one owner field, so shared tasks are a single piece of text.
- Editing is limited to filling in a missing owner or date, changing priority, marking done and deleting.
- It runs only on your own computer, for one user.

## With more time

- Edit any field of a task.
- Ask questions about past notes.
- A live version with sign-in.
- Test on a larger set of real notes written by other people.

## How I used AI to build it

I built this with Claude Code, i told it the plan, it wrote the code and tests, and wrote the sample notes.

My part:

- I asked for the feasibility of the plannbefore any code, including how the project would stand out, then had it built one step at a time.
- I ran the app myself with my own Gemini key and reported problems, such as the page loading forever.
- I went through how the AI's answers are checked, how tasks are stored and how they are ranked.

## One place the AI got it wrong

My notes said "I booked the demo room already", but the app listed "Book the demo room" as still to do, even in today's top three. There was no earlier task to match it to, so the code treated it as a new one. Claude spotted this while looking at my running app. The fix puts finished items under Done, and there is now a test for it.

I learned to check what happens when the AI has nothing to compare with, such as on first use.
