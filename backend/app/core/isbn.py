"""The single ISBN validation and normalization function (data model §10)."""

import re

_ISBN_SHAPE = re.compile(r"^(\d{9}[\dX]|\d{13})$")


class InvalidIsbnError(ValueError):
    pass


def _strip(raw: str) -> str:
    return re.sub(r"[\s-]", "", raw).upper()


def has_isbn_shape(raw: str) -> bool:
    """True when the value, without hyphens and spaces, looks like an ISBN-10 or ISBN-13."""
    return bool(_ISBN_SHAPE.match(_strip(raw)))


def _isbn13_check_digit(first12: str) -> str:
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first12))
    return str((10 - total % 10) % 10)


def normalize_isbn(raw: str) -> str:
    """Validate an ISBN-10 or ISBN-13 and return it as a bare ISBN-13.

    Raises InvalidIsbnError for anything that is not a valid ISBN.
    """
    value = _strip(raw)
    if len(value) == 10:
        if not re.fullmatch(r"\d{9}[\dX]", value):
            raise InvalidIsbnError(raw)
        total = sum(
            (10 if ch == "X" else int(ch)) * weight
            for ch, weight in zip(value, range(10, 0, -1), strict=True)
        )
        if total % 11 != 0:
            raise InvalidIsbnError(raw)
        first12 = "978" + value[:9]
        return first12 + _isbn13_check_digit(first12)
    if len(value) == 13:
        if not value.isdigit() or not value.startswith(("978", "979")):
            raise InvalidIsbnError(raw)
        if _isbn13_check_digit(value[:12]) != value[12]:
            raise InvalidIsbnError(raw)
        return value
    raise InvalidIsbnError(raw)
