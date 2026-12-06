from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.catalogue.models import Author, Book, BookAuthor
from app.loans.models import Loan
from tests.factories import add_loan


def create(client: TestClient, title: str = "Carte", **fields: Any) -> dict[str, Any]:
    response = client.post("/api/books", json={"title": title, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def titles(client: TestClient, **params: Any) -> list[str]:
    response = client.get("/api/books", params={"page_size": 100, **params})
    assert response.status_code == 200, response.text
    return [b["title"] for b in response.json()["items"]]


def error_code(response) -> str:
    return response.json()["error"]["code"]


# --- Create / read / update ------------------------------------------------------------------


def test_create_book_persists_all_fields(auth_client: TestClient, db: Session) -> None:
    book = create(
        auth_client,
        "  Povești  ",
        subtitle="Ediție ilustrată",
        isbn="0-306-40615-2",
        publisher="Editura Ion Creangă",
        publication_year=2019,
        language="RO",
        description="Descriere",
        cover_url="https://example.org/c.jpg",
        publisher_age_min_months=36,
        publisher_age_max_months=72,
        age_source_name="Editura",
        age_source_url="https://example.org/varsta",
        owned=True,
        authors=[{"name": "Ion Creangă"}],
    )
    assert book["title"] == "Povești"
    assert book["isbn13"] == "9780306406157"
    assert book["language"] == "ro"
    assert book["authors"][0]["name"] == "Ion Creangă"
    assert book["effective_age_min_months"] == 36
    assert book["effective_age_source"] == "publisher"
    assert book["currently_borrowed"] is False
    assert book["ever_borrowed"] is False
    assert book["discovery_eligible"] is False  # owned
    assert "search_text" not in book

    stored = db.get(Book, book["id"])
    assert stored is not None
    assert stored.search_text == "povesti editie ilustrata"
    assert stored.owned is True and stored.has_read is False
    author = db.scalars(select(Author)).one()
    assert author.name == "Ion Creangă" and author.normalized_name == "ion creanga"

    fetched = auth_client.get(f"/api/books/{book['id']}").json()
    assert fetched == book


def test_new_book_defaults_do_not_imply_status(auth_client: TestClient) -> None:
    book = create(auth_client, "Doar în catalog")
    assert book["owned"] is False
    assert book["has_read"] is False
    assert book["wishlist_override"] is None
    assert book["discovery_eligible"] is True


@pytest.mark.parametrize(
    ("payload", "loc"),
    [
        ({"title": "   "}, "title"),
        ({}, "title"),
        ({"title": "X", "publisher_age_min_months": 1201}, "publisher_age_min_months"),
        ({"title": "X", "custom_age_max_months": -1}, "custom_age_max_months"),
        (
            {"title": "X", "publisher_age_min_months": 72, "publisher_age_max_months": 36},
            "publisher_age_min_months",
        ),
        (
            {"title": "X", "custom_age_min_months": 72, "custom_age_max_months": 36},
            "custom_age_min_months",
        ),
        ({"title": "X", "language": "xx"}, "language"),
        ({"title": "X", "language": "rom"}, "language"),
        ({"title": "X", "cover_url": "javascript:alert(1)"}, "cover_url"),
        ({"title": "X", "search_text": "hack"}, "search_text"),
        ({"title": "X", "authors": [{"id": None, "name": None}]}, "authors"),
        ({"title": "X", "authors": [{"create_new": True}]}, "authors"),
    ],
)
def test_create_validation_errors(auth_client: TestClient, payload: dict, loc: str) -> None:
    response = auth_client.post("/api/books", json=payload)
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["message"] == "Datele trimise nu sunt valide."
    assert any(loc in field["loc"] for field in body["details"]["fields"])


def test_validation_messages_are_romanian(auth_client: TestClient) -> None:
    response = auth_client.post("/api/books", json={"title": "X", "publication_year": "abc"})
    assert response.json()["error"]["details"]["fields"][0]["message"] == (
        "Trebuie să fie un număr întreg."
    )


def test_open_ended_age_ranges_allowed(auth_client: TestClient) -> None:
    book = create(auth_client, publisher_age_min_months=36)
    assert book["effective_age_min_months"] == 36
    assert book["effective_age_max_months"] is None


@pytest.mark.parametrize("isbn", ["9780306406158", "0306406153", "9771234567898", "12345"])
def test_invalid_isbn_rejected_on_create(auth_client: TestClient, isbn: str) -> None:
    response = auth_client.post("/api/books", json={"title": "X", "isbn": isbn})
    assert response.status_code == 422
    assert error_code(response) == "invalid_isbn"


@pytest.mark.parametrize("second", ["9780306406157", "0306406152", "978-0-306-40615-7"])
def test_duplicate_isbn_detected_across_formats(auth_client: TestClient, second: str) -> None:
    first = create(auth_client, isbn="0-306-40615-2")
    response = auth_client.post("/api/books", json={"title": "Alta", "isbn": second})
    assert response.status_code == 409
    assert error_code(response) == "duplicate_isbn"
    assert response.json()["error"]["details"]["book_id"] == first["id"]


def test_patch_changes_only_supplied_fields(auth_client: TestClient) -> None:
    book = create(
        auth_client,
        "Titlu",
        subtitle="Sub",
        publisher_age_min_months=36,
        publisher_age_max_months=72,
        authors=[{"name": "A"}],
    )
    response = auth_client.patch(f"/api/books/{book['id']}", json={"owned": True})
    assert response.status_code == 200
    updated = response.json()
    assert updated["owned"] is True
    for key in ("title", "subtitle", "publisher_age_min_months", "authors", "isbn13"):
        assert updated[key] == book[key]


def test_patch_isbn_accepts_isbn10_and_validates(auth_client: TestClient) -> None:
    book = create(auth_client)
    ok = auth_client.patch(f"/api/books/{book['id']}", json={"isbn": "080442957x"})
    assert ok.json()["isbn13"] == "9780804429573"
    bad = auth_client.patch(f"/api/books/{book['id']}", json={"isbn": "0804429571"})
    assert bad.status_code == 422 and error_code(bad) == "invalid_isbn"
    cleared = auth_client.patch(f"/api/books/{book['id']}", json={"isbn": None})
    assert cleared.json()["isbn13"] is None


def test_patch_duplicate_isbn_rejected(auth_client: TestClient) -> None:
    create(auth_client, "A", isbn="9780306406157")
    other = create(auth_client, "B")
    response = auth_client.patch(f"/api/books/{other['id']}", json={"isbn": "0306406152"})
    assert response.status_code == 409 and error_code(response) == "duplicate_isbn"


def test_patch_keeping_own_isbn_is_not_duplicate(auth_client: TestClient) -> None:
    book = create(auth_client, isbn="9780306406157")
    response = auth_client.patch(f"/api/books/{book['id']}", json={"isbn": "0306406152"})
    assert response.status_code == 200


def test_patch_title_updates_search_text(auth_client: TestClient, db: Session) -> None:
    book = create(auth_client, "Vechi")
    auth_client.patch(f"/api/books/{book['id']}", json={"title": "Țară nouă"})
    assert db.get(Book, book["id"]).search_text == "tara noua"  # type: ignore[union-attr]


def test_patch_rejects_null_title_and_empty_title(auth_client: TestClient) -> None:
    book = create(auth_client)
    for payload in ({"title": None}, {"title": " "}, {"owned": None}):
        response = auth_client.patch(f"/api/books/{book['id']}", json=payload)
        assert response.status_code == 422, payload


def test_patch_age_validates_resulting_pair(auth_client: TestClient) -> None:
    book = create(auth_client, custom_age_max_months=36)
    response = auth_client.patch(f"/api/books/{book['id']}", json={"custom_age_min_months": 48})
    assert response.status_code == 422
    assert error_code(response) == "validation_error"


def test_family_override_never_alters_publisher_values(auth_client: TestClient) -> None:
    book = create(auth_client, publisher_age_min_months=36, publisher_age_max_months=72)
    custom = auth_client.patch(
        f"/api/books/{book['id']}", json={"custom_age_min_months": 60}
    ).json()
    assert (custom["publisher_age_min_months"], custom["publisher_age_max_months"]) == (36, 72)
    assert (custom["effective_age_min_months"], custom["effective_age_max_months"]) == (60, None)
    assert custom["effective_age_source"] == "custom"
    cleared = auth_client.patch(
        f"/api/books/{book['id']}",
        json={"custom_age_min_months": None, "custom_age_max_months": None},
    ).json()
    assert (cleared["effective_age_min_months"], cleared["effective_age_max_months"]) == (36, 72)
    assert cleared["effective_age_source"] == "publisher"


def test_unknown_book_returns_404(auth_client: TestClient) -> None:
    missing = "00000000-0000-0000-0000-000000000000"
    for method in ("get", "patch", "delete"):
        kwargs = {"json": {"owned": True}} if method == "patch" else {}
        response = getattr(auth_client, method)(f"/api/books/{missing}", **kwargs)
        assert response.status_code == 404
        assert error_code(response) == "book_not_found"
    assert auth_client.get("/api/books/not-a-uuid").status_code == 422


# --- Authors ---------------------------------------------------------------------------------


def test_authors_keep_order_and_display_names(auth_client: TestClient, db: Session) -> None:
    book = create(auth_client, authors=[{"name": "Zoe B"}, {"name": "ana a"}, {"name": "Mihai C"}])
    assert [a["name"] for a in book["authors"]] == ["Zoe B", "ana a", "Mihai C"]
    positions = db.scalars(
        select(BookAuthor.position)
        .where(BookAuthor.book_id == book["id"])
        .order_by(BookAuthor.position)
    ).all()
    assert positions == [0, 1, 2]


def test_identical_name_reuses_author(auth_client: TestClient, db: Session) -> None:
    a = create(auth_client, "A", authors=[{"name": "Ion Creangă"}])
    b = create(auth_client, "B", authors=[{"name": "Ion Creangă"}])
    assert a["authors"][0]["id"] == b["authors"][0]["id"]
    assert db.scalar(select(func.count()).select_from(Author)) == 1


def test_near_match_returns_collision_and_saves_nothing(
    auth_client: TestClient, db: Session
) -> None:
    existing = create(auth_client, "A", authors=[{"name": "Ion Creangă"}])["authors"][0]
    response = auth_client.post(
        "/api/books",
        json={"title": "B", "authors": [{"name": "Mihai Eminescu"}, {"name": "ion creanga"}]},
    )
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "author_name_collision"
    assert error["details"]["collisions"] == [
        {"index": 1, "name": "ion creanga", "candidates": [existing]}
    ]
    assert db.scalar(select(func.count()).select_from(Book)) == 1
    assert db.scalar(select(func.count()).select_from(Author)) == 1  # Eminescu not created


def test_cedilla_variant_is_a_collision(auth_client: TestClient) -> None:
    create(auth_client, "A", authors=[{"name": "Ștefan"}])
    response = auth_client.post("/api/books", json={"title": "B", "authors": [{"name": "Ştefan"}]})
    assert response.status_code == 409


def test_collision_resolved_by_id_or_create_new(auth_client: TestClient, db: Session) -> None:
    existing = create(auth_client, "A", authors=[{"name": "Ion Creangă"}])["authors"][0]
    by_id = create(auth_client, "B", authors=[{"id": existing["id"]}])
    assert by_id["authors"] == [existing]
    separate = create(auth_client, "C", authors=[{"name": "Ion Creanga", "create_new": True}])
    assert separate["authors"][0]["id"] != existing["id"]
    assert separate["authors"][0]["name"] == "Ion Creanga"
    assert db.scalar(select(func.count()).select_from(Author)) == 2


def test_create_new_with_identical_name_makes_separate_author(auth_client: TestClient) -> None:
    first = create(auth_client, "A", authors=[{"name": "Maria Pop"}])["authors"][0]
    second = create(auth_client, "B", authors=[{"name": "Maria Pop", "create_new": True}])
    assert second["authors"][0]["id"] != first["id"]
    # Two identical names now exist: a plain name is ambiguous and must be confirmed.
    response = auth_client.post(
        "/api/books", json={"title": "C", "authors": [{"name": "Maria Pop"}]}
    )
    assert response.status_code == 409
    candidates = response.json()["error"]["details"]["collisions"][0]["candidates"]
    assert [c["id"] for c in candidates] == [first["id"], second["authors"][0]["id"]]


def test_identical_name_preferred_as_default_candidate(auth_client: TestClient) -> None:
    near = create(auth_client, "A", authors=[{"name": "Ion Creanga"}])["authors"][0]
    exact = create(auth_client, "B", authors=[{"name": "Ion Creangă", "create_new": True}])
    exact_author = exact["authors"][0]
    # Exactly one identical name: reused even though a near match also exists.
    reused = create(auth_client, "C", authors=[{"name": "Ion Creangă"}])
    assert reused["authors"] == [exact_author]
    assert near["id"] != exact_author["id"]


def test_existing_authors_never_merged_or_renamed(auth_client: TestClient, db: Session) -> None:
    create(auth_client, "A", authors=[{"name": "ION CREANGĂ"}])
    create(auth_client, "B", authors=[{"name": "Ion Creangă", "create_new": True}])
    names = sorted(db.scalars(select(Author.name)))
    assert names == ["ION CREANGĂ", "Ion Creangă"]


def test_duplicate_author_in_one_book_rejected(auth_client: TestClient) -> None:
    author = create(auth_client, "A", authors=[{"name": "X"}])["authors"][0]
    for authors in ([{"id": author["id"]}, {"name": "X"}], [{"name": "Nou"}, {"name": "Nou"}]):
        response = auth_client.post("/api/books", json={"title": "B", "authors": authors})
        assert response.status_code == 422, authors


def test_unknown_author_id_rejected(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/api/books",
        json={"title": "B", "authors": [{"id": "00000000-0000-0000-0000-000000000001"}]},
    )
    assert response.status_code == 422


def test_patch_authors_replaces_list_and_omitting_keeps_it(auth_client: TestClient) -> None:
    book = create(auth_client, authors=[{"name": "A"}, {"name": "B"}])
    kept = auth_client.patch(f"/api/books/{book['id']}", json={"title": "Nou"}).json()
    assert [a["name"] for a in kept["authors"]] == ["A", "B"]
    swapped = auth_client.patch(
        f"/api/books/{book['id']}",
        json={"authors": [{"id": book["authors"][1]["id"]}, {"name": "C"}, {"name": "A"}]},
    ).json()
    assert [a["name"] for a in swapped["authors"]] == ["B", "C", "A"]
    emptied = auth_client.patch(f"/api/books/{book['id']}", json={"authors": []}).json()
    assert emptied["authors"] == []


def test_patch_with_collision_changes_nothing(auth_client: TestClient) -> None:
    create(auth_client, "A", authors=[{"name": "Ion Creangă"}])
    book = create(auth_client, "B", authors=[{"name": "Altul"}])
    response = auth_client.patch(
        f"/api/books/{book['id']}", json={"title": "Schimbat", "authors": [{"name": "ion creanga"}]}
    )
    assert response.status_code == 409
    unchanged = auth_client.get(f"/api/books/{book['id']}").json()
    assert unchanged["title"] == "B"
    assert [a["name"] for a in unchanged["authors"]] == ["Altul"]


# --- Search ----------------------------------------------------------------------------------


def test_search_ignores_diacritics_case_and_cedilla(auth_client: TestClient) -> None:
    create(auth_client, "Povești", subtitle="de seară")
    create(auth_client, "Ţara lui Andrei")  # cedilla
    create(auth_client, "Altceva")
    assert titles(auth_client, search="Povesti") == ["Povești"]
    assert titles(auth_client, search="POVEŞTI") == ["Povești"]  # cedilla query
    assert titles(auth_client, search="seara") == ["Povești"]  # subtitle
    assert titles(auth_client, search="Țara") == ["Ţara lui Andrei"]  # comma query
    assert titles(auth_client, search="  tara   LUI ") == ["Ţara lui Andrei"]


def test_search_matches_author_names(auth_client: TestClient) -> None:
    create(auth_client, "Amintiri", authors=[{"name": "Ion Creangă"}])
    create(auth_client, "Poezii", authors=[{"name": "Mihai Eminescu"}])
    assert titles(auth_client, search="creanga") == ["Amintiri"]


def test_search_escapes_like_wildcards(auth_client: TestClient) -> None:
    create(auth_client, "100% adevărat")
    create(auth_client, "1000 de zile")
    assert titles(auth_client, search="100%") == ["100% adevărat"]
    assert titles(auth_client, search="_") == []


@pytest.mark.parametrize(
    "term", ["9780306406157", "978-0-306-40615-7", "0306406152", "0-306-40615-2"]
)
def test_search_by_isbn_in_any_format(auth_client: TestClient, term: str) -> None:
    create(auth_client, "Cu ISBN", isbn="0306406152")
    create(auth_client, "Fără ISBN")
    assert titles(auth_client, search=term) == ["Cu ISBN"]


def test_search_with_invalid_isbn_shape_rejected(auth_client: TestClient) -> None:
    response = auth_client.get("/api/books", params={"search": "0306406153"})
    assert response.status_code == 422
    assert error_code(response) == "invalid_isbn"


# --- Filters ---------------------------------------------------------------------------------


Y = 12


@pytest.fixture
def age_books(auth_client: TestClient) -> None:
    create(auth_client, "2-5", publisher_age_min_months=2 * Y, publisher_age_max_months=5 * Y)
    create(auth_client, "3+", publisher_age_min_months=3 * Y)
    create(auth_client, "pana la 4", publisher_age_max_months=4 * Y)
    create(auth_client, "fara varsta")
    # Family range 10-12 overrides publisher 0-2.
    create(
        auth_client,
        "familie 10-12",
        publisher_age_min_months=0,
        publisher_age_max_months=2 * Y,
        custom_age_min_months=10 * Y,
        custom_age_max_months=12 * Y,
    )
    # Family open-ended max only: publisher min is NOT used.
    create(
        auth_client,
        "familie pana la 1",
        publisher_age_min_months=5 * Y,
        custom_age_max_months=1 * Y,
    )


@pytest.mark.usefixtures("age_books")
@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"age_min_months": 4 * Y, "age_max_months": 6 * Y}, ["2-5", "3+", "pana la 4"]),
        ({"age_min_months": 0, "age_max_months": 2 * Y}, ["2-5", "familie pana la 1", "pana la 4"]),
        ({"age_min_months": 10 * Y}, ["3+", "familie 10-12"]),
        ({"age_max_months": 1 * Y}, ["familie pana la 1", "pana la 4"]),
        ({"age_min_months": 5 * Y, "age_max_months": 5 * Y}, ["2-5", "3+"]),
        ({"age_min_months": 0}, ["2-5", "3+", "familie 10-12", "familie pana la 1", "pana la 4"]),
    ],
)
def test_age_filter_overlap(auth_client: TestClient, params: dict, expected: list[str]) -> None:
    assert sorted(titles(auth_client, **params)) == sorted(expected)


