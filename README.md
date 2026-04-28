# Otto Revenue Engine

AI communication platform for automotive dealerships in Poland.

## Repo structure

```
.
├── backend/   # FastAPI — API, business logic, AI orchestration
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
- Python 3.11+ and `pip`
- Node.js 20+ and `npm`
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

### 3. Install backend dependencies

Using a virtual environment is recommended:

```bash
python3 -m venv .venv
source .venv/bin/activate
cd backend && pip install -r requirements.txt && cd ..
```

### 4. Install frontend dependencies

```bash
cd frontend && npm install && cd ..
```

### 5. Install pre-commit hooks

```bash
pip install pre-commit
pre-commit install
```

The root pre-commit config scopes checks by path:

- Python formatting/linting runs for `backend/**/*.py`
- Frontend linting runs for `frontend/**`
- Lightweight file hygiene checks run across the repo

You can run the hooks manually before pushing:

```bash
pre-commit run --all-files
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
# Backend tests, once tests are configured for your local environment
cd backend && pytest

# Frontend lint/build
cd frontend && npm run lint
cd frontend && npm run build
```

## Auth0 invite-only architecture

Access is by invitation only — users cannot self-register. Admins invite team members via the Users page, which calls `POST /orgs/{slug}/users` and triggers a password-setup email from Auth0.

Setup docs and Auth0 action:

- [`backend/docs/auth0_setup.md`](backend/docs/auth0_setup.md)
- [`backend/config/auth0/post-login-action.js`](backend/config/auth0/post-login-action.js)
