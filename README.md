# MediRemind

A working medicine-reminder app, split into two folders:

```
mediremind/
├── backend/            Flask app, models, all routes and business logic
│   ├── app.py
│   ├── models.py
│   └── requirements.txt
└── frontend/            Everything rendered in the browser
    ├── templates/        Jinja2 HTML templates
    └── static/            CSS, vendored Bootstrap, JS, images
```

The backend is still a server-rendering Flask app (not a separate JSON API + JS SPA) —
`backend/app.py` points Flask's `template_folder` and `static_folder` at the `frontend/`
directory, so the two are physically separated on disk but still work together as one app.
This keeps the project simple to run while making it obvious which files are "frontend"
(anything a designer or frontend dev would touch — HTML, CSS, JS, images) and which are
"backend" (Python, database, routes).

## Run it

```bash
cd backend
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

By default it uses a local SQLite file (`backend/mediremind.db`, created automatically on
first run) — no database setup required. Every account, medicine, reminder time, and dose
log is persisted there.

## Switching to MySQL

Set the `DATABASE_URL` environment variable before running, e.g.:

```bash
cd backend
export DATABASE_URL="mysql+pymysql://user:password@localhost/mediremind"
pip install pymysql
python app.py
```

The models (`backend/models.py`) work unchanged against either database — SQLAlchemy
handles the dialect differences.

## Editing the frontend

Every template in `frontend/templates/` extends one of two base layouts:

- `base_public.html` — home, login, register (unauthenticated pages)
- `base_app.html` — dashboard, medicines, history, settings (logged-in pages, shared nav tabs)

`frontend/static/css/style.css` is the single stylesheet all pages share. `frontend/static/js/medicines.js`
drives the Add/Edit Medicine modal (segmented food-instruction control, add/remove reminder-time
rows, pre-filling the Edit modal from the clicked medicine's data).

None of the frontend files talk to the database directly — they only render what the Flask
routes in `backend/app.py` pass into `render_template(...)`, and forms POST back to those
same routes. If you later want a fully decoupled frontend (e.g. a separate JS app calling a
JSON API), the natural next step is adding `/api/...` JSON routes in `backend/app.py`
alongside the existing HTML routes, and pointing new frontend code at those instead.

## Notes

- Password reset ("Forgot password?") is a placeholder link — no email sending is wired up.
- "Continue with Google" is a placeholder button — no OAuth is wired up.
- Adherence is calculated over the trailing 7 days: taken doses ÷ doses that were due
  (i.e. whose reminder time has already passed), so it naturally starts at 100% with
  0/0 doses when there's no history yet.
