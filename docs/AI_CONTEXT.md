# AI Context Guide

Use this file as the first stop for context gathering. Load only the docs needed for the task.

## Provenance Rules

- `client/project-requirements-spec/` contains client/project requirement material. Treat it as product intent and source-of-need.
- `internal/solution/` contains the team's interpretation of those requirements into solution, implementation, integration, and dashboard direction. Treat it as more implementation-oriented than the raw client requirements.
- `internal/prototypes/` contains team-created design prototypes. Treat these as visual/design references, not production-ready frontend code.
- `architecture/technical-architecture-v2.pdf` is an abstract technical architecture diagram/reference. Use it for orientation, then validate details against code and solution docs.

## Current Product Snapshot

Otto Revenue Engine is an AI communication platform for automotive dealerships in Poland. It is intended to capture missed revenue across service and sales by handling inbound calls, SMS/chat, booking, reminders, status updates, human escalation, lead capture, and KPI reporting.

The current codebase has:

- A FastAPI backend with module placeholders for voice, messaging, booking, and reporting.
- Implemented Auth0 invite-only user management, organization membership, and internal profile sync.
- A React/Vite frontend with Auth0 login, protected dashboard shell, and user invitation UI.
- No implemented conversation, booking, reminder, lead, repair-order, or KPI event domain model yet.

## Task-Based Reading Map

For product intent or scope:

- Start with [client/project-requirements-spec/01-product-vision.md](client/project-requirements-spec/01-product-vision.md).
- Then read [client/project-requirements-spec/06-feature-backlog-service-and-sales.md](client/project-requirements-spec/06-feature-backlog-service-and-sales.md).

For user roles, permissions, and workflow UX:

- Read [client/project-requirements-spec/02-personas-and-jobs-to-be-done.md](client/project-requirements-spec/02-personas-and-jobs-to-be-done.md).
- Read [client/project-requirements-spec/03-workflows.md](client/project-requirements-spec/03-workflows.md).
- Then use [internal/solution/02-dealership-operations-task-map.md](internal/solution/02-dealership-operations-task-map.md) for implementation-oriented actor/task mapping.

For backend domain modeling:

- Read [client/project-requirements-spec/07-poland-dealership-operating-context.md](client/project-requirements-spec/07-poland-dealership-operating-context.md).
- Read [internal/solution/dealership-aso-systems.md](internal/solution/dealership-aso-systems.md).
- Read [internal/solution/03-data-systems-architecture.md](internal/solution/03-data-systems-architecture.md).

For AI automation, escalation, and safety boundaries:

- Read [client/project-requirements-spec/04-requirements-and-constraints.md](client/project-requirements-spec/04-requirements-and-constraints.md).
- Read [internal/solution/04-ai-automation-map.md](internal/solution/04-ai-automation-map.md).

For voice, SMS, chat, missed-call recovery, and routing:

- Read [client/project-requirements-spec/03-workflows.md](client/project-requirements-spec/03-workflows.md).
- Read [internal/solution/05-communication-channel-strategy.md](internal/solution/05-communication-channel-strategy.md).

For dashboard, reporting, KPI, and frontend visual direction:

- Read [internal/solution/06-owner-gm-kpi-dashboard-spec.md](internal/solution/06-owner-gm-kpi-dashboard-spec.md).
- Read [internal/solution/01-market-reality-and-problem-space.md](internal/solution/01-market-reality-and-problem-space.md).
- Review [internal/prototypes/README.md](internal/prototypes/README.md) and then open the relevant prototype HTML file.

For Auth0, organization, and current backend implementation context:

- Read [backend/backend-context.md](backend/backend-context.md).
- Then inspect the live backend code before changing behavior.

## Context Hygiene

- Treat these docs as product, solution, and design intent, not proof that the corresponding code already exists.
- Prefer the current codebase as the source of truth for implemented behavior.
- When client requirements and internal solution docs differ, preserve the client requirement as the "why" and use the internal solution as the current "how" unless the task says otherwise.
- When docs conflict with code, preserve code behavior unless the task explicitly asks to implement the documented direction.
