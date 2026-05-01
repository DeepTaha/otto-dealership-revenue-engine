# AGENTS.md - AI Agent Instructions

## Commit Messages

Never add `Co-Authored-By: Codex` or any Codex/Anthropic attribution lines to git commit messages.

Use conventional commit prefixes when committing: `feat:`, `fix:`, `chore:`, `docs:`, or `refactor:`.

## Reading Order

1. Read `docs/AI_CONTEXT.md` for project context.
2. For backend work, read `backend/BACKEND.md`.
3. For frontend work, read `frontend/FRONTEND.md`.
4. For domain modeling, read `docs/internal/solution/03-data-systems-architecture.md`.

## Backend Conventions

- Keep FastAPI routers thin.
- Put business workflows in `backend/src/services/`.
- Put database access in `backend/src/repos/`.
- Put Pydantic request and response schemas in `backend/src/schemas/`.
- Keep backend database code async-first. Use SQLAlchemy async engines/sessions and `asyncpg` URLs, including Alembic migration configuration; do not introduce synchronous database drivers or sync SQLAlchemy engines unless explicitly approved for a narrow exception.
- Python code, SQLAlchemy models, and Pydantic schema fields use `snake_case` internally.
- Public API JSON exchanged with the frontend uses `camelCase`. New request/response schemas must translate frontend `camelCase` payloads to Python `snake_case`, and serialize Python `snake_case` fields back to frontend `camelCase`.
- Do not create `backend/src/ai/` or store AI prompt text in the repo for now.
- Do not hardcode secrets, credentials, API keys, or dealership-specific private data.

## Frontend Conventions

- Keep API calls out of visual components.
- Frontend TypeScript types, API payloads, and component data props use `camelCase`.
- Do not leak backend `snake_case` names into frontend-facing types unless consuming a legacy endpoint that has not been migrated yet.
- Add larger domains under `frontend/src/features/{feature_name}/` only when the feature needs local components, hooks, and API wrappers.
- Keep shared UI in `frontend/src/components/`.
- Keep route-level screens in `frontend/src/pages/`.

## Quality Checks

- Backend: `ruff check`, `ruff format --check`, `mypy`, and `pytest`.
- Frontend: `npm run build` and `npm run lint`.
