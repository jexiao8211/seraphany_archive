"""Create an admin user, or promote an existing one.

Run from the backend directory: poetry run python create_admin.py

Prompts for anything not given in ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_FIRST_NAME, ADMIN_LAST_NAME.
"""

import os
import sys
from getpass import getpass

from pydantic import ValidationError

from app.auth import create_user, find_user_by_email
from app.database import SessionLocal
from app.schemas import UserCreate


def ask(variable: str, prompt: str, default: str = "") -> str:
    return os.getenv(variable) or input(prompt).strip() or default


def ask_password() -> str:
    if password := os.getenv("ADMIN_PASSWORD"):
        return password
    password = getpass("Password (min 8 characters): ")
    if getpass("Confirm password: ") != password:
        sys.exit("Passwords do not match.")
    return password


def main() -> None:
    email = ask("ADMIN_EMAIL", "Admin email: ")
    with SessionLocal() as db:
        if user := find_user_by_email(db, email):
            if input(f"{user.email} already exists. Make them an admin? (y/n): ").lower() != "y":
                sys.exit("No changes made.")
            user.is_admin = True
            db.commit()
            print(f"{user.email} is now an admin.")
            return

        try:
            details = UserCreate(
                email=email,
                password=ask_password(),
                first_name=ask("ADMIN_FIRST_NAME", "First name (default: Admin): ", "Admin"),
                last_name=ask("ADMIN_LAST_NAME", "Last name (default: User): ", "User"),
            )
        except ValidationError as error:
            # Only the messages: the full error would print the password.
            sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors()))
        user = create_user(db, **details.model_dump(), is_admin=True)
        print(f"Created admin {user.email} (id {user.id}).")


if __name__ == "__main__":
    main()
