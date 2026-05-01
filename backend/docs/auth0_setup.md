# Auth0 Invite-Only Setup

This project implements invite-only user onboarding with Auth0 + FastAPI:

- No self sign-up
- Admin-only user creation
- Org-scoped membership in app DB
- Auth0 profile sync on login

## Environment Variables

Configure the following in `.env`:

- `DATABASE_URL`
- `AUTH0_DOMAIN`
- `AUTH0_AUDIENCE`
- `AUTH0_MGMT_CLIENT_ID`
- `AUTH0_MGMT_CLIENT_SECRET`
- `AUTH0_DB_CONNECTION`
- `AUTH0_ROLE_ID_ADMIN`
- `AUTH0_ROLE_ID_EDITOR`
- `AUTH0_ROLE_ID_VIEWER`
- `INTERNAL_SYNC_SECRET`

## Auth0 Dashboard Checklist

1. Disable sign-ups on your database connection.
2. Configure API RBAC and enable "Add Permissions in the Access Token".
3. Create roles: `admin`, `editor`, `viewer`.
4. Create an M2M app for Management API and grant:
   - `create:users`
   - `update:users`
   - `delete:users`
   - `create:role_members`
5. Add Post-Login Action from `config/auth0/post-login-action.js`.
6. Add Action secret:
   - `SYNC_SECRET` = same value as `INTERNAL_SYNC_SECRET` in backend `.env`.

## Endpoints Implemented

- `POST /orgs/{org_slug}/users`
  - Requires org role `admin`
  - Creates user in Auth0
  - Assigns Auth0 role
  - Sends setup email
  - Creates `users` and `org_members` rows atomically
  - Deletes Auth0 user if DB write fails

- `POST /internal/sync`
  - Requires header `x-internal-secret`
  - Updates display/profile fields only
  - Returns `404` if user row does not exist

## Migrations

- Alembic config: `alembic.ini`, `alembic/env.py`
- Initial migration: `alembic/versions/001_initial_schema.py`

Run:

```bash
cd backend
uv run alembic upgrade head
```
