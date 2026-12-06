import pytest

from app.catalogue.rules import age_overlaps, discovery_eligible, effective_age


@pytest.mark.parametrize(
    ("custom", "publisher", "expected"),
    [
        ((None, None), (None, None), (None, None, None)),
        ((None, None), (36, 72), (36, 72, "publisher")),
        ((None, None), (36, None), (36, None, "publisher")),
        ((48, 96), (36, 72), (48, 96, "custom")),
        # The family pair is used as a whole; publisher values never complete it.
        ((48, None), (36, 72), (48, None, "custom")),
        ((None, 60), (36, 72), (None, 60, "custom")),
        ((24, None), (None, None), (24, None, "custom")),
    ],
)
def test_effective_age(custom, publisher, expected) -> None:
    assert effective_age(*custom, *publisher) == expected


Y = 12


@pytest.mark.parametrize(
    ("book", "flt", "expected"),
    [
        ((2 * Y, 5 * Y), (4 * Y, 6 * Y), True),  # data model example
        ((3 * Y, None), (0, 2 * Y), False),  # 3+ vs 0-2
        ((None, 4 * Y), (4 * Y, 6 * Y), True),  # inclusive bound
        ((3 * Y, None), (10 * Y, None), True),  # 3+ vs 10+
        ((2 * Y, 5 * Y), (5 * Y, 5 * Y), True),  # touching upper bound
        ((2 * Y, 5 * Y), (5 * Y + 1, None), False),
        ((2 * Y, 5 * Y), (None, 2 * Y), True),  # open filter min, touching
        ((2 * Y, 5 * Y), (None, 2 * Y - 1), False),
        ((None, None), (0, 1200), False),  # missing range never matches
        ((None, None), (None, None), False),
        ((None, 4 * Y), (None, None), True),
    ],
)
def test_age_overlap(book, flt, expected) -> None:
    assert age_overlaps(*book, *flt) is expected


@pytest.mark.parametrize(
    ("owned", "has_read", "borrowed", "override", "expected"),
    [
        (False, False, False, None, True),
        (True, False, False, None, False),
        (False, True, False, None, False),
        (False, False, True, None, False),
        (False, False, False, False, False),
        (True, True, True, True, True),
        (False, False, False, True, True),
    ],
)
def test_discovery_eligible(owned, has_read, borrowed, override, expected) -> None:
    assert discovery_eligible(owned, has_read, borrowed, override) is expected
