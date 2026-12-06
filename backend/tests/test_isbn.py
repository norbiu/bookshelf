import pytest

from app.core.isbn import InvalidIsbnError, has_isbn_shape, normalize_isbn


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("9789734609444", "9789734609444"),
        ("978-973-46-0944-4", "9789734609444"),
        ("978 973 46 0944 4", "9789734609444"),
        ("0306406152", "9780306406157"),  # ISBN-10 converted
        ("0-306-40615-2", "9780306406157"),
        ("080442957X", "9780804429573"),  # check digit X
        ("080442957x", "9780804429573"),  # lowercase x
        ("0-8044-2957-x", "9780804429573"),
        ("9791032305690", "9791032305690"),  # 979 prefix
    ],
)
def test_valid_isbns_normalize_to_isbn13(raw: str, expected: str) -> None:
    assert normalize_isbn(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "9789734609445",  # bad ISBN-13 checksum
        "0306406153",  # bad ISBN-10 checksum
        "9771234567898",  # valid EAN checksum, wrong prefix
        "123456789",  # too short
        "97897346094440",  # too long
        "X306406152",  # X not in last position
        "978973460944X",  # X in ISBN-13
        "abc",
        "",
    ],
)
def test_invalid_isbns_rejected(raw: str) -> None:
    with pytest.raises(InvalidIsbnError):
        normalize_isbn(raw)


@pytest.mark.parametrize(
    ("raw", "shape"),
    [
        ("0306406152", True),
        ("0-306-40615-2", True),
        ("080442957x", True),
        ("9789734609444", True),
        ("9789734609447", True),  # shape only, checksum not considered
        ("Povești", False),
        ("12345", False),
        ("978973460944", False),
    ],
)
def test_isbn_shape(raw: str, shape: bool) -> None:
    assert has_isbn_shape(raw) is shape
