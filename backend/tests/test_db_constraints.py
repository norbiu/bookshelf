"""Database-level integrity: loan constraints and book check constraints (migration 0001)."""

from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests.factories import add_loan


def _book(db: Session, **extra: object) -> str:
    columns = {"title": "Carte", "search_text": "carte", **extra}
    names = ", ".join(columns)
    params = ", ".join(f":{k}" for k in columns)
    book_id = db.scalar(
        text(f"INSERT INTO books (id, {names}) VALUES (gen_random_uuid(), {params}) RETURNING id"),
        columns,
    )
    db.commit()
    return str(book_id)


def test_second_active_loan_rejected_by_partial_unique_index(db: Session) -> None:
    book = _book(db)
    add_loan(db, book)
    with pytest.raises(IntegrityError, match="uq_loans_one_active_per_book"):
        add_loan(db, book)


def test_returned_loans_do_not_block_a_new_active_loan(db: Session) -> None:
    book = _book(db)
    add_loan(db, book, borrowed_at=date(2026, 1, 1), returned_at=date(2026, 1, 5))
    add_loan(db, book, borrowed_at=date(2026, 1, 6), returned_at=date(2026, 1, 7))
    add_loan(db, book, borrowed_at=date(2026, 1, 8))


def test_due_date_before_borrowed_rejected(db: Session) -> None:
    book = _book(db)
    with pytest.raises(IntegrityError, match="due_not_before_borrowed"):
        add_loan(db, book, borrowed_at=date(2026, 1, 10), due_date=date(2026, 1, 9))


def test_returned_before_borrowed_rejected(db: Session) -> None:
    book = _book(db)
    with pytest.raises(IntegrityError, match="returned_not_before_borrowed"):
        add_loan(db, book, borrowed_at=date(2026, 1, 10), returned_at=date(2026, 1, 9))


def test_same_day_due_and_return_allowed(db: Session) -> None:
    book = _book(db)
    add_loan(
        db,
        book,
        borrowed_at=date(2026, 1, 10),
        due_date=date(2026, 1, 10),
        returned_at=date(2026, 1, 10),
    )


def test_loan_foreign_key_restricts_book_deletion(db: Session) -> None:
    book = _book(db)
    add_loan(db, book, returned_at=date(2026, 1, 12))
    with pytest.raises(IntegrityError):
        db.execute(text("DELETE FROM books WHERE id = :id"), {"id": book})
        db.commit()


@pytest.mark.parametrize(
    "extra",
    [
        {"title": "   "},
        {"isbn13": "0306406152"},
        {"language": "RO"},
        {"publisher_age_min_months": -1},
        {"custom_age_max_months": 1201},
        {"publisher_age_min_months": 72, "publisher_age_max_months": 36},
        {"custom_age_min_months": 72, "custom_age_max_months": 36},
    ],
)
def test_book_check_constraints(db: Session, extra: dict[str, object]) -> None:
    with pytest.raises(IntegrityError):
        _book(db, **extra)


def test_isbn13_unique_but_many_books_without_isbn(db: Session) -> None:
    _book(db)
    _book(db)
    _book(db, isbn13="9780306406157")
    with pytest.raises(IntegrityError):
        _book(db, isbn13="9780306406157")
