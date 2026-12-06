import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    case,
    func,
    or_,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.catalogue import rules
from app.core.database import Base

if TYPE_CHECKING:
    from app.loans.models import Loan


def _age_checks(prefix: str) -> list[CheckConstraint]:
    lo, hi = f"{prefix}_age_min_months", f"{prefix}_age_max_months"
    return [
        CheckConstraint(f"{lo} IS NULL OR {lo} BETWEEN 0 AND 1200", name=f"{prefix}_age_min_range"),
        CheckConstraint(f"{hi} IS NULL OR {hi} BETWEEN 0 AND 1200", name=f"{prefix}_age_max_range"),
        CheckConstraint(
            f"{lo} IS NULL OR {hi} IS NULL OR {lo} <= {hi}", name=f"{prefix}_age_min_le_max"
        ),
    ]


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("length(btrim(title)) > 0", name="title_not_empty"),
        CheckConstraint("isbn13 IS NULL OR isbn13 ~ '^97[89][0-9]{10}$'", name="isbn13_format"),
        CheckConstraint("language IS NULL OR language ~ '^[a-z]{2}$'", name="language_format"),
        *_age_checks("publisher"),
        *_age_checks("custom"),
        Index("ix_books_search_text_id", "search_text", "id"),
        Index("ix_books_created_at_id", "created_at", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String)
    subtitle: Mapped[str | None] = mapped_column(String)
    isbn13: Mapped[str | None] = mapped_column(String(13), unique=True)
    publisher: Mapped[str | None] = mapped_column(String)
    publication_year: Mapped[int | None] = mapped_column(Integer)
    language: Mapped[str | None] = mapped_column(String(2))
    description: Mapped[str | None] = mapped_column(Text)
    cover_url: Mapped[str | None] = mapped_column(Text)
    publisher_age_min_months: Mapped[int | None] = mapped_column(Integer)
    publisher_age_max_months: Mapped[int | None] = mapped_column(Integer)
    custom_age_min_months: Mapped[int | None] = mapped_column(Integer)
    custom_age_max_months: Mapped[int | None] = mapped_column(Integer)
    age_source_url: Mapped[str | None] = mapped_column(Text)
    age_source_name: Mapped[str | None] = mapped_column(String)
    owned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    has_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    wishlist_override: Mapped[bool | None] = mapped_column(Boolean)
    search_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), onupdate=func.now()
    )

    author_links: Mapped[list["BookAuthor"]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        order_by="BookAuthor.position",
        passive_deletes=True,
    )
    loans: Mapped[list["Loan"]] = relationship(back_populates="book", passive_deletes="all")

    # --- Effective age range (data model §7) -------------------------------------------------

    @hybrid_property
    def custom_age_set(self) -> bool:
        return self.custom_age_min_months is not None or self.custom_age_max_months is not None

    @custom_age_set.inplace.expression
    @classmethod
    def _custom_age_set_expr(cls) -> Any:
        return or_(cls.custom_age_min_months.is_not(None), cls.custom_age_max_months.is_not(None))

    @hybrid_property
    def effective_age_min_months(self) -> int | None:
        return self._effective_age()[0]

    @effective_age_min_months.inplace.expression
    @classmethod
    def _effective_min_expr(cls) -> Any:
        return case(
            (cls.custom_age_set, cls.custom_age_min_months),
            else_=cls.publisher_age_min_months,
        )

    @hybrid_property
    def effective_age_max_months(self) -> int | None:
        return self._effective_age()[1]

    @effective_age_max_months.inplace.expression
    @classmethod
    def _effective_max_expr(cls) -> Any:
        return case(
            (cls.custom_age_set, cls.custom_age_max_months),
            else_=cls.publisher_age_max_months,
        )

    @property
    def effective_age_source(self) -> rules.AgeSource | None:
        return self._effective_age()[2]

    def _effective_age(self) -> tuple[int | None, int | None, rules.AgeSource | None]:
        return rules.effective_age(
            self.custom_age_min_months,
            self.custom_age_max_months,
            self.publisher_age_min_months,
            self.publisher_age_max_months,
        )


class Author(Base):
    __tablename__ = "authors"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String)
    normalized_name: Mapped[str] = mapped_column(String, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )

    __table_args__ = (CheckConstraint("length(btrim(name)) > 0", name="name_not_empty"),)


class BookAuthor(Base):
    __tablename__ = "book_authors"
    __table_args__ = (
        UniqueConstraint("book_id", "position", name="uq_book_authors_book_id_position"),
        CheckConstraint("position >= 0", name="position_non_negative"),
    )

    book_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("books.id", ondelete="CASCADE"), primary_key=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("authors.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    position: Mapped[int] = mapped_column(Integer)

    book: Mapped[Book] = relationship(back_populates="author_links")
    author: Mapped[Author] = relationship(lazy="joined")
