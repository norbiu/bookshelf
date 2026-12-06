"""Catalogue business logic: books, author resolution, filters, sorting and deletion."""

import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, and_, delete, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.catalogue import rules
from app.catalogue.models import Author, Book, BookAuthor
from app.catalogue.schemas import AuthorOut, AuthorRef, BookCreate, BookOut, BookUpdate, SortKey
from app.core.errors import ApiError, validation_error
from app.core.isbn import InvalidIsbnError, has_isbn_shape, normalize_isbn
from app.core.languages import is_valid_language
from app.core.pagination import Page
from app.core.text import normalize_text
from app.loans.models import Loan

# --- Derived SQL expressions ----------------------------------------------------------------

currently_borrowed_expr = exists().where(Loan.book_id == Book.id, Loan.returned_at.is_(None))
ever_borrowed_expr = exists().where(Loan.book_id == Book.id)

# Data model §6, mirroring rules.discovery_eligible.
discovery_expr = or_(
    Book.wishlist_override.is_(True),
    and_(
        Book.wishlist_override.is_(None),
        Book.owned.is_(False),
        Book.has_read.is_(False),
        ~ever_borrowed_expr,
    ),
)

effective_min = Book.effective_age_min_months
effective_max = Book.effective_age_max_months
has_age_range_expr = or_(effective_min.is_not(None), effective_max.is_not(None))


def age_overlap_expr(filter_min: int | None, filter_max: int | None) -> ColumnElement[bool]:
    """Data model §8, mirroring rules.age_overlaps."""
    conditions: list[ColumnElement[bool]] = [has_age_range_expr]
    if filter_max is not None:
        conditions.append(func.coalesce(effective_min, 0) <= filter_max)
    if filter_min is not None:
        conditions.append(or_(effective_max.is_(None), effective_max >= filter_min))
    return and_(*conditions)


first_author_name_expr = (
    select(Author.normalized_name)
    .join(BookAuthor, BookAuthor.author_id == Author.id)
    .where(BookAuthor.book_id == Book.id, BookAuthor.position == 0)
    .correlate(Book)
    .scalar_subquery()
)


def order_by_for(sort: SortKey) -> list[Any]:
    """Data model §11: total, deterministic order (tie-breakers always ascending, ending with id)."""
    descending = sort.startswith("-")
    key = sort.lstrip("-")
    if key == "title":
        primary = Book.search_text.desc() if descending else Book.search_text.asc()
        return [primary, Book.id.asc()]
    if key == "created_at":
        created = Book.created_at.desc() if descending else Book.created_at.asc()
        return [created, Book.id.asc()]
    author = first_author_name_expr.desc() if descending else first_author_name_expr.asc()
    return [author.nulls_last(), Book.search_text.asc(), Book.id.asc()]


# --- Input normalization --------------------------------------------------------------------


def _invalid_isbn(value: str) -> ApiError:
    return ApiError(
        422,
        "invalid_isbn",
        "ISBN-ul nu este valid. Verifică cifrele (ISBN-10 sau ISBN-13).",
        {"value": value},
    )


