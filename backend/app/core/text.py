"""The single text normalization function used for search, sorting and author matching."""

import re
import unicodedata

_COMMA_CEDILLA = str.maketrans(
    {
        "ș": "s",
        "ş": "s",
        "Ș": "s",
        "Ş": "s",
        "ț": "t",
        "ţ": "t",
        "Ț": "t",
        "Ţ": "t",
    }
)
_WHITESPACE = re.compile(r"\s+")


def normalize_text(value: str | None) -> str:
    """Normalize text for matching (data model §9).

    1. Comma-below and cedilla forms of ș/ț become s/t.
    2. NFKD decomposition, combining marks removed.
    3. Case-folded.
    4. Whitespace collapsed and trimmed.
    """
    if not value:
        return ""
    text = value.translate(_COMMA_CEDILLA)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold()
    return _WHITESPACE.sub(" ", text).strip()
