# WalkForward Setup Guide

WalkForward is a React/Vite frontend backed by a FastAPI API and a local SQLite
database. You can run the frontend and backend directly on your machine or use
Docker Compose. This guide covers both paths, the environment variables, the
demo/forecasting seeds, and how to run the tests.

## Requirements

| Requirement | Version | Notes |
| :--- | :--- | :--- |
| Python | 3.14 or newer | Backend runtime; `python:3.14-slim` is used in Docker. |
| Node.js | 24 (npm included) | Frontend; `node:24-slim` is used in Docker. |
| Docker Desktop | With Docker Compose | Only needed for the container path. |
| Git | Any recent version | For cloning and the Husky git hooks. |

Nothing else is required: the database is SQLite (bundled with Python) and no
external services or `.env` files are needed to start.

## Technology stack

Key pinned versions, for reference and debugging.

**Backend** (`backend/requirements.txt`)

| Package | Version |
| :--- | :--- |
| FastAPI | 0.143.0 |
| Uvicorn | 0.54.0 |
| SQLAlchemy | 2.1.4 |
| Alembic | 1.20.0 |
| Pydantic | 2.14.1 |
| statsmodels | 0.15.0 |
| scikit-learn | 1.9.1 |
| pandas / numpy | 3.1.0 / 2.5.4 |
| SQLite | bundled with Python |

`backend/requirements-dev.txt` adds the development tools that extend
`requirements.txt`: **Ruff**, **pytest**, and `httpx2`.

**Frontend** (`frontend/package.json`)

| Package | Version |
| :--- | :--- |
| React / React DOM | ^19.2 |
| TypeScript | ~6.0 |
| Vite | ^8.3 |
| Vitest | ^5.0 |
| Tailwind CSS | ^4.3 |
| Oxlint | ^1.81 |
| ESLint | ^10.14 |
| Prettier | ^3.9 |

**Repo tooling** (root `package.json`): Husky ^9.1 and lint-staged ^17.6 for the
git hooks.

## Environment variables

The application starts with **no environment variables set** — every value has a
safe default. The two things you may override:

| Variable | Where | Default | Purpose |
| :--- | :--- | :--- | :--- |
| `VITE_PROXY_TARGET` | Frontend (Vite dev server) | `http://localhost:8000` | Backend URL the dev server proxies `/api` to. Compose sets it to `http://backend:8000`. |

Other fixed settings worth knowing:

- Backend listens on `http://localhost:8000`; the API docs are at `/docs` and
  the health check is at `/api/health`.
- Frontend dev server listens on `http://localhost:5173`.
- CORS only allows the Vite dev origins `http://localhost:5173` and
  `http://127.0.0.1:5173` — the app is single-user and local by design.

## Manual Setup

### 1. Set up the backend

From the repository root, open a terminal and run:

