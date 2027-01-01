# Taskboard

A kanban task board. Python (Flask + SQLite) on the back end; plain HTML, CSS and JavaScript on the front end, with no build step.

## Run it

Needs Python 3.9+ and a recent browser.

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000. On macOS, if port 5000 is taken by AirPlay, change the port on the last line of `app.py`.

Run the tests with `python -m pytest`.

## Host it on GitHub Pages

In the repository, open Settings > Pages, choose "Deploy from a branch", then pick `main` and `/docs`.

Pages can't run Python, so there the app saves tasks in each visitor's own browser (`localStorage`). They don't sync between devices, and clearing site data deletes them.

## Features

- Create, edit and delete tasks with notes, priority and due date
- Drag cards to reorder them or change column (on touch or keyboard, use the Status field)
- Search, priority filter, overdue warnings
- Light and dark mode, phone layout

## Files

| File | Role |
| --- | --- |
| `app.py` | JSON API, validation, database |
| `docs/index.html` | Page structure |
| `docs/style.css` | Layout and themes |
| `docs/app.js` | Rendering, API calls, drag and drop |
| `docs/local-api.js` | Browser storage, used on GitHub Pages |
| `docs/config.js` | Chooses browser storage or the Flask API |
| `tests/test_api.py` | API tests |

## API

| Method | Path | Does |
| --- | --- | --- |
| GET | `/api/tasks` | List tasks |
| POST | `/api/tasks` | Create a task |
| PATCH | `/api/tasks/<id>` | Edit or move a task |
| DELETE | `/api/tasks/<id>` | Delete a task |

There is no login, and `python app.py` uses Flask's development server, so run it on your own machine only.
