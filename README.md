# JEE Study API

> 🌐 **Live website:** not deployed — run locally (see instructions below). Portfolio: [https://bits-beyond-ctrl.github.io/](https://bits-beyond-ctrl.github.io/)

A professional **FastAPI backend** for JEE Main preparation — the server side
of the JEE Revision Tracker, Formula Vault and mobile app ecosystem.

## Features
- Complete **54-unit JEE Main Paper 1 syllabus** (Physics 20 · Chemistry 20 · Maths 14), auto-seeded
- Topic progress: status, confidence 1–5, PYQ count, notes
- **Spaced revision**: due dates from confidence (1→1d, 2→2d, 3→4d, 4→7d, 5→14d)
- Mock tests with negative-marking-aware validation (-25…100 per subject), totals recalculated server-side
- Mistake log with fixed/open toggle
- **Readiness analytics**: score, syllabus %, weak/due counts, PYQ total, target gap, subject breakdown
- SQLite persistence (PostgreSQL-ready design), strict Pydantic validation, CORS
- Interactive docs at `/docs` (Swagger) and `/redoc`

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# open http://127.0.0.1:8000/docs
```

## Docker
```bash
docker build -t jee-study-api .
docker run -p 8000:8000 jee-study-api
```

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q
```

## v2.0.0
- Study sessions log with total hours, full JSON `/export` backup
- Deterministic `/analytics/weekly-plan` (due/weak first, then lowest confidence)

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service health |
| GET | `/syllabus` | 54-unit syllabus |
| GET | `/topics?subject=&status=&due_only=&search=` | Filter topics |
| PATCH | `/topics/{id}` | Update progress + spaced due date |
| POST/GET | `/mocks` | Record / list mock tests |
| POST/GET | `/mistakes` | Mistake log |
| PATCH | `/mistakes/{id}/toggle` | Mark fixed/open |
| GET | `/analytics/readiness?target=220` | Readiness dashboard data |

Built by **Nilesh Bugalia** · Bikaner, Rajasthan.


## APEX standard
Part of Nilesh Bugalia's 9-project portfolio. Built in public, versioned, documented, and continuously upgraded.

## AI API key policy (BYOK)

This project contains **no API key of the owner** and makes no paid AI calls on the owner's account. All current AI/ML features run locally in the browser/device. If a future version adds a cloud AI provider, each user must enter **their own API key**, stored only on their own device/browser, never sent to or billed to the owner.
