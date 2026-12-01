"""Fail closed before destructive synthetic-database operations."""

import os

from sqlalchemy import text

from app.core.db import engine


def verify_test_database() -> None:
    expected = os.environ.get("TEST_DATABASE_CONFIRM")
    if (
        not expected
        or not expected.endswith("_test")
        or engine.url.database != expected
    ):
        raise RuntimeError(
            "Set TEST_DATABASE_CONFIRM to the dedicated *_test database name"
        )
    with engine.connect() as connection:
        actual = connection.execute(text("SELECT current_database()")).scalar_one()
    if actual != expected:
        raise RuntimeError("Connected database differs from the confirmed test target")
    print(  # noqa: T201 - CLI verification output
        f"Verified synthetic database: {engine.url.host}:{engine.url.port or 5432}/{actual}"
    )


if __name__ == "__main__":
    verify_test_database()
