# Permissions & Authorization Gates

A complete map of every gate in the project. **Backend gates are real security; frontend gates only hide UI.** All file:line references are against the current `main`.

---

## TL;DR

- Authentication uses **Auth0**. Tokens carry three things the app cares about: `permissions[]` (RBAC), `roles[]` (custom claim under `AUTH0_ROLES_CLAIM`), and the `sub` (Auth0 user id).
- Backend enforces auth via FastAPI dependencies in `backend/src/deps/auth.py`. Frontend hides UI via `usePermissions()` (`hooks/usePermissions.ts`) and `useIsSuperAdmin()` (`hooks/useRoles.ts`).
- **Super admins bypass UI permission gates entirely** — `usePermissions()` exposes a `can(perm)` callback that short-circuits to `true` when the Auth0 roles claim contains `super_admin`. Backend already lets super admins through `get_org_member` and `require_super_admin`.
- Webhooks (Retell, Auth0 Action) authenticate with shared secrets / HMAC signatures, not Auth0 tokens.

---

## Gate Types In Use

| Mechanism | Where | Source of truth |
|---|---|---|
| Auth0 RBAC permission (`permissions[]` claim) | Backend `require_permission`, frontend `permissions.includes(...)` | Auth0 API + role assignments |
| Auth0 role (`roles[]` namespaced claim) | Backend `require_super_admin` / `is_super_admin`, frontend `useIsSuperAdmin()` | Auth0 dashboard |
| Org membership row (`org_members`) | Backend `get_org_member` | App database |
| Org role (`org_members.role` ∈ `admin`/`editor`/`viewer`) | Backend inline checks | App database |
| Shared secret header | `POST /internal/sync` (`x-internal-secret`) | `INTERNAL_SYNC_SECRET` env |
| HMAC signature | All `POST /voice/retell/*` (`X-Retell-Signature`) | `RETELL_API_KEY` env |

---

## The 5 Auth0 Permission Strings In Use

| Permission | What it grants |
|---|---|
| `analytics:view` | Default-land on Analytics; show Analytics nav tab; render OwnerDashboard. |
| `queue:view` | Show Queue nav tab; render EmployeeDashboard. Without it the page redirects to `/profile`. |
| `users:view` | Show User nav tab; render edit/delete affordances on members. |
| `users:invite` | Show "Invite User" button on Dashboard; render invite form on Users page. |
| `create:orgs` | Backend-only. Required to call `POST /orgs` (works for users *and* M2M tokens). |

The Auth0 API must have **RBAC** + **Add Permissions in the Access Token** enabled; otherwise the `permissions` claim is empty and gated UI fails closed.

---

## Naming Convention & Renaming Guide

### Convention

All new permissions should follow **`<resource>:<action>`** — the resource (page or domain object) first, the verb second. Example: `users:invite`, `orgs:create`, `analytics:view`.

### Current state vs. target

The Auth0 API currently holds permissions in mixed conventions. Audit:

| Current name in Auth0 | Used by code? | Convention OK? | Proposed rename |
|---|---|---|---|
| `analytics:view` | ✅ frontend | ✅ | keep |
| `users:invite` | ✅ frontend | ✅ | keep |
| `users:view` | ✅ frontend | ✅ | already renamed (was `manage:users`) |
| `create:orgs` | ✅ backend (`POST /orgs`) | ❌ | `orgs:create` |
| `create:role_members` | ❌ unused | ❌ | `roles:add_member` |
| `create:users` | ❌ unused | ❌ | `users:create` |
| `delete:users` | ❌ unused | ❌ | `users:delete` |
| `read:users` | ❌ unused | ❌ | `users:read` |
| `update:users` | ❌ unused | ❌ | `users:update` |
| `edit:data` | ❌ unused | ❌ | needs a real resource name |
| `read:data` | ❌ unused | ❌ | needs a real resource name |

### Why Auth0 doesn't have a "rename"

Permissions in Auth0 are immutable strings. To "rename" you must:

1. Add the new permission alongside the old.
2. Reassign roles to point at the new one.
3. Update the application code to check the new string.
4. Wait for stale tokens to expire.
5. Delete the old permission.

### Safe rollout checklist (per renamed permission)

