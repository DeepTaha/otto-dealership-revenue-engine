# Backend Guide

## Structure

- `src/routers/` contains FastAPI route handlers. Keep routers thin: dependencies, request parsing, service calls, and HTTP errors.
- `src/services/` contains business workflows and external API orchestration.
- `src/repos/` contains database access. Routers and services should not hand-write SQLAlchemy queries when a repo fits.
- `src/schemas/` contains Pydantic request and response models. Do not define API schemas inside routers.
- `src/models.py` is the current SQLAlchemy model home. Split into `src/models/` only when the model set grows enough to justify the move.
- `src/core/` contains settings and shared backend infrastructure.

## User Management Pattern

The users flow is the reference pattern:

- Router: `src/routers/users.py`
- Schemas: `src/schemas/users.py`
- Service: `src/services/users.py`
- Repos: `src/repos/users.py`

When adding a new domain, follow the same shape. Keep external API compensation logic in services, not routers.

## API Naming Convention

- Keep Python internals in `snake_case`: ORM attributes, service parameters, repo methods, and Pydantic model fields.
- Expose frontend JSON in `camelCase` for both request bodies and response bodies.
- New Pydantic schemas should accept frontend `camelCase` input and serialize responses with `camelCase` aliases.
- Do not pass `snake_case` response keys to frontend code unless maintaining an existing legacy response shape.

## AI And Prompts

Do not create `src/ai/` or store AI prompt text in this repository for now. If AI provider integration becomes necessary, keep prompt content in the external system chosen for runtime configuration and store only stable identifiers or client code here after the architecture is revisited.

## Database Conventions

- Use SQLAlchemy ORM models and Alembic migrations.
- Table and column names use plural/snake_case conventions already present in the schema.
- Foreign key columns should be indexed.
- Migrations must include a downgrade path.

## Checks

Use these commands from `backend/`:

```bash
ruff check .
ruff format --check .
mypy --config-file pyproject.toml src
pytest
```
