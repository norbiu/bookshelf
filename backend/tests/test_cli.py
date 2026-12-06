import io

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.cli import main
from app.auth.models import HouseholdUser, UserSession
from app.core.security import verify_password


def run(monkeypatch: pytest.MonkeyPatch, password: str, *args: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(password + "\n"))
    main(["create-user", *args, "--password-stdin"])


def test_create_user_stores_argon2id_hash(monkeypatch, db: Session, capsys) -> None:
    run(monkeypatch, "o-parola-lunga", "--username", "familia")
    user = db.scalars(select(HouseholdUser)).one()
    assert user.username == "familia"
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password(user.password_hash, "o-parola-lunga")
    assert "creat" in capsys.readouterr().out


def test_create_user_again_resets_password_and_revokes_sessions(
    monkeypatch, db: Session, client, capsys
) -> None:
    run(monkeypatch, "o-parola-lunga", "--username", "familia")
    assert (
        client.post(
            "/api/auth/login", json={"username": "familia", "password": "o-parola-lunga"}
        ).status_code
        == 200
    )
    run(monkeypatch, "alta-parola-lunga", "--username", "familia")
    db.expire_all()
    user = db.scalars(select(HouseholdUser)).one()
    assert verify_password(user.password_hash, "alta-parola-lunga")
    assert all(s.revoked_at is not None for s in db.scalars(select(UserSession)))
    assert client.get("/api/auth/me").status_code == 401


def test_second_household_user_refused(monkeypatch, db: Session) -> None:
    run(monkeypatch, "o-parola-lunga", "--username", "familia")
    with pytest.raises(SystemExit):
        run(monkeypatch, "o-parola-lunga", "--username", "altcineva")
    assert len(db.scalars(select(HouseholdUser)).all()) == 1


def test_short_password_refused(monkeypatch, db: Session) -> None:
    with pytest.raises(SystemExit):
        run(monkeypatch, "scurta", "--username", "familia")
    assert db.scalars(select(HouseholdUser)).all() == []
