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
- Expiry: sessions have an absolute lifetime set by `SESSION_TTL_HOURS`. Expired sessions are rejected with 401.

### POST `/auth/login`

Request: `{ "username": string, "password": string }`.

On success:
- Always creates a new session (rotation). If the request carried an existing session cookie, that session is revoked.
- Sets the session cookie.
- Returns `{ "user": { "username": string }, "csrf_token": string }`.

On failure: 401 with a generic Romanian error that does not reveal whether the username exists.

Rate limiting: database-backed (see technical spec). When the limit is exceeded, returns 429 with a `Retry-After` header and a Romanian error. Rate-limited attempts do not check the password.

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
- `{ "name": string }` — match by name as defined in the data model.
- `{ "name": string, "create_new": true }` — create a new author even if the normalized name collides.

If a `{ "name" }` item collides with an existing author (same normalized name, different display name), the request is rejected with 409, error code `author_name_collision`, and details listing the submitted name and the candidate authors `{ id, name }`. Nothing is saved. The client resends with an `id` or `create_new: true`.

In PATCH, sending `authors` replaces the book's author list; omitting it leaves authors unchanged.

### Validation

- `title` must be non-empty after trimming.
- `isbn13` input accepts ISBN-10 or ISBN-13, with or without hyphens and spaces; it is validated and stored as ISBN-13. A duplicate ISBN returns 409.
- Age values must be integers in 0–1200. Within each pair, minimum must not exceed maximum when both are present.
- `language` must be a valid ISO 639-1 code, or null.

### GET `/books`

Query parameters:
- `search` — normalized as defined in the data model (diacritics ignored; ș/ş and ț/ţ variants treated alike) and matched against title, subtitle, and author names. Also matches ISBN.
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
- `sort`

The response is paginated: `{ "items": [...], "page": int, "page_size": int, "total": int }`.

### DELETE `/books/{id}`

Query parameter: `confirm_delete_history` — optional boolean.

- If the book has no loan records, it is deleted. Returns 204.
- If the book has any loan records (active or returned) and `confirm_delete_history` is not exactly `true`, returns 409 with error code `book_has_loan_history` and the loan count. Nothing is deleted.
- If the book has loan records and `confirm_delete_history=true`, the book, its loan records, and its author links are deleted in one transaction. Returns 204.
- A value other than `true` or `false` returns 422.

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

Support marking a loan returned.

Creating a loan for a book that already has an active loan returns 409.

These endpoints belong to Milestone 2. In Milestone 1, loans exist in the database and drive the `currently_borrowed`, `ever_borrowed`, and `discovery` filters only.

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
- review flags, including `author_collision` with the candidate authors

Confirmation accepts selected entries and explicit user choices. For an entry flagged `author_collision`, the choice must name an existing author id or explicitly create a new author.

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

- `code` is a stable English identifier for the frontend (for example `author_name_collision`, `book_has_loan_history`, `rate_limited`).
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
- Return 429 when login rate limiting applies.
- Paginate collection endpoints.
- Never silently discard invalid imported entries.
- Use transactions for bulk operations.
- Document endpoints through FastAPI OpenAPI.
