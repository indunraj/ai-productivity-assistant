# AI Productivity Assistant

A beginner-friendly AI-ready productivity backend built with **FastAPI, SQLAlchemy, PostgreSQL/SQLite, JWT authentication, and optional OpenAI integration**.

## Features
- Register and log in with hashed passwords and JWT access tokens.
- Create, list, complete, and delete personal tasks.
- Each task belongs to the authenticated user.
- Optional AI task breakdown endpoint (requires an OpenAI API key).
- SQLAlchemy models, Pydantic validation, API docs, tests, and Docker support.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs.

By default the app uses SQLite, so no database server is needed. To use PostgreSQL, set `DATABASE_URL` in `.env`, for example `postgresql+psycopg://postgres:password@localhost:5432/productivity`.

## Authentication
1. POST `/auth/register` with `{"email":"you@example.com","password":"strong-password"}`.
2. POST `/auth/token` with form fields `username` (your email) and `password`.
3. Click **Authorize** in Swagger and enter the token.

## AI task breakdown
Set `OPENAI_API_KEY` and optionally `OPENAI_MODEL` in `.env`, then call POST `/ai/breakdown` with a task description and a bearer token. Without a key, the rest of the API still works.

## Tests
```bash
pytest -q
```

## Next improvements
Add refresh tokens, email verification, background reminders with Redis/Celery, rate limiting, and a React frontend. Never commit real secrets.