@pytest.mark.usefixtures("age_books")
def test_missing_age_range_filter(auth_client: TestClient) -> None:
    assert titles(auth_client, missing_age_range="true") == ["fara varsta"]
    assert "fara varsta" not in titles(auth_client, missing_age_range="false")
    assert len(titles(auth_client, missing_age_range="false")) == 5


def test_age_filter_min_greater_than_max_rejected(auth_client: TestClient) -> None:
    response = auth_client.get("/api/books", params={"age_min_months": 60, "age_max_months": 12})
    assert response.status_code == 422


def test_effective_age_sql_matches_python(auth_client: TestClient, db: Session) -> None:
    combos = [
        (None, None, 36, 72),
        (48, None, 36, 72),
        (None, 24, 36, None),
        (None, None, None, None),
    ]
    for cmin, cmax, pmin, pmax in combos:
        create(
            auth_client,
            f"{cmin}-{cmax}-{pmin}-{pmax}",
            custom_age_min_months=cmin,
            custom_age_max_months=cmax,
            publisher_age_min_months=pmin,
            publisher_age_max_months=pmax,
        )
    rows = db.execute(
        select(Book, Book.effective_age_min_months, Book.effective_age_max_months)
    ).all()
    for book, sql_min, sql_max in rows:
        assert (sql_min, sql_max) == (book.effective_age_min_months, book.effective_age_max_months)


