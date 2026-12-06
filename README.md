# bookshelf

A private book catalogue and library manager for one household. The interface is in Romanian and built for phones first.

## Status

**Milestone 1 (foundation and catalogue) is done.** It includes:

- Login with the single household account, created from the command line.
- The book catalogue: add, view, edit and delete books.
- Search, every catalogue filter, sorting and pagination.
- Book covers, with a placeholder when a cover is missing.
- Age recommendations entered as years and months.
- Confirmation when a typed author name resembles an existing author.
- Loans exist only as a database model with its constraints. They drive the "currently borrowed", "ever borrowed" and "discovery" filters. Loan screens and endpoints come in Milestone 2.

See [CLAUDE.md](CLAUDE.md) for the milestone plan.

## Documentation

- [Product specification](docs/PRODUCT_SPEC.md): what the app does and for whom.
- [Technical specification](docs/TECHNICAL_SPEC.md): architecture, repository structure, security and deployment.
- [Data model](docs/DATA_MODEL.md): tables, business rules, age and search rules.
- [API specification](docs/API_SPEC.md): endpoints and their behaviour.

## Architecture

```text
browser ──HTTPS──> household reverse proxy ──> web (nginx) ──/api──> api (FastAPI) ──> db (PostgreSQL)
                                               serves the built
                                               React app
```

- `frontend/`: React, TypeScript and Vite, with TanStack Query and React Router. It is served by nginx, which also proxies `/api`, so everything runs on one origin.
- `backend/`: FastAPI, SQLAlchemy 2, Alembic and Pydantic, organised by domain (`app/core`, `app/auth`, `app/catalogue`, `app/loans`).
- Only the `web` service publishes a port. `api` and `db` are reachable only on the internal Compose networks. The database network has no outside access.

## Setup (Docker Compose)

Requirements: Docker with the Compose plugin.

1. Create the configuration and set a database password:

   ```bash
   cp .env.example .env
   ```

   Edit `.env`. At minimum, set `POSTGRES_PASSWORD` to a long random value (`openssl rand -base64 32`).

2. Build and start:

   ```bash
   docker compose up -d --build
   ```

   The API applies pending database migrations every time it starts. `docker compose ps` should show all three services as `healthy`.

3. Create the household account. The command asks for the password twice; it needs at least 10 characters:

   ```bash
   docker compose exec api python -m app.auth.cli create-user --username familia
   ```

   Running the same command again with the same username resets the password and closes every open session. Only one household account can exist.

4. Open `http://127.0.0.1:8080` (or your `BOOKSHELF_PORT`) and log in.

### Behind the household reverse proxy

By default nginx listens only on `127.0.0.1:${BOOKSHELF_PORT}`. Point the existing HTTPS reverse proxy at that address, and keep `SESSION_COOKIE_SECURE=true`.

Add the reverse proxy to `TRUSTED_PROXIES`, so that login throttling sees each visitor's real address. Use the address the proxy connects from, as nginx sees it. For a proxy on the same machine, that is the Docker network gateway:

```dotenv
TRUSTED_PROXIES=172.31.250.10,172.31.250.1
```

Without it, every visitor appears to come from the proxy and they all share one per-address limit. `X-Forwarded-For` is ignored when it comes from any address not in this list. nginx itself always has the fixed address `172.31.250.10` on the Compose `frontend` network.

Keep the reverse proxy's read timeout above `LOGIN_DELAY_MAX_SECONDS` (default 30 s). nginx is set to 90 s.

### Local testing over plain HTTP

Browsers do not send `Secure` cookies over plain `http`, except to `localhost`. To try the stack over plain HTTP on another host, set `SESSION_COOKIE_SECURE=false` in `.env`. Never use that setting in production.

### Running database migrations by hand

Migrations run on API start-up. To run them explicitly, for example before starting a new version:

```bash
docker compose run --rm api alembic upgrade head
```

### Maintenance

Expired and revoked sessions and old login attempts are removed on every successful login. To clean them up at any time (for example from a weekly cron job):

```bash
docker compose exec api python -m app.auth.cli cleanup
```

## Configuration

Every setting is documented in [`.env.example`](.env.example).