1. **Auth0 dashboard** → Applications → APIs → *Otto API* → Permissions → **Add Permission** with the new `<resource>:<action>` name and a description.
2. Auth0 → User Management → Roles → for each role that holds the old permission (admin / editor / viewer / super_admin), open it → Permissions tab → **Add** the new one. Do **not** remove the old one yet.
3. Update code to check the new string. With both permissions live, both old and new tokens still work.
4. Re-deploy. Wait for cached access tokens to expire (`ACCESS_TOKEN_TTL_SECONDS` defaults to **86400s = 24h**) or force users to re-login.
5. Auth0 → Roles → remove the old permission from each role.
6. Auth0 → API → Permissions → delete the old permission entirely.

The two-phase add-then-remove avoids a window where a logged-in user holds an old token referencing a deleted permission.

### Code touch points for the in-use renames

~~For `manage:users` → `users:view`:~~ **Done** — renamed in code as of this commit. The Auth0 dashboard side (delete the old `manage:users` permission and remove from roles, after the 24h token-expiry window) is the user's remaining work.

For `create:orgs` → `orgs:create`:

- `backend/src/routers/organisations.py:92` — `require_permission("create:orgs")`

After any rename, also update the **"The 4 Auth0 Permission Strings In Use"** table at the top of this file and the **"Auth0 Permissions on the Backend"** section.

### Unused permissions

`create:role_members`, `create:users`, `delete:users`, `read:users`, `update:users`, `edit:data`, `read:data` are defined in Auth0 but never checked in code. Two options:

- **Delete them** if there's no concrete plan to use them.
- **Leave them** and only add new permissions with the right names when you actually need them in code.

Renaming them now is busywork unless you're about to wire them up.

---

## Roles

Two separate role systems coexist:

### Auth0 role (per-user, global)
- `super_admin` — name configurable via `AUTH0_SUPER_ADMIN_ROLE_NAME` env (default `super_admin`). Source of truth lives in Auth0; mirrored to `users.is_super_admin` on every authenticated request (`backend/src/deps/auth.py:64-69`).

### Org role (per-membership, stored in `org_members.role`)
- `admin` — manage users, edit org settings.
- `editor` — read access; no admin actions.
- `viewer` — read access; no admin actions.

Super admins receive a **synthetic** `OrgMember(role="super_admin")` from `get_org_member` (`backend/src/deps/auth.py:198-204`) so they bypass real membership while keeping the same dependency shape.

---

## Backend Gates (real security)

### Auth-required, app routes

| Endpoint | Gate | Plain meaning |
|---|---|---|
| `GET /organisations` (`routers/organisations.py:80`) | `require_super_admin` | Super admin only. Lists every org regardless of membership/active status. |
| `POST /orgs` (`routers/organisations.py:92`) | `require_permission("create:orgs")` | Caller's token must carry `create:orgs`. Works for users *and* M2M. |
| `GET /orgs` (`routers/organisations.py:121`) | `get_principal` | Any authenticated principal. Users see their orgs (with role); M2M sees all active orgs. |
| `GET /orgs/current` (`routers/organisations.py:155-156`) | `get_org_member` | Any role works. Super admins auto-allowed. |
| `PATCH /orgs/current` (`routers/organisations.py:166-173`) | `get_org_member` + `member.role in ("admin","super_admin")` | Org admin or super admin. |
| `POST /users` — invite (`routers/users.py:226-234`) | `get_org_member` + `member.role in ("admin","super_admin")` | Admin/super-admin only. |
| `GET /users` (`routers/users.py:325`) | `get_org_member` | Any role works. ⚠ Editors/viewers can list members. |
| `PUT /users/{id}` — profile (`routers/users.py:344-352`) | `get_org_member` + `member.role in ("admin","super_admin")` | Admin/super-admin only. |
| `PATCH /users/{id}` — role/email/etc (`routers/users.py:395-403`) | `get_org_member` + `member.role in ("admin","super_admin")` | Admin/super-admin only. |
| `DELETE /users/{id}` (`routers/users.py:509-517`) | `get_org_member` + `member.role in ("admin","super_admin")` | Admin/super-admin only. |
| `POST /auth/switch-org` (`routers/auth.py:40-51`) | `get_current_user` + super-admin bypass on membership | Super admins skip membership; everyone else must be a member of the target org. |
| `GET /queue` (`routers/queue.py:35-36`) | `get_org_member` + `get_current_user` | Any org member. |
| `GET /queue/{id}` (`routers/queue.py:55`) | `get_org_member` | Any org member. |
| `PATCH /queue/{id}` (`routers/queue.py:71`) | `get_org_member` | Any org member. |
| Every authenticated endpoint | `get_current_user` / `get_principal` | Valid Auth0 token + user must be active (not disabled). |

