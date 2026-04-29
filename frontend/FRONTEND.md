# Frontend Guide

## Structure

- `src/pages/` contains route-level screens.
- `src/components/` contains shared layout and reusable UI components.
- `src/hooks/` contains shared React hooks.
- `src/api/` may be added for shared typed API primitives.
- `src/features/` may be added for larger domains when a feature needs its own components, hooks, and API calls.
- `src/types/` may be added for generated or shared TypeScript types.

## API And State

- Keep API calls out of visual components.
- Prefer typed API wrappers before introducing more page logic.
- Use React Query for server state when a screen starts needing caching, refresh, mutation state, or shared server data.
- Use runtime validation, such as Zod, when consuming API shapes that are not already generated and trusted.

## Routing

Add new protected app pages under the protected layout in `src/App.tsx`. Keep login and public routes outside the protected layout.

## Checks

Use these commands from `frontend/`:

```bash
npm run build
npm run lint
```
