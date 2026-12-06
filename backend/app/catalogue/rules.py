"""Catalogue business rules as pure functions (age range, discovery).

The SQL counterparts used for filtering live next to the models (hybrid expressions) and in
the service; tests check that both agree.
"""

from typing import Literal

AgeSource = Literal["custom", "publisher"]

AGE_MIN_MONTHS = 0
AGE_MAX_MONTHS = 1200


def effective_age(
    custom_min: int | None,
    custom_max: int | None,
    publisher_min: int | None,
    publisher_max: int | None,
) -> tuple[int | None, int | None, AgeSource | None]:
    """Data model §7: the family pair is used as a whole when any part of it is set."""
    if custom_min is not None or custom_max is not None:
        return custom_min, custom_max, "custom"
    if publisher_min is not None or publisher_max is not None:
        return publisher_min, publisher_max, "publisher"
    return None, None, None


def age_overlaps(
    book_min: int | None,
    book_max: int | None,
    filter_min: int | None,
    filter_max: int | None,
) -> bool:
    """Data model §8: inclusive overlap; open bounds are unbounded; missing ranges never match."""
    if book_min is None and book_max is None:
        return False
    book_lower = book_min if book_min is not None else 0
    filter_lower = filter_min if filter_min is not None else 0
    book_upper_ok = book_max is None or book_max >= filter_lower
    lower_ok = filter_max is None or book_lower <= filter_max
    return book_upper_ok and lower_ok


def discovery_eligible(
    owned: bool, has_read: bool, ever_borrowed: bool, wishlist_override: bool | None
) -> bool:
    """Data model §6: explicit inclusion, or automatic eligibility when not overridden."""
    if wishlist_override is True:
        return True
    if wishlist_override is False:
        return False
    return not owned and not has_read and not ever_borrowed