def test_boolean_filters(auth_client: TestClient) -> None:
    create(auth_client, "detinuta", owned=True)
    create(auth_client, "citita", has_read=True)
    create(auth_client, "nimic")
    assert titles(auth_client, owned="true") == ["detinuta"]
    assert titles(auth_client, owned="false") == ["citita", "nimic"]
    assert titles(auth_client, has_read="true") == ["citita"]
    assert titles(auth_client, has_read="false") == ["detinuta", "nimic"]


@pytest.mark.parametrize("value", ["1", "yes", "True", ""])
def test_boolean_filters_are_strict(auth_client: TestClient, value: str) -> None:
    assert auth_client.get("/api/books", params={"owned": value}).status_code == 422


def test_loan_derived_filters_and_discovery(auth_client: TestClient, db: Session) -> None:
    active = create(auth_client, "activ")
    past = create(auth_client, "returnat")
    create(auth_client, "niciodata")
    create(auth_client, "exclusa", wishlist_override=False)
    create(auth_client, "inclusa", owned=True, has_read=True, wishlist_override=True)
    create(auth_client, "detinuta", owned=True)
    add_loan(db, active["id"])
    add_loan(db, past["id"], borrowed_at=date(2026, 1, 1), returned_at=date(2026, 1, 20))

    assert titles(auth_client, currently_borrowed="true") == ["activ"]
    assert "activ" not in titles(auth_client, currently_borrowed="false")
    assert titles(auth_client, ever_borrowed="true") == ["activ", "returnat"]
    assert titles(auth_client, ever_borrowed="false") == [
        "detinuta",
        "exclusa",
        "inclusa",
        "niciodata",
    ]
    assert titles(auth_client, discovery="true") == ["inclusa", "niciodata"]
    assert titles(auth_client, discovery="false") == ["activ", "detinuta", "exclusa", "returnat"]

    items = {
        b["title"]: b
        for b in auth_client.get("/api/books", params={"page_size": 100}).json()["items"]
    }
    assert items["activ"]["currently_borrowed"] and items["activ"]["ever_borrowed"]
    assert not items["returnat"]["currently_borrowed"] and items["returnat"]["ever_borrowed"]
    assert items["niciodata"]["discovery_eligible"] and items["inclusa"]["discovery_eligible"]
    assert not items["exclusa"]["discovery_eligible"]
    assert not items["returnat"]["discovery_eligible"]