```powershell
Set-Location backend
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m app.scripts.init_db
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

`requirements-dev.txt` includes `requirements.txt`, so the single install gives
you the runtime **and** the test/lint tools (pytest, Ruff). If you only need to
run the API, `python -m pip install -r requirements.txt` is enough.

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

### 3. Install the git hooks (optional)

The Husky hooks live in the repository root. Install them once from the root
so pre-commit and pre-push checks run:

```powershell
npm install   # runs the "prepare" script, which installs Husky's hooks
```

## Docker Compose

From the repository root:

```powershell
docker compose up
```

Compose starts the FastAPI backend and Vite frontend. The backend installs its
Python requirements, and the frontend installs its npm packages on startup. The
frontend waits until the backend health check passes before starting. The whole
repository is bind-mounted into the containers (`.:/app`), so the SQLite
database in the host's `data/` directory is shared with the containers.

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

> The container installs only the runtime requirements (`requirements.txt`), so
> `pytest` and `ruff` are **not** available inside it. Run the tests and linters
> against a local virtualenv (see [Running the tests](#running-the-tests)).

## Database and migrations

- The database is a single SQLite file at `data/finance.db`. The directory is
  created automatically, and the file is created the first time the API or a
  seed script runs. It is git-ignored.
- `python -m app.scripts.init_db` is the normal way to create the schema and the
  default categories on a fresh database. It is idempotent — safe to re-run.
- `init_db` builds the schema directly, so a fresh database is already at the
  latest revision. Schema migrations live in `backend/migrations/` (Alembic) and
  read the same database URL as the app; run these from `backend/` to inspect or
  bring an existing database up to date:

  ```powershell
  alembic current        # show the revision the database is on
  alembic upgrade head   # apply any pending migrations
  ```

- To start completely fresh, delete the database file and re-initialize:

  ```powershell
  Remove-Item ..\data\finance.db*   # from backend/; removes the DB and any -wal/-shm
  python -m app.scripts.init_db
  ```

## Seed data

Optional demo data. Some scripts write straight to SQLite (no server needed);
others post to the running API. Both manual and Docker forms are shown below.

| Script | Server needed | What it inserts |
| :--- | :--- | :--- |
| `seed_demo` | No (writes to SQLite) | The Workspace v2.0 showcase: 4 accounts, holdings, goals, ~120 days of transactions. |
| `seed_cashflow` | No (writes to SQLite) | The expanded multi-year forecasting ledger (36 months of daily cashflow) plus two companion CSVs under `data/`. |
| `seed_demo_labels` | Yes (posts to API) | ~80 varied transactions so the category classifier has data to learn from. |
| `seed_demo_review` | Yes (posts to API) | Review-queue transactions with `PREDICTED` status so the "Needs review" UI is populated. |
| `seed_synthetic` | Yes (posts to API) | A larger synthetic Indonesian ledger (defaults to 37 months). |

Run them from `backend/` (manual setup) or with the equivalent
`docker compose exec backend ...` command. For example:

```powershell
python -m app.scripts.seed_demo         # showcase data
python -m app.scripts.seed_cashflow     # expanded forecasting ledger
```

`seed_cashflow` regenerates `data/cashflow_segments.csv` and
`data/cashflow_market_factors.csv` alongside the ledger. All seeds are
deterministic (seed 42); the SQLite seeds reset only the tables they own, and
the API seeds are additive. Use a fresh database if you do not want to mix
datasets.

After seeding, you can train the category classifier (manual, never automatic):

```powershell
python -m app.scripts.train_classifier
```

To reproduce the before/after short-term cash-flow forecast metrics, run the
offline evaluation harness (no server or database needed):

```powershell
python -m app.scripts.evaluate_forecast
```

## Running the tests

**Backend** — from `backend/`, with the virtualenv active (requires
`requirements-dev.txt`):

```powershell
python -m pytest                       # full suite
python -m ruff check app               # lint
python -m ruff format --check app      # formatting check
```

**Frontend** — from `frontend/`:

```powershell
npm test          # Vitest, once
npm run lint      # Oxlint
npm run lint:eslint
npm run typecheck
npm run build     # check:i18n + lint + typecheck + production build
```

## Git hooks

Husky installs the hooks from the root `prepare` script. The **pre-commit** hook
runs lint-staged (`lint-staged.config.cjs`), which formats and lints only the
staged files (Ruff for Python, Prettier/Oxlint/ESLint/tsc for TypeScript, plus
the i18n and locale-catalog checks). The **pre-push** hook runs the full
frontend `npm run build`.

Use `git commit --no-verify` only in emergencies: CI and the build repeat the
same checks and will still fail on the same problems.

## Troubleshooting

- **The UI reports API errors or a 502:** confirm the backend is running. With
  Docker, check `docker compose ps` and `docker compose logs backend frontend`.
  Wait for the backend to become healthy before retrying.
- **The API health check works, but dashboard data requests fail:** on a fresh
  database, run `python -m app.scripts.init_db` (manual setup) or
  `docker compose exec backend python -m app.scripts.init_db` (Docker). A `422`
  on a transaction usually means the chosen `category_id` does not exist yet —
  the same fix applies.
- **"database is locked":** only one writer should touch SQLite at a time. Stop
  other seed scripts or a second API instance, then retry. A leftover
  `data/finance.db-journal` from an interrupted run can also be removed safely.
- **A port is already in use:** stop the other process using port `5173` or
  `8000`, then restart the affected service.
- **`pytest`/`ruff` not found in Docker:** those are development tools and are
  not installed in the container. Run them from a local virtualenv built with
  `requirements-dev.txt`.

## Useful frontend commands

Run these from `frontend/`:

```powershell
npm run dev           # dev server on http://localhost:5173
npm test              # Vitest suite
npm run build         # check:i18n + lint + typecheck, then production build
npm run preview       # serve the production build locally
npm run lint          # Oxlint
npm run lint:eslint   # ESLint (owns the i18n rules)
npm run typecheck     # tsc for both TS projects
npm run check:i18n    # verify the en/id catalogs are in sync
npm run format        # Prettier, write
npm run format:check  # Prettier, verify only
```
