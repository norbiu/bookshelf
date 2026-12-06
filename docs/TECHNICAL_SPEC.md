# Technical Specification

## 1. Architecture

Use a modular monolith.

Components:
- React + TypeScript + Vite PWA.
- FastAPI backend.
- PostgreSQL database.
- Persistent file storage for uploaded documents.
- Optional background worker for imports and external availability checks.

The frontend communicates only with the backend.

The frontend and API share one origin: an nginx container serves the built frontend and proxies `/api` to FastAPI. The household's existing reverse proxy forwards to nginx only.

External metadata providers are accessed through backend adapters.

## 2. Repository structure

The backend is organized by domain. Each domain package owns its models, schemas, service logic, and router.

```text
/
├── frontend/
│   ├── src/
│   │   ├── api/          typed API client and TanStack Query hooks
│   │   ├── components/   shared UI components
│   │   ├── features/     feature modules (auth, catalogue, books, …)
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── i18n/         Romanian strings and language-code labels
│   ├── nginx.conf
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── core/         config, database, security helpers, errors, pagination, text normalization
│   │   ├── auth/         household user, sessions, CSRF, login throttling, CLI
│   │   ├── catalogue/    books and authors
│   │   ├── loans/
│   │   ├── discovery/
│   │   ├── metadata/     provider adapters (later milestone)
│   │   ├── imports/      (later milestone)
│   │   └── main.py
│   │   # each domain: models.py, schemas.py, service.py, router.py
│   ├── migrations/
│   └── tests/
├── docs/
├── docker-compose.yml
├── .env.example
├── README.md
└── CLAUDE.md
```

Domain packages for later milestones are created when that milestone starts, not as empty placeholders.

## 3. Frontend

Use:
- React.
- TypeScript.
- Vite.
- TanStack Query.
- React Router.
- PWA manifest and service worker.

The application must support installation on mobile devices.

Camera access requires HTTPS or localhost.

Use `@zxing/browser` as the reliable scanning implementation. Native BarcodeDetector may be used as an optimization when available.

All interface text must be Romanian.

Romanian strings live in a plain TypeScript dictionary under `src/i18n/`; no i18n library is required for a single language.

Age inputs are entered as years and months and converted to months before sending to the API.

Book covers are loaded from the external `cover_url`. When a cover is missing or fails to load, show a placeholder.

## 4. Backend

Use FastAPI with:
- SQLAlchemy 2.
- Alembic.
- Pydantic.
- PostgreSQL.

Organize code by domain rather than creating a large collection of generic utility modules or a layered `models/`, `schemas/`, `services/` split.

Domains:
- Authentication.
- Catalogue (books and authors).
- Loans.
- Discovery.
- Metadata.
- Imports.
- Library integration.

### Text normalization and search

Search and author matching use one backend function, `normalize_text`, defined in the data model. It ignores diacritics and treats comma-below and cedilla variants of ș and ț as the same letter.

Normalized values are stored in derived columns (`books.search_text`, `authors.normalized_name`) maintained by the backend. The database does not use the `unaccent` extension, so normalization rules are defined and tested in one place.

### Age rules

The effective age range, the missing-age definition, and the overlap filter with open-ended ranges are defined in the data model. They are implemented once in the backend; the frontend displays the values the API returns and does not recompute them.

### Household account creation

The household user is created or its password reset with a backend CLI command (for example `python -m app.auth.cli create-user`), run inside the API container. There is no registration endpoint or screen.

## 5. Metadata providers

Implement a provider interface.

Initial providers:
- Open Library.
- Google Books.
- Manual entry.

Publisher websites or trusted sources should be used for age recommendations.

Do not assume metadata providers reliably expose age recommendations.

Store source name and URL for publisher age recommendations.

If no reliable recommendation is available, leave the values empty.

## 6. ISBN handling

Support ISBN-10 and ISBN-13, hyphenated or not, in every workflow: search, lookup, scanning, creation, editing, and import.

Normalize valid ISBNs to ISBN-13 for matching and storage, using one backend function (rules in the data model, section 10).

Validate checksums. Reject invalid ISBNs with a clear Romanian validation error; in imports, flag the entry `invalid_isbn` for review instead of discarding it.

Check existing records before creating new books.

Do not assume that two different editions are the same book solely because their titles match.

## 7. Imports

Use PyMuPDF for PDF text extraction.

Support DOCX, CSV, XLSX, and plain text.

For scanned PDFs, provide an OCR fallback.

Extraction and matching should be separate stages.

Store original uploaded documents.

Use a review interface for uncertain matches.

Never silently merge ambiguous records. This includes authors: an extracted author whose normalized name matches an existing author with a different display name is flagged `author_collision` for review.

Do not overwrite existing metadata with missing or lower-quality extracted values.

## 8. Background processing

Keep initial processing simple.