### Webhooks / system endpoints

| Endpoint | Gate | Plain meaning |
|---|---|---|
| `POST /internal/sync` (`routers/internal.py:25-35`) | `x-internal-secret` header == `INTERNAL_SYNC_SECRET` | Auth0 Post-Login Action calls this; rejects 401 on mismatch. |
| `POST /voice/retell/inbound` (`voice/retell.py:99`) | Retell HMAC signature via `_validated_body` (`voice/retell.py:41-65`) | Webhook signed with `RETELL_API_KEY`; tolerance `RETELL_SIGNATURE_TOLERANCE_SECONDS`. |
| `POST /voice/retell/events` (`voice/retell.py:136`) | Retell HMAC signature | Same. |
| `POST /voice/retell/functions/verify-vehicle-identity` (`voice/retell.py:187`) | Retell HMAC signature | Same. |
| `POST /voice/retell/functions/search-service-slots` (`voice/retell.py:196`) | Retell HMAC signature | Same. |
| `POST /voice/retell/functions/book-service-appointment` (`voice/retell.py:205`) | Retell HMAC signature | Same. |
| `POST /voice/retell/functions/appointment-update` (`voice/retell.py:214`) | Retell HMAC signature | Same. |

### Unauthenticated endpoints

| Endpoint | Notes |
|---|---|
| `GET /` | App banner / version info. |
| `GET /voice/health`, `GET /messaging/health`, `GET /booking/health`, `GET /reporting/health` | Liveness probes — no auth. |
| `GET /docs`, `GET /openapi.json` | FastAPI Swagger — no auth. |

### Invariants enforced inline (in `routers/users.py`)
- **Last-admin protection** (`users.py:444`, `users.py:530`): cannot demote or delete the only remaining `admin` of an org.
- **Self-role-change block** (`users.py:438`): you cannot change your own role.

### Dead code
- `require_org_role(...)` (`backend/src/deps/auth.py:230`) is defined but no longer used by any router after PR #13 (`fix/super-admin-org`). If reused, it will reject super admins because their synthetic role string `super_admin` won't match `("admin","editor","viewer")`.

---

## Auth0 Permissions on the Backend

Despite three of the four permission strings being checked in the frontend, **only `create:orgs` is ever enforced on the backend**. Every other admin action is gated by org-role string comparison instead. This is intentional: super admins and org admins are the source of truth for "can manage this org", and the backend trusts the org-role rather than mirroring it into Auth0 RBAC.

### `require_permission` mechanics (`backend/src/deps/auth.py:128-140`)

```python
def require_permission(permission: str):
    async def guard(payload: TokenPayload = Depends(get_token_payload)) -> TokenPayload:
        granted = set(payload.permissions or []) | set(payload.scopes)
        if permission not in granted:
            raise HTTPException(403, "Insufficient permissions")
        return payload
    return guard
```

