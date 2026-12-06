# API Specification

Base path: `/api`

Use JSON request and response bodies unless uploading files.

All endpoints require authentication except the login endpoint.

The frontend and API are served from the same origin (nginx serves the frontend and proxies `/api` to FastAPI), so no CORS configuration is required.

## Authentication

- POST `/auth/login`
- POST `/auth/logout`
- GET `/auth/me`

One shared household account. It is created with a backend CLI command; there is no registration endpoint.

### Session cookie

- Name configurable; default `bookshelf_session`.
- Attributes: `HttpOnly`, `Secure` (configurable off only for local development), `SameSite=Lax`, `Path=/`.
- Value: a cryptographically random token (at least 256 bits). The server stores only its SHA-256 hash.
- Expiry: fixed lifetime from login, `SESSION_TTL_DAYS` (default 30). The cookie `Max-Age` matches. Activity does not extend a session; there is no inactivity timeout. Expired sessions are rejected with 401.

### POST `/auth/login`

Request: `{ "username": string, "password": string }`.

On success:
- Always creates a new session (rotation). If the request carried an existing session cookie, that session is revoked.
- Sets the session cookie.
- Returns `{ "user": { "username": string }, "csrf_token": string }`.

On failure: 401 with a generic Romanian error that does not reveal whether the username exists.

Throttling: database-backed (see technical spec). There is no username lockout and no permanent account lockout.

- **Per IP address:** at most 5 failed attempts within a rolling 15-minute window (configurable). When exceeded, returns 429 with error code `rate_limited`, a `Retry-After` header (seconds until the limit is no longer exceeded), and a Romanian error. These requests do not check the password and are not counted as failures.
- **Per username:** repeated failures add a progressive delay before the password is checked, up to a configurable maximum. The response is the normal success or 401, only slower. The delay applies to every attempt for that username, including correct ones, so it does not reveal whether the password was right. A correct password is always accepted after at most the maximum delay, so nobody can lock the household out by guessing.
- A successful login resets the failure counters for that username and for the client IP.

The login endpoint does not require a CSRF token.

### POST `/auth/logout`

Revokes the current session in the database and clears the cookie. Returns 204. A revoked session is rejected on any later request, even if the cookie is replayed.

### GET `/auth/me`

Returns `{ "user": { "username": string }, "csrf_token": string }` for a valid session, otherwise 401. The frontend uses this to restore the CSRF token after a page reload.

### CSRF

Every state-changing request (`POST`, `PATCH`, `PUT`, `DELETE`) except login must send the session's CSRF token in the `X-CSRF-Token` header. The server compares its hash to the session's `csrf_token_hash` in constant time. A missing or wrong token returns 403.

## Catalogue

- GET `/books`
- POST `/books`
- GET `/books/{id}`
- PATCH `/books/{id}`
- DELETE `/books/{id}`

### Book responses

Every book response includes, in addition to stored fields:
- `authors`: ordered list of `{ id, name }`, using the original display names.
- `effective_age_min_months`, `effective_age_max_months`, and `effective_age_source` (`custom`, `publisher`, or `null`), calculated as defined in the data model.
- `currently_borrowed` and `ever_borrowed` booleans.
- `discovery_eligible` boolean.

`search_text` and normalized author names are internal and not returned.

### Authors in POST and PATCH `/books`

`authors` is an ordered list. Each item is exactly one of:
- `{ "id": UUID }` — link an existing author.
- `{ "name": string }` — resolve by name as defined in the data model: reuse exactly one identical name; otherwise collision or new author.
- `{ "name": string, "create_new": true }` — always create a separate author record, even if an author with the same or a similar name exists. Used for two different authors who share a name.

If a `{ "name" }` item has a collision (an existing author with the same normalized name but a different display name, or several matching authors), the request is rejected with 409, error code `author_name_collision`, and details listing the submitted name and the candidate authors `{ id, name }`, with the proposed default first. Nothing is saved. The client resends with an `id` or `create_new: true`.

In PATCH, sending `authors` replaces the book's author list; omitting it leaves authors unchanged.

