# Data Model

## 1. Books

One record represents one identifiable book edition.

Fields:

| Field | Type |
|---|---|
| id | UUID |
| title | VARCHAR, required |
| subtitle | VARCHAR, nullable |
| isbn13 | VARCHAR, nullable, unique when present |
| publisher | VARCHAR, nullable |
| publication_year | INTEGER, nullable |
| language | VARCHAR(2), nullable, ISO 639-1 code |
| description | TEXT, nullable |
| cover_url | TEXT, nullable |
| publisher_age_min_months | INTEGER, nullable |
| publisher_age_max_months | INTEGER, nullable |
| custom_age_min_months | INTEGER, nullable |
| custom_age_max_months | INTEGER, nullable |
| age_source_url | TEXT, nullable |
| age_source_name | VARCHAR, nullable |
| owned | BOOLEAN, default false |
| has_read | BOOLEAN, default false |
| wishlist_override | BOOLEAN, nullable |
| search_text | TEXT, required, derived (see section 9) |
| created_at | TIMESTAMPTZ |
| updated_at | TIMESTAMPTZ |

ISBN may be absent. Multiple books may have no ISBN.

`language` stores a lowercase ISO 639-1 code (for example `ro`, `en`, `hu`). The backend validates it against the ISO 639-1 code list. The frontend displays Romanian labels for codes.

`cover_url` stores an external image URL only. Cover images are not downloaded or cached locally in the initial release.

`search_text` is maintained by the backend whenever `title` or `subtitle` changes. It is never accepted from API input.

### Age values

- All age values are integer months in the range 0–1200 inclusive.
- Within each pair (publisher, custom), when both values are present, minimum must not exceed maximum.
- Either value of a pair may be present without the other. A pair with only one value is an open-ended range (for example "3+ years" = min 36, max empty).
- The UI accepts years and months; storage is months only.

## 2. Authors

Authors are separate records.

Fields:

| Field | Type |
|---|---|
| id | UUID |
| name | VARCHAR, required — original display name, preserved as entered |
| normalized_name | VARCHAR, required, indexed, not unique — derived (see section 9) |
| created_at | TIMESTAMPTZ |

Book–author association (`book_authors`):

| Field | Type |
|---|---|
| book_id | UUID, FK books |
| author_id | UUID, FK authors |
| position | INTEGER, required — author order on the book, starting at 0 |

Primary key: (`book_id`, `author_id`). Unique: (`book_id`, `position`).

### Author matching

- `name` is always displayed as originally entered; it is never rewritten to the normalized form.
- `normalized_name` is used only for matching and search. Neither `name` nor `normalized_name` is unique: two different real authors may share the same name, and each can have its own record.
- Existing author records are never merged, automatically or otherwise. There is no author-merge operation in the initial release.

Resolving an incoming author name (manual entry or import):

| Situation | Default | Manual entry | Import |
|---|---|---|---|
| Exactly one existing author has an identical `name` | Reuse that author | Reused automatically | Reused; shown in review and changeable |
| An existing author has the same `normalized_name` but a different `name` (for example "Ion Creanga" vs "Ion Creangă"), or several existing authors match | Existing author proposed | Rejected until the user picks one (see API spec) | Entry flagged `author_collision`; existing author preselected; user must confirm |
| No existing author matches | Create new author | Created automatically | Created on confirmation |

In every case the user can explicitly choose to create a separate author record instead of reusing a match (`create_new`). This is how two different authors with the same name are kept apart.

Known MVP limitation: when two different authors have identical names, the default is to reuse the existing record. The user must notice and choose "new author" explicitly.

## 3. Loans

Fields:

| Field | Type |
|---|---|
| id | UUID |
| book_id | UUID, FK books |
| borrowed_at | DATE, required |
| due_date | DATE, nullable |
| returned_at | DATE, nullable |
| notes | TEXT, nullable |
| created_at | TIMESTAMPTZ |
| updated_at | TIMESTAMPTZ |