def test_author_and_language_filters(auth_client: TestClient) -> None:
    a = create(auth_client, "A", language="ro", authors=[{"name": "X"}, {"name": "Y"}])
    create(auth_client, "B", language="en", authors=[{"name": "Y"}])
    create(auth_client, "C")
    x_id = a["authors"][0]["id"]
    y_id = a["authors"][1]["id"]
    assert titles(auth_client, author=x_id) == ["A"]
    assert titles(auth_client, author=y_id) == ["A", "B"]
    assert titles(auth_client, language="en") == ["B"]
    assert auth_client.get("/api/books", params={"language": "zz"}).status_code == 422
    assert auth_client.get("/api/books", params={"author": "nope"}).status_code == 422


def test_filters_combine(auth_client: TestClient) -> None:
    create(auth_client, "Povești 1", owned=True, publisher_age_min_months=36)
    create(auth_client, "Povești 2", publisher_age_min_months=36)
    create(auth_client, "Povești 3", owned=True)
    assert titles(auth_client, search="povesti", owned="true", age_min_months=48) == ["Povești 1"]


# --- Sorting and pagination ------------------------------------------------------------------


@pytest.fixture
def sort_books(auth_client: TestClient) -> dict[str, str]:
    ids: dict[str, str] = {}
    for title, authors in [
        ("Ăla", [{"name": "Zamfir"}]),
        ("Banane", [{"name": "Ana"}]),
        ("Ana", []),
        ("Cireșe", [{"name": "ana", "create_new": True}]),
        ("Ana", []),  # duplicate title: tie broken by id
        ("Zmeu", [{"name": "Ștefan"}, {"name": "Ana"}]),
    ]:
        ids.setdefault(title, create(auth_client, title, authors=authors)["id"])
    return ids


