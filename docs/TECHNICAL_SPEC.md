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

External metadata providers are accessed through backend adapters.

## 2. Repository structure

Suggested structure:

```text
/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── features/
│   │   ├── pages/
│   │   ├── api/
│   │   ├── hooks/
│   │   └── i18n/
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── providers/
│   │   ├── imports/
│   │   └── core/
│   ├── migrations/
│   └── tests/
├── docs/
├── docker-compose.yml
├── .env.example
├── README.md
└── CLAUDE.md
```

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

## 4. Backend

Use FastAPI with:
- SQLAlchemy 2.
- Alembic.
- Pydantic.
- PostgreSQL.

Organize code by domain rather than creating a large collection of generic utility modules.

Suggested domains:
- Authentication.
- Catalogue.
- Authors.
- Loans.
- Discovery.
- Metadata.
- Imports.
- Library integration.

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

Support ISBN-10 and ISBN-13.

Normalize valid ISBNs to ISBN-13 for matching and storage.

Validate checksums.

Check existing records before creating new books.

Do not assume that two different editions are the same book solely because their titles match.

## 7. Imports

Use PyMuPDF for PDF text extraction.

Support DOCX, CSV, XLSX, and plain text.

For scanned PDFs, provide an OCR fallback.

Extraction and matching should be separate stages.

Store original uploaded documents.

Use a review interface for uncertain matches.

Never silently merge ambiguous records.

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
- Login rate limiting.
- Server-side validation.
- File type and size restrictions.
- Secrets in environment variables.
- No public unauthenticated access.

Do not expose database or upload storage directly to the internet.

## 10. Deployment

Deploy using Docker Compose on the household server.

Services:
- Frontend.
- FastAPI.
- PostgreSQL.
- Optional worker.

Use persistent volumes for database and uploaded files.

Provide:
- `.env.example`.
- Health checks.
- Restart policies.
- Database migration command.
- Backup instructions.
- Restore instructions.

Use the existing reverse proxy and HTTPS setup.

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
- ISBN normalization tests.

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