A loan is active when `returned_at` is empty, and returned when `returned_at` is set. Marking a loan returned means setting `returned_at`.

Keep historical loan records.

Loan rules. Each is validated by the application; the database enforces those it can:

| Rule | Database enforcement |
|---|---|
| At most one active loan per book | Partial unique index on `book_id` where `returned_at IS NULL` |
| `due_date`, when present, is not earlier than `borrowed_at` | Check constraint `due_date IS NULL OR due_date >= borrowed_at` |
| `returned_at`, when present, is not earlier than `borrowed_at` | Check constraint `returned_at IS NULL OR returned_at >= borrowed_at` |
| `borrowed_at` is not later than today in `Europe/Bucharest` | Application rule only (a check constraint cannot depend on the current date) |
| `returned_at`, when present, is not later than today in `Europe/Bucharest` | Application rule only (same reason) |
| A loan can be returned only once | Application rule: once `returned_at` is set it cannot be changed, set again, or cleared through ordinary edits; only the undo-return action clears it |

A returned loan therefore has `borrowed_at <= returned_at <= today`. Same-day values are allowed (a book borrowed today, or returned on the day it was borrowed). `due_date` may be in the future.

"Today" is the current date in the `Europe/Bucharest` time zone, derived from the server's timezone-aware current time, regardless of the server's own time zone setting.

Changing `borrowed_at` on an existing loan is validated against today's date, its `due_date`, and its `returned_at` under the same rules.

### Undo return

The undo-return action restores a returned loan to active status by setting `returned_at` back to empty on the same loan record. No new loan is created, and `borrowed_at`, `due_date`, and `notes` are unchanged.

- Only a returned loan can be un-returned.
- It is rejected if the book already has another active loan, because that would create a second active loan. The partial unique index is the final guard against concurrent requests.
- After an undo, the loan is active again and can be returned again normally.
- There is no time limit: any returned loan can be reopened by the authenticated household user.
- No audit trail of undo actions is kept in the initial release.
- The UI must ask for explicit confirmation before calling undo-return.

### Milestone placement

| Milestone 1 | Milestone 2 |
|---|---|
| Loans table, relationship to books | Loan-management endpoints |
| Database constraints: partial unique index for one active loan; check constraints for due and return dates not before borrowed date | Return and undo-return actions |
| Loan-derived catalogue filters: currently borrowed, ever borrowed, discovery eligibility | Date validation against today in `Europe/Bucharest` (borrowed and return dates) and the other application-level loan validation |
| | Loan-management UI |

In Milestone 1, loan rows exist only through tests and fixtures; there is no API or UI to create them.

## 4. Import batches

Fields:
- id
- filename
- source_type
- source_file_path
- status
- created_at
- completed_at

## 5. Import entries

Fields:
- id
- batch_id
- extracted_title
- extracted_author
- extracted_isbn
- extracted_age_min_months
- extracted_age_max_months
- matched_book_id, nullable
- match_type
- status
- review_flags, JSONB, default empty list
- author_resolution, JSONB, nullable — per extracted author: an existing author id or `create_new`
- extraction_metadata, JSONB

Possible match types:
- exact_isbn
- probable
- new
- ambiguous

Possible statuses:
- pending
- accepted
- skipped
- needs_review

Possible review flags:
- `author_collision`: an extracted author name collides with one or more existing authors (see section 2). The flag records the extracted name and the candidate author ids. An entry with this flag has status `needs_review` until the user confirms the preselected author, picks another, or chooses to create a new author.
- `invalid_isbn`: the extracted ISBN failed validation. The original extracted value is kept in `extracted_isbn` for reference. The entry has status `needs_review`; the user may correct the ISBN or confirm the entry without one. Invalid entries are never discarded silently.

Each entry's author resolution (reuse a specific author or create a new one) is stored with the entry so that the review screen can show and change it before confirmation.

