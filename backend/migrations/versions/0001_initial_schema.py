"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-06 19:43:49.690490
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "authors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("normalized_name", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name=op.f("ck_authors_name_not_empty")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_authors")),
    )
    op.create_index(
        op.f("ix_authors_normalized_name"), "authors", ["normalized_name"], unique=False
    )
    op.create_table(
        "books",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("subtitle", sa.String(), nullable=True),
        sa.Column("isbn13", sa.String(length=13), nullable=True),
        sa.Column("publisher", sa.String(), nullable=True),
        sa.Column("publication_year", sa.Integer(), nullable=True),
        sa.Column("language", sa.String(length=2), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("cover_url", sa.Text(), nullable=True),
        sa.Column("publisher_age_min_months", sa.Integer(), nullable=True),
        sa.Column("publisher_age_max_months", sa.Integer(), nullable=True),
        sa.Column("custom_age_min_months", sa.Integer(), nullable=True),
        sa.Column("custom_age_max_months", sa.Integer(), nullable=True),
        sa.Column("age_source_url", sa.Text(), nullable=True),
        sa.Column("age_source_name", sa.String(), nullable=True),
        sa.Column("owned", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("has_read", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("wishlist_override", sa.Boolean(), nullable=True),
        sa.Column("search_text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "isbn13 IS NULL OR isbn13 ~ '^97[89][0-9]{10}$'", name=op.f("ck_books_isbn13_format")
        ),
        sa.CheckConstraint(
            "language IS NULL OR language ~ '^[a-z]{2}$'", name=op.f("ck_books_language_format")
        ),
        sa.CheckConstraint(
            "custom_age_max_months IS NULL OR custom_age_max_months BETWEEN 0 AND 1200",
            name=op.f("ck_books_custom_age_max_range"),
        ),
        sa.CheckConstraint(
            "custom_age_min_months IS NULL OR custom_age_max_months IS NULL OR custom_age_min_months <= custom_age_max_months",
            name=op.f("ck_books_custom_age_min_le_max"),
        ),
        sa.CheckConstraint(
            "custom_age_min_months IS NULL OR custom_age_min_months BETWEEN 0 AND 1200",
            name=op.f("ck_books_custom_age_min_range"),
        ),
        sa.CheckConstraint("length(btrim(title)) > 0", name=op.f("ck_books_title_not_empty")),
        sa.CheckConstraint(
            "publisher_age_max_months IS NULL OR publisher_age_max_months BETWEEN 0 AND 1200",
            name=op.f("ck_books_publisher_age_max_range"),
        ),
        sa.CheckConstraint(
            "publisher_age_min_months IS NULL OR publisher_age_max_months IS NULL OR publisher_age_min_months <= publisher_age_max_months",
            name=op.f("ck_books_publisher_age_min_le_max"),
        ),
        sa.CheckConstraint(
            "publisher_age_min_months IS NULL OR publisher_age_min_months BETWEEN 0 AND 1200",
            name=op.f("ck_books_publisher_age_min_range"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_books")),
        sa.UniqueConstraint("isbn13", name=op.f("uq_books_isbn13")),
    )
    op.create_index("ix_books_created_at_id", "books", ["created_at", "id"], unique=False)
    op.create_index("ix_books_search_text_id", "books", ["search_text", "id"], unique=False)
    op.create_table(
        "household_users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_household_users")),
        sa.UniqueConstraint("username", name=op.f("uq_household_users_username")),
    )
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("client_ip", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=True),
        sa.Column("succeeded", sa.Boolean(), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_attempts")),
    )
    op.create_index(
        op.f("ix_login_attempts_attempted_at"), "login_attempts", ["attempted_at"], unique=False
    )
    op.create_index(
        op.f("ix_login_attempts_client_ip"), "login_attempts", ["client_ip"], unique=False
    )
    op.create_index(
        op.f("ix_login_attempts_username"), "login_attempts", ["username"], unique=False
    )
    op.create_table(
        "book_authors",
        sa.Column("book_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.CheckConstraint("position >= 0", name=op.f("ck_book_authors_position_non_negative")),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["authors.id"],
            name=op.f("fk_book_authors_author_id_authors"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["book_id"],
            ["books.id"],
            name=op.f("fk_book_authors_book_id_books"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("book_id", "author_id", name=op.f("pk_book_authors")),
        sa.UniqueConstraint("book_id", "position", name="uq_book_authors_book_id_position"),
    )
    op.create_index(op.f("ix_book_authors_author_id"), "book_authors", ["author_id"], unique=False)
    op.create_table(
        "loans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_id", sa.Uuid(), nullable=False),
        sa.Column("borrowed_at", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("returned_at", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "due_date IS NULL OR due_date >= borrowed_at",
            name=op.f("ck_loans_due_not_before_borrowed"),
        ),
        sa.CheckConstraint(
            "returned_at IS NULL OR returned_at >= borrowed_at",
            name=op.f("ck_loans_returned_not_before_borrowed"),
        ),
        sa.ForeignKeyConstraint(
            ["book_id"], ["books.id"], name=op.f("fk_loans_book_id_books"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_loans")),
    )
    op.create_index(op.f("ix_loans_book_id"), "loans", ["book_id"], unique=False)
    op.create_index(
        "uq_loans_one_active_per_book",
        "loans",
        ["book_id"],
        unique=True,
        postgresql_where=sa.text("returned_at IS NULL"),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("csrf_token_hash", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["household_users.id"],
            name=op.f("fk_sessions_user_id_household_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )
    op.create_index(op.f("ix_sessions_expires_at"), "sessions", ["expires_at"], unique=False)
    op.create_index(op.f("ix_sessions_user_id"), "sessions", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_sessions_user_id"), table_name="sessions")
    op.drop_index(op.f("ix_sessions_expires_at"), table_name="sessions")
    op.drop_table("sessions")
    op.drop_index(
        "uq_loans_one_active_per_book",
        table_name="loans",
        postgresql_where=sa.text("returned_at IS NULL"),
    )
    op.drop_index(op.f("ix_loans_book_id"), table_name="loans")
    op.drop_table("loans")
    op.drop_index(op.f("ix_book_authors_author_id"), table_name="book_authors")
    op.drop_table("book_authors")
    op.drop_index(op.f("ix_login_attempts_username"), table_name="login_attempts")
    op.drop_index(op.f("ix_login_attempts_client_ip"), table_name="login_attempts")
    op.drop_index(op.f("ix_login_attempts_attempted_at"), table_name="login_attempts")
    op.drop_table("login_attempts")
    op.drop_table("household_users")
    op.drop_index("ix_books_search_text_id", table_name="books")
    op.drop_index("ix_books_created_at_id", table_name="books")
    op.drop_table("books")
    op.drop_index(op.f("ix_authors_normalized_name"), table_name="authors")
    op.drop_table("authors")
