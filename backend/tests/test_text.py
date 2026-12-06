import pytest

from app.core.text import normalize_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Povești", "povesti"),
        ("Poveşti", "povesti"),  # cedilla
        ("POVEȘTI", "povesti"),
        ("POVEŞTI", "povesti"),
        ("Ţară", "tara"),
        ("Țară", "tara"),
        ("Ion Creangă", "ion creanga"),
        ("Mâine În Râu", "maine in rau"),
        ("  Multe   spații\tși\nrânduri  ", "multe spatii si randuri"),
        ("Straße", "strasse"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_text(raw: str | None, expected: str) -> None:
    assert normalize_text(raw) == expected


@pytest.mark.parametrize(("comma", "cedilla"), [("ș", "ş"), ("Ș", "Ş"), ("ț", "ţ"), ("Ț", "Ţ")])
def test_comma_and_cedilla_forms_match_both_ways(comma: str, cedilla: str) -> None:
    assert normalize_text(comma) == normalize_text(cedilla)
    assert normalize_text(f"a{comma}a") == normalize_text(f"A{cedilla}A")
