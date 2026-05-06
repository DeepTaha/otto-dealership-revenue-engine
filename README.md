# Otto Revenue Engine

AI communication platform for automotive dealerships in Poland. Otto fields inbound dealership calls with an AI voice agent, verifies the caller's vehicle, books or reschedules service appointments, and gives dealership owners and employees role-specific dashboards to monitor every conversation and follow-up.

## What the application does

Otto sits between a dealership's phone line and its operations team. The platform combines a Retell-powered voice agent on the backend with a React control plane on the frontend.

### Voice agent (Retell + Polish)

Inbound calls are routed to Retell, which calls back into the FastAPI backend at signed webhook endpoints under `/voice/retell`:

- `POST /voice/retell/inbound` — selects the dealership (organisation) by the dialed phone number and returns the agent configuration for the call.
- `POST /voice/retell/events` — receives lifecycle events (`call_started`, `call_ended`, `call_analyzed`) and persists call records, transcripts, and analysis.
- `POST /voice/retell/functions/verify-vehicle-identity` — verifies a caller's identity against the dealership's customer/vehicle records.
- `POST /voice/retell/functions/search-service-slots` — searches available service appointment slots.
- `POST /voice/retell/functions/book-service-appointment` — books a confirmed slot.
- `POST /voice/retell/functions/appointment-update` — reschedules or cancels an existing appointment.

All Retell webhooks verify the `X-Retell-Signature` header before the payload is processed. Polish-language prompt templates and dialogue copy live under `backend/src/voice/language/` and `backend/src/voice/prompts/`.

### Multi-tenant organisations

Otto is multi-tenant: every dealership is an `Organisation` with its own users, phone numbers, customers, vehicles, and calls. Tenant scoping is enforced by `OrgMember` membership and the `X-Org-Id` request header. A super-admin role can manage organisations across the whole platform from `/admin/organisations`.

### Auth0 invite-only access

Users cannot self-register. Admins invite teammates from the **Users** page, which calls `POST /orgs/{slug}/users` and triggers a password-setup email through Auth0. Roles are mirrored from Auth0 and stored per-organisation on `OrgMember`:

- **Admin** — manage users and organisation settings **within their own organisation only**. An org admin can create/invite, view, edit, and delete users that belong to that same organisation; they cannot see or modify users in any other organisation. Every user-management endpoint authorises against the active `OrgMember` (resolved from the `X-Org-Id` header) and filters all reads/writes by that `org_id`, so cross-org access returns 404.
- **Editor** — work the queue and edit customer/vehicle/appointment data within the organisation.
- **Viewer** — read-only access to dashboards and call history within the organisation.
- **Super admin** — platform-wide role for managing organisations themselves at `/admin/organisations`. Org admin scope rules above do not apply to super admins.

A post-login Auth0 Action enriches the access token with org membership and role claims; the backend validates JWTs against the configured JWKS and authorises requests against `OrgMember` records.

### Role-specific dashboards

The frontend lands users on the dashboard that matches their permissions:

- `/analytics` — **Owner / GM dashboard** with KPIs across calls, appointments booked, and follow-ups.
- `/queue` — **Employee dashboard** showing the live work queue of calls that need human attention or follow-up.
- `/user` and `/user/:userId` — per-user activity and member detail.
- `/users` — invite and manage organisation members (admins).
- `/admin/organisations` — super-admin management of organisations.
- `/profile` — current user's profile and organisation membership.

Routing and the org-switcher live in `frontend/src/App.tsx`, `frontend/src/components/OrgGate.tsx`, and `frontend/src/components/OrganisationSwitcher.tsx`.

### Backend modules

- `voice/` — Retell webhooks, dialogue manager, intent detection, Polish prompts.
- `messaging/` — outbound messaging (channel scaffolding for Twilio / SMS).
- `booking/` — service appointment workflows shared by voice and UI.
- `reporting/` — dashboard data aggregation.
- `escalation/`, `reminders/`, `status_updates/` — domain modules for human escalation, reminder scheduling, and customer status updates.
- `routers/` — `auth`, `organisations`, `users`, `queue`, `internal` HTTP routers.
- `services/`, `repos/`, `schemas/`, `models.py` — service / repo / Pydantic / SQLAlchemy layers (see `backend/BACKEND.md`).