- Reads the `permissions[]` claim from the access token (Auth0 RBAC, attached to the user's role assignments) **or** the OAuth `scope` claim (space-delimited; how M2M tokens declare their grants).
- Either source is sufficient. This is what lets the same endpoint accept user tokens *and* M2M tokens cleanly.
- `TokenPayload.permissions` is parsed in `backend/src/auth/jwt.py:40, 247`. `TokenPayload.scopes` is derived from the `scope` string in `auth/jwt.py:47-49`.
- Does **not** consult `users.is_super_admin` — a super admin without `create:orgs` in their token would still be rejected. (In practice the `super_admin` Auth0 role should be configured to include `create:orgs`.)

### Where it's used

| Endpoint | Required permission | Notes |
|---|---|---|
| `POST /orgs` (`routers/organisations.py:92`) | `create:orgs` | The only `require_permission(...)` call site in the entire backend. |

### What is **not** checked on the backend (intentionally)

| Frontend permission | Backend equivalent | Backend check |
|---|---|---|
| `analytics:view` | none | No analytics endpoint exists yet on the backend; UI gate is purely cosmetic for now. |
| `users:view` | none | `POST /users`, `PUT/PATCH/DELETE /users/{id}` instead check `member.role in ("admin","super_admin")`. |
| `users:invite` | none | `POST /users` is the invite endpoint; same admin role check as above. |

So a user can carry `users:view` in their Auth0 token and still be 403'd by the backend if they aren't an org admin/super admin — and conversely, an org admin without `users:view` will be allowed by the backend but won't see the UI affordances. The two systems are independent.

### M2M (machine-to-machine) callers

`get_principal` returns a `ServiceIdentity` (not a `User`) for M2M tokens (`deps/auth.py:51-56`). M2M tokens:
- Cannot use any endpoint that depends on `get_current_user` (rejected with 401).
- Cannot use any org-scoped endpoint (`get_org_member` requires `get_current_user`).
- **Can** call `POST /orgs` if their OAuth `scope` includes `create:orgs`.
- **Can** call `GET /orgs` (returns all active orgs, no per-row role).

---

## Frontend Gates (UI visibility only)

| Component / route | Gate | Effect |
|---|---|---|
| Default landing (`App.tsx:25`) | `analytics:view`, `queue:view` | `analytics:view` → `/analytics`; else `queue:view` → `/queue`; else → `/profile`. |
| Navbar — Analytics tab (`Navbar.tsx:14`) | `analytics:view` | Tab visible only with permission. |
| Navbar — Queue tab (`Navbar.tsx:15`) | `queue:view` | Tab visible only with permission. |
| `EmployeeDashboard.tsx` (the queue page itself) | `queue:view` | Page redirects to `/profile` if missing. |
| Navbar — User tab (`Navbar.tsx:16`) | `users:view` | Tab visible only with permission. |
| `OwnerDashboard.tsx:8-13` (the page itself) | `analytics:view` | Page blocks render without permission. |
| Dashboard — Invite button (`Dashboard.tsx:46`) | `users:invite` | Hidden without permission. |
| Dashboard — member edit/delete icons (`Dashboard.tsx:47`) | `users:view` | Hidden without permission. |
| Users page — invite form (`Users.tsx:19`) | `users:invite` | Hidden without permission. |
| MemberDetail — save/delete buttons (`MemberDetail.tsx:64`) | `users:view` | Hidden without permission. |
| Header — OrganisationSwitcher (`OrganisationSwitcher.tsx:20-54`) | `useIsSuperAdmin()` | Org dropdown only renders for super admins. |

`usePermissions()` decodes the access token's `permissions` claim. `useIsSuperAdmin()` reads the namespaced roles claim and checks for the literal string `'super_admin'`.

---

## Super-Admin Bypass (frontend)

`usePermissions()` (`frontend/src/hooks/usePermissions.ts`) returns a `can(perm)` callback alongside the raw `permissions` array. Every UI gate in the app calls `can('foo')` instead of `permissions.includes('foo')`. The bypass lives in one line:

```ts
can: (perm: string) => isSuperAdmin || state.permissions.includes(perm)
```

Effect: super admins short-circuit to `true` for every permission check; non-super-admins fall through to the actual token claim. The `permissions` array is no longer mutated, so it always reflects the real Auth0 token contents.

**Source of truth is Auth0.** `isSuperAdmin` is computed by `useIsSuperAdmin()` (`hooks/useRoles.ts`), which reads `user[ROLES_CLAIM]` from the Auth0 SDK's user object — the array is populated by the Auth0 Post-Login Action, which writes the user's role assignments into the token under a namespaced custom claim. Removing `super_admin` from the user in the Auth0 dashboard drops the bypass on the next token refresh.

**Maintenance**: no list to keep in sync. Adding a new permission gate anywhere just needs `can('new:perm')`.

---

## End-to-End: Super-Admin Flow

1. User logs in → Auth0 issues a token containing `roles: ["super_admin", ...]` under `AUTH0_ROLES_CLAIM` (default `http://localhost:5173/roles`).
2. First API call → backend `get_principal` flips `users.is_super_admin = true`.
3. Frontend: `useIsSuperAdmin()` reads the same claim → `OrganisationSwitcher` renders, `usePermissions()` injects `ALL_PERMISSIONS`, every nav tab and admin affordance becomes visible.
4. User picks an org → `POST /auth/switch-org` (membership check skipped for super admins) sets the `org_id` cookie.
5. Subsequent org-scoped API calls → `get_org_member` returns a synthetic `OrgMember(role="super_admin")` → handlers that allow `("admin","super_admin")` accept the request.

---

## End-to-End: Webhook Flow

1. Auth0 Post-Login Action (`backend/config/auth0/post-login-action.js`) fires after each successful login.
2. Action POSTs to `/internal/sync` with `x-internal-secret: <SYNC_SECRET>` and the user's `sub`/`email`/`name`/`picture`.
3. Backend matches the header against `INTERNAL_SYNC_SECRET` and updates the user row's profile + `last_synced_at`. Returns `{"status":"ok"}` or 401.
4. The Action is best-effort; it never blocks login on failure.

For Retell:
1. Retell signs every webhook body with `RETELL_API_KEY` and includes `X-Retell-Signature`.
2. `_validated_body` re-computes the signature server-side (rejecting if drift exceeds `RETELL_SIGNATURE_TOLERANCE_SECONDS`) before parsing the payload.
3. Verified payloads are dispatched to `RetellService` for processing.

---

## Mismatches & Footguns

1. **Frontend `users:view` ≠ backend admin check.** Tab visibility uses the Auth0 permission; backend write endpoints check `member.role`. An org admin who lacks `users:view` could call the API but not see the tab — and vice versa. (Super admins are unaffected — they bypass frontend permission gates entirely.)
2. **`GET /users` is org-member-gated only.** Editors/viewers can call it directly and list members even though the UI hides the User tab.
3. **Frontend gates hide, never enforce.** Any token holder can call the API directly. Always re-validate on the backend.
4. **Hardcoded frontend strings** (`useRoles.ts:4, 12`): `ROLES_CLAIM` is `'http://localhost:5173/roles'` and the role name `'super_admin'` is a string literal — neither reads from `VITE_*` env vars (even though `VITE_AUTH0_ROLES_CLAIM` exists). Production deploy will silently mismatch if either changes.
5. **Roles-injection Auth0 Action not in repo** — only the profile-sync Action is checked in (`backend/config/auth0/post-login-action.js`). Onboarding requires manual Auth0 dashboard setup to deploy a second Action that emits the `roles[]` claim.
6. **`AUTH0_ROLE_SUPER_ADMIN`** (rol_xxx ID) is declared in `core/settings.py` but never read.
7. **Inline role checks duplicated** across 5+ handlers (`if member.role not in ("admin", "super_admin")`). Easy to forget on the next admin endpoint — consider extracting a `require_admin` dependency.
8. **`require_org_role` is dead code.** Re-using it in a new router would silently regress the super-admin bypass.

---

## File Reference

| File | Role |
|---|---|
| `backend/src/deps/auth.py` | All auth dependencies (`get_principal`, `get_current_user`, `get_org_member`, `require_super_admin`, `require_permission`, `require_org_role`). |
| `backend/src/core/settings.py` | All Auth0 + secret env vars. |
| `backend/src/routers/organisations.py` | Org CRUD; super-admin and `create:orgs` gates. |
| `backend/src/routers/users.py` | User invite/update/delete; admin gates + last-admin invariants. |
| `backend/src/routers/queue.py` | Queue read/update; org-member gate. |
| `backend/src/routers/auth.py` | `/auth/switch-org`. |
| `backend/src/routers/internal.py` | `/internal/sync` shared-secret webhook. |
| `backend/src/voice/retell.py` | Retell HMAC-signed webhooks. |
| `backend/config/auth0/post-login-action.js` | Profile-sync Auth0 Action (the roles-injection Action is **not** in repo). |
| `frontend/src/hooks/usePermissions.ts` | Reads `permissions[]` from access token; super-admin bypass injection. |
| `frontend/src/hooks/useRoles.ts` | Reads `roles[]` from ID token; `useIsSuperAdmin()`. |
| `frontend/src/components/Navbar.tsx` | Nav tab gating. |
| `frontend/src/components/OrganisationSwitcher.tsx` | Super-admin-only org switcher. |
| `frontend/src/pages/Dashboard.tsx`, `Users.tsx`, `MemberDetail.tsx`, `OwnerDashboard.tsx`, `App.tsx` | UI permission gates. |