A background worker may handle:
- Large imports.
- OCR.
- Metadata enrichment.
- Scheduled library availability checks.

Do not add Redis or Celery until actual workload requires them.

## 9. Security

Use one shared household account.

Requirements:
- Secure password hashing with Argon2id.
- Secure HTTP-only session cookies.
- CSRF protection when cookie authentication is used.
- Login throttling.
- Server-side validation.
- File type and size restrictions.
- Secrets in environment variables.
- No public unauthenticated access.

Do not expose database or upload storage directly to the internet.

### Sessions

Sessions are stored in PostgreSQL (see data model). No Redis.

- Session tokens are generated with a cryptographically secure random source (Python `secrets`), at least 256 bits.
- Only the SHA-256 hash of the token is stored. The raw token exists only in the cookie.
- A new session is created on every successful login (rotation). A previous session presented with the login request is revoked.
- Sessions expire after `SESSION_TTL_DAYS` (default 30), a fixed lifetime from login. Activity never extends a session; there is no inactivity timeout. Expired sessions are rejected.
- Logout revokes the session in the database, so a replayed cookie is rejected.
- Expired and revoked sessions are removed by periodic cleanup.

### CSRF

Each session has its own random CSRF token. Only its hash is stored. The token is returned by login and `/auth/me`, and must be sent in the `X-CSRF-Token` header on state-changing requests. Comparison is constant-time.

### Login throttling

Throttling is database-backed, using the login attempts table. No Redis or in-memory counters, so state survives restarts. There is no per-username lockout and no permanent account lockout: a hard username limit would let anyone who knows the username deny the household access.

Settings (all configurable):

| Setting | Default | Meaning |
|---|---|---|
| `LOGIN_WINDOW_MINUTES` | 15 | Rolling window for counting failures |
| `LOGIN_MAX_FAILURES_PER_IP` | 5 | Failures per IP before the IP is refused |
| `LOGIN_DELAY_FREE_FAILURES` | 3 | Username failures allowed before delays start |
| `LOGIN_DELAY_BASE_SECONDS` | 1 | First delay once delays start |
| `LOGIN_DELAY_MAX_SECONDS` | 30 | Maximum delay per attempt |

Counting: a failure counts when it is within the last `LOGIN_WINDOW_MINUTES` and after the most recent successful login for the same key (IP or username). A successful login therefore resets the counters for its username and its client IP, without deleting history.

Each login request is handled in this order:

1. **Per-IP limit.** If the client IP has reached `LOGIN_MAX_FAILURES_PER_IP` counted failures, return 429 with `Retry-After` (seconds until the oldest counted failure leaves the window). The password is not checked and the request is not recorded.
2. **Per-username progressive delay.** With `n` counted failures for the submitted username:

   ```text
   delay = 0                                                        if n < LOGIN_DELAY_FREE_FAILURES
   delay = min(LOGIN_DELAY_BASE_SECONDS * 2^(n - LOGIN_DELAY_FREE_FAILURES),
               LOGIN_DELAY_MAX_SECONDS)                             otherwise
   ```

   With the defaults: no delay for the first 3 failures, then 1, 2, 4, 8, 16, and 30 seconds (the maximum) for each further attempt.
   The server waits for the delay before verifying the password. The wait is asynchronous and holds no database connection or transaction, so other requests are not blocked.
3. **Verify the password** (Argon2id) and record the attempt (`succeeded` true or false).
4. Respond with success or a generic 401.

Properties:
- The delay depends only on earlier failures, not on the current password, so it applies equally to correct and wrong passwords and reveals nothing.
- A correct password always succeeds after at most `LOGIN_DELAY_MAX_SECONDS`, so a guesser cannot lock out the household.
- The username delay applies to the submitted username whether or not it exists, so responses do not reveal valid usernames.
- `LOGIN_DELAY_MAX_SECONDS` must stay below the proxy read timeouts (nginx and the existing reverse proxy), or delayed logins would time out.
- The client IP is taken from `X-Forwarded-For` only when the request comes from a configured trusted proxy (`TRUSTED_PROXIES`); otherwise the direct peer address is used.
- Old attempt rows are removed by periodic cleanup.

**Known MVP limitation:** distributed attempts from many IP addresses are not rate-limited globally. Each IP is limited separately, and each attempt against the username is slowed by the progressive delay, but parallel attempts from different addresses are not queued or capped in total. This is accepted for the initial release; no additional infrastructure (Redis, external rate limiter, WAF) is added to address it.

### Book deletion

A book with an active loan can never be deleted; the request is rejected even with `confirm_delete_history=true`. A book with only returned loans is deleted only when the request explicitly supplies `confirm_delete_history=true`. The backend checks this; the frontend confirmation dialog is not a substitute.

### Loan integrity

