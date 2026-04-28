# Backend Context

This file bridges the current backend implementation to the client requirements and internal solution documentation. It is intentionally descriptive; it does not add requirements beyond the source docs.

## Current Backend Shape

The backend is a FastAPI application under `backend/`.

Current implemented areas:

- Application entrypoint and router wiring.
- Auth0 JWT verification.
- Invite-only user creation through Auth0 Management API.
- Organization membership and role checks.
- Internal Auth0 profile sync endpoint.
- Initial database tables for users, organisations, and org members.

Current placeholder areas:

- Voice module.
- Messaging module.
- Booking module.
- Reporting module.
- Reminder, escalation, integration, and status-update packages.

## Useful Docs by Backend Work Type

For database modeling:

- Read [../client/project-requirements-spec/07-poland-dealership-operating-context.md](../client/project-requirements-spec/07-poland-dealership-operating-context.md) for fields and workflows the client context expects the platform to capture.
- Read [../internal/solution/dealership-aso-systems.md](../internal/solution/dealership-aso-systems.md) for core dealership entities.
- Read [../internal/solution/03-data-systems-architecture.md](../internal/solution/03-data-systems-architecture.md) for what should be owned locally versus integrated from DMS, CRM, and OEM systems.

For voice, messaging, booking, and reminders:

- Read [../client/project-requirements-spec/03-workflows.md](../client/project-requirements-spec/03-workflows.md) for client-facing target flows.
- Read [../internal/solution/05-communication-channel-strategy.md](../internal/solution/05-communication-channel-strategy.md) for channel and routing assumptions.
- Read [../internal/solution/04-ai-automation-map.md](../internal/solution/04-ai-automation-map.md) for automation boundaries and escalation points.

For reporting:

- Read [../internal/solution/06-owner-gm-kpi-dashboard-spec.md](../internal/solution/06-owner-gm-kpi-dashboard-spec.md) for KPI definitions and data-source expectations.
- Read [../internal/solution/01-market-reality-and-problem-space.md](../internal/solution/01-market-reality-and-problem-space.md) for the business problems behind those metrics.

For authorization and organization behavior:

- Use the current backend code as source of truth.
- Read [../client/project-requirements-spec/04-requirements-and-constraints.md](../client/project-requirements-spec/04-requirements-and-constraints.md) for role, escalation, compliance, and tone constraints.

## Implementation Notes

- Client requirements describe product intent, while internal solution docs describe the team's current implementation direction.
- The backend currently implements only the identity and invitation foundation.
- New domain modules should keep clear boundaries between local platform-owned records and external DMS/CRM/OEM data.
- AI automation should be designed with explicit escalation paths where the docs say AI cannot safely decide or act alone.