def ids_for(client: TestClient, sort: str, **params: Any) -> list[str]:
    response = client.get("/api/books", params={"sort": sort, "page_size": 100, **params})
    assert response.status_code == 200, response.text
    return [b["id"] for b in response.json()["items"]]


def test_sort_by_title_both_directions(auth_client: TestClient, sort_books, db: Session) -> None:
    books = db.scalars(select(Book)).all()
    asc = sorted(books, key=lambda b: (b.search_text, str(b.id)))
    assert ids_for(auth_client, "title") == [str(b.id) for b in asc]
    # Descending primary key, ascending id tie-breaker.
    desc = sorted(books, key=lambda b: str(b.id))
    desc = sorted(desc, key=lambda b: b.search_text, reverse=True)
    assert ids_for(auth_client, "-title") == [str(b.id) for b in desc]
    # Diacritics do not affect order: "Ăla" sorts as "ala", before "ana".
    first_titles = [b["title"] for b in auth_client.get("/api/books").json()["items"]][:3]
    assert first_titles == ["Ăla", "Ana", "Ana"]


def test_default_sort_is_title(auth_client: TestClient, sort_books) -> None:
    assert ids_for(auth_client, "title") == [
        b["id"] for b in auth_client.get("/api/books", params={"page_size": 100}).json()["items"]
    ]


