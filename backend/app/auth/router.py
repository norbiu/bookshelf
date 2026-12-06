from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.dependencies import CurrentAuth
from app.auth.schemas import AuthResponse, LoginRequest, UserOut
from app.core.clock import Clock, Sleeper, get_clock, get_sleeper
from app.core.config import Settings, get_settings
from app.core.database import get_db, new_session
from app.core.errors import ApiError
from app.core.security import derive_csrf_token

router = APIRouter(prefix="/auth", tags=["auth"])


def _evaluate(ip: str, username: str, clock: Clock, settings: Settings) -> service.ThrottleDecision:
    with new_session() as db:
        return service.evaluate_throttle(db, ip, username, clock(), settings)


def _authenticate(
    body: LoginRequest, ip: str, previous: str | None, clock: Clock, settings: Settings
) -> service.LoginResult | None:
    with new_session() as db:
        return service.authenticate(
            db,
            username=body.username,
            password=body.password,
            client_ip=ip,
            previous_token=previous,
            now=clock(),
            settings=settings,
        )


@router.post(
    "/login",
    response_model=AuthResponse,
    responses={401: {}, 429: {}},
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    clock: Annotated[Clock, Depends(get_clock)],
    sleep: Annotated[Sleeper, Depends(get_sleeper)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthResponse:
    ip = service.resolve_client_ip(
        request.client.host if request.client else None,
        request.headers.get("X-Forwarded-For"),
        settings,
    )
    # Each step uses its own short DB session, so no connection is held while waiting.
    decision = await run_in_threadpool(_evaluate, ip, body.username, clock, settings)
    if decision.retry_after_seconds is not None:
        raise ApiError(
            429,
            "rate_limited",
            "Prea multe încercări eșuate. Încearcă din nou mai târziu.",
            {"retry_after_seconds": decision.retry_after_seconds},
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    if decision.delay_seconds > 0:
        await sleep(decision.delay_seconds)

    previous = request.cookies.get(settings.session_cookie_name)
    result = await run_in_threadpool(_authenticate, body, ip, previous, clock, settings)
    if result is None:
        raise ApiError(401, "invalid_credentials", "Numele de utilizator sau parola sunt greșite.")

    response.set_cookie(
        settings.session_cookie_name,
        result.session_token,
        max_age=settings.session_ttl_days * 24 * 3600,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return AuthResponse(user=UserOut(username=result.user.username), csrf_token=result.csrf_token)


@router.post("/logout", status_code=204, response_class=Response)
def logout(
    auth: CurrentAuth,
    db: Annotated[Session, Depends(get_db)],
    clock: Annotated[Clock, Depends(get_clock)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    service.revoke_session(db, auth.session, clock())
    response = Response(status_code=204)
    response.delete_cookie(
        settings.session_cookie_name,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.get("/me", response_model=AuthResponse)
def me(auth: CurrentAuth) -> AuthResponse:
    return AuthResponse(
        user=UserOut(username=auth.user.username), csrf_token=derive_csrf_token(auth.token)
    )