Core domain models: `User`, `Organisation`, `OrgMember`, `OrganisationPhoneNumber`, `Customer`, `Vehicle`, `Call`, `DashboardQueue`.

## Tech stack

**Backend** — FastAPI 0.110, SQLAlchemy 2 (async) + Alembic, asyncpg / PostgreSQL, Redis + Celery, Pydantic v2, Auth0 (PyJWT / python-jose), Retell, Twilio, OpenAI, Anthropic, `uv` for dependency management.

**Frontend** — React 18 + TypeScript, Vite, React Router v6, Auth0 React SDK, Tailwind CSS.

**Infra** — Docker Compose stack (Postgres + Redis + backend + frontend), pre-commit + ruff + mypy + pytest, ESLint, GitGuardian secret scanning.

## Repo structure

```
.
├── backend/   # FastAPI — voice, messaging, booking, reporting, auth, multi-tenant orgs
├── docs/      # Client requirements, internal solution notes, prototypes, architecture context
└── frontend/  # React + Vite — Auth0 login, role-based dashboards, queue, admin
```

## Documentation

Shared product and engineering context lives in [`docs/`](docs/). The docs are organized by provenance: client requirements, internal solution notes, internal design prototypes, architecture reference, and backend context.

- [`docs/README.md`](docs/README.md) maps the documentation by source and purpose.
- [`docs/AI_CONTEXT.md`](docs/AI_CONTEXT.md) tells agents and contributors which docs to read for common frontend, backend, domain, and dashboard tasks.
- [`backend/BACKEND.md`](backend/BACKEND.md) — backend layering, naming conventions, and checks.
- [`frontend/FRONTEND.md`](frontend/FRONTEND.md) — frontend layering, routing, and checks.

## Developer setup

### Prerequisites

- Git
- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) for backend virtualenv and dependency management
- Node.js 20+ and `npm`
- Docker Desktop or Docker Engine with Compose, if using Docker targets
- PostgreSQL-compatible database URL for the backend
- Auth0 tenant/application/API settings for invite-only auth
- Retell API credentials and webhook signing secret for the voice agent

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
# Fill in DATABASE_URL, AUTH0_*, RETELL_*, INTERNAL_SYNC_SECRET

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

### 6. Run database migrations

```bash
make migrate
```

Optionally seed reproducible Retell mock customer/vehicle data for local voice testing:

```bash
make seed-retell-mock-data
```

### 7. Run both servers

```bash
make run
```

This starts:
- **Backend** → `http://localhost:8000` (FastAPI + uvicorn, hot-reload)
- **Frontend** → `http://localhost:3000` (Vite dev server, proxies `/api/*` to the backend)

`Ctrl+C` stops both. To run them individually:

```bash
make run-backend
make run-frontend
```

Interactive API docs are available at `http://localhost:8000/docs` once the backend is up.

### 8. Useful checks

```bash
# Backend (ruff, ruff format, mypy, pytest)
make check-backend

# Frontend (eslint, vite build)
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

Access is by invitation only — users cannot self-register. Admins invite team members via the Users page, which calls `POST /orgs/{slug}/users` and triggers a password-setup email from Auth0. Roles (`admin`, `editor`, `viewer`) are mirrored from Auth0 and enforced on every request through `OrgMember` membership.

Setup docs and Auth0 action:

- [`backend/docs/auth0_setup.md`](backend/docs/auth0_setup.md)
- [`backend/config/auth0/post-login-action.js`](backend/config/auth0/post-login-action.js)

## API conventions

- Python backend code uses `snake_case` for variables, models, schemas, and internal interfaces.
- Frontend-facing JSON uses `camelCase` for both request and response payloads — Pydantic schemas serialize with `camelCase` aliases.
- Tenant scoping uses the `X-Org-Id` request header; the backend resolves the active `OrgMember` and authorizes accordingly.
- Internal sync endpoints under `/internal/*` require the `x-internal-secret` header.