Loan rules (one active loan per book, due and return dates not before the borrowed date, borrowed and return dates not in the future, return only once unless undone) are validated in the loans service and backed by database constraints where practical: a partial unique index for the active loan and check constraints for dates. Database constraint violations are mapped to the same API errors as the application checks.

The undo-return action clears `returned_at` on the existing loan after checking, in the same transaction, that the book has no other active loan. It has no time limit and writes no audit record in the initial release. The frontend requires explicit confirmation before calling it.

Milestone split: the loans model, its relationship to books, and the database constraints (partial unique index, date check constraints) are built in Milestone 1. The loans service with its application-level validation, the loan endpoints including return and undo-return, and the loan UI are built in Milestone 2.

"Today" for the borrowed-date and return-date checks is the current date in `Europe/Bucharest`, computed from the timezone-aware current time with Python's `zoneinfo`. It does not depend on the server's or container's own time zone. The API container must include the IANA time zone database (system `tzdata` or the `tzdata` Python package).

### Sorting

Catalogue sorting by title, date added, and author (ascending or descending) uses the deterministic tie-breakers defined in the data model, ending with `id`, so offset pagination is stable. Supporting indexes cover the sort keys.

## 10. Deployment

Deploy using Docker Compose on the household server.

Services:
- Frontend: nginx serving the built frontend and proxying `/api` to FastAPI.
- FastAPI.
- PostgreSQL.
- Optional worker.

Only the nginx service publishes a port. FastAPI and PostgreSQL are reachable only on the internal Compose network.

Use persistent volumes for database and uploaded files.

Provide:
- `.env.example`.
- Health checks.
- Restart policies.
- Database migration command.
- Household user creation command.
- Backup instructions.
- Restore instructions.

Use the existing reverse proxy and HTTPS setup. The existing reverse proxy forwards to the nginx service, and must be listed in `TRUSTED_PROXIES` (together with the nginx container) for correct client IPs in login throttling.

## 11. Optional AI

AI is optional and must never be required for core functionality.

Potential uses:
- Extracting difficult PDF layouts.
- Suggesting duplicate matches.
- Natural-language search.
- Recommendation assistance.

AI-generated metadata must be treated as unverified until supported by a reliable source or confirmed by the user.

Do not invent age recommendations.

## 12. Bihor library integration

The Bihor public library appears to use a Liberty OPAC catalogue.

Do not assume a public API exists.

Investigate:
1. Public search behavior.
2. Available integration methods.
3. Terms of use.
4. Whether the library provides an approved API.

If an approved integration is possible, implement a provider adapter.

Keep library availability separate from household loan records.

An OPAC bibliographic record does not prove that a copy is currently available.

## 13. Testing

Backend:
- Unit tests for business rules.
- API tests.
- Database integration tests.
- Import parsing tests.
- ISBN normalization tests: ISBN-10 and ISBN-13, hyphenated and not, lowercase `x`, ISBN-10 to ISBN-13 conversion, invalid checksums, invalid prefixes; the same rules applied in search, creation, editing, and lookup.
- Text normalization and search tests: diacritics ignored (for example "Povesti" finds "Povești"); comma-below and cedilla forms of ș/Ș and ț/Ț match each other in both directions; author matching, collision detection, and explicit creation of a separate author with an identical name.
- Sorting tests: each sort key in both directions, books without authors, ties resolved deterministically, and stable pagination across pages.
- Loan rule tests (database model in Milestone 1): duplicate active loan rejected by the database; due and return dates before the borrowed date rejected. Milestone 2 adds: borrowed or return date after today in `Europe/Bucharest` rejected, including around midnight when UTC and Bucharest dates differ; undo return restores the same loan; undo return rejected when another loan is active or the loan is not returned.
- Effective age range tests: custom pair used as a unit, open-ended pairs, missing-age definition.
- Age filter tests: overlap semantics, inclusive bounds, open-ended book ranges, open-ended filter ranges, exclusion of books with missing ranges.
- Authentication tests: session rotation on login, 30-day expiry not extended by activity, logout invalidation, CSRF enforcement, per-IP limit with `Retry-After` ending after the rolling window, progressive per-username delays capped at the maximum, delay applied equally to correct and wrong passwords, correct password accepted despite repeated failures by others, counters reset after a successful login. Tests use an injectable clock and sleep function so they run without real waiting.
- Book deletion tests: rejection with an active loan even when confirmed, rejection with returned loans unless confirmed, acceptance with `confirm_delete_history=true`, invalid values rejected.

Frontend:
- Component tests.
- Catalogue filter tests.
- Bulk editing tests.
- Import review tests.
- Scanner behavior tests with mocked camera input.

End-to-end:
- Add book.
- Scan ISBN.
- Mark owned.
- Borrow and return.
- Import and reconcile.
- Bulk edit age ranges.
- Filter missing age recommendations.
