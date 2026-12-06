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
- `normalized_name` is used only for matching and search. It is not unique, because two distinct authors may share a normalized name once the user has confirmed they are different.
- **Exact match**: an incoming name identical to an existing author's `name` reuses that author.
- **Collision**: an incoming name whose normalized form equals an existing author's `normalized_name` but whose display name differs (for example "Ion Creangă" vs "Ion Creanga") is a collision. Collisions are never merged silently:
  - Manual entry: the API rejects the request and returns the candidate authors; the client must resend with an explicit existing author id or an explicit instruction to create a new author (see API spec).
  - Import: the entry is flagged for review (see section 5).
- No match: a new author record is created.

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

At most one active loan per book, enforced by a partial unique index on `book_id` where `returned_at IS NULL`.

The loans table and loan-derived filters (currently borrowed, ever borrowed, discovery eligibility) are part of Milestone 1. Loan management screens are Milestone 2.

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
- `author_collision`: an extracted author name collides with an existing author (see section 2). The flag records the extracted name and the candidate author ids. An entry with this flag has status `needs_review` until the user chooses an existing author or confirms a new one.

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

Search queries are normalized with the same function and matched as substrings against `books.search_text` and the normalized names of the book's authors. ISBN search matches against `isbn13`.

Because normalization happens in the backend, the database needs no `unaccent` extension, and search and author matching always agree.

## 10. Authentication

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
| last_seen_at | TIMESTAMPTZ |
| expires_at | TIMESTAMPTZ |
| revoked_at | TIMESTAMPTZ, nullable |

- The session token is at least 256 bits from a cryptographically secure random source. Only its hash is stored; the raw token exists only in the cookie.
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

Used for database-backed login rate limiting (see technical spec). Old rows may be deleted by periodic cleanup.

## 11. Important constraints

- Title cannot be empty.
- ISBN-13 must be normalized and validated.
- Age values must be within 0–1200 months.
- Within each age pair, minimum must not exceed maximum when both are present.
- `language`, when present, must be a valid ISO 639-1 code.
- At most one active loan per book.
- Import entries must belong to an import batch.
- Deleting a book that has any loan records (active or returned) is rejected unless the request explicitly confirms deletion of the loan history (see API spec). A confirmed deletion removes the book and its loan records in one transaction.
- Bulk edits must be transactional.
- All timestamps use timezone-aware storage (`TIMESTAMPTZ`).
- Loan dates (`borrowed_at`, `due_date`, `returned_at`) are date-only (`DATE`).
