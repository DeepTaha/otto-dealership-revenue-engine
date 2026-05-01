# Claude Code Instructions

## Commit Messages

Never add `Co-Authored-By: Claude` or any Claude/Anthropic attribution lines to git commit messages.

## API Naming Convention

- Python backend code uses `snake_case` for variables, models, schemas, and internal service/repo interfaces.
- Frontend-facing JSON uses `camelCase` for request and response payloads.
- When writing new APIs or endpoints, translate incoming frontend `camelCase` into backend `snake_case`, and serialize backend `snake_case` back to frontend `camelCase`.
- Frontend TypeScript should use `camelCase` types and props; do not introduce new frontend-facing `snake_case` fields.

## Backend Database Convention

- Keep backend database code async-first. Use SQLAlchemy async engines/sessions and `asyncpg` URLs, including Alembic migration configuration; do not introduce synchronous database drivers or sync SQLAlchemy engines unless explicitly approved for a narrow exception.
