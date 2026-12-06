"""Household account administration.

python -m app.auth.cli create-user --username familia
python -m app.auth.cli cleanup
"""

import argparse
import getpass
import sys

from app.auth import service
from app.core.clock import utc_now
from app.core.config import get_settings
from app.core.database import new_session

MIN_PASSWORD_LENGTH = 10


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Parolă: ")
        if getpass.getpass("Repetă parola: ") != password:
            sys.exit("Parolele nu coincid.")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Parola trebuie să aibă cel puțin {MIN_PASSWORD_LENGTH} caractere.")
    return password


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.auth.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser(
        "create-user", help="Creează contul familiei sau îi resetează parola."
    )
    create.add_argument("--username", required=True)
    create.add_argument(
        "--password-stdin", action="store_true", help="Citește parola de pe intrarea standard."
    )
    commands.add_parser("cleanup", help="Șterge sesiunile expirate și încercările vechi.")
    args = parser.parse_args(argv)

    if args.command == "create-user":
        username = args.username.strip()
        if not username:
            sys.exit("Numele de utilizator nu poate fi gol.")
        password = _read_password(args.password_stdin)
        with new_session() as db:
            try:
                created = service.create_or_reset_user(db, username, password, utc_now())
            except service.OtherUserExistsError as exc:
                sys.exit(
                    f"Există deja contul familiei „{exc.username}”. "
                    "Rulează comanda cu acel nume pentru a-i reseta parola."
                )
        print(
            "Contul a fost creat."
            if created
            else "Parola a fost resetată; sesiunile au fost închise."
        )
    elif args.command == "cleanup":
        with new_session() as db:
            service.cleanup(db, utc_now(), get_settings())
            db.commit()
        print("Curățenie terminată.")


if __name__ == "__main__":
    main()
