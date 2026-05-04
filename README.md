# Otto Revenue Engine

AI communication platform for automotive dealerships in Poland.

## Repo structure

```
.
├── backend/   # FastAPI — API, business logic, and external integrations
├── docs/      # Client requirements, internal solution notes, prototypes, and architecture context
└── frontend/  # React + Vite — SPA, Auth0 login, invite management
```

## Documentation

Shared product and engineering context lives in [`docs/`](docs/). The docs are organized by provenance: client requirements, internal solution notes, internal design prototypes, architecture reference, and backend context.

- [`docs/README.md`](docs/README.md) maps the documentation by source and purpose.
- [`docs/AI_CONTEXT.md`](docs/AI_CONTEXT.md) tells agents and contributors which docs to read for common frontend, backend, domain, and dashboard tasks.

## Developer setup

### Prerequisites

- Git
- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) for backend virtualenv and dependency management
- Node.js 20+ and `npm`
- Docker Desktop or Docker Engine with Compose, if using Docker targets
- PostgreSQL-compatible database URL for the backend
- Auth0 tenant/application/API settings for invite-only auth

### 1. Clone and enter the repo

```bash
git clone git@github.com:sbinek-boop/otto_dealership_revenue_engine.git
cd otto_dealership_revenue_engine
```

Create feature branches from the latest `main`:

```bash
git checkout main
git pull origin main
git checkout -b codex/your-change-name
```

### 2. Configure environment

```bash
# Backend
cp backend/.env.example backend/.env
# Fill in DATABASE_URL, AUTH0_*, INTERNAL_SYNC_SECRET

# Frontend
cp frontend/.env.example frontend/.env
# Fill in VITE_AUTH0_DOMAIN, VITE_AUTH0_CLIENT_ID, VITE_AUTH0_AUDIENCE, VITE_ORG_SLUG
```

Do not commit `.env` files.

### 3. Install backend dependencies with uv

The backend uses `uv` as the default installer. From `backend/`, `uv sync` creates `.venv` automatically if it does not exist, installs from `pyproject.toml` and `uv.lock`, and includes the default `dev` dependency group.

```bash
make backend-sync
```

Useful backend dependency commands:

```bash
# Add a runtime dependency
cd backend && uv add package-name

# Add a development-only dependency
cd backend && uv add --dev package-name

# Re-sync exactly from pyproject.toml / uv.lock
make backend-sync

# Update the lockfile (also commit uv.lock)
make backend-lock
```

Use `uv run ...` for backend commands so they execute inside the managed virtualenv:

```bash
cd backend && uv run pytest
cd backend && uv run ruff check .
```

### 4. Install frontend dependencies

```bash
make frontend-install
```

### 5. Install pre-commit hooks

```bash
make hooks
```

The root pre-commit config scopes checks by path:

- Python formatting/linting runs for `backend/**/*.py`
- Frontend linting runs for `frontend/**`
- Lightweight file hygiene checks run across the repo
- GitGuardian secret scanning runs through `ggshield`

You can run the hooks manually before pushing:

```bash
cd backend && uv run pre-commit run --all-files --config ../.pre-commit-config.yaml
```

### 6. Run both servers

```bash
make dev
```

This starts:
- **Backend** → `http://localhost:8000` (FastAPI + uvicorn, hot-reload)
- **Frontend** → `http://localhost:3000` (Vite dev server, proxies `/api/*` to the backend)

`Ctrl+C` stops both. To run them individually:

```bash
make dev-backend
make dev-frontend
```

### 7. Useful checks

```bash
# Backend
make check-backend

# Frontend
make check-frontend

# Everything
make check
```

## Docker

The local Docker stack includes Postgres, Redis, the FastAPI backend, and the Vite frontend.

Docker Compose needs the database variables while parsing `docker-compose.yml`, before
service-level `env_file` entries are loaded. The Makefile handles this by running Compose
with `--env-file backend/.env`.

Before starting Docker, create the backend and frontend env files:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

For Docker, keep these database values in `backend/.env`:

```dotenv
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=otto_revenue_engine
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/otto_revenue_engine
```

If you run Compose directly instead of using `make`, pass the backend env file explicitly:

```bash
docker compose --env-file backend/.env up --build
```

```bash
# Build images
make docker-build

# Start the stack
make docker-start

# Follow logs
make docker-logs

# Stop containers
make docker-stop

# Stop containers and remove local volumes
make docker-clean
```

## Auth0 invite-only architecture

Access is by invitation only — users cannot self-register. Admins invite team members via the Users page, which calls `POST /orgs/{slug}/users` and triggers a password-setup email from Auth0.

Setup docs and Auth0 action:

- [`backend/docs/auth0_setup.md`](backend/docs/auth0_setup.md)
- [`backend/config/auth0/post-login-action.js`](backend/config/auth0/post-login-action.js)