def parse_isbn(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    try:
        return normalize_isbn(value)
    except InvalidIsbnError:
        raise _invalid_isbn(value) from None


def parse_language(value: str | None, loc: list[str]) -> str | None:
    if value is None or not value.strip():
        return None
    code = value.strip().lower()
    if not is_valid_language(code):
        raise validation_error(
            [{"loc": loc, "message": "Codul de limbă nu este valid (ISO 639-1, de ex. „ro”)."}]
        )
    return code


def _check_age_pairs(values: dict[str, Any]) -> None:
    errors = []
    for prefix in ("publisher", "custom"):
        lo, hi = values.get(f"{prefix}_age_min_months"), values.get(f"{prefix}_age_max_months")
        if lo is not None and hi is not None and lo > hi:
            errors.append(
                {
                    "loc": ["body", f"{prefix}_age_min_months"],
                    "message": "Vârsta minimă nu poate fi mai mare decât vârsta maximă.",
                }
            )
    if errors:
        raise validation_error(errors)


def _search_text(title: str, subtitle: str | None) -> str:
    return normalize_text(f"{title} {subtitle or ''}")


# --- Author resolution (data model §2) ------------------------------------------------------


@dataclass
class _Resolution:
    kind: Literal["existing", "new"]
    author: Author | None = None
    name: str | None = None


def resolve_authors(db: Session, refs: list[AuthorRef]) -> list[Author]:
    """Resolve an ordered author list. Nothing is created unless every item resolves.

    Raises 409 `author_name_collision` listing every colliding name and its candidates.
    """
    resolutions: list[_Resolution] = []
    collisions: list[dict[str, Any]] = []
    for index, ref in enumerate(refs):
        if ref.id is not None:
            author = db.get(Author, ref.id)
            if author is None:
                raise validation_error(
                    [{"loc": ["body", "authors", str(index)], "message": "Autorul nu există."}]
                )
            resolutions.append(_Resolution("existing", author=author))
            continue
        name = ref.name
        assert name is not None  # guaranteed by AuthorRef  # noqa: S101
        if ref.create_new:
            resolutions.append(_Resolution("new", name=name))
            continue
        normalized = normalize_text(name)
        candidates = list(
            db.scalars(
                select(Author)
                .where(Author.normalized_name == normalized)
                .order_by(Author.created_at, Author.id)
            )
        )
        identical = [a for a in candidates if a.name == name]
        if len(identical) == 1:
            resolutions.append(_Resolution("existing", author=identical[0]))
        elif not candidates:
            resolutions.append(_Resolution("new", name=name))
        else:
            ordered = identical + [a for a in candidates if a.name != name]
            collisions.append(
                {
                    "index": index,
                    "name": name,
                    "candidates": [{"id": str(a.id), "name": a.name} for a in ordered],
                }
            )
            resolutions.append(_Resolution("existing", author=ordered[0]))

    if collisions:
        raise ApiError(
            409,
            "author_name_collision",
            "Există deja un autor cu un nume asemănător. Alege autorul existent "
            "sau creează un autor nou.",
            {"collisions": collisions},
        )

    seen: set[object] = set()
    for index, (ref, res) in enumerate(zip(refs, resolutions, strict=True)):
        if res.kind == "existing":
            assert res.author is not None  # noqa: S101
            key: object = res.author.id
        elif ref.create_new:
            key = ("create_new", index)
        else:
            key = ("new", normalize_text(res.name))
        if key in seen:
            raise validation_error(
                [
                    {
                        "loc": ["body", "authors", str(index)],
                        "message": "Același autor apare de mai multe ori.",
                    }
                ]
            )
        seen.add(key)

    authors: list[Author] = []
    for res in resolutions:
        if res.kind == "existing":
            assert res.author is not None  # noqa: S101
            authors.append(res.author)
        else:
            assert res.name is not None  # noqa: S101
            author = Author(name=res.name, normalized_name=normalize_text(res.name))
            db.add(author)
            authors.append(author)
    db.flush()
    return authors


# --- Reading --------------------------------------------------------------------------------


@dataclass(frozen=True)
class BookFilters:
    search: str | None = None
    author: uuid.UUID | None = None
    language: str | None = None
    age_min_months: int | None = None
    age_max_months: int | None = None
    missing_age_range: bool | None = None
    owned: bool | None = None
    has_read: bool | None = None
    currently_borrowed: bool | None = None
    ever_borrowed: bool | None = None
    discovery: bool | None = None


def _flag(expr: ColumnElement[bool], wanted: bool) -> ColumnElement[bool]:
    return expr if wanted else ~expr


def filter_conditions(f: BookFilters) -> list[ColumnElement[bool]]:
    conds: list[ColumnElement[bool]] = []
    if f.search is not None and f.search.strip():
        term = f.search.strip()
        if has_isbn_shape(term):
            isbn = parse_isbn(term)
            conds.append(Book.isbn13 == isbn)
        else:
            normalized = normalize_text(term)
            if normalized:
                escaped = normalized.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                pattern = f"%{escaped}%"
                author_match = (
                    exists()
                    .where(
                        BookAuthor.book_id == Book.id,
                        BookAuthor.author_id == Author.id,
                        Author.normalized_name.like(pattern, escape="\\"),
                    )
                    .correlate(Book)
                )
                conds.append(or_(Book.search_text.like(pattern, escape="\\"), author_match))
    if f.author is not None:
        conds.append(
            exists().where(BookAuthor.book_id == Book.id, BookAuthor.author_id == f.author)
        )
    if f.language is not None:
        conds.append(Book.language == parse_language(f.language, ["query", "language"]))
    if f.age_min_months is not None or f.age_max_months is not None:
        if (
            f.age_min_months is not None
            and f.age_max_months is not None
            and f.age_min_months > f.age_max_months
        ):
            raise validation_error(
                [
                    {
                        "loc": ["query", "age_min_months"],
                        "message": "Vârsta minimă nu poate fi mai mare decât vârsta maximă.",
                    }
                ]
            )
        conds.append(age_overlap_expr(f.age_min_months, f.age_max_months))
    if f.missing_age_range is not None:
        conds.append(_flag(~has_age_range_expr, f.missing_age_range))
    if f.owned is not None:
        conds.append(Book.owned.is_(f.owned))
    if f.has_read is not None:
        conds.append(Book.has_read.is_(f.has_read))
    if f.currently_borrowed is not None:
        conds.append(_flag(currently_borrowed_expr, f.currently_borrowed))
    if f.ever_borrowed is not None:
        conds.append(_flag(ever_borrowed_expr, f.ever_borrowed))
    if f.discovery is not None:
        conds.append(_flag(discovery_expr, f.discovery))
    return conds


def _book_select() -> Select[Book, bool, bool]:
    return select(
        Book,
        currently_borrowed_expr.label("currently_borrowed"),
        ever_borrowed_expr.label("ever_borrowed"),
    ).options(selectinload(Book.author_links))


def to_out(book: Book, currently_borrowed: bool, ever_borrowed: bool) -> BookOut:
    return BookOut(
        id=book.id,
        title=book.title,
        subtitle=book.subtitle,
        isbn13=book.isbn13,
        publisher=book.publisher,
        publication_year=book.publication_year,
        language=book.language,
        description=book.description,
        cover_url=book.cover_url,
        publisher_age_min_months=book.publisher_age_min_months,
        publisher_age_max_months=book.publisher_age_max_months,
        custom_age_min_months=book.custom_age_min_months,
        custom_age_max_months=book.custom_age_max_months,
        age_source_url=book.age_source_url,
        age_source_name=book.age_source_name,
        owned=book.owned,
        has_read=book.has_read,
        wishlist_override=book.wishlist_override,
        created_at=book.created_at,
        updated_at=book.updated_at,
        authors=[AuthorOut(id=link.author.id, name=link.author.name) for link in book.author_links],
        effective_age_min_months=book.effective_age_min_months,
        effective_age_max_months=book.effective_age_max_months,
        effective_age_source=book.effective_age_source,
        currently_borrowed=currently_borrowed,
        ever_borrowed=ever_borrowed,
        discovery_eligible=rules.discovery_eligible(
            book.owned, book.has_read, ever_borrowed, book.wishlist_override
        ),
    )


def list_books(
    db: Session, filters: BookFilters, sort: SortKey, page: int, page_size: int
) -> Page[BookOut]:
    conds = filter_conditions(filters)
    total = db.scalar(select(func.count()).select_from(Book).where(*conds)) or 0
    rows = db.execute(
        _book_select()
        .where(*conds)
        .order_by(*order_by_for(sort))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page[BookOut](
        items=[to_out(book, cur, ever) for book, cur, ever in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


def _not_found() -> ApiError:
    return ApiError(404, "book_not_found", "Cartea nu a fost găsită.")


def get_book(db: Session, book_id: uuid.UUID) -> BookOut:
    db.expire_all()
    row = db.execute(_book_select().where(Book.id == book_id)).first()
    if row is None:
        raise _not_found()
    book, cur, ever = row
    return to_out(book, cur, ever)


# --- Writing --------------------------------------------------------------------------------


def _duplicate_isbn(db: Session, isbn13: str, exclude: uuid.UUID | None) -> ApiError | None:
    stmt = select(Book.id).where(Book.isbn13 == isbn13)
    if exclude is not None:
        stmt = stmt.where(Book.id != exclude)
    existing = db.scalar(stmt)
    if existing is None:
        return None
    return ApiError(
        409,
        "duplicate_isbn",
        "Există deja o carte cu acest ISBN.",
        {"book_id": str(existing), "isbn13": isbn13},
    )


def _commit_book(db: Session, isbn13: str | None, book_id: uuid.UUID) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if isbn13 and "uq_books_isbn13" in str(exc.orig):
            error = _duplicate_isbn(db, isbn13, book_id)
            if error:
                raise error from None
        raise


def _set_authors(db: Session, book: Book, authors: list[Author]) -> None:
    if book.author_links:
        book.author_links.clear()
        db.flush()  # remove old links before inserting new positions
    book.author_links.extend(
        BookAuthor(author=author, position=position) for position, author in enumerate(authors)
    )


_PLAIN_FIELDS = (
    "subtitle",
    "publisher",
    "publication_year",
    "description",
    "cover_url",
    "publisher_age_min_months",
    "publisher_age_max_months",
    "custom_age_min_months",
    "custom_age_max_months",
    "age_source_url",
    "age_source_name",
    "wishlist_override",
)


def create_book(db: Session, data: BookCreate) -> BookOut:
    values = data.model_dump(exclude={"authors", "isbn", "language"})
    values["isbn13"] = parse_isbn(data.isbn)
    values["language"] = parse_language(data.language, ["body", "language"])
    _check_age_pairs(values)
    if values["isbn13"] and (error := _duplicate_isbn(db, values["isbn13"], None)):
        raise error
    authors = resolve_authors(db, data.authors)
    book = Book(**values, search_text=_search_text(data.title, data.subtitle))
    db.add(book)
    _set_authors(db, book, authors)
    db.flush()
    _commit_book(db, values["isbn13"], book.id)
    return get_book(db, book.id)


def update_book(db: Session, book_id: uuid.UUID, data: BookUpdate) -> BookOut:
    book = db.get(Book, book_id, with_for_update=True)
    if book is None:
        raise _not_found()
    supplied = data.model_fields_set
    changes: dict[str, Any] = {}
    for name in (*_PLAIN_FIELDS, "title", "owned", "has_read"):
        if name in supplied:
            changes[name] = getattr(data, name)
    if "isbn" in supplied:
        changes["isbn13"] = parse_isbn(data.isbn)
    if "language" in supplied:
        changes["language"] = parse_language(data.language, ["body", "language"])

    resulting = {
        name: changes.get(name, getattr(book, name))
        for name in (
            "publisher_age_min_months",
            "publisher_age_max_months",
            "custom_age_min_months",
            "custom_age_max_months",
        )
    }
    _check_age_pairs(resulting)
    if changes.get("isbn13") and (error := _duplicate_isbn(db, changes["isbn13"], book.id)):
        raise error

    authors = resolve_authors(db, data.authors) if data.authors is not None else None
    for name, value in changes.items():
        setattr(book, name, value)
    book.search_text = _search_text(book.title, book.subtitle)
    if authors is not None:
        _set_authors(db, book, authors)
    db.flush()
    _commit_book(db, book.isbn13, book.id)
    return get_book(db, book.id)


def _active_loan_error() -> ApiError:
    return ApiError(
        409,
        "book_has_active_loan",
        "Cartea este împrumutată acum și nu poate fi ștearsă. Marcheaz-o mai întâi ca returnată.",
    )


def delete_book(db: Session, book_id: uuid.UUID, confirm_delete_history: bool | None) -> None:
    """API spec DELETE /books/{id}. The row lock blocks concurrent loan creation until commit."""
    book = db.get(Book, book_id, with_for_update=True)
    if book is None:
        raise _not_found()
    active = db.scalar(
        select(func.count())
        .select_from(Loan)
        .where(Loan.book_id == book_id, Loan.returned_at.is_(None))
    )
    if active:
        raise _active_loan_error()
    history = (
        db.scalar(
            select(func.count())
            .select_from(Loan)
            .where(Loan.book_id == book_id, Loan.returned_at.is_not(None))
        )
        or 0
    )
    if history and confirm_delete_history is not True:
        raise ApiError(
            409,
            "book_has_loan_history",
            "Cartea are împrumuturi în istoric. Confirmă că vrei să ștergi și istoricul.",
            {"loan_count": history},
        )
    # Only returned loans are deleted; the RESTRICT foreign key makes any other loan
    # block the deletion instead of being removed with the book.
    db.execute(delete(Loan).where(Loan.book_id == book_id, Loan.returned_at.is_not(None)))
    db.delete(book)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _active_loan_error() from None
