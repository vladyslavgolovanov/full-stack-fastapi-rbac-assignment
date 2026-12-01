"""Seed synthetic roles only after verifying the disposable database."""

from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.core.db import engine
from app.models import Role, UserCreate
from app.test_database import verify_test_database


def main() -> None:
    verify_test_database()
    with Session(engine) as session:
        for role in Role:
            email = f"{role.value}@example.com"
            if not crud.get_user_by_email(session=session, email=email):
                crud.create_user(
                    session=session,
                    user_create=UserCreate(
                        email=email,
                        password=settings.FIRST_SUPERUSER_PASSWORD,
                        full_name=f"Demo {role.value.title()}",
                        role=role,
                    ),
                )
            print(f"{role.value}: {email}")  # noqa: T201 - CLI verification output


if __name__ == "__main__":
    main()
