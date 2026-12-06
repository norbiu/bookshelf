"""Authentication and CSRF dependencies applied to every protected router."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.models import HouseholdUser, UserSession
from app.auth.service import find_valid_session
from app.core.clock import Clock, get_clock
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import constant_time_equals, sha256_hex

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@dataclass(frozen=True)
class AuthContext:
    session: UserSession
    user: HouseholdUser
    token: str


def _not_authenticated() -> ApiError:
    return ApiError(401, "not_authenticated", "Sesiunea a expirat sau nu ești autentificat.")


def get_auth_context(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    clock: Annotated[Clock, Depends(get_clock)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise _not_authenticated()
    session = find_valid_session(db, token, clock())
    if session is None:
        raise _not_authenticated()
    if request.method in UNSAFE_METHODS:
        header = request.headers.get("X-CSRF-Token")
        if not header or not constant_time_equals(sha256_hex(header), session.csrf_token_hash):
            raise ApiError(
                403, "csrf_failed", "Cererea nu a putut fi verificată. Reîncarcă pagina."
            )
    return AuthContext(session=session, user=session.user, token=token)


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
