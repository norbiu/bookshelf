import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.catalogue.rules import AGE_MAX_MONTHS, AGE_MIN_MONTHS, AgeSource

SortKey = Literal["title", "-title", "created_at", "-created_at", "author", "-author"]


def _strip_required(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Câmpul nu poate fi gol.")
    return value


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _http_url(value: str | None) -> str | None:
    value = _strip_optional(value)
    if value is not None and not value.lower().startswith(("http://", "https://")):
        raise ValueError("Adresa trebuie să înceapă cu http:// sau https://.")
    return value


RequiredText = Annotated[str, Field(max_length=500), AfterValidator(_strip_required)]
OptionalText = Annotated[str | None, Field(max_length=500), AfterValidator(_strip_optional)]
LongText = Annotated[str | None, Field(max_length=20000), AfterValidator(_strip_optional)]
UrlText = Annotated[str | None, Field(max_length=2000), AfterValidator(_http_url)]
AgeMonths = Annotated[int | None, Field(ge=AGE_MIN_MONTHS, le=AGE_MAX_MONTHS)]
Year = Annotated[int | None, Field(ge=0, le=9999)]


class AuthorRef(BaseModel):
    """Exactly one of `{id}`, `{name}` or `{name, create_new: true}`."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID | None = None
    name: Annotated[str | None, Field(max_length=300)] = None
    create_new: bool = False

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        if self.name is not None:
            self.name = self.name.strip()
            if not self.name:
                raise ValueError("Numele autorului nu poate fi gol.")
        if (self.id is None) == (self.name is None):
            raise ValueError("Fiecare autor trebuie să aibă fie un id, fie un nume.")
        if self.create_new and self.name is None:
            raise ValueError("Opțiunea create_new se folosește doar împreună cu un nume.")
        return self


class BookFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subtitle: OptionalText = None
    isbn: Annotated[str | None, Field(max_length=40)] = None
    publisher: OptionalText = None
    publication_year: Year = None
    language: Annotated[str | None, Field(max_length=10)] = None
    description: LongText = None
    cover_url: UrlText = None
    publisher_age_min_months: AgeMonths = None
    publisher_age_max_months: AgeMonths = None
    custom_age_min_months: AgeMonths = None
    custom_age_max_months: AgeMonths = None
    age_source_url: UrlText = None
    age_source_name: OptionalText = None
    wishlist_override: bool | None = None


class BookCreate(BookFields):
    title: RequiredText
    owned: bool = False
    has_read: bool = False
    authors: Annotated[list[AuthorRef], Field(max_length=50)] = []


class BookUpdate(BookFields):
    """Only fields present in the request body are changed."""

    title: RequiredText | None = None
    owned: bool | None = None
    has_read: bool | None = None
    authors: Annotated[list[AuthorRef] | None, Field(max_length=50)] = None

    @model_validator(mode="after")
    def _no_null_for_required(self) -> Self:
        for name in ("title", "owned", "has_read", "authors"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"Câmpul {name} nu poate fi null.")
        return self


class AuthorOut(BaseModel):
    id: uuid.UUID
    name: str


class BookOut(BaseModel):
    id: uuid.UUID
    title: str
    subtitle: str | None
    isbn13: str | None
    publisher: str | None
    publication_year: int | None
    language: str | None
    description: str | None
    cover_url: str | None
    publisher_age_min_months: int | None
    publisher_age_max_months: int | None
    custom_age_min_months: int | None
    custom_age_max_months: int | None
    age_source_url: str | None
    age_source_name: str | None
    owned: bool
    has_read: bool
    wishlist_override: bool | None
    created_at: datetime
    updated_at: datetime
    authors: list[AuthorOut]
    effective_age_min_months: int | None
    effective_age_max_months: int | None
    effective_age_source: AgeSource | None
    currently_borrowed: bool
    ever_borrowed: bool
    discovery_eligible: bool