### Validation

- `title` must be non-empty after trimming.
- The ISBN field (`isbn`) accepts ISBN-10 or ISBN-13, with or without hyphens and spaces. It is validated (checksum, `978`/`979` prefix for ISBN-13) and stored as ISBN-13 in `isbn13`, as defined in the data model. An invalid ISBN returns 422 with error code `invalid_isbn`. A duplicate ISBN returns 409 with error code `duplicate_isbn` and the existing book's id. Responses return `isbn13`.
- Age values must be integers in 0–1200. Within each pair, minimum must not exceed maximum when both are present.
- `language` must be a valid ISO 639-1 code, or null.

### GET `/books`

Query parameters:
- `search` — if the term has ISBN shape (data model section 10), it is validated, normalized to ISBN-13 and matched exactly against `isbn13`; an invalid ISBN returns 422 `invalid_isbn`. Otherwise it is normalized as defined in the data model (diacritics ignored; ș/ş and ț/ţ variants treated alike) and matched against title, subtitle, and author names.
- `author` — author id.
- `language` — ISO 639-1 code.
- `age_min_months`, `age_max_months` — optional, independently. Either may be omitted to make the filter open-ended. Matching uses overlap semantics with open-ended book ranges, as defined in the data model. If both are supplied and minimum exceeds maximum, returns 422. Books with a missing age range are excluded when either parameter is present.
- `missing_age_range` — `true` returns only books with no effective age range; `false` returns only books with one (including open-ended ranges).
- `owned`
- `has_read`
- `currently_borrowed` — derived from loans.
- `ever_borrowed` — derived from loans.
- `discovery` — `true` returns the effective discovery list.
- `page`
- `page_size`
- `sort` — one of `title`, `-title`, `created_at`, `-created_at`, `author`, `-author` (a leading `-` means descending). Default `title`. Tie-breakers are defined in the data model so the order is total and pagination is stable. Any other value returns 422.

The response is paginated: `{ "items": [...], "page": int, "page_size": int, "total": int }`.

### DELETE `/books/{id}`

Query parameter: `confirm_delete_history` — optional boolean.

Checks are applied in this order:

1. A value other than `true` or `false` returns 422.
2. If the book has an active loan (`returned_at IS NULL`), returns 409 with error code `book_has_active_loan`, regardless of `confirm_delete_history`. Nothing is deleted. The loan must be returned first.
3. If the book has returned loans and `confirm_delete_history` is not `true`, returns 409 with error code `book_has_loan_history` and the loan count. Nothing is deleted.
4. If the book has returned loans and `confirm_delete_history=true`, the book, its loan records, and its author links are deleted in one transaction. Returns 204.
5. If the book has no loan records, it is deleted. Returns 204.

The active-loan check and the deletion run in the same transaction, so a loan created concurrently cannot be lost.

The backend makes this decision; the frontend's confirmation dialog alone is not sufficient.

## Bulk editing

POST `/books/bulk-update`

Accept:
- book_ids
- fields to update

Support:
- owned
- has_read
- wishlist_override
- custom_age_min_months
- custom_age_max_months

Only explicitly supplied fields should change.

Clearing the family age range means supplying both custom values as `null`.

Validate all selected records before applying the transaction. Age validation is applied to each book's resulting custom pair.

## Metadata

POST `/books/lookup`

Accept ISBN or search text.

Return normalized candidate records from available providers.

POST `/books/scan`

Accept scanned ISBN and return matching catalogue record or metadata candidates.

Both endpoints accept ISBN-10 or ISBN-13, hyphenated or not, and normalize to ISBN-13 before matching the catalogue or querying providers. An invalid ISBN returns 422 `invalid_isbn`.

## Discovery

GET `/discovery`

Return:
- explicitly included books
- automatically eligible books
- effective age range
- discovery reason

## Loans

- POST `/loans`
- GET `/loans/active`
- GET `/loans/history`
- GET `/loans/{id}`
- PATCH `/loans/{id}`
- POST `/loans/{id}/undo-return`

