"""Import every model so SQLAlchemy relationships and Alembic metadata are complete."""

from app.auth.models import HouseholdUser, LoginAttempt, UserSession
from app.catalogue.models import Author, Book, BookAuthor
from app.core.database import Base
from app.loans.models import Loan

__all__ = [
    "Author",
    "Base",
    "Book",
    "BookAuthor",
    "HouseholdUser",
    "Loan",
    "LoginAttempt",
    "UserSession",
]
