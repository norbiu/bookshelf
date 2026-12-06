import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import get_auth_context
from app.catalogue import service
from app.catalogue.schemas import BookCreate, BookOut, BookUpdate, SortKey
from app.core.database import get_db
from app.core.pagination import DEFAULT_PAGE_SIZE, Page, PageParam, PageSizeParam
from app.core.params import StrictBool

router = APIRouter(prefix="/books", tags=["books"], dependencies=[Depends(get_auth_context)])

Db = Annotated[Session, Depends(get_db)]
AgeQuery = Annotated[int | None, Query(ge=0, le=1200)]
FlagQuery = Annotated[StrictBool | None, Query()]


@router.get("", response_model=Page[BookOut])
def list_books(
    db: Db,
    search: Annotated[str | None, Query(max_length=200)] = None,
    author: uuid.UUID | None = None,
    language: Annotated[str | None, Query(max_length=10)] = None,
    age_min_months: AgeQuery = None,
    age_max_months: AgeQuery = None,
    missing_age_range: FlagQuery = None,
    owned: FlagQuery = None,
    has_read: FlagQuery = None,
    currently_borrowed: FlagQuery = None,
    ever_borrowed: FlagQuery = None,
    discovery: FlagQuery = None,
    page: PageParam = 1,
    page_size: PageSizeParam = DEFAULT_PAGE_SIZE,
    sort: SortKey = "title",
) -> Page[BookOut]:
    filters = service.BookFilters(
        search=search,
        author=author,
        language=language,
        age_min_months=age_min_months,
        age_max_months=age_max_months,
        missing_age_range=missing_age_range,
        owned=owned,
        has_read=has_read,
        currently_borrowed=currently_borrowed,
        ever_borrowed=ever_borrowed,
        discovery=discovery,
    )
    return service.list_books(db, filters, sort, page, page_size)


@router.post("", response_model=BookOut, status_code=201)
def create_book(body: BookCreate, db: Db) -> BookOut:
    return service.create_book(db, body)


@router.get("/{book_id}", response_model=BookOut)
def get_book(book_id: uuid.UUID, db: Db) -> BookOut:
    return service.get_book(db, book_id)


@router.patch("/{book_id}", response_model=BookOut)
def update_book(book_id: uuid.UUID, body: BookUpdate, db: Db) -> BookOut:
    return service.update_book(db, book_id, body)


@router.delete("/{book_id}", status_code=204, response_class=Response)
def delete_book(book_id: uuid.UUID, db: Db, confirm_delete_history: FlagQuery = None) -> Response:
    service.delete_book(db, book_id, confirm_delete_history)
    return Response(status_code=204)
