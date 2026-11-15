# WalkForward Setup Guide

WalkForward is a React/Vite frontend backed by a FastAPI API and a local SQLite
database. You can run the frontend and backend directly on your machine or use
Docker Compose.

## Requirements

- Python 3.14 or newer
- Node.js 24 (npm is included)
- Docker Desktop with Docker Compose, if using the container setup

## Manual Setup

### 1. Set up the backend

From the repository root, open a terminal and run:

```powershell
Set-Location backend
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.scripts.init_db
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

If PowerShell blocks virtual-environment activation, allow it for the current
terminal session and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

The initialization script creates the database tables and default categories.
SQLite is stored at `data/finance.db` in the repository root.

### 2. Set up the frontend

Keep the backend running, open a second terminal at the repository root, and
run:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the app at <http://localhost:5173>. The frontend proxies `/api` requests to
the backend at <http://localhost:8000>. API documentation is available at
<http://localhost:8000/docs>, and the health endpoint is
<http://localhost:8000/api/health>.

## Docker Compose

From the repository root:

```powershell
docker compose up
```

Compose starts the FastAPI backend and Vite frontend. The backend installs its
Python requirements, and the frontend installs its npm packages on startup. The
frontend waits until the backend health check passes before starting.

Open <http://localhost:5173>. To run Compose in the background instead, use
`docker compose up -d`; view service status with `docker compose ps` and logs
with `docker compose logs -f`.

On a fresh database, initialize its schema and default categories after the
services are up:

```powershell
docker compose exec backend python -m app.scripts.init_db
```

Stop the services with `docker compose down`. The SQLite database is in the
host's `data/` directory and remains there when containers stop. Compose also
uses a named volume for the frontend's Linux `node_modules`.

## Optional Demo Data

Start the backend first, then run one of these from `backend/` for a manual
setup, or use the equivalent `docker compose exec backend ...` command:

```powershell
python -m app.scripts.seed_demo
```

This inserts a small set of transactions across roughly six months. To generate
a larger synthetic Indonesian ledger instead:

```powershell
python -m app.scripts.seed_synthetic
```

The synthetic seed defaults to 37 months. Both commands add transactions; use a
fresh database if you do not want to duplicate existing demo data. After
creating the synthetic ledger, you can optionally train the category
classifier:

```powershell
python -m app.scripts.train_classifier
```

## Troubleshooting

- **The UI reports API errors or a 502:** confirm the backend is running. With
  Docker, check `docker compose ps` and `docker compose logs backend frontend`.
  Wait for the backend to become healthy before retrying.
- **The API health check works, but dashboard data requests fail:** on a fresh
  database, run `python -m app.scripts.init_db` (manual setup) or
  `docker compose exec backend python -m app.scripts.init_db` (Docker).
- **A port is already in use:** stop the other process using port `5173` or
  `8000`, then restart the affected service.

## Useful Frontend Commands

Run these from `frontend/`:

```powershell
npm test
npm run build
```
