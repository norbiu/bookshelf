"""Strict query-parameter parsing shared by routers."""

from typing import Annotated, Any

from pydantic import BeforeValidator


def _strict_bool(value: Any) -> Any:
    """Accept only the literal strings "true" and "false" (and real booleans)."""
    if isinstance(value, bool) or value is None:
        return value
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("Valoarea trebuie să fie true sau false.")


StrictBool = Annotated[bool, BeforeValidator(_strict_bool)]
