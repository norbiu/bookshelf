"""Direct database helpers for tests (loans have no API in Milestone 1)."""

import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.loans.models import Loan


def add_loan(
    db: Session,
    book_id: str | uuid.UUID,
    borrowed_at: date = date(2026, 1, 10),
    due_date: date | None = None,
    returned_at: date | None = None,
) -> Loan:
    loan = Loan(
        book_id=uuid.UUID(str(book_id)),
        borrowed_at=borrowed_at,
        due_date=due_date,
        returned_at=returned_at,
    )
    db.add(loan)
    db.commit()
    return loan
