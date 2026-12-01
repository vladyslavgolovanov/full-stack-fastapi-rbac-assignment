"""Standalone populated-database check. Use a fresh dedicated *_test database."""

import uuid
from datetime import timedelta

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.db import engine
from app.core.security import create_access_token
from app.main import app
from app.test_database import verify_test_database

verify_test_database()
with engine.connect() as connection:
    assert (
        connection.execute(
            text("SELECT to_regclass('public.alembic_version')")
        ).scalar()
        is None
    ), "Migration check requires a fresh database"
config = Config("alembic.ini")
command.upgrade(config, "fe56fa70289e")
ids = [uuid.uuid4() for _ in range(4)]
with engine.begin() as connection:
    for i, identifier in enumerate(ids):
        connection.execute(
            text(
                'INSERT INTO "user" (id, email, hashed_password, is_active, is_superuser, full_name) VALUES (:id, :email, :password, :active, :admin, :name)'
            ),
            {
                "id": identifier,
                "email": f"migration{i}@example.com",
                "password": "synthetic-hash",
                "active": i < 2,
                "admin": i % 2 == 0,
                "name": f"Existing {i}",
            },
        )
    connection.execute(
        text("INSERT INTO item (id, owner_id, title) VALUES (:id, :owner, :title)"),
        {"id": uuid.uuid4(), "owner": ids[1], "title": "Preserved item"},
    )
    before = connection.execute(
        text(
            'SELECT id, email, hashed_password, is_active, is_superuser, full_name, created_at FROM "user" ORDER BY email'
        )
    ).all()
    items_before = connection.execute(text("SELECT * FROM item")).all()
# Tokens issued before the migration must preserve their access.
tokens = [create_access_token(identifier, timedelta(minutes=5)) for identifier in ids]
command.upgrade(config, "head")
with engine.connect() as connection:
    assert (
        connection.execute(
            text(
                'SELECT id, email, hashed_password, is_active, is_superuser, full_name, created_at FROM "user" ORDER BY email'
            )
        ).all()
        == before
    )
    assert connection.execute(text("SELECT * FROM item")).all() == items_before
    assert connection.execute(
        text('SELECT role FROM "user" ORDER BY email')
    ).scalars().all() == ["admin", "member", "admin", "member"]
with TestClient(app) as client:
    for i, token in enumerate(tokens):
        response = client.get(
            "/api/v1/users/", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == ([200, 403, 400, 400][i])
command.downgrade(config, "fe56fa70289e")
with engine.connect() as connection:
    assert (
        connection.execute(
            text(
                'SELECT id, email, hashed_password, is_active, is_superuser, full_name, created_at FROM "user" ORDER BY email'
            )
        ).all()
        == before
    )
print("Populated upgrade, existing tokens, preserved items/users, and downgrade passed")  # noqa: T201 - CLI verification output
