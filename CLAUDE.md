# Claude Code Instructions — Family Book Library

## Project

Build a private, mobile-first family book library application.

The application is intended for a household to catalogue books, track ownership and borrowing, import book lists, scan ISBN barcodes, and discover books suitable for their child.

Before writing code:
1. Read all files in `docs/`.
2. Understand the data model and business rules.
3. Identify ambiguities and report them rather than inventing behavior.
4. Propose a short implementation plan for the current milestone.

## Technology

- Frontend: React, TypeScript, Vite.
- Backend: Python, FastAPI.
- Database: PostgreSQL.
- ORM: SQLAlchemy 2.
- Migrations: Alembic.
- Validation: Pydantic.
- Frontend data fetching: TanStack Query.
- Routing: React Router.
- Barcode scanning: `@zxing/browser`, with native BarcodeDetector where supported.
- Deployment: Docker Compose.

Use a modular monolith. Do not introduce microservices, Kubernetes, Redis, or a message broker without a demonstrated need.

- Organize the backend by domain (`app/<domain>/{models,schemas,service,router}.py`), not by layer.
- Sessions and login throttling state are stored in PostgreSQL.
- nginx serves the frontend and proxies `/api`, so the app runs on a single origin.

## Product decisions

- One shared household account.
- All interface text must be in Romanian.
- Design must be simple, warm, approachable, and book-focused.
- Mobile usability is a first-class requirement.
- The application must work without AI.
- A book's catalogue existence does not imply ownership, reading, borrowing, or wishlist status.
- Ownership is a boolean, not a physical-copy inventory.
- Reading status is a boolean, not a reading-session history.
- Borrowing is tracked through loan records.
- Missing age recommendations must never block imports.
- Publisher age recommendations and family overrides must remain separate.
- Bulk editing must preserve publisher metadata.
- Import must never silently mark books as owned, read, borrowed, or wanted.
- Uncertain duplicate matches require user confirmation.
- AI must not invent book metadata or age recommendations.
- The family age range is used as a whole when any part of it is set; family and publisher values are never mixed. Open-ended ranges are allowed. A range is missing only when both effective bounds are empty.
- Age filtering uses overlap semantics with inclusive bounds and open-ended ranges.
- Author names are displayed exactly as entered. Normalized names are for matching only. Identical names reuse the existing author by default; near-matches are confirmed by the user; the user can always create a separate author. Existing authors are never merged.
- Search ignores diacritics and treats comma-below and cedilla forms of ș and ț as identical, using one backend normalization function.
- ISBNs are accepted as ISBN-10 or ISBN-13, hyphenated or not, in every workflow; they are checksum-validated and normalized to ISBN-13 before matching or storage.
- A book with an active loan cannot be deleted. A book with past loans is deleted only with `confirm_delete_history=true`; the backend enforces this.
- Loan due and return dates cannot precede the borrowed date; borrowed and return dates cannot be after today in `Europe/Bucharest`; a loan is returned once, but a mistaken return can be undone on the same record (no time limit, UI confirmation, no audit trail in MVP); one active loan per book, enforced in the database.
- Sessions last a fixed 30 days from login. Login throttling: 5 failures per IP in a rolling 15 minutes (429), and progressive, capped delays per username instead of a username lockout. A successful login resets the counters. All limits configurable. Known MVP limitation: no global limit across many IP addresses; do not add infrastructure for it.
- Catalogue sorting by title, date added, or author, with deterministic tie-breakers for stable pagination.
- The household account is created with a CLI command; there is no registration.

## Engineering rules

- Keep business rules in the backend.
- Use database migrations for all schema changes.
- Add automated tests alongside implementation.
- Validate all inputs server-side.
- Use typed frontend API contracts.
- Handle loading, empty, error, and success states.
- Use pagination for catalogue endpoints.
- Avoid unnecessary dependencies.
- Keep secrets out of source control.
- Preserve uploaded import documents and their provenance.
- Document configuration through `.env.example`.
- Keep Docker data in persistent volumes.
- Use Romanian UI labels, validation messages, and user-facing errors.

## Implementation process

Implement one milestone at a time:

1. Foundation and catalogue. Includes the loans database model, its relationship to books, its database-level integrity constraints, and the loan-derived filters (currently borrowed, ever borrowed, discovery eligibility).
2. Household book management. Includes loan-management endpoints, return and undo-return actions, loan date validation workflows, and the loan-management UI.
3. Import system.
4. Mobile ISBN scanner.
5. Library integration investigation.
6. Polish and optional AI.

At the end of each milestone:
- Run backend tests.
- Run frontend tests.
- Run lint and type checks.
- Verify Docker Compose startup.
- Report completed functionality and known limitations.
- Update documentation.

Do not claim a feature is complete merely because its UI exists. Verify its backend behavior and persistence.

## Initial task

Start by proposing the repository structure and Milestone 1 implementation plan. Do not generate the entire application in one pass.

The repository structure is defined in `docs/TECHNICAL_SPEC.md` section 2.