## 6. Discovery rules

Calculate automatic eligibility:

```text
not owned
AND not has_read
AND never borrowed
AND wishlist_override IS NOT FALSE
```

"Never borrowed" means the book has no loan records, active or returned.

Explicit inclusion:

```text
wishlist_override IS TRUE
```

Explicit exclusion:

```text
wishlist_override IS FALSE
```

The effective discovery list combines explicit inclusions with automatic eligibility.

## 7. Effective age range

The family (custom) range and the publisher range are each treated as a unit. Values from the two pairs are never mixed.

```text
if custom_age_min_months IS NOT NULL OR custom_age_max_months IS NOT NULL:
    effective_min = custom_age_min_months
    effective_max = custom_age_max_months
else:
    effective_min = publisher_age_min_months
    effective_max = publisher_age_max_months
```

A family range with one value is an open-ended family range; the publisher's other value is not used to complete it.

A book has a **missing age range** when both `effective_min` and `effective_max` are empty. A range with only one value (open-ended) is not missing.

A family override must never alter publisher values. Clearing the family override sets both custom values to empty, after which the publisher range applies again.

## 8. Age range filter (overlap)

The catalogue age filter takes an optional `filter_min` and optional `filter_max`. A book matches when its effective range overlaps the filter range. Missing bounds are unbounded:

```text
book_lower   = effective_min,  or 0 when empty
book_upper   = effective_max,  or +infinity when empty
filter_lower = filter_min,     or 0 when empty
filter_upper = filter_max,     or +infinity when empty

matches = book_lower <= filter_upper AND book_upper >= filter_lower
```

Bounds are inclusive. Books with a missing age range never match the age filter; they are found through the missing-age filter instead.

Examples (in years for readability):
- Book 2–5, filter 4–6: matches.
- Book 3+, filter 0–2: no match.
- Book up to 4, filter 4–6: matches (inclusive).
- Book 3+, filter 10+: matches.

## 9. Text normalization

One backend function, `normalize_text`, is used for search and author matching. It:

1. Converts comma-below and cedilla variants to one form: `ș`/`ş` and `Ș`/`Ş` become `s`; `ț`/`ţ` and `Ț`/`Ţ` become `t`.
2. Applies Unicode NFKD decomposition and removes combining marks (so `ă`, `â`, `î` become `a`, `a`, `i`).
3. Lowercases (case-folds).
4. Collapses runs of whitespace to a single space and trims.

Derived columns:
- `books.search_text` = `normalize_text(title + " " + subtitle)`.
- `authors.normalized_name` = `normalize_text(name)`.

Search queries are normalized with the same function and matched as substrings against `books.search_text` and the normalized names of the book's authors. ISBN search is described in section 10.

Because normalization happens in the backend, the database needs no `unaccent` extension, and search and author matching always agree.

## 10. ISBN handling

One backend function validates and normalizes ISBNs for every workflow: search, metadata lookup, scanning, book creation, book editing, and import.

Accepted input:
- ISBN-10 or ISBN-13.
- With or without hyphens and spaces.
- ISBN-10 check digit `X` in either case.

Processing:
1. Remove hyphens and spaces.
2. Validate length and characters (10 characters: 9 digits plus a digit or `X`; 13 characters: digits only).
3. Validate the checksum (ISBN-10 mod 11; ISBN-13 mod 10).
4. ISBN-13 must start with `978` or `979`.
5. Convert valid ISBN-10 to ISBN-13 (`978` prefix, recalculated check digit).

Invalid ISBNs are rejected with a clear Romanian validation error, except in import, where the entry is kept and flagged `invalid_isbn` (section 5).

Only normalized ISBN-13 values are stored and compared.

**ISBN in catalogue search**: if the search term, after removing hyphens and spaces, has ISBN shape (10 characters: 9 digits plus a digit or `X`; or 13 digits), it is treated as an ISBN: a valid one is normalized and matched exactly against `isbn13`; an invalid one is rejected with a validation error. Any other term is a text search.

