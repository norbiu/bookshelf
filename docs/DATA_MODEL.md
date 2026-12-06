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
| language | VARCHAR, nullable |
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
| created_at | TIMESTAMP |
| updated_at | TIMESTAMP |

ISBN may be absent. Multiple books may have no ISBN.

Validate that minimum age does not exceed maximum age.

## 2. Authors

Authors are separate records.

Suggested fields:
- id
- name

Use a many-to-many relationship between books and authors.

## 3. Loans

Fields:
- id
- book_id
- borrowed_at
- due_date, nullable
- returned_at, nullable
- notes, nullable

An active loan has no returned_at value.

Keep historical loan records.

Prevent accidental duplicate active loans for the same book unless explicitly supported by future requirements.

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

## 6. Discovery rules

Calculate automatic eligibility:

```text
not owned
AND not has_read
AND never borrowed
AND wishlist_override IS NOT FALSE
```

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

```text
effective_min =
    custom_age_min_months
    if custom value exists
    else publisher_age_min_months

effective_max =
    custom_age_max_months
    if custom value exists
    else publisher_age_max_months
```

The missing-age filter should identify books with no effective age range.

A family override must never alter publisher values.

## 8. Important constraints

- Title cannot be empty.
- ISBN-13 must be normalized and validated.
- Age minimum must not exceed age maximum.
- A returned loan must have returned_at.
- Import entries must belong to an import batch.
- Deleting a book with loan history should require deliberate handling; avoid accidental loss of history.
- Bulk edits must be transactional.
- All timestamps should use timezone-aware storage.
- Store date-only loan dates consistently where time of day is irrelevant.
