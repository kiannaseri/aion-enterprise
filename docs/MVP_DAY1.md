# AION MVP — Day 1

## Delivered in this branch

- FastAPI application with a local SQLite database.
- Reproducible fictional operational records for 90 days, 4 products, and 3 regions.
- Read-only API endpoints for health, summary KPIs, daily trends, recent operations, and deterministic operational insights.
- Date-range filters shared by the dashboard, API reports, and analyst requests.
- KPI cards for revenue, sales volume, production volume, waste rate, and latest inventory.
- A Persian responsive dashboard.
- A deterministic analyst endpoint for supported revenue, scrap-rate, and top-product questions, with evidence and selected reporting period.
- Evidence is returned with supported answers; unsupported questions explicitly receive no numeric answer.
- Automated tests and GitHub Actions workflow.

## Run locally

Requires Python 3.11 or newer.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000

The first run creates `data/aion_demo.sqlite3` from deterministic synthetic data. The database is local and ignored by Git.

## Important limits

- All data is fictional and must remain visibly labelled synthetic.
- No LLM provider is connected yet; the analyst currently uses a small deterministic question router and SQL. The insights panel is also deterministic SQL, not generative AI.
- No company systems, external services, write actions, or production data are connected.
- CI is the execution authority for this branch; local tests have not been claimed by the authoring assistant.