def test_sort_by_created_at_both_directions(
    auth_client: TestClient, sort_books, db: Session
) -> None:
    books = db.scalars(select(Book)).all()
    asc = sorted(books, key=lambda b: (b.created_at, str(b.id)))
    assert ids_for(auth_client, "created_at") == [str(b.id) for b in asc]
    desc = sorted(sorted(books, key=lambda b: str(b.id)), key=lambda b: b.created_at, reverse=True)
    assert ids_for(auth_client, "-created_at") == [str(b.id) for b in desc]


def test_sort_by_author_books_without_authors_last(
    auth_client: TestClient, sort_books, db: Session
) -> None:
    def first_author(b: Book) -> str | None:
        return b.author_links[0].author.normalized_name if b.author_links else None

    books = db.scalars(select(Book)).all()
    with_authors = [b for b in books if first_author(b) is not None]
    without = sorted(
        [b for b in books if first_author(b) is None], key=lambda b: (b.search_text, str(b.id))
    )
    asc = sorted(with_authors, key=lambda b: (first_author(b), b.search_text, str(b.id)))
    assert ids_for(auth_client, "author") == [str(b.id) for b in asc + without]
    desc = sorted(
        sorted(with_authors, key=lambda b: (b.search_text, str(b.id))),
        key=lambda b: first_author(b) or "",
        reverse=True,
    )
    assert ids_for(auth_client, "-author") == [str(b.id) for b in desc + without]
    titles_asc = [
        b["title"]
        for b in auth_client.get("/api/books", params={"sort": "author", "page_size": 100}).json()[
            "items"
        ]
    ]
    # "Ana" and "ana" tie on normalized name -> by title: Banane, Cireșe. Then Ștefan, Zamfir.
    assert titles_asc == ["Banane", "Cireșe", "Zmeu", "Ăla", "Ana", "Ana"]