| Setting | Default | Purpose |
|---|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `bookshelf`, `bookshelf`, *(required)* | Database credentials |
| `BOOKSHELF_BIND`, `BOOKSHELF_PORT` | `127.0.0.1`, `8080` | Host address and port nginx is published on |
| `SESSION_COOKIE_NAME` | `bookshelf_session` | Session cookie name |
| `SESSION_COOKIE_SECURE` | `true` | Send the cookie over HTTPS only |
| `SESSION_TTL_DAYS` | `30` | Fixed session lifetime from login |
| `LOGIN_WINDOW_MINUTES` | `15` | Rolling window for counting failed logins |
| `LOGIN_MAX_FAILURES_PER_IP` | `5` | Failures per address before 429 |
| `LOGIN_DELAY_FREE_FAILURES` | `3` | Username failures before delays start |
| `LOGIN_DELAY_BASE_SECONDS` | `1` | First delay; doubles with each further failure |
| `LOGIN_DELAY_MAX_SECONDS` | `30` | Maximum delay per attempt |
| `TRUSTED_PROXIES` | `172.31.250.10` | Comma-separated IPs or CIDRs whose `X-Forwarded-For` is trusted |
| `API_DOCS_ENABLED` | `false` | Serve the interactive OpenAPI docs at `/api/docs` |

## Backup and restore

All data lives in PostgreSQL, in the named volume `bookshelf_db-data`. Back up with `pg_dump`; there is no need to stop the app.

### Backup

```bash
mkdir -p backups
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "backups/bookshelf-$(date +%F).dump"
```

Keep copies off the server too, for example on another disk or in cloud storage. A nightly cron job running the command above is enough for a household. To check that a backup is readable, list its contents:

```bash
docker compose exec -T db pg_restore --list < backups/bookshelf-YYYY-MM-DD.dump | head
```

### Restore

This replaces the current data with the backup.

```bash
docker compose stop api web
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < backups/bookshelf-YYYY-MM-DD.dump
docker compose start api web
```

When the API starts, it applies any migrations that are newer than the backup.

To restore onto a fresh server, follow steps 1 and 2 of the setup, run the restore commands above, and skip `create-user`: the household account is part of the backup.

**Warning:** `docker compose down -v` deletes the database volume. Use `docker compose down` (without `-v`) to stop the stack and keep the data.

## Development

### Backend

Requirements: [uv](https://docs.astral.sh/uv/) and Docker (for the test database).

```bash
cd backend
uv sync
```

The tests run against a real PostgreSQL database. Start a throwaway one on port 55432:

```bash
docker run -d --name bookshelf-testdb -e POSTGRES_USER=bookshelf -e POSTGRES_PASSWORD=bookshelf -e POSTGRES_DB=bookshelf -p 55432:5432 postgres:17-alpine
```

Then run the checks:

```bash
uv run pytest
```

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy app tests
```

The tests create and migrate a `bookshelf_test` database. To use another server, set `TEST_DATABASE_URL`.

To run the API locally against that database:

```bash
DATABASE_URL=postgresql+psycopg://bookshelf:bookshelf@localhost:55432/bookshelf SESSION_COOKIE_SECURE=false API_DOCS_ENABLED=true uv run sh -c "alembic upgrade head && uvicorn app.main:app --reload"
```

### Frontend

Requirements: Node.js 24.

```bash
cd frontend
npm ci
npm run dev
```

The Vite dev server proxies `/api` to `http://localhost:8000`.

To run the checks:

```bash
npm test
```

```bash
npm run lint && npm run typecheck
```

```bash
npm run build
```

## Known limitations (Milestone 1)

- Loans have no API or screens yet (Milestone 2). Loan rows can only be created directly in the database.
- There is no global login limit across many IP addresses. Each address is limited separately, and attempts against the username are slowed down. This is an accepted MVP limitation.
- The author filter is reached from a book's details page (tap an author's name). The API has no author list, so the filter panel has no author picker.
- Covers are shown from their external address and are not stored locally.
- There is no dashboard, discovery screen, bulk editing, import, scanner or metadata lookup yet (later milestones).