Support marking a loan returned (PATCH with `returned_at`).

### Validation

- Creating a loan for a book that already has an active loan returns 409 `book_already_borrowed`. The database partial unique index is the final guard against concurrent requests; a violation is mapped to the same error.
- `due_date` or `returned_at` earlier than `borrowed_at` returns 422 `invalid_loan_dates`. Same-day values are allowed. The same check applies when `borrowed_at` is changed on an existing loan.
- `borrowed_at` later than today in `Europe/Bucharest` returns 422 `borrowed_date_in_future`, on creation and when changed. Today is allowed.
- `returned_at` later than today in `Europe/Bucharest` returns 422 `returned_date_in_future`. Today is allowed. `due_date` may be in the future.
- Setting, changing, or clearing `returned_at` through PATCH on a loan that is already returned returns 409 `loan_already_returned`. To reopen a loan, use the undo-return action.

### POST `/loans/{id}/undo-return`

Restores a returned loan to active status by setting `returned_at` back to `null` on the same record. No new loan is created; other fields are unchanged. Requires an authenticated session and CSRF token, like every state-changing request. There is no time limit, and no audit record is written in the initial release. The frontend asks the user for explicit confirmation before calling it; the backend does not require a confirmation parameter.

- Loan not found: 404.
- Loan is not returned: 409 `loan_not_returned`.
- The book already has another active loan: 409 `book_already_borrowed`. Nothing changes.
- Success: 200 with the updated loan.

The check and the update run in one transaction; the partial unique index guards against concurrent requests.

All loan endpoints, including return and undo-return, and their date validation belong to Milestone 2. In Milestone 1, loans exist only as a database model with its integrity constraints, and drive the `currently_borrowed`, `ever_borrowed`, and `discovery` filters.

## Imports

- POST `/imports`
- GET `/imports`
- GET `/imports/{id}`
- PATCH `/imports/{id}/entries`
- POST `/imports/{id}/confirm`

Upload endpoint accepts multipart form data.

The review endpoint must expose:
- extracted fields
- metadata enrichment results
- matched catalogue record
- match confidence/type
- review status
- review flags, including `author_collision` with the candidate authors and `invalid_isbn` with the original extracted value
- the current author resolution for each extracted author (reused author or new)

`PATCH /imports/{id}/entries` lets the user change an entry's author resolution (pick a different existing author, or `create_new`) and correct its ISBN. A corrected ISBN is validated like any other.

Confirmation accepts selected entries and explicit user choices. For an entry flagged `author_collision`, the choice must name an existing author id or explicitly create a new author. For an entry flagged `invalid_isbn`, the user either supplies a valid ISBN or confirms the entry without one. Invalid ISBNs are never stored.

Missing age recommendations must not prevent confirmation.

## Statistics

GET `/stats`

Return:
- total_books
- owned_books
- currently_borrowed
- missing_age_range
- discovery_count
- recently_added

`missing_age_range` uses the same definition as the catalogue filter.

## Errors

All errors use one schema:

```json
{ "error": { "code": "string", "message": "string", "details": {} } }
```

- `code` is a stable English identifier for the frontend (for example `author_name_collision`, `book_has_active_loan`, `book_has_loan_history`, `invalid_isbn`, `duplicate_isbn`, `invalid_loan_dates`, `borrowed_date_in_future`, `returned_date_in_future`, `loan_already_returned`, `loan_not_returned`, `book_already_borrowed`, `rate_limited`).
- `message` is a Romanian, user-facing text.
- `details` is optional and specific to the code (for example field validation errors or collision candidates).

## API behavior

- Use consistent error response schemas.
- Validate input with Pydantic.
- Return 401 for missing, expired, or revoked sessions.
- Return 403 for missing or invalid CSRF tokens.
- Return 404 for unknown IDs.
- Return 409 for conflicting operations.
- Return 422 for invalid input.
- Return 429 when the per-IP login limit applies.
- Paginate collection endpoints.
- Never silently discard invalid imported entries.
- Use transactions for bulk operations.
- Document endpoints through FastAPI OpenAPI.
