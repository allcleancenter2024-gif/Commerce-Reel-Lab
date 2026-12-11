import argparse
import os
import secrets
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from commerce_api.persistence.database import build_engine
from commerce_api.persistence.models import User
from commerce_api.security.auth import digest_token
from commerce_api.security.files import make_private
from commerce_api.settings import Settings


def create_user(display_name: str, token_file: Path) -> UUID:
    if not 1 <= len(display_name.strip()) <= 100:
        raise ValueError("Display name must be 1 to 100 non-blank characters")
    token = "crl_" + secrets.token_urlsafe(32)
    engine = build_engine(Settings())
    try:
        with token_file.open("x", encoding="utf-8") as output:
            try:
                make_private(token_file)
                with Session(engine) as session:
                    user = User(display_name=display_name.strip(), token_digest=digest_token(token))
                    session.add(user)
                    session.flush()
                    output.write(token + "\n")
                    output.flush()
                    os.fsync(output.fileno())
                    user_id = user.id
                    session.commit()
                return user_id
            except Exception:
                output.seek(0)
                output.truncate()
                raise
    finally:
        engine.dispose()


def revoke_user(user_id: UUID) -> None:
    engine = build_engine(Settings())
    try:
        with Session(engine) as session:
            user = session.scalar(select(User).where(User.id == user_id))
            if user is None:
                raise ValueError("User not found")
            user.active = False
            session.commit()
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Private local API access provisioning")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user")
    create.add_argument("--name", required=True)
    create.add_argument("--token-file", type=Path, required=True)
    revoke = commands.add_parser("revoke-user")
    revoke.add_argument("--user-id", type=UUID, required=True)
    args = parser.parse_args()
    try:
        if args.command == "create-user":
            user_id = create_user(args.name, args.token_file)
            print(f"Created user {user_id}; credential saved to the requested file.")
        else:
            revoke_user(args.user_id)
            print("User access revoked.")
    except Exception:
        parser.exit(1, "Operation failed; check settings, database and file permissions.\n")


if __name__ == "__main__":
    main()