## 11. Sorting

The catalogue supports these sort keys, each ascending or descending:

| Sort | Primary key | Tie-breakers (always ascending) |
|---|---|---|
| Title | `search_text` (normalized title + subtitle) | `id` |
| Date added | `created_at` | `id` |
| Author | `normalized_name` of the book's first author (`position = 0`) | `search_text`, then `id` |

- Books without authors sort after all books with authors, in both directions.
- `id` as the final tie-breaker guarantees a total, deterministic order, so pagination is stable.
- Title and author sorting use normalized text, so diacritics do not affect order (ă sorts as a).
- Default sort: title ascending.

## 12. Authentication

### Household user

| Field | Type |
|---|---|
| id | UUID |
| username | VARCHAR, required, unique |
| password_hash | VARCHAR, required — Argon2id |
| created_at | TIMESTAMPTZ |
| updated_at | TIMESTAMPTZ |

There is exactly one household user in normal operation. It is created with a backend CLI command, not through the API.

### Sessions

| Field | Type |
|---|---|
| id | UUID |
| user_id | UUID, FK household user |
| token_hash | VARCHAR, required, unique — SHA-256 of the session token |
| csrf_token_hash | VARCHAR, required — SHA-256 of the CSRF token |
| created_at | TIMESTAMPTZ |
| last_seen_at | TIMESTAMPTZ — informational only; does not affect expiry |
| expires_at | TIMESTAMPTZ |
| revoked_at | TIMESTAMPTZ, nullable |

- The session token is at least 256 bits from a cryptographically secure random source. Only its hash is stored; the raw token exists only in the cookie.
- `expires_at` is set at login to `created_at` plus a fixed lifetime (default 30 days, configurable). It is never extended by activity; there is no inactivity timeout.
- A session is valid when `revoked_at` is empty and `expires_at` is in the future.
- Logout sets `revoked_at`.
- On login, a new session is always created (rotation). If the request carried a previous session token, that session is revoked.
- Expired and revoked sessions may be deleted by periodic cleanup.

### Login attempts

| Field | Type |
|---|---|
| id | UUID |
| client_ip | VARCHAR, required |
| username | VARCHAR, nullable — as submitted |
| succeeded | BOOLEAN, required |
| attempted_at | TIMESTAMPTZ, required, indexed |

Used for database-backed login throttling (see technical spec):
- Per IP address: failed attempts in the rolling window since that IP's most recent successful login.
- Per username: failed attempts in the rolling window since that username's most recent successful login, used to calculate a progressive delay.

A successful login resets both counters by starting the count after it; rows are not deleted to reset, so the attempt history stays available.

Only real password checks are recorded. Requests refused by the per-IP limit are not recorded, so the limit ends once older failures leave the window. Rows older than the window may be deleted by periodic cleanup.

## 13. Important constraints

- Title cannot be empty.
- ISBN-13 must be normalized and validated (section 10).
- Age values must be within 0–1200 months.
- Within each age pair, minimum must not exceed maximum when both are present.
- `language`, when present, must be a valid ISO 639-1 code.
- At most one active loan per book.
- Loan due and return dates must not be earlier than the borrowed date; the borrowed and return dates must not be later than today in `Europe/Bucharest`; a loan can be returned only once unless the return is undone (section 3).
- Import entries must belong to an import batch.
- A book with an active loan cannot be deleted, even with confirmation. The loan must be returned first.
- A book with only returned loans can be deleted only when the request explicitly confirms deletion of the loan history (see API spec). A confirmed deletion removes the book and its loan records in one transaction.
- Author records are never merged.
- Bulk edits must be transactional.
- All timestamps use timezone-aware storage (`TIMESTAMPTZ`).
- Loan dates (`borrowed_at`, `due_date`, `returned_at`) are date-only (`DATE`).
