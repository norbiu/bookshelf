# API Specification

Base path: `/api`

Use JSON request and response bodies unless uploading files.

All endpoints require authentication except the login endpoint.

## Authentication

- POST `/auth/login`
- POST `/auth/logout`
- GET `/auth/me`

One shared household account.

## Catalogue

- GET `/books`
- POST `/books`
- GET `/books/{id}`
- PATCH `/books/{id}`
- DELETE `/books/{id}`

GET `/books` supports:
- search
- author
- language
- age_min_months
- age_max_months
- missing_age_range
- owned
- has_read
- currently_borrowed
- ever_borrowed
- discovery
- page
- page_size
- sort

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

Validate all selected records before applying the transaction.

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

Confirmation accepts selected entries and explicit user choices.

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

## API behavior

- Use consistent error response schemas.
- Validate input with Pydantic.
- Return 404 for unknown IDs.
- Return 409 for conflicting operations.
- Paginate collection endpoints.
- Never silently discard invalid imported entries.
- Use transactions for bulk operations.
- Document endpoints through FastAPI OpenAPI.
