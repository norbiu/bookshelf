# Product Specification — Family Book Library

## 1. Purpose

A private household application for managing a family book catalogue, ownership, reading status, library borrowing, and book discovery.

The primary users are two adults sharing one household account. The application must be easy to use on a phone, particularly during library visits.

The household account is created once by whoever runs the server, using a command-line tool. There is no sign-up screen.

The interface language is Romanian.

## 2. Core concepts

### Catalogue

The catalogue contains all known books, regardless of whether the household owns, borrowed, read, or wants them.

Adding a book only creates a catalogue record.

### Ownership

Each book has an `owned` boolean.

The application does not manage individual physical copies in the first version.

### Reading

Each book has a `has_read` boolean.

No reading sessions, dates, reader identities, or reading history are required.

A book may be owned but unread.

### Borrowing

Borrowing is represented by loan records.

Each loan has:
- Borrowed date.
- Optional due date.
- Optional returned date.

A book is currently borrowed when it has an active loan. A book can have at most one active loan.

Historical loans must remain accessible.

Deleting a book that has loan history requires explicit confirmation that its loan history will also be deleted. Without that confirmation, the deletion is refused.

### Age recommendations

Publisher age recommendations and family-assigned recommendations are separate.

- Publisher age recommendations are sourced from reliable evidence.
- Family recommendations may override publisher recommendations.
- Both ranges may be missing.
- Missing age information never blocks book creation or import.
- The catalogue must provide a Missing age range filter.

Age values are stored as integer months, from 0 to 1200. Users enter ages as years and months.

Example: 3–6 years = 36–72 months.

A range may be open-ended: only a minimum ("3+ years") or only a maximum ("up to 4 years").

When the family has set any part of its own range, the family range is used as a whole and the publisher range is ignored for display and filtering. Publisher and family values are never mixed. Clearing the family range makes the publisher range apply again.

A book has a missing age range only when it has no effective minimum and no effective maximum. An open-ended range counts as known.

The age range filter shows books whose range overlaps the selected range. For example, a book for 2–5 years appears when filtering for 4–6 years, and a "3+ years" book appears for any filter that reaches 3 years or more.

### Discovery / wishlist

The discovery list uses a hybrid approach.

Default automatic eligibility:
- Not owned.
- Not read.
- Never borrowed.
- Not explicitly excluded.

A nullable override controls individual books:

- `true`: explicitly include.
- `false`: explicitly exclude.
- `null`: use automatic eligibility.

This list is intended to help identify books worth discovering or borrowing, not to represent a purchase commitment.

## 3. Book entry methods

### ISBN scanning

Users can scan a barcode with their phone camera.

The application:
1. Detects the barcode.
2. Validates and normalizes the ISBN.
3. Searches metadata providers.
4. Checks the existing catalogue.
5. Presents the book for confirmation.
6. Allows the user to choose catalogue, ownership, discovery, or borrowing actions.

Scanning does not automatically imply ownership.

### Manual entry

Users can add books without an ISBN.

Title is required. Other metadata is optional.

Authors are kept as separate records, in the order they appear on the book, and always shown exactly as entered. When a typed author name looks the same as an existing one except for diacritics or letter case (for example "Ion Creanga" vs "Ion Creangă"), the user is asked whether it is the same person or a new author. Authors are never merged silently.

### Bulk import

Supported initial formats:
- PDF
- DOCX
- CSV
- XLSX
- Plain text

Use one import workflow for initial migration and recurring curator documents.

The workflow:
1. Upload document.
2. Extract book entries.
3. Enrich metadata.
4. Match against existing catalogue.
5. Review matches and duplicates.
6. Confirm selected entries.

Import must not automatically set ownership, reading, borrowing, or discovery status.

Missing age recommendations must not block confirmation.

Extracted author names that look like an existing author but are written differently are flagged for review; the user chooses the existing author or confirms a new one.

Preserve source document and import batch provenance.

## 4. Bulk editing

Users can select multiple books and update:

- Family age range.
- Owned status.
- Read status.
- Discovery override.

Bulk age editing must never overwrite publisher age metadata.

Allow clearing the family override (both family values are cleared together).

## 5. Main screens

- Dashboard.
- Book catalogue.
- Book details.
- Scan ISBN.
- Add book manually.
- Import books.
- Import review.
- Discovery list.
- Currently borrowed.
- Loan history.
- Settings.

## 6. Catalogue filters

- Search by title, author, or ISBN. Search ignores diacritics and letter case, and treats both written forms of ș and ț (comma below and cedilla) as the same letter: "Povesti" finds "Povești".
- Age range (overlap, as described above).
- Missing age range.
- Owned / not owned.
- Read / unread.
- Currently borrowed.
- Previously borrowed.
- Discovery eligible.
- Language (shown with Romanian names, for example "Română", "Engleză").
- Author.

## 7. Dashboard

Show:
- Total catalogue books.
- Owned books.
- Currently borrowed books.
- Books with missing age recommendations.
- Recently added books.
- Quick access to scanning and importing.

## 8. Design direction

The interface should feel like a small family library, not enterprise inventory software.

Design principles:
- Warm, calm visual style.
- Book covers are important visual elements. In the initial release covers are shown from their external image address and are not stored locally; a placeholder is shown when a cover is missing.
- Clear typography and generous spacing.
- Simple navigation.
- Minimal actions per screen.
- Mobile-first layouts.
- Romanian interface labels.
- Accessible contrast and touch targets.

Avoid excessive dashboard metrics, complex menus, and unnecessary gamification.

## 9. Out of scope for initial release

- Multiple physical copies.
- Reading session tracking.
- Individual family reading statistics.
- Social features.
- Public accounts.
- Purchase integrations.
- AI dependency.
- Automated library reservations.

## 10. Success criteria

The application is useful when the household can catalogue books, scan ISBNs, import curator lists, track loans, edit age recommendations, and identify books to discover without maintaining separate documents.