def test_invalid_sort_rejected(auth_client: TestClient) -> None:
    response = auth_client.get("/api/books", params={"sort": "publisher"})
    assert response.status_code == 422
    assert error_code(response) == "validation_error"


@pytest.mark.parametrize(
    "sort", ["title", "-title", "created_at", "-created_at", "author", "-author"]
)
def test_pagination_is_stable_and_complete(auth_client: TestClient, sort: str) -> None:
    for i in range(23):
        # Many identical titles and authors force tie-breaking.
        create(auth_client, f"Carte {i % 3}", authors=[{"name": "Autor"}] if i % 2 else [])
    full = ids_for(auth_client, sort)
    paged: list[str] = []
    for page in range(1, 6):
        response = auth_client.get(
            "/api/books", params={"sort": sort, "page": page, "page_size": 5}
        )
        body = response.json()
        assert body["total"] == 23 and body["page"] == page and body["page_size"] == 5
        paged.extend(b["id"] for b in body["items"])
    assert paged == full
    assert len(set(paged)) == 23


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 0}, {"page_size": 101}])
def test_pagination_bounds(auth_client: TestClient, params: dict) -> None:
    assert auth_client.get("/api/books", params=params).status_code == 422


# --- Deletion --------------------------------------------------------------------------------


def _count(db: Session, model) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_delete_book_without_loans(auth_client: TestClient, db: Session) -> None:
    book = create(auth_client, authors=[{"name": "A"}])
    assert auth_client.delete(f"/api/books/{book['id']}").status_code == 204
    assert _count(db, Book) == 0
    assert _count(db, BookAuthor) == 0
    assert _count(db, Author) == 1  # authors are kept


