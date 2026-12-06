# bookshelf
A personal book catalogue and library management app, built specifically for our household.

## Status

Specification phase. No application code yet. Implementation follows the milestones in [CLAUDE.md](CLAUDE.md), starting with Milestone 1 (foundation and catalogue).

## Documentation

- [Product specification](docs/PRODUCT_SPEC.md) — what the app does and for whom.
- [Technical specification](docs/TECHNICAL_SPEC.md) — architecture, repository structure, security, deployment.
- [Data model](docs/DATA_MODEL.md) — tables, business rules, age and search rules.
- [API specification](docs/API_SPEC.md) — endpoints and behavior.

## Planned stack

React + TypeScript + Vite frontend, FastAPI + SQLAlchemy 2 + Alembic backend, PostgreSQL, deployed with Docker Compose. nginx serves the frontend and proxies `/api` to the backend, behind the household's existing HTTPS reverse proxy.

The single household account is created with a backend CLI command after the first deployment. Setup, backup and restore instructions will be added here as the milestones land.