@pytest.mark.parametrize("confirm", [None, "false", "true"])
def test_delete_rejected_with_active_loan_even_when_confirmed(
    auth_client: TestClient, db: Session, confirm: str | None
) -> None:
    book = create(auth_client)
    add_loan(db, book["id"], borrowed_at=date(2026, 1, 1), returned_at=date(2026, 1, 2))
    add_loan(db, book["id"], borrowed_at=date(2026, 1, 3))
    params = {"confirm_delete_history": confirm} if confirm else {}
    response = auth_client.delete(f"/api/books/{book['id']}", params=params)
    assert response.status_code == 409
    assert error_code(response) == "book_has_active_loan"
    assert _count(db, Book) == 1
    assert _count(db, Loan) == 2


@pytest.mark.parametrize("confirm", [None, "false"])
def test_delete_with_history_requires_confirmation(
    auth_client: TestClient, db: Session, confirm: str | None
) -> None:
    book = create(auth_client)
    add_loan(db, book["id"], borrowed_at=date(2026, 1, 1), returned_at=date(2026, 1, 2))
    add_loan(db, book["id"], borrowed_at=date(2026, 1, 3), returned_at=date(2026, 1, 4))
    params = {"confirm_delete_history": confirm} if confirm else {}
    response = auth_client.delete(f"/api/books/{book['id']}", params=params)
    assert response.status_code == 409
    assert error_code(response) == "book_has_loan_history"
    assert response.json()["error"]["details"] == {"loan_count": 2}
    assert _count(db, Book) == 1 and _count(db, Loan) == 2


def test_delete_with_history_confirmed_removes_book_and_loans(
    auth_client: TestClient, db: Session
) -> None:
    book = create(auth_client, authors=[{"name": "A"}])
    other = create(auth_client, "Alta")
    add_loan(db, book["id"], borrowed_at=date(2026, 1, 1), returned_at=date(2026, 1, 2))
    add_loan(db, other["id"], borrowed_at=date(2026, 1, 1), returned_at=date(2026, 1, 2))
    response = auth_client.delete(
        f"/api/books/{book['id']}", params={"confirm_delete_history": "true"}
    )
    assert response.status_code == 204
    assert _count(db, Book) == 1
    assert _count(db, Loan) == 1  # the other book's loan is untouched
    assert _count(db, BookAuthor) == 0


@pytest.mark.parametrize("value", ["yes", "1", "TRUE", ""])
def test_delete_invalid_confirmation_value_rejected(
    auth_client: TestClient, db: Session, value: str
) -> None:
    book = create(auth_client)
    response = auth_client.delete(
        f"/api/books/{book['id']}", params={"confirm_delete_history": value}
    )
    assert response.status_code == 422
    assert _count(db, Book) == 1


def test_openapi_documents_books() -> None:
    from app.main import create_app

    paths = create_app().openapi()["paths"]
    assert {"/api/books", "/api/books/{book_id}", "/api/auth/login"} <= set(paths)


def test_docs_disabled_by_default(client: TestClient) -> None:
    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404
